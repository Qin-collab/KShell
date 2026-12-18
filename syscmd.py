"""
KShell - 系统命令解析模块 (v2.2)
扫描系统 PATH，使系统命令可以被直接调用。

设计要点:
  1. 启动时建立 PATH 索引；PATH 发生变化时自动重建（支持 set PATH / path -a）
  2. 未命中时按间隔惰性重扫（支持新安装的命令）
  3. Windows 下识别 PATHEXT 扩展名（.exe/.cmd/.bat/.com 等）
  4. Windows 下识别 cmd.exe 内部命令（dir/ver/title 等，磁盘上无对应可执行文件）
  5. 支持显式路径（./script.sh、C:\\tools\\run.exe）与带扩展名命令（python.exe）
  6. 环境变量读取在 Windows 下大小写不敏感
  7. 不使用 os 库，路径操作全部基于 pathlib
"""

import pathlib
import time
from typing import Callable, Dict, List, Optional

# Windows cmd.exe 内部命令：磁盘上没有对应可执行文件，必须通过 cmd /c 调用
WINDOWS_CMD_BUILTINS = {
    'assoc', 'break', 'call', 'chdir', 'cls', 'color', 'copy', 'date',
    'del', 'dir', 'echo', 'endlocal', 'erase', 'exit', 'for', 'ftype',
    'goto', 'if', 'md', 'mkdir', 'mklink', 'move', 'path', 'pause', 'popd',
    'prompt', 'pushd', 'rd', 'rem', 'ren', 'rename', 'rmdir', 'set',
    'setlocal', 'shift', 'start', 'time', 'title', 'type', 'ver', 'verify',
    'vol',
}

# Windows 默认可执行扩展名（PATHEXT 缺失时使用）
DEFAULT_PATHEXT = ['.com', '.exe', '.bat', '.cmd']

# 未命中时的重新扫描间隔（秒），用于发现新安装的命令
RESCAN_INTERVAL = 5.0


class SystemCommand:
    """一条系统命令的描述"""

    __slots__ = ('name', 'path', 'kind')

    def __init__(self, name: str, path: str, kind: str = 'executable'):
        self.name = name
        self.path = path
        self.kind = kind  # 'executable' | 'cmd_builtin'

    def __repr__(self) -> str:
        return f"<SystemCommand {self.name} [{self.kind}] {self.path}>"


