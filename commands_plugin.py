"""
KShell - 插件管理命令 (v2.2)

提供 plugin 命令组：
    plugin                    列出全部插件
    plugin list               同上
    plugin info <name>        插件详情（元数据、命令、配置、警告）
    plugin enable <name>      启用插件（立即生效并持久化）
    plugin disable <name>     禁用插件（立即移除命令并持久化）
    plugin reload [name]      重新加载插件
    plugin config <name>      查看插件配置
    plugin config <n> k=v     修改插件配置（支持 JSON 值）
    plugin reset <name> [k]   清除配置覆盖，恢复默认值
    plugin doctor             诊断插件与搜索目录
    plugin dirs               显示插件搜索目录
    plugin new <name>         生成插件骨架
"""

import json
import pathlib
import unicodedata
from typing import List, Tuple

from version import VERSION


class PluginCommands:
    """plugin 命令处理器"""

    def __init__(self, builtin):
        self.builtin = builtin
        self.theme = getattr(builtin, 'theme', None)
        self.platform = builtin.platform
        self._register()

    def _register(self):
        self.builtin.commands.update({
            'plugin': self.cmd_plugin,
        })

    # ------------------------------------------------------------------ 工具

    @property
    def manager(self):
        """延迟获取插件管理器（由 Terminal 注入）"""
        return getattr(self.builtin, 'plugin_manager', None)

    def _c(self, text, key):
        if self.theme:
            try:
                return self.theme.colorize(text, key)
            except Exception:
                return text
        return text

    @staticmethod
    def _bool_mark(flag: bool) -> str:
        # 用 GBK 可编码的字符，避免 Windows 控制台输出崩溃
        return '是' if flag else '否'

    @staticmethod
    def _display_width(text: str) -> int:
        """计算终端显示宽度（中文等全角字符占 2 列）"""
        width = 0
        for ch in str(text):
            if unicodedata.east_asian_width(ch) in ('F', 'W'):
                width += 2
            else:
                width += 1
        return width

    @classmethod
    def _pad(cls, text: str, width: int, align: str = 'left') -> str:
        """按显示宽度补空格，保证中英文混排对齐"""
        text = str(text)
        gap = max(0, width - cls._display_width(text))
        if align == 'right':
            return ' ' * gap + text
        if align == 'center':
            left = gap // 2
            return ' ' * left + text + ' ' * (gap - left)
        return text + ' ' * gap

    # ------------------------------------------------------------------ 入口

    def cmd_plugin(self, args: List[str], options: dict) -> Tuple[int, str]:
        mgr = self.manager
        if mgr is None:
            return 1, '插件系统未初始化'

        action = args[0] if args else 'list'
        rest = args[1:]

        handlers = {
            'list': self._action_list,
            'ls': self._action_list,
            'info': self._action_info,
            'show': self._action_info,
            'enable': self._action_enable,
            'disable': self._action_disable,
            'reload': self._action_reload,
            'config': self._action_config,
            'reset': self._action_reset,
            'doctor': self._action_doctor,
            'check': self._action_doctor,
            'dirs': self._action_dirs,
            'dir': self._action_dirs,
            'new': self._action_new,
            'create': self._action_new,
            'help': self._action_help,
        }

        handler = handlers.get(action)
        if handler is None:
            return 1, (f'未知的 plugin 子命令: {action}\n'
                       f'可用: list | info | enable | disable | reload | config | '
                       f'reset | doctor | dirs | new | help')

        return handler(rest, options)

    # ------------------------------------------------------------------ list

    def _action_list(self, args: List[str], options: dict) -> Tuple[int, str]:
        mgr = self.manager
        plugins = mgr.list_plugins()
        stats = mgr.stats()

        lines = [
            self._c(f'KShell 插件（{stats["total"]} 个）', 'title'),
            '',
        ]

        if not plugins:
            lines.append('  暂无插件。')
            lines.append('')
            lines.append(f'  插件目录: {stats["dirs"][0] if stats["dirs"] else "-"}')
            lines.append('  用 plugin new <名称> 生成一个插件骨架。')
            return 0, '\n'.join(lines)

        lines.append(
            f'  {self._pad("名称", 14)}{self._pad("版本", 10)}'
            f'{self._pad("状态", 8)}{self._pad("命令数", 8)}说明'
        )
        lines.append('  ' + '-' * 64)

        for p in plugins:
            if p.loaded:
                status = self._c(self._pad('已加载', 8), 'success')
            elif p.load_error:
                status = self._c(self._pad('失败', 8), 'error')
            else:
                status = self._c(self._pad('已禁用', 8), 'warning')

            desc = p.description or '-'
            if self._display_width(desc) > 30:
                trimmed = ''
                for ch in desc:
                    if self._display_width(trimmed + ch + '…') > 30:
                        break
                    trimmed += ch
                desc = trimmed + '…'

            lines.append(
                f'  {self._pad(p.name, 14)}{self._pad(p.version, 10)}'
                f'{status}{self._pad(len(p.registered), 8, "center")}  {desc}'
            )

        lines.append('')
        lines.append(f'  已加载 {stats["loaded"]} · 禁用 {stats["disabled"]} · '
                     f'失败 {stats["failed"]} · 注册命令 {stats["commands"]} 条')
        warn_count = sum(len(p.warnings) for p in plugins)
        if warn_count:
            lines.append(self._c(
                f'  有 {warn_count} 条警告，执行 plugin doctor 查看详情', 'warning'))
        lines.append('  用 plugin info <名称> 查看详情，plugin help 查看全部子命令。')
        return 0, '\n'.join(lines)

    # ------------------------------------------------------------------ info

    def _action_info(self, args: List[str], options: dict) -> Tuple[int, str]:
        mgr = self.manager
        if not args:
            return 1, '用法: plugin info <插件名>'

        name = args[0]
        plugin = mgr.get(name)
        if plugin is None:
            return 1, f'找不到插件: {name}（用 plugin list 查看已安装插件）'

        conf = plugin.config(mgr)

        lines = [
            self._c(f'插件: {plugin.name}', 'title'),
            '',
            f'  版本    : {plugin.version}',
            f'  作者    : {plugin.author or "-"}',
            f'  说明    : {plugin.description or "-"}',
        ]
        if plugin.homepage:
            lines.append(f'  主页    : {plugin.homepage}')
        if plugin.tags:
            lines.append(f'  标签    : {", ".join(plugin.tags)}')
        lines.append(f'  要求    : KShell {plugin.requires or ">= " + VERSION}')
        lines.append(f'  目录    : {plugin.path}')
        lines.append(f'  启用    : {self._bool_mark(mgr.is_enabled(name))}')

        if plugin.load_error:
            lines.append(f'  状态    : {self._c("加载失败", "error")} → {plugin.load_error}')
        elif plugin.loaded:
            lines.append(f'  状态    : {self._c("已加载", "success")}')
        else:
            lines.append(f'  状态    : {self._c("已禁用", "warning")}')

        # 命令
        lines.append('')
        lines.append('  注册的命令:')
        if plugin.registered:
            spec_by_name = {s.name: s for s in plugin.commands}
            alias_owner = {}
            for s in plugin.commands:
                for alias in s.aliases:
                    alias_owner[alias] = s
            for cmd in plugin.registered:
                spec = spec_by_name.get(cmd)
                if spec is not None:
                    usage = spec.usage or cmd
                    lines.append(f'    {self._pad(usage, 24)} {spec.description}')
                elif cmd in alias_owner:
                    owner = alias_owner[cmd]
                    lines.append(f'    {self._pad(cmd, 24)} 别名 → {owner.name}')
                else:
                    lines.append(f'    {cmd}  （运行期动态注册）')
        elif plugin.commands:
            for spec in plugin.commands:
                lines.append(f'    {self._pad(spec.usage or spec.name, 24)} {spec.description}')
        else:
            lines.append('    （未声明命令）')

        if plugin.overrides:
            lines.append('')
            lines.append(self._c(
                f'  覆盖的命令: {", ".join(plugin.overrides)}', 'warning'))

        if plugin.warnings:
            lines.append('')
            lines.append(self._c('  警告:', 'warning'))
            for warning in plugin.warnings:
                lines.append(f'    - {warning}')

        if plugin.local_modules:
            lines.append('')
            lines.append(f'  辅助模块: {", ".join(sorted(plugin.local_modules))}')

        # 配置
        lines.append('')
        lines.append('  配置项:')
        if conf:
            for key, value in conf.items():
                default = plugin.settings_defaults.get(key, None)
                changed = '' if default == value else '  (已修改)'
                lines.append(f'    {key} = {value!r}{changed}')
        else:
            lines.append('    （无配置项）')

        lines.append('')
        lines.append(f'  修改配置: plugin config {name} <键>=<值>')
        lines.append(f'  恢复默认: plugin reset {name} [键]')
        return 0, '\n'.join(lines)

    # ------------------------------------------------------------ enable/disable

    def _action_enable(self, args: List[str], options: dict) -> Tuple[int, str]:
        return self._toggle(args, True)

    def _action_disable(self, args: List[str], options: dict) -> Tuple[int, str]:
        return self._toggle(args, False)

    def _toggle(self, args: List[str], flag: bool) -> Tuple[int, str]:
        mgr = self.manager
        if not args:
            return 1, f'用法: plugin {"enable" if flag else "disable"} <插件名>'

        name = args[0]
        plugin = mgr.get(name)
        if plugin is None:
            return 1, f'找不到插件: {name}'

        mgr.set_enabled(name, flag)
        if flag:
            # v2.2：启用后立即加载并注册命令，无需手动 reload
            if plugin.loaded:
                return 0, f'插件 {name} 已处于启用状态'
            result = mgr.reload(name)
            if result.get('ok'):
                loaded = mgr.get(name)
                count = len(loaded.registered) if loaded else 0
                return 0, f'已启用插件 {name}（已加载 {count} 条命令）'
            return 1, f'已启用插件 {name}，但加载失败: {result.get("message", "")}'

        # v2.2：禁用后立即卸载并移除其命令
        mgr.unload(name)
        return 0, f'已禁用插件 {name}（相关命令已移除）'

    # ------------------------------------------------------------------ reload

    def _action_reload(self, args: List[str], options: dict) -> Tuple[int, str]:
        mgr = self.manager
        name = args[0] if args else None
        result = mgr.reload(name)

        lines = []
        if result.get('ok'):
            lines.append(self._c(result['message'], 'success'))
        else:
            lines.append(self._c(result['message'], 'error'))

        summary = result.get('summary')
        if summary:
            lines.append(f'  已加载 {summary["loaded"]} · 禁用 {summary["disabled"]} · '
                         f'失败 {summary["failed"]} · 命令 {summary["commands"]} 条')
            for pname, err in summary.get('errors', []):
                lines.append(f'  {self._c(pname, "error")}: {err}')

        return (0 if result.get('ok') else 1), '\n'.join(lines)

    # ------------------------------------------------------------------ config

    def _action_config(self, args: List[str], options: dict) -> Tuple[int, str]:
        mgr = self.manager
        if not args:
            return 1, '用法: plugin config <插件名> [键=值 ...]'

        name = args[0]
        plugin = mgr.get(name)
        if plugin is None:
            return 1, f'找不到插件: {name}'

        assignments = args[1:]
        if not assignments:
            # 查看
            conf = plugin.config(mgr)
            lines = [self._c(f'插件 {name} 的配置', 'title'), '']
            if not conf:
                lines.append('  （无配置项）')
            for key, value in conf.items():
                default = plugin.settings_defaults.get(key, None)
                mark = '' if default == value else '  (已修改)'
                lines.append(f'  {key} = {value!r}{mark}')
            lines.append('')
            lines.append(f'  修改: plugin config {name} <键>=<值>')
            return 0, '\n'.join(lines)

        # 修改
        changed = []
        for item in assignments:
            if '=' not in item:
                return 1, f'参数格式应为 <键>=<值>，收到: {item}'
            key, raw_value = item.split('=', 1)
            key = key.strip()
            if not key:
                return 1, '配置键不能为空'
            mgr.set_plugin_config(name, key, self._coerce(raw_value))
            changed.append(key)

        lines = [self._c(f'已更新插件 {name} 的配置: {", ".join(changed)}', 'success')]
        lines.append('  配置已立即生效（插件每次执行都会重新读取配置）。')
        lines.append('  只有修改了 plugin.py 源码才需要执行 plugin reload。')
        return 0, '\n'.join(lines)

    @staticmethod
    def _coerce(raw: str):
        """把配置值字符串转成合适的类型（支持 JSON 数组/对象）"""
        text = raw.strip()
        low = text.lower()
        if low in ('true', 'yes', 'on'):
            return True
        if low in ('false', 'no', 'off'):
            return False
        if low in ('null', 'none'):
            return None
        if text[:1] in ('[', '{'):
            try:
                return json.loads(text)
            except (ValueError, TypeError):
                pass
        try:
            return int(text)
        except ValueError:
            pass
        try:
            return float(text)
        except ValueError:
            pass
        return raw

    # ------------------------------------------------------------------ reset / doctor

    def _action_reset(self, args: List[str], options: dict) -> Tuple[int, str]:
        mgr = self.manager
        if not args:
            return 1, '用法: plugin reset <插件名> [键]'
        name = args[0]
        if mgr.get(name) is None:
            return 1, f'找不到插件: {name}'
        if len(args) > 1:
            key = args[1]
            if not mgr.reset_plugin_config(name, key):
                return 0, f'插件 {name} 的配置项 {key} 没有用户覆盖'
            return 0, f'已恢复插件 {name} 的配置项 {key} 为默认值'
        if not mgr.reset_plugin_config(name):
            return 0, f'插件 {name} 没有用户配置覆盖'
        return 0, f'已重置插件 {name} 的全部配置为默认值'

    def _action_doctor(self, args: List[str], options: dict) -> Tuple[int, str]:
        mgr = self.manager
        report = mgr.diagnose()
        stats = mgr.stats()
        issues = report.get('issues', [])

        lines = [
            self._c('插件诊断报告', 'title'),
            '',
            f'  搜索目录: {len(mgr.dirs)} 个 · 插件: {stats["total"]} 个 · '
            f'已加载 {stats["loaded"]} · 禁用 {stats["disabled"]} · 失败 {stats["failed"]}',
            '',
        ]
        if not issues:
            lines.append(self._c('  [OK] 未发现问题，全部目录与插件状态正常。', 'success'))
            return 0, '\n'.join(lines)

        labels = {
            'error': ('[错误]', 'error'),
            'conflict': ('[冲突]', 'error'),
            'warning': ('[警告]', 'warning'),
            'dir': ('[目录]', 'info'),
        }
        for level, target, message in issues:
            label, color = labels.get(level, ('[信息]', 'info'))
            lines.append(f'  {self._c(label, color)} {target}: {message}')

        errors = sum(1 for lvl, _, _ in issues if lvl in ('error', 'conflict'))
        lines.append('')
        if errors:
            lines.append(self._c(f'  共 {len(issues)} 项问题，其中 {errors} 项错误需要处理。', 'error'))
        else:
            lines.append(self._c(f'  共 {len(issues)} 项提示，无阻塞性错误。', 'warning'))
        return (0 if report.get('ok') else 1), '\n'.join(lines)

    # ------------------------------------------------------------------ dirs

    def _action_dirs(self, args: List[str], options: dict) -> Tuple[int, str]:
        mgr = self.manager
        lines = [self._c('插件搜索目录（优先级从高到低）', 'title'), '']
        for idx, directory in enumerate(mgr.dirs, 1):
            exists = directory.is_dir()
            mark = self._c('存在', 'success') if exists else self._c('不存在', 'warning')
            count = 0
            if exists:
                try:
                    count = sum(1 for d in directory.iterdir()
                                if (d / 'plugin.json').is_file())
                except OSError:
                    count = 0
            lines.append(f'  {idx}. {directory}')
            lines.append(f'     [{mark}] 插件数: {count}')
        lines.append('')
        lines.append('  可用 config set plugins.dirs 追加自定义目录（JSON 数组），')
        lines.append('  或设置环境变量 KSHELL_PLUGIN_PATH（按系统分隔符分隔）临时追加。')
        return 0, '\n'.join(lines)

    # ------------------------------------------------------------------ new

    def _action_new(self, args: List[str], options: dict) -> Tuple[int, str]:
        mgr = self.manager
        if not args:
            return 1, '用法: plugin new <名称> [--author "作者"] [--description "说明"]'

        name = args[0]
        author = str(options.get('author') or options.get('a') or '')
        description = str(options.get('description') or options.get('d') or '')

        ok, info = mgr.scaffold(name, author, description)
        if not ok:
            return 1, info

        lines = [
            self._c(f'插件骨架已生成: {info}', 'success'),
            '',
            '  生成的文件:',
            '    plugin.json   元数据与命令声明、默认配置',
            '    plugin.py     Python 实现（函数签名 (args, options, ctx)）',
            '',
            '  下一步:',
            f'    1. 编辑 {info}\\plugin.py 实现你的命令',
            f'    2. 执行 plugin reload {name} 加载测试',
            f'    3. 执行 plugin info {name} 查看注册结果',
        ]
        return 0, '\n'.join(lines)

    # ------------------------------------------------------------------ help

    def _action_help(self, args: List[str], options: dict) -> Tuple[int, str]:
        lines = [
            self._c('plugin - KShell 插件管理 (v2.2)', 'title'),
            '',
            '  plugin                     列出全部插件',
            '  plugin list                同上',
            '  plugin info <名称>          插件详情：元数据、命令、配置、警告',
            '  plugin enable <名称>        启用插件（立即生效并写入配置）',
            '  plugin disable <名称>       禁用插件（立即移除命令并写入配置）',
            '  plugin reload [名称]        重新加载插件（省略名称则全部）',
            '  plugin config <名称>        查看插件配置',
            '  plugin config <名称> k=v    修改插件配置（支持 JSON 值）',
            '  plugin reset <名称> [k]     清除配置覆盖，恢复默认值',
            '  plugin doctor              诊断插件目录、加载错误与命令冲突',
            '  plugin dirs                显示插件搜索目录',
            '  plugin new <名称>           生成插件骨架',
            '',
            self._c('插件结构', 'info'),
            '  plugins/<名称>/plugin.json  元数据、命令声明、默认配置',
            '  plugins/<名称>/plugin.py    实现（每个命令一个函数）',
            '  同目录辅助 .py 模块可直接 import，重载/卸载时自动清理',
            '',
            self._c('函数签名', 'info'),
            '  def cmd_xxx(args, options, ctx):',
            '      return 0, "输出内容"',
            '',
            '  args    —— 位置参数列表',
            '  options —— 选项字典，如 {"v": True} 或 {"name": "value"}',
            '  ctx     —— 上下文：ctx.get/set/reset 读写配置，ctx.fs/platform/theme，',
            '             ctx.env_get/env_set/which/run 调用系统环境与命令，',
            '             ctx.warn 警告，ctx.register_command 动态注册命令',
            '',
            '  详细文档见项目根目录 PLUGIN_DEV.md',
        ]
        return 0, '\n'.join(lines)
