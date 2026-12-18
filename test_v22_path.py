"""
KShell 2.2 系统 PATH / 环境变量修复测试

覆盖:
  · 环境变量实时同步（set/unset 对子进程立即生效）
  · 运行时修改 PATH 立即重建索引（set PATH / 直接修改 / path -a）
  · 显式路径解析与执行（./tool、绝对路径、Windows 带扩展名命令）
  · path -a / -r 校验、规范化与 os.environ 同步
  · Windows cmd 内部命令 ComSpec 兜底
"""

import os
import pathlib
import shutil
import stat
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).parent))

from kplatform import Platform
from filesystem import FileSystem
from parser import CommandParser
from process import ProcessManager
from settings import SettingsManager
from theme import ThemeManager
from builtin import BuiltinCommands

PASS = 0
FAIL = 0
TOOL_NAME = 'kshell_probe_cmd'


def check(name, condition, detail=''):
    global PASS, FAIL
    if condition:
        PASS += 1
        print(f"  [PASS] {name}")
    else:
        FAIL += 1
        print(f"  [FAIL] {name} {detail}")


def make_env(tmp_dir):
    platform = Platform()
    fs = FileSystem(platform)
    parser = CommandParser()
    settings = SettingsManager(str(pathlib.Path(tmp_dir) / 'config.json'))
    theme = ThemeManager(enabled=False)
    pm = ProcessManager(platform)
    pm.set_filesystem(fs)
    builtin = BuiltinCommands(fs, platform, parser, settings, theme)
    builtin.set_process_manager(pm)
    return platform, fs, parser, settings, theme, pm, builtin


