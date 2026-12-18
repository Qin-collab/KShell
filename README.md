# KShell - 跨平台终端

一个支持 Windows/MacOS/Linux 的纯 Python 终端，不使用 os 库，完全自己实现底层逻辑。

## 特性

- ✅ 跨平台支持（Windows/MacOS/Linux）
- ✅ 纯 Python 实现，不依赖 os 库
- ✅ 丰富的内置命令（60+）
- ✅ 命令历史记录（可配置大小）
- ✅ 别名支持（持久化）
- ✅ 管道支持（基础实现）
- ✅ 输入输出重定向
- ✅ 环境变量管理
- ✅ 脚本执行支持
- ✅ 启动横幅
- ✅ 可配置设置（JSON）
- ✅ 多种提示符样式
- ✅ 6 种颜色主题（可预览/切换/持久化）
- ✅ 系统 PATH 命令直通（显式路径、环境变量实时同步）
- ✅ 插件系统（JSON + Python，热重载、即时启停、诊断）

## 安装

无需安装，只需 Python 3.6+ 即可运行。

```bash
# 克隆仓库
git clone <repository-url>
cd KShell
```

## 使用方法

### 交互模式

```bash
python kshell.py
```

### 执行脚本

```bash
python kshell.py script.ksh
```

## 内置命令

### 文件操作
| 命令 | 描述 |
|------|------|
| `cd <dir>` | 改变当前目录 |
| `ls [dir]` | 列出目录内容 |
| `pwd` | 显示当前目录 |
| `mkdir <dir>` | 创建目录 |
| `rmdir <dir>` | 删除空目录 |
| `rm <file>` | 删除文件 |
| `cp <src> <dst>` | 复制文件 |
| `mv <src> <dst>` | 移动/重命名文件 |
| `cat <file>` | 显示文件内容 |
| `touch <file>` | 创建空文件 |
| `head [-n N] <file>` | 显示文件前 N 行 (默认 10) |
| `tail [-n N] <file>` | 显示文件后 N 行 (默认 10) |
| `grep [-i] [-n] [-r] [-c] <pattern> [file...]` | 搜索文本 |
| `wc [-l] [-w] [-c] <file>` | 统计行数/字数/字节 |
| `sort [-r] [-n] <file>` | 排序文本行 |
| `uniq <file>` | 去除相邻重复行 |
| `nl <file>` | 带行号显示文件 |
| `find [path] [-name pattern] [-type f\|d]` | 查找文件 |
| `tree [path]` | 显示目录树 |
| `stat <file>` | 显示文件详细信息 |
| `du [-h] [path]` | 计算目录/文件大小 |
| `df [-h]` | 显示磁盘使用情况 |

### 系统命令
| 命令 | 描述 |
|------|------|
| `sudo <cmd>` | 以管理员/root 权限执行 (Windows UAC / Unix sudo) |
| `ps` | 显示进程列表 |
| `kill [-f] <pid>` | 终止进程 |
| `sleep <sec>` | 延迟指定秒数 |
| `uptime` | 显示系统运行时间 |
| `uname [-a]` | 显示系统信息 |
| `id` | 显示用户身份 |
| `date` | 显示日期 |
| `time` | 显示时间 |
| `whoami` | 显示当前用户 |
| `hostname` | 显示主机名 |

### 工具命令
| 命令 | 描述 |
|------|------|
| `echo <text>` | 打印文本 |
| `clear/cls` | 清屏 |
| `history` | 显示命令历史 (`history -c` 清空) |
| `env` | 显示环境变量 |
| `set <key=val>` | 设置环境变量 |
| `unset <key>` | 删除环境变量 |
| `alias <name=val>` | 设置别名 |
| `unalias <name>` | 删除别名 |
| `which <cmd>` | 查找命令路径 |
| `base64 [-d] <text\|file>` | Base64 编码/解码 |
| `md5sum <file>` | 计算 MD5 哈希 |
| `sha1sum <file>` | 计算 SHA1 哈希 |
| `sha256sum <file>` | 计算 SHA256 哈希 |
| `seq [start] end [step]` | 生成数字序列 |
| `yes [text]` | 重复输出文本 |
| `true/false` | 返回成功/失败状态 |
| `man <cmd>` | 显示命令帮助 |
| `config [list\|get\|set\|reset]` | 管理终端设置 |
| `help` | 显示帮助 |
| `exit` | 退出终端 |

## 常用选项

