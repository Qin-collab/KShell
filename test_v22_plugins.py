"""
KShell 2.2 插件系统增强测试

覆盖:
  · 版本号 2.2
  · plugin enable/disable 立即生效
  · 全量 reload 清理已删除/已禁用插件的命令
  · plugin reset / doctor
  · ctx 新增 API：process/env_get/env_set/which/run/reset/warn/unregister_command
  · 多文件插件（同目录辅助模块 import 与清理）
  · 命令覆盖与卸载还原、别名冲突告警
  · manifest 命令重复校验、tags 元数据
  · 配置 JSON 值解析、KSHELL_PLUGIN_PATH 环境变量目录
"""

import json
import os
import pathlib
import shutil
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
from pluginmgr import PluginManager
from version import VERSION, VERSION_SHORT

PASS = 0
FAIL = 0


def check(name, condition, detail=''):
    global PASS, FAIL
    if condition:
        PASS += 1
        print(f"  [PASS] {name}")
    else:
        FAIL += 1
        print(f"  [FAIL] {name} {detail}")


TMP = pathlib.Path(tempfile.mkdtemp(prefix='ksh_v22_plugins_'))
CFG = TMP / 'config.json'


def make_env(plugin_dir=None):
    platform = Platform()
    fs = FileSystem(platform)
    parser = CommandParser()
    settings = SettingsManager(str(CFG))
    theme = ThemeManager(enabled=False)
    pm = ProcessManager(platform)
    pm.set_filesystem(fs)
    builtin = BuiltinCommands(fs, platform, parser, settings, theme)
    builtin.set_process_manager(pm)
    mgr = PluginManager(platform, fs, parser, settings, theme, builtin)
    builtin.set_plugin_manager(mgr)
    if plugin_dir is not None:
        mgr.dirs = [pathlib.Path(plugin_dir)]
    return platform, fs, parser, settings, theme, builtin, mgr


def write_plugin(base, name, manifest, code, extra_files=None):
    d = pathlib.Path(base) / name
    d.mkdir(parents=True, exist_ok=True)
    (d / 'plugin.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2),
                                   encoding='utf-8')
    (d / 'plugin.py').write_text(code, encoding='utf-8')
    for fname, content in (extra_files or {}).items():
        (d / fname).write_text(content, encoding='utf-8')
    return d


print("=" * 62)
print("KShell 2.2 插件系统增强测试")
print("=" * 62)