def make_tool(directory: pathlib.Path):
    """在目录里创建一个跨平台可执行的探针命令"""
    if os.name == 'nt':
        script = directory / (TOOL_NAME + '.cmd')
        script.write_text('@echo off\r\necho KSHTEST_PATH_OK\r\n', encoding='utf-8')
        return script, TOOL_NAME
    script = directory / TOOL_NAME
    script.write_text('#!/bin/sh\necho KSHTEST_PATH_OK\n', encoding='utf-8')
    script.chmod(script.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return script, TOOL_NAME


print("=" * 62)
print("KShell 2.2 PATH / 环境变量修复测试")
print("=" * 62)

tmp = pathlib.Path(tempfile.mkdtemp(prefix='ksh_v22_path_'))
platform, fs, parser, settings, theme, pm, builtin = make_env(tmp)
old_path = os.environ.get('PATH', '')
sep = platform.get_env_separator()

try:
    # ---------------------------------------------------------- 环境同步
    print("\n=== 1. 环境变量实时同步 ===")
    check("ProcessManager.env 即 os.environ（非快照）", pm.env is os.environ)

    code, out = builtin.execute('set', ['KSHELL_V22_VAR=hello'], {})
    check("set 内置命令成功", code == 0 and out == '', f"out={out!r}")
    check("ProcessManager 立即读到新变量", pm.get_env('KSHELL_V22_VAR') == 'hello')

    code, out = pm.run_system(sys.executable, ['-c',
                             'import os; print(os.environ.get("KSHELL_V22_VAR", "MISSING"))'])
    check("子进程能看到 shell 中 set 的变量", code == 0 and 'hello' in out, f"out={out!r}")

    code, out = builtin.execute('unset', ['KSHELL_V22_VAR'], {})
    check("unset 内置命令成功", code == 0, f"code={code}")
    check("ProcessManager 立即读到变量已删除", pm.get_env('KSHELL_V22_VAR') is None)
    code, out = pm.run_system(sys.executable, ['-c',
                             'import os; print(os.environ.get("KSHELL_V22_VAR", "MISSING"))'])
    check("子进程看不到已 unset 的变量", code == 0 and 'MISSING' in out, f"out={out!r}")

    # ---------------------------------------------------------- PATH 变更
    print("\n=== 2. set PATH 立即生效 ===")
    tool_path, tool_cmd = make_tool(tmp)
    check("初始 PATH 中找不到探针命令", pm.resolve(tool_cmd) is None)

    new_path = str(tmp) + sep + old_path
    code, out = builtin.execute('set', [f'PATH={new_path}'], {})
    check("set PATH 成功", code == 0, f"out={out!r}")
    check("set PATH 后立即解析到新命令", pm.resolve(tool_cmd) is not None,
          f"resolve={pm.resolve(tool_cmd)}")
    code, out = pm.run_system(tool_cmd, [])
    check("新 PATH 命令可直接执行", code == 0 and 'KSHTEST_PATH_OK' in out,
          f"code={code} out={out!r}")

    # 恢复后再测试「直接修改 os.environ 触发自动重扫」
    pm.set_env('PATH', old_path)
    check("恢复 PATH 后命令不可解析", pm.resolve(tool_cmd) is None)

    print("\n=== 3. 直接修改 PATH 自动重建索引 ===")
    os.environ['PATH'] = str(tmp) + sep + old_path
    check("未手动 refresh 也能解析新命令", pm.resolve(tool_cmd) is not None)
    os.environ['PATH'] = old_path

    # ---------------------------------------------------------- 显式路径
    print("\n=== 4. 显式路径与带扩展名命令 ===")
    code, out = pm.run_system(sys.executable, ['--version'])
    check("绝对路径可执行（sys.executable --version）",
          code == 0 and 'Python' in out, f"code={code} out={out!r}")

    old_cwd = fs.getcwd()
    try:
        fs.chdir(str(tmp))
        rel = './' + tool_path.name
        check("相对路径 ./tool 可解析", pm.resolve(rel) is not None,
              f"rel={rel} resolved={pm.resolve(rel)}")
        code, out = pm.run_system(rel, [])
        check("相对路径 ./tool 可执行", code == 0 and 'KSHTEST_PATH_OK' in out,
              f"code={code} out={out!r}")
    finally:
        fs.chdir(old_cwd)

    if platform.is_windows():
        py_entry = pm.resolve('python')
        if py_entry is not None:
            exe_name = pathlib.Path(py_entry.path).name
            check("Windows 下带扩展名命令（python.exe）可解析",
                  pm.resolve(exe_name) is not None, f"name={exe_name}")

    check("不存在的显式路径返回 None", pm.resolve('./no_such_tool_xyz') is None)

    # ---------------------------------------------------------- path 命令
    print("\n=== 5. path -a / -r 同步与校验 ===")
    code, out = builtin.execute('path', ['C:\\no_such_dir_xyz' if platform.is_windows()
                                         else '/no_such_dir_xyz'], {'a': True})
    check("path -a 拒绝不存在的目录", code == 1, f"code={code} out={out!r}")

    code, out = builtin.execute('path', [str(tmp)], {'a': True})
    check("path -a 添加成功", code == 0 and '已添加' in out, f"out={out!r}")
    env_path = os.environ.get('PATH', '')
    if platform.is_windows():
        synced = str(tmp.resolve()).lower() in env_path.lower() or \
            str(tmp).lower() in env_path.lower()
    else:
        synced = str(tmp) in env_path
    check("path -a 同步写入 os.environ", synced, f"PATH={env_path[:120]!r}")
    check("path -a 后命令立即可解析", pm.resolve(tool_cmd) is not None)

    code, out = builtin.execute('path', [str(tmp)], {'r': True})
    check("path -r 移除成功", code == 0 and '已移除' in out, f"out={out!r}")
    check("path -r 后命令不可解析", pm.resolve(tool_cmd) is None,
          f"resolve={pm.resolve(tool_cmd)}")

    # ---------------------------------------------------------- cmd 兜底
    print("\n=== 6. Windows cmd 内部命令 ComSpec 兜底 ===")
    if platform.is_windows():
        check("ComSpec 路径存在", pathlib.Path(pm._comspec()).is_file(), pm._comspec())
        # 即使 PATH 被清空，ver 等 cmd 内部命令仍可执行
        saved = os.environ.get('PATH', '')
        try:
            pm.set_env('PATH', '')
            code, out = pm.run_system('ver', [])
            check("空 PATH 下 cmd 内部命令仍可执行", code == 0 and out.strip() != '',
                  f"code={code} out={out!r}")
        finally:
            pm.set_env('PATH', saved)
    else:
        check("非 Windows 跳过 ComSpec 检查", True)

finally:
    pm.set_env('PATH', old_path)
    shutil.rmtree(tmp, ignore_errors=True)

print("\n" + "=" * 62)
print(f"测试完成: {PASS} 通过, {FAIL} 失败")
print("=" * 62)

sys.exit(1 if FAIL else 0)