- `-l, --long` - 显示详细信息
- `-a, --all` - 显示隐藏文件
- `-r, --recursive` - 递归操作
- `-f, --force` - 强制操作
- `-i` - 忽略大小写 (grep)
- `-n` - 显示行号
- `-h` - 人类可读大小 (du/df)
- `-c` - 统计计数 (grep/wc)

## 示例

### 基本用法

```bash
# 列出当前目录
ls

# 列出详细信息
ls -l

# 显示隐藏文件
ls -la

# 创建目录
mkdir mydir

# 进入目录
cd mydir

# 创建文件
touch test.txt

# 写入内容
echo "Hello, KShell!" > test.txt

# 查看内容
cat test.txt

# 复制文件
cp test.txt test_copy.txt

# 删除文件
rm test_copy.txt

# 返回上级目录
cd ..

# 删除目录
rmdir mydir
```

### 使用别名

```bash
# 设置别名
alias ll='ls -la'

# 使用别名
ll

# 删除别名
unalias ll
```

### 权限提升 (sudo)

```bash
# Windows: 触发 UAC 以管理员身份运行 (弹出确认窗口)
sudo dir C:\

# Unix/Linux/macOS: 调用系统 sudo
sudo ls /root
sudo systemctl restart nginx
```

> Windows 下 `sudo` 会弹出 UAC 确认窗口，命令在新的提升权限窗口中执行；
> Unix 下直接调用系统 `sudo`，按提示输入密码。

### 文本搜索和统计

```bash
# 搜索文件内容
grep error app.log

# 忽略大小写 + 显示行号
grep -in error app.log

# 递归搜索目录
grep -r "class" .

# 统计行数/字数/字节
wc -l app.log

# 查看日志文件头部/尾部
head -n 20 app.log
tail -n 50 app.log
```

### 查找文件

```bash
# 按名字查找
find . -name "*.py"

# 只找目录
find . -type d

# 限制深度
find . -name "*.txt" -maxdepth 2
```

### 管道（基础支持）

```bash
# 列出文件并分页显示
ls -l | more
```

### 重定向

```bash
# 输出重定向
echo "Hello" > output.txt

# 追加输出
echo "World" >> output.txt

# 查看文件
cat output.txt
```

## 脚本示例

创建一个脚本文件 `example.ksh`：

```bash
#!/usr/bin/env kshell
# 示例脚本

echo "开始执行脚本"
echo "当前目录:"
pwd
echo ""
echo "目录内容:"
ls -l
echo "脚本执行完成"
```

运行脚本：

```bash
python kshell.py example.ksh
```

## 设置与配置

KShell 使用 JSON 文件 (`kshell_config.json`) 来保存配置。配置文件会在首次运行时自动创建。

### 使用 `config` 命令

```bash
# 列出所有设置
config list

# 查看特定设置
config get prompt_style

# 修改设置（支持自动类型推断）
config set prompt_style poweruser
config set history_size 2000
config set banner_enabled false

# 重置为默认设置
config reset
```

### 可用的设置项

| 设置项 | 类型 | 默认值 | 描述 |
|--------|------|--------|------|
| `banner_enabled` | bool | true | 是否显示启动横幅 |
| `history_size` | int | 1000 | 命令历史最大条数 |
| `prompt_style` | string | default | 提示符样式 (default/simple/poweruser) |
| `use_colors` | bool | true | 是否使用颜色 (预留) |
| `welcome_message` | string | Welcome... | 启动欢迎消息 |

### 提示符样式

- **default**: 标准提示符 `user@path>` (Windows) 或 `user:path$` (Unix)
- **simple**: 极简提示符 `$`
- **poweruser**: 包含时间和主机名 `[HH:MM] user@host:path\n$`

### 持久化别名

使用 `alias` 命令设置的别名现在会自动保存到配置文件中，下次启动时自动加载。

```bash
# 设置别名（会自动保存）
alias ll='ls -la'

# 查看所有别名（包括持久化的）
alias
```

## 主题功能

KShell 内置 6 种颜色主题，可随时切换并持久化保存。

### 使用 theme 命令

```bash
# 查看当前主题
theme

# 列出所有主题
theme list

# 预览所有主题的颜色方案（色块展示）
theme preview

# 切换主题（自动保存，重启后依然生效）
theme ocean
theme monokai
```

### 可用主题

| 主题 | 风格 |
|------|------|
| `default` | 默认（绿/蓝经典配色） |
| `dark` | 暗色（高亮亮色系） |
| `light` | 亮色（适合浅色背景终端） |
| `ocean` | 海洋（蓝色系） |
| `monokai` | Monokai（高饱和霓虹风） |
| `solarized` | Solarized（暖色调） |

