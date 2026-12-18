# KShell 2.2.0 版本文档

> **版本**：2.2.0（代号 Plugin Pro）  
> **发布日期**：2026-12-18  
> **开源协议**：[Apache License 2.0](LICENSE)  
> **支持平台**：Windows 10/11 · macOS 10.15+ · Linux（主流发行版）  
> **运行环境**：Python 3.6+（核心零第三方依赖）

---

## 目录

- [一、版本概览](#一版本概览)
- [二、版本亮点](#二版本亮点)
- [三、系统 PATH 修复](#三系统-path-修复)
- [四、插件系统增强](#四插件系统增强)
- [五、ctx 上下文 API 新增成员](#五ctx-上下文-api-新增成员)
- [六、plugin 命令](#六plugin-命令)
- [七、缺陷修复](#七缺陷修复)
- [八、命令与配置](#八命令与配置)
- [九、架构变化](#九架构变化)
- [十、从 2.1 升级](#十从-21-升级)
- [十一、安装方式](#十一安装方式)
- [十二、测试与验证](#十二测试与验证)
- [十三、已知限制](#十三已知限制)
- [附录：2.2.0 变更文件清单](#附录220-变更文件清单)

---

## 一、版本概览

KShell 2.2 聚焦两件事：

1. **修复「无法使用系统 PATH」**——子进程环境与当前进程实时同步，PATH 变更即时生效，显式路径、带扩展名命令、`cmd.exe` 内部命令均可正常解析与执行。
2. **把插件系统从「能用」做到「好用」**——即时启停、多文件插件、命令覆盖可还原、`plugin doctor` 诊断、`plugin reset` 恢复默认、更丰富的 ctx API。

| 项目 | 2.1.0 | 2.2.0 |
|------|-------|-------|
| 内置命令数量 | 69 | **69**（`plugin` 新增子命令，不新增顶层命令） |
| 环境变量同步 | `dict(os.environ)` 快照 | **实时引用 `os.environ`，PATH 变化自动重建索引** |
| 显式路径 / 带扩展名命令 | 不支持 | **支持 `./script.sh`、`C:\path\tool`、`python.exe`** |
| Windows `cmd` 内部命令 | 硬编码 `cmd` | **ComSpec → `%SystemRoot%\System32\cmd.exe` 兜底** |
| `path -a / -r` | 仅改内存列表 | **目录校验、路径规范化、同步 `os.environ`、立即刷新** |
| `plugin enable/disable` | 写入配置，需手动 reload | **即时生效（自动 reload / unload）** |
| 多文件插件 | 不支持 | **辅助模块可 import，重载/卸载自动清理** |
| 命令覆盖 | 卸载后命令残留 | **记录归属，卸载时还原被覆盖命令并告警冲突** |
| 插件诊断 | 无 | **`plugin doctor`** |
| 插件配置恢复 | 无 | **`plugin reset [名称] [键]`** |
| manifest 字段 | — | **新增 `tags`** |
| 插件目录 | 5 级 | **6 级（新增 `KSHELL_PLUGIN_PATH`）** |

---

## 二、版本亮点

1. **系统 PATH 真正可用** — `set PATH=...`、`path -a`、直接修改 `os.environ['PATH']` 都会立即被解析器感知，无需重启。
2. **系统命令调用更宽容** — 绝对路径、相对路径、Windows 带扩展名命令、`cmd /c` 内部命令（`dir`/`ver`/`title` 等）全部可执行。
3. **即开即用的插件启停** — `plugin enable/disable` 不再需要再敲一次 `plugin reload`。
4. **多文件插件** — 插件可以拆成 `plugin.py` + `helper.py`，`plugin reload` 会一并重载辅助模块，退出时清理 `sys.modules` 与 `sys.path`。
5. **命令覆盖可控** — 插件覆盖内置命令或其它插件命令时会记录原实现，卸载/禁用时自动还原；别名冲突只告警不破坏现有命令。
6. **一键体检** — `plugin doctor` 检查缺失目录、加载失败、警告与跨插件冲突；`plugin reset` 清除用户覆盖的配置。
7. **ctx 能力扩展** — 插件可直接读写环境变量、查系统命令、调用 KShell / 系统命令、获取当前目录、记录警告、重置配置。

---

## 三、系统 PATH 修复

### 3.1 根因

v2.1 及更早版本中，`ProcessManager` 在初始化时对 `os.environ` 做了快照（`dict(os.environ)`）：

- 在终端里 `set PATH=...` 或 `path -a` 修改的是运行时环境，子进程仍继承启动时的旧环境；
- 命令解析器持有的也是旧 PATH 索引，PATH 改动后无法找到新目录里的命令；
- 解析器只按「无扩展名命令」查索引，`./script.sh`、`C:\path\tool.exe`、`python.exe` 直接返回 `None`；
- Windows 下 `cmd.exe` 内部命令硬编码 `cmd`，当 `PATH` 被清空或环境变化时直接失败。

### 3.2 修复内容

| 位置 | 修复 |
|------|------|
| `process.py` | `self.env = os.environ`，子进程与环境变量读写共享同一映射；`set_env/unset_env` 修改 `PATH`（大小写不敏感）后立即调用 `resolver.refresh()` |
| `syscmd.py` | 解析器直接读取 `os.environ`，按 PATH 原始字符串签名检测变化并惰性重建索引；支持相对 PATH 目录（按 cwd 解析）、跳过无效项、超时惰性重扫 |
| `syscmd.py` | 新增 `_looks_like_path()` / `_resolve_explicit_path()`：支持 `./`、`../`、盘符路径；Windows 下按 `PATHEXT` 自动补全扩展名 |
| `syscmd.py` | `resolve('python.exe')` 在 Windows 下回退匹配 `python`，带扩展名的命令可直接执行 |
| `process.py` | `_comspec()` 按 `ComSpec` → `%SystemRoot%\System32\cmd.exe` → `cmd.exe` 回退；内部命令经 `cmd /c` 执行 |
| `process.py` | `run_system()` 区分「命令不存在（127）」与一般执行失败 |
| `builtin.py` | `set` / `unset` 优先走 `process_manager`，保证 PATH 变更触发刷新 |
| `commands_extra.py` | `path -a` 校验目录存在并写入规范化的绝对路径；`path -r` 按规范化路径比较；两者均同步 `os.environ` 并刷新索引 |

### 3.3 使用方式

```bash
set PATH=C:\Tools;%PATH%        # 立即生效
path -a ./bin                   # 校验并添加目录
path -r ./bin                   # 移除目录
path -s git                     # 搜索系统命令
path -F                         # 强制重新扫描
command ls -l                   # 绕过内置命令调用系统版本
./script.sh                     # 显式相对路径
C:\Tools\mytool.exe             # 显式绝对路径
python.exe -V                   # Windows 带扩展名
```

---

## 四、插件系统增强

### 4.1 即时启停与彻底重载

- `plugin enable <名称>`：写入配置后立即 `reload()`，返回实际加载的命令数。
- `plugin disable <名称>`：写入配置后立即 `unload()`，命令立即消失。
- `load_all()` 先逐个卸载旧插件再清空，避免已删除 / 已禁用插件的命令残留；启动时会打印插件警告汇总。

### 4.2 多文件插件

```text
plugins/
└── myplugin/
    ├── plugin.json
    ├── plugin.py       # from helper import format_text
    └── helper.py       # 插件私有辅助模块
```

- 加载期间临时把插件目录加入 `sys.path`，加载完成后移除；
- `plugin reload` 会同时重载插件目录下的辅助模块；
- 卸载时清理本地模块（`sys.modules`）与残留 `sys.path` 条目；
- 加载失败时自动回滚已导入的本地模块。

### 4.3 命令覆盖、别名冲突与还原

| 场景 | 行为 |
|------|------|
| 插件命令与内置 / 其它插件命令同名 | 插件优先；记录被覆盖的原命令，卸载 / 禁用时还原；`plugin list` / `plugin doctor` 给出警告 |
| 别名与已有命令冲突 | 自动跳过该别名并记录警告，不影响主命令注册 |
| 别名重复或非法 | 跳过并告警（非法：非字符串 / 空 / 与命令名相同） |
| manifest 中声明重复命令 | 校验阶段直接拒绝加载 |
| 运行期 `ctx.unregister_command(name)` | 仅移除该插件拥有的命令 |

### 4.4 诊断与配置恢复

```bash
plugin doctor          # 检查目录缺失、加载错误、警告、跨插件命令/别名冲突
plugin reset myplugin  # 清除该插件所有用户配置，恢复默认值
plugin reset myplugin greeting   # 只重置单个配置键
```

`plugin doctor` 输出示例：

```text
插件诊断：正常
  已检查目录 6 个 · 插件 3 个 · 已加载 3 个 · 禁用 0 个
```

### 4.5 新配置能力

- **目录搜索**：新增环境变量 `KSHELL_PLUGIN_PATH`（按系统路径分隔符分隔，可配置多个目录）。
- **manifest `tags`**：支持字符串数组或逗号分隔字符串，显示在 `plugin info`。
- **配置值类型**：`plugin config` 除布尔 / 数字 / null 外，支持以 `[` / `{` 开头的 JSON 数组与对象。
- **列表对齐**：`plugin list` 使用东亚显示宽度对齐中文表头与说明。
- **隐藏目录跳过**：`find_manifests()` 跳过 `.` 开头目录与 `__pycache__`。

### 4.6 官方示例插件

三个官方示例保持兼容（`kshell: >=2.1.0`），源码与结构见 [PLUGIN_DEV.md](PLUGIN_DEV.md)：

| 插件 | 命令 | 演示内容 |
|------|------|---------|
| `hello` | `hello` `greet` | 配置读取、选项解析、回调、别名 |
| `pwgen` | `pwgen` `uuid` `passwd-strength` | 多命令、`secrets` 加密安全随机 |
| `sysinfo` | `sysinfo` `sys` | `--json` 结构化输出、配置开关、优雅降级 |

---

## 五、ctx 上下文 API 新增成员

| 成员 | 说明 |
|------|------|
| `ctx.cwd` | 当前工作目录（`pathlib.Path`） |
| `ctx.env_get(name, default)` | 读取环境变量（Windows 大小写不敏感） |
| `ctx.env_set(name, value)` | 写入环境变量；修改 PATH 自动刷新命令解析器 |
| `ctx.env_unset(name)` | 删除环境变量 |
| `ctx.which(command)` | 在系统 PATH 中查找命令，返回路径或 `None` |
| `ctx.run(command, args=None, stdin=None)` | 调用 KShell 命令 / 系统命令并返回执行结果 |
| `ctx.warn(message)` | 记录插件警告（进入 `plugin list` 提示与 `plugin doctor`） |
| `ctx.unregister_command(name)` | 移除本插件运行期注册的命令 |
| `ctx.reset(key=None)` | 重置插件配置（全部或单个键）为默认值 |
| `ctx.process` | 进程管理器对象 |

原有成员保持不变：`name` / `version` / `dir` / `plugin` / `get` / `set` / `config` / `fs` / `platform` / `settings` / `theme` / `colorize` / `log` / `command_exists` / `register_command`。

---

## 六、plugin 命令

```bash
plugin                      # 列出全部插件（含警告提示）
plugin list                 # 同上
plugin info <名称>           # 详情：元数据、标签、命令、配置、覆盖、警告、辅助模块
plugin enable <名称>         # 启用并立即加载
plugin disable <名称>        # 禁用并立即卸载
plugin reload [名称]         # 重新加载（省略名称则全部）
plugin config <名称>         # 查看插件配置
plugin config <名称> k=v     # 修改配置（支持 JSON 数组 / 对象）
plugin reset <名称> [键]     # 恢复插件默认配置
plugin doctor               # 诊断插件环境与冲突（别名 check）
plugin dirs                 # 显示 6 级搜索目录及来源
plugin new <名称>            # 生成插件骨架
plugin help                 # 子命令帮助
```

---

## 七、缺陷修复

| # | 问题 | 影响 | 修复 |
|---|------|------|------|
| 1 | 环境变量快照不同步 | `set PATH=...`、`path -a` 后子进程与解析器看不到变化 | `ProcessManager.env` 直接引用 `os.environ`，写入时刷新解析器 |
| 2 | PATH 变化后索引陈旧 | 新增目录中的命令必须重启才能找到 | 解析器按 PATH 签名自动重建索引，并支持超时惰性重扫 |
| 3 | 显式路径无法执行 | `./script.sh`、`C:\Tools\tool.exe` 被当成普通命令名查找 | 新增显式路径识别与 Windows PATHEXT 扩展名补全 |
| 4 | Windows 带扩展名命令无法匹配 | `python.exe` 解析失败 | 先按带扩展名查找，未命中回退无扩展名索引 |
| 5 | `cmd` 内部命令依赖硬编码 `cmd` | 空 PATH 或环境异常时 `dir`/`ver` 失败 | 使用 `ComSpec` / `%SystemRoot%\System32\cmd.exe` 兜底 |
| 6 | `path -a` / `path -r` 不同步 | 只改展示列表，不校验目录、不写回环境、移除比较失败 | 校验存在性、规范化路径、写回 `os.environ` 并刷新，比较时忽略解析差异 |
| 7 | 插件禁用/删除后命令残留 | `plugin disable`、删除插件目录后旧命令仍在命令表 | `enable/disable` 即时 reload/unload；`load_all()` 先逐个卸载旧插件 |
| 8 | 插件覆盖内置命令后无法恢复 | 卸载插件后原内置命令丢失 | 记录被覆盖命令归属，卸载时还原并告警 |
| 9 | 插件辅助模块无法导入或残留 | 多文件插件不可用，重载后仍用旧模块 | 加载期临时注入 `sys.path`，记录并重载/清理本地模块 |
| 10 | 别名冲突破坏已有命令 | 插件别名覆盖内置命令或重复注册 | 冲突别名跳过并告警；重复命令声明在校验阶段拒绝 |
| 11 | 插件配置值无法表达数组/对象 | `plugin config x list=[1,2]` 被写成字符串 | `_coerce` 识别 JSON 数组 / 对象 |
| 12 | 中文插件列表错位 | `plugin list` 表头与内容列不齐 | 按 `unicodedata.east_asian_width` 计算显示宽度对齐 |

---

## 八、命令与配置

### 8.1 命令数量

| 类别 | 2.1 | 2.2 |
|------|-----|-----|
| 核心内置 | 36 | 36 |
| 扩展命令 | 32 | 32 |
| 插件管理 | 1（`plugin`） | 1（`plugin`，新增 `reset` / `doctor` 等子命令） |
| **合计** | **69** | **69** |

### 8.2 配置项

无新增配置段。`plugins` 段结构保持不变：

```json
{
  "plugins": {
    "enabled": {},
    "config": {},
    "dirs": []
  }
}
```

v2.2 新增的是**运行时**搜索来源：环境变量 `KSHELL_PLUGIN_PATH`（可多个目录，用系统路径分隔符分隔）。

---

## 九、架构变化

### 9.1 模块变化

```text
syscmd.py           重写系统命令解析
  · 实时读取 os.environ，PATH 签名检测与惰性重建索引
  · 显式路径解析（相对 / 绝对 / PATHEXT 补全）
  · Windows 带扩展名命令回退
  · 相对 PATH 目录按当前工作目录解析

process.py          进程与环境管理
  · env 实时引用 os.environ
  · ComSpec 解析（Windows cmd 内部命令）
  · PATH 变更自动刷新解析器
  · run_system 区分 127 与执行失败

pluginmgr.py        插件系统增强
  · diagnose() / reset_plugin_config()
  · 命令归属与覆盖还原
  · 多文件插件加载 / 重载 / 清理
  · ctx 新增环境、命令、警告、重置等 API
  · manifest tags、KSHELL_PLUGIN_PATH、隐藏目录跳过

commands_plugin.py  plugin 命令组
  · 新增 reset / doctor（别名 check）
  · enable/disable 即时生效
  · 显示宽度对齐、警告与覆盖信息展示、JSON 配置值
```

### 9.2 命令派发顺序（未变）

```text
command 强制系统命令 → 内置命令（含插件命令）→ 系统 PATH 命令
```

---

## 十、从 2.1 升级

### 10.1 兼容性

- ✅ **配置兼容** — 2.1 的 `kshell_config.json` 直接可用。
- ✅ **命令兼容** — 2.1 的命令语法与行为不变。
- ✅ **脚本兼容** — `.ksh` 脚本无需修改。
- ✅ **插件兼容** — 现有 `plugin.json` / `plugin.py` 无需改动即可加载；`kshell: >=2.1.0` 的插件继续可用。

### 10.2 行为变更

| 变更 | 说明 |
|------|------|
| `plugin enable/disable` 即时生效 | 不再需要手动执行 `plugin reload`；脚本中连续 `enable` 后可直接调用命令 |
| PATH 变更即时生效 | `set PATH` / `path -a` 后立即反映到命令解析与子进程 |
| 插件命令覆盖会还原 | 禁用 / 卸载插件时，被覆盖的内置或其它插件命令自动恢复 |
| 插件冲突/警告会可见 | `plugin list` 会提示存在警告，启动时打印插件警告汇总 |

### 10.3 升级步骤

**Windows**

```bat
:: 备份配置
copy kshell_config.json kshell_config.json.bak

:: 用新的 exe 替换（需按 packaging 脚本重新构建 2.2.0 产物）
kshell_windows_x64_v2.2.exe
```

**验证**

```bash
kshell            # 横幅应显示 KShell v2.2
plugin list       # 应列出 3 个官方示例插件
plugin doctor     # 应输出「插件诊断：正常」
path -s git       # 应能搜到系统命令
git --version     # 系统 PATH 命令应可直接执行
```

---

## 十一、安装方式

### Windows

```bat
kshell_windows_x64_v2.2.exe             :: 交互模式
kshell_windows_x64_v2.2.exe script.ksh  :: 脚本模式
```

重新构建：

```bat
packaging\build_windows.bat
```

> 打包会把 `plugins/` 与 `PLUGIN_DEV.md` 一并内嵌。用户插件放在 **exe 同级 `plugins/` 目录** 或 `KSHELL_PLUGIN_PATH` 指定的目录。

### Linux

```bash
# APT 仓库
echo "deb [trusted=yes] http://39.96.82.163/apt stable main" | sudo tee /etc/apt/sources.list.d/kshell.list
sudo apt update && sudo apt install -y kshell

# 或源码
git clone https://github.com/Qin-collab/KShell.git
cd KShell && python3 kshell.py
```

自行构建安装包：`pip3 install pyinstaller && bash packaging/build_linux.sh`（默认版本 2.2.0）。

---

## 十二、测试与验证

| 测试套件 | 覆盖范围 | 结果 |
|---------|---------|------|
| `test_v22_path.py` | **新增**：`env is os.environ`、set/unset 实时同步、`set PATH` 立即生效、直接修改 `os.environ` 自动重扫、绝对/相对显式路径、Windows 带扩展名命令、`path -a` 校验与同步、`path -r`、ComSpec 兜底 | **26 项通过 / 0 失败** |
| `test_v22_plugins.py` | **新增**：版本 2.2.0、官方插件加载无警告、`plugin disable/enable` 即时生效、全量 reload 清理、ctx 新 API、多文件插件导入与清理、命令覆盖 / 别名冲突 / 卸载还原、重复命令拒绝、`plugin doctor`、JSON 配置值、`plugin reset`、`KSHELL_PLUGIN_PATH` | **60 项通过 / 0 失败** |
| `test_v21_plugins.py` | 插件加载、manifest 校验、命令执行、配置、启停、热重载、异常隔离、脚手架、自定义目录、统计 | **92 项通过 / 0 失败** |
| `test_v2_syscmd.py` | PATH 解析、选项透传、优先级派发、`command` 绕过、`path`、`calc` | **27 项通过 / 0 失败** |
| `test.py` | 平台抽象、文件系统、命令解析、内置命令 | 通过 |
| `test_extra.py` | 扩展命令 | 通过 |
| `test_v2_terminal.ksh` | v2.0 端到端脚本 | 通过（exit 0） |
| `test_v21_terminal.ksh` | 插件端到端脚本（含生成 / 加载 / 执行 / 配置 / 卸载） | 通过（exit 0） |
| Windows exe（`dist/kshell_windows_x64_v2.2.exe`） | PyInstaller 6.15.0 构建，内嵌 `plugins/`（hello / pwgen / sysinfo）与 `PLUGIN_DEV.md` | 构建成功 |
| Authenticode 签名 | SignerSign SHA-256 + DigiCert RFC3161 时间戳；`WinVerifyTrust` 返回 `0x00000000`；证书 `CN=KShell, O=Qin-collab, OU=KShell Project, C=CN` | 通过 |

**Windows 发布产物**

| 文件 | 大小 | SHA-256 |
|------|------|---------|
| `dist/kshell_windows_x64_v2.2.exe` | 9,750,784 字节 | `62a23d1839ceea4a891f65455273d73ca281d29c529b9c21d4b67555e8c9ff2d` |
| `dist/kshell.exe` | 9,750,784 字节 | `95782accb4738329c82b520d0af9b6378100c87473566e1e4d1cde7b66fc37b2` |

> 签名后已通过 `WinVerifyTrust` 校验，签名中包含 DigiCert 时间戳证书链。

---

## 十三、已知限制

1. **插件无沙箱** — 插件是普通 Python 代码，拥有与 KShell 相同的权限。只运行可信插件。
2. **插件异常隔离有边界** — 异常会被捕获，但死循环、`sys.exit()`、超大内存分配仍会影响 Shell。
3. **插件命令可覆盖内置命令** — 同名时插件优先（卸载时会还原）；建议避免与内置命令重名。
4. **打包后插件依赖受限于预置标准库** — exe 已内嵌 `PLUGIN_STDLIB_HINTS` 中的常用标准库；第三方库需自行重新打包或源码运行。
5. **多文件插件仅清理插件目录内的辅助模块** — 不重载插件使用的第三方库。
6. **显式路径需用户具有执行权限** — Linux / macOS 下脚本需可执行位；Windows 下按 PATHEXT 补全扩展名。
7. **`KSHELL_PLUGIN_PATH` 与 `plugins.dirs` 仅扫描一层子目录**（每个子目录一个插件），不递归嵌套。
8. **网站后台插件注册表与本地插件目录无关联** — 注册表是社区目录，不会自动安装插件。

---

## 附录：2.2.0 变更文件清单

**新增**

| 文件 | 说明 |
|------|------|
| `RELEASE_2.2.0.md` | 本文档 |
| `test_v22_path.py` | PATH / 环境变量修复测试（26 项） |
| `test_v22_plugins.py` | 插件增强测试（60 项） |
| `tools/sign-windows.py` | ctypes 版 Authenticode 签名/校验脚本（无 PowerShell 环境可用） |

**修改**

| 文件 | 主要变更 |
|------|---------|
| `syscmd.py` | 实时环境、自动重建索引、显式路径、PATHEXT、相对 PATH、惰性重扫 |
| `process.py` | `env` 实时引用、ComSpec、PATH 变更刷新解析器、127 区分 |
| `builtin.py` | `set`/`unset` 走进程管理器；帮助文本更新为 v2.2 |
| `commands_extra.py` | `path -a/-r` 校验、规范化、同步环境；帮助文本更新 |
| `pluginmgr.py` | 诊断、重置配置、多文件插件、覆盖还原、别名冲突、tags、ctx API、环境变量目录 |
| `commands_plugin.py` | `reset` / `doctor`、即时启停、显示宽度对齐、JSON 配置、警告与覆盖展示 |
| `terminal.py` | 启动打印插件警告汇总；版本语义更新 |
| `version.py` | 版本号 2.2.0（Plugin Pro） |
| `README.md` / `PLUGIN_DEV.md` / `STRUCTURE.md` / `QUICKSTART.md` | v2.2 特性、开发指南、模块结构与快速上手同步 |
| `HTML/config.js` / `public/app.js` | 回退版本 2.2.0；演示与站点统计同步 |
| `HTML/public/index.html` | 特性、命令参考、安装示例、测试命令与版本文档链接更新 |
| `HTML/public/community.html` | 插件文档补充多文件、诊断、ctx 新 API、搜索目录与 checklist |
| `HTML/data/settings.json` / `HTML/lib/site.js` / `HTML/data/plugins.json` | 站点描述、公告文案与注册表时间更新 |
| `HTML/admin/index.html` / `HTML/admin/app.js` | 版本要求占位符与公告示例更新 |
| `HTML/package.json` / `HTML/README.md` | 站点版本 2.2.0 与文档同步 |
| `kshell.spec` | 插件系统注释与模块清单更新 |
| `packaging/build_linux.sh` / `build_src.sh` / `README.md` | 默认打包版本 2.2.0 |
| `signing/README.md` / `tools/backup.ps1` | 示例文件名与备份版本号 2.2.0 |

---

**KShell 2.2.0** — 系统命令真正可用，插件开发更顺手。