class SystemCommandResolver:
    """系统 PATH 命令解析器"""

    def __init__(self, platform, env: Optional[Dict[str, str]] = None,
                 cwd_getter: Optional[Callable[[], str]] = None):
        self.platform = platform
        # 直接持有环境变量映射（通常就是 os.environ 本身），保证实时同步
        self.env: Dict[str, str] = env if env is not None else {}
        self._cwd_getter = cwd_getter
        self._index: Dict[str, SystemCommand] = {}
        self._last_scan = 0.0
        self._path_sig: Optional[str] = None

    # ------------------------------------------------------------------
    # 环境与路径辅助
    # ------------------------------------------------------------------

    def _cwd(self) -> pathlib.Path:
        """当前工作目录（优先取 KShell 维护的目录）"""
        if self._cwd_getter is not None:
            try:
                return pathlib.Path(self._cwd_getter())
            except Exception:
                pass
        try:
            return pathlib.Path.cwd()
        except Exception:
            return pathlib.Path('.')

    def _env_get(self, name: str, default: str = '') -> str:
        """读取环境变量：先精确匹配，再大小写不敏感匹配（Windows 兼容）"""
        if not self.env:
            return default
        try:
            if name in self.env:
                value = self.env.get(name)
                return default if value is None else str(value)
        except Exception:
            pass
        target = name.upper()
        try:
            items = self.env.items()
        except Exception:
            return default
        for key, value in items:
            if str(key).upper() == target:
                return default if value is None else str(value)
        return default

    def path_entries(self) -> List[str]:
        """返回 PATH 中的目录列表（保持原始顺序，去除空项与包裹引号）"""
        raw = self._get_path_var()
        return self._split_entries(raw)

    def _split_entries(self, raw: str) -> List[str]:
        if not raw:
            return []
        sep = self.platform.get_env_separator()
        entries: List[str] = []
        for part in str(raw).split(sep):
            item = part.strip().strip('"').strip()
            if item:
                entries.append(item)
        return entries

    def _get_path_var(self) -> str:
        """读取 PATH 环境变量（Windows 下大小写不敏感）"""
        return str(self._env_get('PATH', '') or '')

    def _pathext(self) -> List[str]:
        """Windows 可执行扩展名列表（统一为小写、带点）"""
        raw = self._env_get('PATHEXT', '')
        exts: List[str] = []
        for item in str(raw).split(';'):
            ext = item.strip().lower()
            if not ext:
                continue
            if not ext.startswith('.'):
                ext = '.' + ext
            if ext not in exts:
                exts.append(ext)
        return exts or list(DEFAULT_PATHEXT)

    def _path_changed(self) -> bool:
        return self._get_path_var() != self._path_sig

    def _ensure_index(self):
        if self._last_scan == 0.0 or self._path_changed():
            self.refresh()

    # ------------------------------------------------------------------
    # 扫描与索引
    # ------------------------------------------------------------------

    def refresh(self) -> int:
        """重新扫描 PATH，返回索引到的命令数量"""
        raw = self._get_path_var()
        entries = self._split_entries(raw)
        index: Dict[str, SystemCommand] = {}
        is_windows = self.platform.is_windows()
        exts = self._pathext() if is_windows else None

        for directory in entries:
            try:
                base = pathlib.Path(directory).expanduser()
                if not base.is_absolute():
                    base = self._cwd() / base
                if not base.is_dir():
                    continue
                items = list(base.iterdir())
            except (OSError, PermissionError, ValueError):
                # 目录不存在或无权限，跳过
                continue

            for item in items:
                try:
                    if not item.is_file():
                        continue
                except OSError:
                    continue

                if is_windows:
                    suffix = item.suffix.lower()
                    if suffix not in exts:
                        continue
                    name = item.name[:-len(item.suffix)] if item.suffix else item.name
                    if not name:
                        continue
                    key = name.lower()
                else:
                    if not self._is_executable(item):
                        continue
                    name = item.name
                    key = name

                # PATH 中靠前的目录优先
                if key and key not in index:
                    index[key] = SystemCommand(name, str(item))

        # Windows cmd 内部命令（不覆盖真实可执行文件）
        if is_windows:
            for name in WINDOWS_CMD_BUILTINS:
                index.setdefault(name, SystemCommand(name, 'cmd.exe', 'cmd_builtin'))

        self._index = index
        self._path_sig = raw
        self._last_scan = time.monotonic()
        return len(index)

    @staticmethod
    def _is_executable(item: pathlib.Path) -> bool:
        """判断文件是否具有可执行权限（Unix）"""
        try:
            return bool(item.stat().st_mode & 0o111)
        except OSError:
            return False

    def _key(self, name: str) -> str:
        return name.lower() if self.platform.is_windows() else name

    # ------------------------------------------------------------------
    # 解析
    # ------------------------------------------------------------------

    @staticmethod
    def _looks_like_path(name: str) -> bool:
        return ('/' in name or '\\' in name
                or (len(name) >= 2 and name[1] == ':'))

    def _resolve_explicit_path(self, name: str) -> Optional[SystemCommand]:
        """解析显式路径（./script.sh、..\\tool.exe、C:\\xxx\\tool）"""
        if not self._looks_like_path(name):
            return None
        is_windows = self.platform.is_windows()
        try:
            raw_path = pathlib.Path(name).expanduser()
        except (OSError, ValueError):
            return None
        if not raw_path.is_absolute():
            raw_path = self._cwd() / raw_path

        candidates = [raw_path]
        if is_windows:
            exts = self._pathext()
            if raw_path.suffix.lower() not in exts:
                for ext in exts:
                    candidates.append(pathlib.Path(str(raw_path) + ext))

        for cand in candidates:
            try:
                if not cand.is_file():
                    continue
                if is_windows:
                    if cand.suffix.lower() not in self._pathext():
                        continue
                elif not self._is_executable(cand):
                    continue
                return SystemCommand(cand.name, str(cand), 'executable')
            except OSError:
                continue
        return None

    def _lookup(self, name: str) -> Optional[SystemCommand]:
        return self._index.get(self._key(name))

    def resolve(self, name: str) -> Optional[SystemCommand]:
        """解析命令名或显式路径，返回系统命令描述或 None"""
        if not name:
            return None
        text = str(name).strip().strip('"')
        if not text:
            return None

        # 1. 显式路径（不做 PATH 搜索）
        if self._looks_like_path(text):
            return self._resolve_explicit_path(text)

        # 2. PATH 索引；PATH 变更时自动重建
        self._ensure_index()
        cmd = self._lookup(text)
        if cmd is not None:
            return cmd

        # 3. Windows 下带扩展名的命令名（python.exe / npm.cmd）
        if self.platform.is_windows():
            suffix = pathlib.Path(text).suffix.lower()
            if suffix in self._pathext():
                stem = text[:-len(suffix)]
                if stem:
                    cmd = self._lookup(stem)
                    if cmd is not None:
                        return cmd

        # 4. 未命中：按间隔惰性重扫，支持运行期间新安装的命令
        if time.monotonic() - self._last_scan > RESCAN_INTERVAL:
            self.refresh()
            cmd = self._lookup(text)
            if cmd is not None:
                return cmd
            if self.platform.is_windows():
                suffix = pathlib.Path(text).suffix.lower()
                if suffix in self._pathext():
                    stem = text[:-len(suffix)]
                    if stem:
                        return self._lookup(stem)
        return None

    def exists(self, name: str) -> bool:
        return self.resolve(name) is not None

    def path_of(self, name: str) -> Optional[str]:
        cmd = self.resolve(name)
        return cmd.path if cmd else None

    # ------------------------------------------------------------------
    # 查询
    # ------------------------------------------------------------------

    def count(self) -> int:
        self._ensure_index()
        return len(self._index)

    def all_names(self) -> List[str]:
        self._ensure_index()
        return sorted(self._index.keys())

    def search(self, keyword: str) -> List[SystemCommand]:
        """按关键字搜索系统命令（子串匹配，忽略大小写）"""
        self._ensure_index()
        kw = str(keyword).lower()
        found = [c for k, c in self._index.items() if kw in k]
        found.sort(key=lambda c: c.name.lower())
        return found

    def shadowed(self, builtin_names) -> List[tuple]:
        """
        找出被 KShell 内置命令遮蔽的系统命令。
        返回: [(命令名, 系统命令描述), ...] 按名称排序
        """
        self._ensure_index()
        result = []
        for name in builtin_names:
            cmd = self._index.get(self._key(name))
            if cmd is not None:
                result.append((name, cmd))
        result.sort(key=lambda pair: pair[0].lower())
        return result