### 通过 config 切换

```bash
# 查看当前主题设置
config get theme

# 切换主题（与 theme 命令等效）
config set theme ocean

# 关闭颜色（管道/重定向场景自动禁用，也可手动关闭）
config set use_colors false
```

### 颜色应用范围

- 启动横幅（logo 和标题）
- 提示符（用户名/目录/符号）
- `ls` 输出（目录蓝色加粗、链接青色、文件白色）
- `help` 输出（分类标题着色）
- 主题预览色块

> 重定向输出到文件时会自动清理 ANSI 颜色码，不会污染文件内容。

## v2.2 新特性

### 1. 系统 PATH 修复与增强

修复了此前「修改 PATH 后系统命令不生效」的问题，并补齐了 PATH 命令的使用场景：

- **环境变量实时同步**：`ProcessManager` 直接使用 `os.environ`，`set PATH=...`、
  `export`、`unset` 立即对系统命令及其子进程生效（此前是启动时快照，改动只在 Shell 内部可见）
- **PATH 变更自动重建索引**：无论是 `set PATH=...`、`path -a/-r` 还是外部直接修改，
  下一次解析命令时都会自动重新扫描；`path -a` 还会同步写回 `os.environ`
- **显式路径**：支持 `./script.sh`、`.\tool.cmd`、`C://tools//run.exe` 等直接执行，
  相对路径按 KShell 当前工作目录解析
- **带扩展名命令**：Windows 下可直接输入 `python.exe`、`npm.cmd`
- **`PATH` 解析健壮性**：大小写不敏感读取环境变量、处理带引号/带空格的 PATH 条目、
  识别相对 PATH 目录、`path -a` 校验目录存在并规范化短路径
- **cmd 内部命令兜底**：优先使用 `%ComSpec%`，其次 `%SystemRoot%\System32\cmd.exe`，
  PATH 被清空时 `ver`、`dir` 等仍可执行

```bash
$ set PATH=D://tools;%PATH%     # 立即生效
$ .\mytool.exe --version       # 显式路径直接执行
$ path -a D://tools             # 添加目录并同步环境变量
```

### 2. 插件系统增强

- **即时启停**：`plugin disable <名称>` 立即移除命令，`plugin enable <名称>` 立即加载，
  不再需要手动 `plugin reload`
- **全量重载彻底清理**：`plugin reload` 会先卸载旧插件，删除/禁用插件后不会残留命令
- **新增 `plugin reset`**：清除插件配置覆盖、恢复默认值（支持单键或全部）
- **新增 `plugin doctor`**：诊断搜索目录、加载错误、警告与跨插件命令冲突
- **多文件插件**：`plugin.py` 可直接 `import` 插件目录内的辅助模块，重载/卸载自动清理
- **命令覆盖可还原**：插件覆盖内置命令后会记录告警，禁用/卸载时自动还原原命令；
  冲突别名会被忽略并告警，不再静默覆盖
- **约束更严格**：`commands` 中重复命令名直接报错；`tags` 标签元数据展示在 `plugin info`
- **配置支持 JSON 值**：`plugin config` 可写入数组/对象，如 `arr=[1,2]`
- **`KSHELL_PLUGIN_PATH`**：通过环境变量临时追加插件搜索目录（按系统分隔符分隔）

### 3. `ctx` 上下文新增能力

```python
def cmd_demo(args, options, ctx):
    ctx.warn('这是一条插件警告')                 # 显示在 plugin info / doctor
    ctx.env_set('MY_FLAG', '1')                 # 子进程立即看到
    code, out = ctx.run('python', ['--version']) # 调用 PATH 或显式路径命令
    ctx.reset('greeting')                       # 清除配置覆盖
    return 0, f'{ctx.cwd} | {ctx.which("python")}'
```

新增成员：`ctx.cwd`、`ctx.process`、`ctx.env_get`、`ctx.env_set`、`ctx.env_unset`、
`ctx.which`、`ctx.run`、`ctx.warn`、`ctx.reset`、`ctx.unregister_command`。

### 4. `plugin` 命令速查