try:
    # ---------------------------------------------------------- 版本与官方插件
    print("\n=== 1. 版本与官方示例插件 ===")
    check("VERSION 为 2.2.0", VERSION == '2.2.0', VERSION)
    check("VERSION_SHORT 为 2.2", VERSION_SHORT == '2.2', VERSION_SHORT)
    _official = pathlib.Path(__file__).parent / 'plugins'
    _, _, _, _, _, builtin, mgr = make_env(_official)
    summary = mgr.load_all()
    check("官方示例插件全部加载", summary['failed'] == 0 and summary['loaded'] >= 3,
          f"summary={summary}")
    check("官方插件无警告", summary['warnings'] == [], f"warnings={summary['warnings']}")

    # ---------------------------------------------------------- 即时启停
    print("\n=== 2. plugin disable / enable 立即生效 ===")
    _p1 = TMP / 'p1'
    _p1.mkdir()
    write_plugin(_p1, 'togglep', {
        'name': 'togglep', 'version': '1.0.0', 'commands': ['togglep'],
    }, 'def cmd_togglep(args, options, ctx):\n    return 0, "toggle-on"\n')
    _, _, _, _, _, builtin, mgr = make_env(_p1)
    mgr.load_all()
    check("初始命令可用", builtin.execute('togglep', [], {}) == (0, 'toggle-on'))

    code, out = builtin.execute('plugin', ['disable', 'togglep'], {})
    check("plugin disable 立即生效", code == 0 and '已禁用' in out, f"out={out!r}")
    check("禁用后命令立即移除", 'togglep' not in builtin.commands)
    check("插件状态标记为禁用", not mgr.is_enabled('togglep'))

    code, out = builtin.execute('plugin', ['enable', 'togglep'], {})
    check("plugin enable 立即加载", code == 0 and '已启用' in out, f"out={out!r}")
    check("启用后命令恢复可用", 'togglep' in builtin.commands and
          builtin.execute('togglep', [], {}) == (0, 'toggle-on'))

    code, out = builtin.execute('plugin', ['enable', 'togglep'], {})
    check("重复启用提示已启用", code == 0 and '已处于启用状态' in out, f"out={out!r}")

    # ---------------------------------------------------------- 全量重载清理
    print("\n=== 3. plugin reload 全量清理 ===")
    _p2 = TMP / 'p2'
    _p2.mkdir()
    write_plugin(_p2, 'keepk', {
        'name': 'keepk', 'version': '1.0.0', 'commands': ['keepk'],
    }, 'def cmd_keepk(args, options, ctx):\n    return 0, "keep"\n')
    write_plugin(_p2, 'gonep', {
        'name': 'gonep', 'version': '1.0.0', 'commands': ['gonep'],
    }, 'def cmd_gonep(args, options, ctx):\n    return 0, "gone"\n')
    _, _, _, _, _, builtin, mgr = make_env(_p2)
    mgr.load_all()
    check("两个插件命令均已注册", 'keepk' in builtin.commands and 'gonep' in builtin.commands)

    shutil.rmtree(_p2 / 'gonep')
    result = mgr.reload()
    check("全量 reload 成功", result.get('ok') is True)
    check("已删除插件的命令被清理", 'gonep' not in builtin.commands)
    check("未删除插件仍可用", builtin.execute('keepk', [], {}) == (0, 'keep'))

    mgr.set_enabled('keepk', False)
    mgr.load_all()
    check("被禁用插件的命令在 reload 后移除", 'keepk' not in builtin.commands)

    # ---------------------------------------------------------- ctx 新 API
    print("\n=== 4. ctx 新增 API ===")
    _p3 = TMP / 'p3'
    _p3.mkdir()
    ctx_code = '''import sys

def _dyn(args, options, ctx):
    return 0, "dyn-ok"

def cmd_demo(args, options, ctx):
    ctx.set("msg", "B")
    overridden = ctx.get("msg")
    reset_ok = ctx.reset("msg")
    restored = ctx.get("msg")
    ctx.env_set("KSHELL_PLUGIN_FLAG", "yes")
    flag = ctx.env_get("KSHELL_PLUGIN_FLAG")
    code, out = ctx.run(sys.executable, ["--version"])
    has_python = "Python" in out
    which_path = ctx.which("python")
    ctx.warn("demo warning")
    return 0, "|".join([
        overridden, restored, flag, str(reset_ok), str(code),
        str(has_python), str(bool(which_path)), ctx.cwd,
    ])

def cmd_add(args, options, ctx):
    ok = ctx.register_command("dyn-hello", _dyn, "dyn-hello", "动态命令")
    return 0, "reg=" + str(ok)

def cmd_del(args, options, ctx):
    ok = ctx.unregister_command("dyn-hello")
    return 0, "unreg=" + str(ok)
'''
    write_plugin(_p3, 'ctxdemo', {
        'name': 'ctxdemo', 'version': '1.0.0',
        'commands': {
            'ctxdemo': {'function': 'cmd_demo', 'usage': 'ctxdemo', 'description': '上下文演示'},
            'dyn-add': {'function': 'cmd_add'},
            'dyn-del': {'function': 'cmd_del'},
        },
        'settings': {'msg': 'A'},
    }, ctx_code)
    _, fs, _, _, _, builtin, mgr = make_env(_p3)
    mgr.load_all()
    try:
        code, out = builtin.execute('ctxdemo', [], {})
        parts = out.split('|')
        check("ctxdemo 执行成功", code == 0 and len(parts) == 8, f"out={out!r}")
        check("ctx.set/get/reset 生效", parts[0] == 'B' and parts[1] == 'A' and parts[3] == 'True',
              f"out={out!r}")
        check("ctx.env_set/env_get 生效", parts[2] == 'yes')
        check("ctx.run 执行显式路径 Python 成功", parts[4] == '0' and parts[5] == 'True')
        check("ctx.which 返回命令可用", parts[6] == 'True')
        check("ctx.cwd 返回当前目录", parts[7] == fs.getcwd())
        check("ctx.warn 记录警告",
              any('demo warning' in w for w in mgr.get('ctxdemo').warnings),
              f"warnings={mgr.get('ctxdemo').warnings}")
        code, info_out = builtin.execute('plugin', ['info', 'ctxdemo'], {})
        check("plugin info 显示警告", 'demo warning' in info_out, f"out={info_out!r}")

        check("运行期动态注册命令", builtin.execute('dyn-add', [], {}) == (0, 'reg=True'))
        check("动态命令可执行", builtin.execute('dyn-hello', [], {}) == (0, 'dyn-ok'))
        check("运行期注销命令", builtin.execute('dyn-del', [], {}) == (0, 'unreg=True'))
        check("注销后动态命令移除", 'dyn-hello' not in builtin.commands)
    finally:
        os.environ.pop('KSHELL_PLUGIN_FLAG', None)

    # ---------------------------------------------------------- 多文件插件
    print("\n=== 5. 多文件插件（辅助模块 import 与清理） ===")
    _p4 = TMP / 'p4'
    _p4.mkdir()
    mf_dir = write_plugin(_p4, 'multifile', {
        'name': 'multifile', 'version': '1.0.0', 'commands': ['multifile'],
    }, 'import helper\n\ndef cmd_multifile(args, options, ctx):\n    return 0, helper.VALUE\n',
        {'helper.py': 'VALUE = "one"\n'})
    _, _, _, _, _, builtin, mgr = make_env(_p4)
    mgr.load_all()
    check("多文件插件加载并执行", builtin.execute('multifile', [], {}) == (0, 'one'))
    check("辅助模块被记录", 'helper' in mgr.get('multifile').local_modules,
          f"local={mgr.get('multifile').local_modules}")
    check("插件目录不再残留在 sys.path", str(mf_dir) not in sys.path)

    (mf_dir / 'helper.py').write_text('VALUE = "two"\n', encoding='utf-8')
    mgr.reload('multifile')
    check("修改辅助模块后热重载生效", builtin.execute('multifile', [], {}) == (0, 'two'))

    mgr.unload('multifile')
    check("卸载时清理辅助模块", 'helper' not in sys.modules)

    # ---------------------------------------------------------- 覆盖与别名冲突
    print("\n=== 6. 命令覆盖、别名冲突与卸载还原 ===")
    _p5 = TMP / 'p5'
    _p5.mkdir()
    write_plugin(_p5, 'overridep', {
        'name': 'overridep', 'version': '1.0.0',
        'commands': {
            'echo': {'function': 'cmd_my_echo', 'usage': 'echo', 'description': '覆盖内置 echo'},
            'aliasp': {'function': 'cmd_aliasp', 'aliases': ['ls', 'good-alias']},
        },
    }, 'def cmd_my_echo(args, options, ctx):\n    return 0, "OVERRIDDEN"\n\n'
       'def cmd_aliasp(args, options, ctx):\n    return 0, "ALIASOK"\n')
    _, _, _, _, _, builtin, mgr = make_env(_p5)
    mgr.load_all()
    op = mgr.get('overridep')
    check("插件命令覆盖内置 echo", builtin.execute('echo', ['hi'], {}) == (0, 'OVERRIDDEN'))
    check("记录覆盖信息", 'echo' in op.overrides, f"overrides={op.overrides}")
    check("产生覆盖告警", any('覆盖' in w for w in op.warnings), f"warnings={op.warnings}")
    check("冲突别名被忽略并告警",
          any('ls' in w and '别名' in w for w in op.warnings), f"warnings={op.warnings}")
    check("合法别名可执行", builtin.execute('good-alias', [], {}) == (0, 'ALIASOK'))
    check("冲突别名未覆盖内置 ls", 'ls' in builtin.commands and
          'ALIASOK' not in builtin.execute('ls', ['.'], {})[1])

    code, info_out = builtin.execute('plugin', ['info', 'overridep'], {})
    check("plugin info 标注别名归属", '别名 → aliasp' in info_out, f"out={info_out!r}")
    check("plugin info 显示覆盖告警", '覆盖的命令' in info_out, f"out={info_out!r}")

    code, out = builtin.execute('plugin', ['disable', 'overridep'], {})
    check("禁用覆盖插件成功", code == 0)
    check("禁用后内置 echo 被还原",
          builtin.execute('echo', ['hi'], {})[1].strip() == 'hi')
    check("禁用后别名被清理", 'good-alias' not in builtin.commands)

    # ---------------------------------------------------------- manifest 校验 & doctor
    print("\n=== 7. manifest 校验与 plugin doctor ===")
    _p6 = TMP / 'p6'
    _p6.mkdir()
    write_plugin(_p6, 'dupe', {
        'name': 'dupe', 'version': '1.0.0', 'commands': ['dupe', 'dupe'],
    }, 'def cmd_dupe(args, options, ctx):\n    return 0, "x"\n')
    write_plugin(_p6, 'goodp', {
        'name': 'goodp', 'version': '1.0.0', 'commands': ['goodp'],
        'tags': ['demo', '工具'],
    }, 'def cmd_goodp(args, options, ctx):\n    return 0, "good"\n')
    _, _, _, _, _, builtin, mgr = make_env(_p6)
    mgr.load_all()
    check("重复命令声明被拒绝", '重复' in mgr.get('dupe').load_error,
          f"err={mgr.get('dupe').load_error}")
    check("tags 元数据被解析", mgr.get('goodp').tags == ['demo', '工具'],
          f"tags={mgr.get('goodp').tags}")
    code, out = builtin.execute('plugin', ['info', 'goodp'], {})
    check("plugin info 显示 tags", '标签' in out and 'demo' in out, f"out={out!r}")

    code, out = builtin.execute('plugin', ['doctor'], {})
    check("doctor 报告加载错误", code == 1 and 'dupe' in out and '重复' in out, f"out={out!r}")

    # 冲突检测
    _p7 = TMP / 'p7'
    _p7.mkdir()
    write_plugin(_p7, 'confa', {
        'name': 'confa', 'version': '1.0.0', 'commands': ['shared-cmd'],
    }, 'def cmd_shared_cmd(args, options, ctx):\n    return 0, "a"\n')
    write_plugin(_p7, 'confb', {
        'name': 'confb', 'version': '1.0.0', 'commands': ['shared-cmd'],
    }, 'def cmd_shared_cmd(args, options, ctx):\n    return 0, "b"\n')
    _, _, _, _, _, builtin, mgr = make_env(_p7)
    mgr.load_all()
    report = mgr.diagnose()
    levels = {lvl for lvl, _, _ in report['issues']}
    check("diagnose 发现冲突", not report['ok'] and 'conflict' in levels,
          f"issues={report['issues']}")
    code, out = builtin.execute('plugin', ['doctor'], {})
    check("plugin doctor 显示冲突", code == 1 and 'shared-cmd' in out and '冲突' in out,
          f"out={out!r}")

    # 干净环境 doctor 通过
    _p8 = TMP / 'p8'
    _p8.mkdir()
    write_plugin(_p8, 'cleanp', {
        'name': 'cleanp', 'version': '1.0.0', 'commands': ['cleanp'],
    }, 'def cmd_cleanp(args, options, ctx):\n    return 0, "clean"\n')
    _, _, _, _, _, builtin, mgr = make_env(_p8)
    mgr.load_all()
    code, out = builtin.execute('plugin', ['doctor'], {})
    check("干净环境 doctor 通过", code == 0 and '[OK]' in out, f"out={out!r}")

    # ---------------------------------------------------------- 配置 JSON 值 & reset
    print("\n=== 8. 配置 JSON 值解析与 plugin reset ===")
    _p9 = TMP / 'p9'
    _p9.mkdir()
    write_plugin(_p9, 'cfg', {
        'name': 'cfg', 'version': '1.0.0', 'commands': ['cfg'],
        'settings': {'arr': [], 'obj': {}, 'num': 1, 'text': 'x'},
    }, 'def cmd_cfg(args, options, ctx):\n'
       '    return 0, repr(ctx.get("arr")) + "|" + repr(ctx.get("obj")) + "|" + '
       'repr(ctx.get("num")) + "|" + repr(ctx.get("text"))\n')
    _, _, _, _, _, builtin, mgr = make_env(_p9)
    mgr.load_all()
    code, out = builtin.execute('plugin', [
        'config', 'cfg', 'arr=[1,2]', 'obj={"a": 1}', 'num=2.5', 'text=hello'
    ], {})
    check("plugin config 支持 JSON 数组/对象", code == 0, f"out={out!r}")
    stored = mgr.stored_config('cfg')
    check("配置值类型正确", stored.get('arr') == [1, 2] and
          stored.get('obj') == {'a': 1} and stored.get('num') == 2.5 and
          stored.get('text') == 'hello', f"stored={stored}")
    code, out = builtin.execute('cfg', [], {})
    check("插件读到 JSON 配置", out == "[1, 2]|{'a': 1}|2.5|'hello'", f"out={out!r}")

    code, out = builtin.execute('plugin', ['reset', 'cfg', 'arr'], {})
    check("plugin reset 单个键", code == 0 and '恢复' in out, f"out={out!r}")
    stored = mgr.stored_config('cfg')
    check("单键恢复默认值", 'arr' not in stored and stored.get('obj') == {'a': 1},
          f"stored={stored}")

    code, out = builtin.execute('plugin', ['reset', 'cfg'], {})
    check("plugin reset 全部键", code == 0 and '重置' in out, f"out={out!r}")
    check("全部配置恢复默认", mgr.stored_config('cfg') == {})

    code, out = builtin.execute('plugin', ['reset', 'cfg'], {})
    check("无覆盖时 reset 给出提示", code == 0 and '没有用户配置覆盖' in out, f"out={out!r}")

    # ---------------------------------------------------------- 环境变量目录
    print("\n=== 9. KSHELL_PLUGIN_PATH 搜索目录 ===")
    env_dir = TMP / 'envplugins'
    env_dir.mkdir()
    old_env = os.environ.get('KSHELL_PLUGIN_PATH')
    try:
        os.environ['KSHELL_PLUGIN_PATH'] = str(env_dir)
        _, _, _, _, _, _, mgr = make_env()
        dirs_text = [str(d) for d in mgr.dirs]
        check("插件搜索目录包含 KSHELL_PLUGIN_PATH",
              any(pathlib.Path(d).name == 'envplugins' for d in dirs_text),
              f"dirs={dirs_text}")
    finally:
        if old_env is None:
            os.environ.pop('KSHELL_PLUGIN_PATH', None)
        else:
            os.environ['KSHELL_PLUGIN_PATH'] = old_env

finally:
    shutil.rmtree(TMP, ignore_errors=True)

print("\n" + "=" * 62)
print(f"测试完成: {PASS} 通过, {FAIL} 失败")
print("=" * 62)

sys.exit(1 if FAIL else 0)
