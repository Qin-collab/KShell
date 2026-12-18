"""
KShell - 进程管理模块 (v2.2)
使用 subprocess 执行系统命令。

v2.2 变化:
  * 环境变量实时同步 os.environ：`set PATH=...` / `export` 立即对系统命令生效
  * PATH 变更自动触发解析器重建；同时支持显式路径和带扩展名命令
  * cmd 内部命令优先使用 ComSpec（%ComSpec% / System32\\cmd.exe）兜底
  * run_system() 继续完整 argv 透传，并支持 stdin_data 管道输入
  * 输出使用 errors='replace' 解码，避免非 UTF-8 输出导致崩溃
"""

import os
import pathlib
import subprocess
import sys
from typing import Optional, Tuple, List
from kplatform import Platform
from syscmd import SystemCommandResolver


class ProcessManager:
    """进程管理器"""

    def __init__(self, platform: Platform):
        self.platform = platform
        # v2.2: 直接引用 os.environ（实时同步），而不是启动时拷贝快照
        self.env = os.environ
        self.filesystem = None
        # 系统命令解析器（扫描 PATH，cwd 跟随 KShell 当前目录）
        self.resolver = SystemCommandResolver(platform, self.env, self._get_cwd)

    def _get_env_vars(self):
        """获取环境变量（兼容旧接口，返回实时环境映射）"""
        return self.env

    # ------------------------------------------------------------------
    # 环境与工作目录
    # ------------------------------------------------------------------

    def set_filesystem(self, filesystem):
        """绑定文件系统，使外部命令在 KShell 当前目录下执行"""
        self.filesystem = filesystem

    def _get_cwd(self) -> str:
        """获取当前工作目录（优先使用 KShell 维护的目录）"""
        if self.filesystem is not None:
            try:
                return self.filesystem.getcwd()
            except Exception:
                pass
        try:
            return str(pathlib.Path.cwd())
        except Exception:
            return '.'

    def _env_lookup(self, name: str) -> Optional[str]:
        """按名称读取环境变量（大小写不敏感兜底）"""
        try:
            if name in self.env:
                value = self.env.get(name)
                return None if value is None else str(value)
        except Exception:
            pass
        target = name.upper()
        try:
            for key, value in self.env.items():
                if str(key).upper() == target:
                    return None if value is None else str(value)
        except Exception:
            pass
        return None

    # ------------------------------------------------------------------
    # 系统命令解析（v2.0 起；v2.2 支持自动刷新与显式路径）
    # ------------------------------------------------------------------

    def refresh_commands(self) -> int:
        """重新扫描系统 PATH，返回命令数量"""
        return self.resolver.refresh()

    def resolve(self, command: str):
        """解析系统命令，返回 SystemCommand 或 None"""
        return self.resolver.resolve(command)

    def path_entries(self) -> List[str]:
        """返回 PATH 目录列表"""
        return self.resolver.path_entries()

    # ------------------------------------------------------------------
    # 执行
    # ------------------------------------------------------------------

    def _comspec(self) -> str:
        """Windows cmd.exe 路径（优先 ComSpec，其次 System32，最后回退 cmd.exe）"""
        comspec = self._env_lookup('ComSpec')
        if comspec and pathlib.Path(comspec).is_file():
            return comspec
        system_root = self._env_lookup('SystemRoot') or self._env_lookup('WINDIR')
        if system_root:
            candidate = pathlib.Path(system_root) / 'System32' / 'cmd.exe'
            if candidate.is_file():
                return str(candidate)
        return 'cmd.exe'

    def _build_argv(self, command: str, entry, args: List[str]) -> List[str]:
        """根据解析结果构造真实 argv"""
        if entry.kind == 'cmd_builtin':
            return [self._comspec(), '/c', command] + list(args)
        return [entry.path] + list(args)

    def run_system(self, command: str, args: List[str],
                   stdin_data: Optional[str] = None) -> Tuple[int, str]:
        """
        执行系统命令（完整参数透传）
        stdin_data: 管道上游输出，作为标准输入传入
        返回: (返回码, 合并后的输出)
        """
        entry = self.resolver.resolve(command)

        if entry is None:
            return 127, f"{command}: command not found\n"

        argv = self._build_argv(command, entry, list(args))

        try:
            result = subprocess.run(
                argv,
                input=stdin_data,
                capture_output=True,
                text=True,
                errors='replace',
                cwd=self._get_cwd(),
                env=self.env,
            )
            output = result.stdout or ''
            if result.stderr:
                output += result.stderr
            return result.returncode, output

        except FileNotFoundError as e:
            # 区分「命令不存在」与「当前工作目录不存在」
            if entry.kind != 'cmd_builtin' and not pathlib.Path(entry.path).is_file():
                return 127, f"{command}: command not found\n"
            return 1, f"{command}: 执行失败（{e}）\n"
        except PermissionError as e:
            return 126, f"{command}: 权限不足 ({e})\n"
        except KeyboardInterrupt:
            return 130, f"{command}: 已被中断\n"
        except Exception as e:
            return 1, f"Error executing {command}: {e}\n"

    def execute(self,
                command: str,
                args: List[str],
                capture_output: bool = False,
                shell: bool = False) -> Tuple[int, str, str]:
        """
        执行命令（兼容旧接口）
        返回: (返回码, 标准输出, 标准错误)
        """
        try:
            if shell:
                if self.platform.is_windows():
                    full_cmd = [self._comspec(), '/c', command] + args
                else:
                    full_cmd = [command] + args
            else:
                full_cmd = [command] + args

            result = subprocess.run(
                full_cmd,
                capture_output=capture_output,
                text=True,
                errors='replace',
                env=self.env,
                shell=shell,
                cwd=self._get_cwd()
            )

            stdout = result.stdout if capture_output else ''
            stderr = result.stderr if capture_output else ''

            return result.returncode, stdout, stderr

        except FileNotFoundError:
            return 127, '', f"Command not found: {command}"
        except Exception as e:
            return 1, '', str(e)

    def execute_interactive(self, command: str, args: List[str]) -> int:
        """交互式执行命令"""
        try:
            entry = self.resolver.resolve(command)
            if entry is None:
                print(f"{command}: command not found")
                return 127
            full_cmd = self._build_argv(command, entry, list(args))
            result = subprocess.run(
                full_cmd,
                env=self.env,
                cwd=self._get_cwd()
            )
            return result.returncode
        except FileNotFoundError:
            print(f"{command}: command not found")
            return 127
        except Exception as e:
            print(f"Error: {e}")
            return 1

    # ------------------------------------------------------------------
    # 环境变量
    # ------------------------------------------------------------------

    def set_env(self, key: str, value: str):
        """设置环境变量（直接写入 os.environ，系统命令立即可见）"""
        key = str(key)
        self.env[key] = str(value)
        if key.upper() == 'PATH':
            self.resolver.refresh()

    def get_env(self, key: str) -> Optional[str]:
        """获取环境变量"""
        return self._env_lookup(key)

    def unset_env(self, key: str):
        """删除环境变量"""
        try:
            self.env.pop(key, None)
        except Exception:
            # Windows 大小写不敏感回退
            target = str(key).upper()
            for existing in list(self.env.keys()):
                if str(existing).upper() == target:
                    self.env.pop(existing, None)
        if str(key).upper() == 'PATH':
            self.resolver.refresh()

    def list_env(self) -> dict:
        """列出所有环境变量"""
        return dict(self.env)

    def which(self, command: str) -> Optional[str]:
        """查找系统命令路径"""
        return self.resolver.path_of(command)

    def run_script(self, script_path: str, args: List[str] = None) -> Tuple[int, str, str]:
        """运行脚本文件"""
        args = args or []

        if script_path.endswith('.py'):
            return self.execute(sys.executable, [script_path] + args, capture_output=True)
        elif script_path.endswith('.sh'):
            return self.execute('bash', [script_path] + args, capture_output=True)
        elif script_path.endswith('.bat') or script_path.endswith('.cmd'):
            return self.execute(script_path, args, capture_output=True)
        else:
            return self.execute(script_path, args, capture_output=True)