```bash
plugin list                  # 列出全部插件（显示警告数）
plugin info <名称>            # 详情：命令、别名归属、配置、警告、辅助模块
plugin enable <名称>          # 立即启用并加载
plugin disable <名称>         # 立即禁用并移除命令
plugin reload [名称]          # 热重载（省略名称则全量重载并清理）
plugin config <名称> k=v      # 修改配置（支持 true/false/数字/JSON）
plugin reset <名称> [k]       # 恢复默认配置
plugin doctor                # 插件诊断
plugin dirs                  # 搜索目录
plugin new <名称>             # 生成骨架
```

### 5. 版本与测试

- 版本号升级至 **2.2.0**（`version.py` 单一来源）
- 新增测试：`test_v22_path.py`（26 项）、`test_v22_plugins.py`（60 项）
- 详细说明见 [RELEASE_2.2.0.md](RELEASE_2.2.0.md)

## v2.1 新特性

### 1. 插件系统：JSON 配置 + Python 实现

插件是一个目录，含两个文件，放进 `plugins/` 即被自动发现：

```
plugins/myplugin/
├── plugin.json     元数据、命令声明、默认配置
└── plugin.py       Python 实现
```

```bash
$ plugin new myplugin          # 生成可运行的插件骨架
$ plugin reload myplugin       # 加载（改代码后重复执行即热重载）
$ myplugin hello               # 运行
```

`plugin.py` 里每个命令对应一个函数，签名固定：

```python
def cmd_hello(args, options, ctx):
    greeting = ctx.get('greeting', 'Hello')   # 读插件配置
    name = args[0] if args else 'World'
    return 0, f'{greeting}, {name}!'          # (退出码, 输出)
```

`ctx` 提供 `fs` / `platform` / `settings` / `theme` / `colorize`，以及 `get` / `set` 读写插件自己的配置。

**关键特性**：

- **热重载** —— `plugin reload` 立即生效，无需重启
- **异常隔离** —— 插件加载失败或执行出错只提示，不会拖垮 Shell
- **配置持久化** —— `plugin config <名称> 键=值`，重启后仍生效
- **脚手架** —— `plugin new` 自动生成可运行骨架
- **免改本体** —— 不需要动 KShell 任何源码

官方示例插件（`plugins/`）：

| 插件 | 命令 | 演示内容 |
|------|------|---------|
| `hello` | `hello` `greet` | 配置读取、选项、回调、别名 |
| `pwgen` | `pwgen` `uuid` `passwd-strength` | 多命令、`secrets` 加密安全随机 |
| `sysinfo` | `sysinfo` `sys` | `--json` 输出、配置开关、优雅降级 |

完整开发指南见 [PLUGIN_DEV.md](PLUGIN_DEV.md)，在线版见官网 `/community` 开发者社区。

### 2. `plugin` 命令组

```bash
plugin                      # 列出全部插件
plugin info <名称>           # 详情：元数据、命令、配置、失败原因
plugin enable/disable <名称> # 启用/禁用（写入配置）
plugin reload [名称]         # 重新加载
plugin config <名称> k=v     # 修改插件配置（自动推断类型）
plugin dirs                 # 显示插件搜索目录
plugin new <名称>            # 生成插件骨架
```

插件搜索目录（优先级从高到低）：打包内置 → 项目 `plugins/` → **可执行文件同级 `plugins/`** → `~/.kshell/plugins` → 配置 `plugins.dirs`。

### 3. 其它改进

- **`safe_print()` 安全输出** —— Windows GBK 控制台遇到 `✓`、emoji 等字符不再崩溃，降级为替换字符
- **配置支持点号路径** —— `plugins.enabled` 这类嵌套配置读写更自然，并兼容旧扁平键
- **`version.py` 统一版本号** —— 避免各处硬编码不一致

## v2.0 新特性

### 1. 系统 PATH 命令直接使用

系统 PATH 中的任何命令都可以直接输入执行，无需额外配置：

```bash
git status          # 直接调用系统 git
python --version    # 直接调用系统 python
ipconfig /all       # Windows 命令（含选项完整透传）
docker ps           # 任意已安装的命令
```

v2.0 会自动扫描 PATH 建立命令索引，并识别 Windows 的 `PATHEXT`（.exe/.cmd/.bat/.com）。
未命中的命令会按间隔自动重新扫描，新安装的软件无需重启 KShell。

### 2. 内置命令优先于系统命令

当同名命令同时存在于 KShell 内置和系统 PATH 时，**优先执行 KShell 的内置实现**：

```bash
ls -l          # 走 KShell 内置 ls（不是系统的 ls）
grep foo f.txt # 走 KShell 内置 grep
```

如需强制执行系统版本，使用 `command` 绕过（bash 风格）：

```bash
command ls -l  # 强制使用系统 ls
command find . # 强制使用系统 find
```

切换优先级（系统命令优先，不存在时回退内置）：

```bash
config set builtin_priority false
```

### 3. 新增 `path` 命令

```bash
path                  # 列出 PATH 目录 + 系统/内置命令总数
path -s <关键字>       # 搜索系统命令
path -b               # 查看被内置命令优先接管的系统命令
path -a <目录>         # 添加 PATH 目录（当前会话）
path -r <目录>         # 移除 PATH 目录（当前会话）
path -F               # 强制重新扫描系统命令
```

### 4. 其它改进

- **选项完整透传**：修复了系统命令选项被解析器丢弃的问题（`ping -n 2` 不再丢失 `-n`）
- **管道数据真正传递**：`内置命令 | 系统命令` 可混合使用，上游输出作为下游标准输入
- **Windows cmd 内部命令**：`dir`、`ver`、`title`、`color` 等非可执行文件命令也可调用
- **非 UTF-8 输出解码**：使用 `errors='replace'`，避免 GBK 输出导致崩溃
- **`ls <文件>`**：现在可以列出单个文件（此前对文件路径无输出）
- **新增 `calc` 计算器**：基于 AST 安全求值，支持 `+ - * / // % **` 和括号
- **`which -a`**：同时显示内置命令与系统命令路径

## 架构说明

### 模块结构

- `kplatform.py` - 平台检测和底层接口抽象（命名避免与标准库冲突）
- `version.py` - **v2.2** 版本号单一来源 + 版本要求校验
- `pluginmgr.py` - **v2.2** 插件系统核心（发现、加载、注册、配置、诊断、脚手架、多文件插件）
- `commands_plugin.py` - **v2.2** `plugin` 命令组（含 reset / doctor）
- `plugins/` - **v2.2** 官方示例插件（hello / pwgen / sysinfo）
- `syscmd.py` - **v2.2** 系统 PATH 命令解析（自动重建索引、显式路径、PATHEXT、cmd 内部命令、遮蔽报告）
- `filesystem.py` - 文件系统操作（使用 pathlib 和 shutil）
- `parser.py` - 命令解析器（含 `raw_split` 原始参数切分）
- `process.py` - 进程管理（使用 subprocess，完整 argv 透传，环境变量实时同步）
- `builtin.py` - 内置命令实现
- `commands_extra.py` - 扩展命令（`path`、`calc` 等）
- `theme.py` - 颜色主题（ANSI 转义码 + 预设主题）
- `settings.py` - 设置和配置管理（JSON 存储）
- `banner.py` - 启动横幅和 ASCII 艺术
- `terminal.py` - 终端核心逻辑
- `kshell.py` - 启动脚本

### 设计原则

1. **不使用 os 库**：使用 pathlib、shutil、subprocess 等标准库替代
2. **跨平台**：自动检测平台并适配不同系统
3. **模块化**：各功能独立模块，易于扩展
4. **纯 Python**：无外部依赖，开箱即用

## 平台兼容性

- ✅ Windows 10/11
- ✅ macOS 10.15+
- ✅ Linux (主流发行版)

## 打包发布

### Windows (已打包)

```bash
dist\kshell.exe              # 交互模式
dist\kshell.exe script.ksh   # 脚本模式
```

重新打包：`packaging\build_windows.bat`

### Linux

在 Linux 机器上运行 `packaging/build_linux.sh`，可生成：
- 原生二进制 `kshell`
- `.deb` 安装包（`sudo dpkg -i kshell_1.0.0_amd64.deb`）
- `.tar.gz` 压缩包

### 源码包（跨平台）

```bash
bash packaging/build_src.sh
```

详见 `packaging/README.md`。

## 注意事项

1. 部分高级功能（如复杂的管道、后台任务）可能有限制
2. 外部命令执行依赖于系统 PATH
3. Windows 下某些 Unix 风格命令可能不可用

## 开发

### 运行测试

```bash
python test.py
```

### 添加新命令

在 `builtin.py` 中添加新命令方法，然后在 `__init__` 中注册：

```python
def cmd_mycommand(self, args: List[str], options: dict) -> Tuple[int, str]:
    # 实现命令逻辑
    return 0, "Output"

# 在 __init__ 中注册
self.commands['mycommand'] = self.cmd_mycommand
```

## 许可证

MIT License

## 贡献

欢迎提交 Issue 和 Pull Request！