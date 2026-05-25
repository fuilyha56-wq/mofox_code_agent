# MoFox Code Agent

Neo-MoFox 多模态代码执行与计算机自主操控智能体。

## 版本

```text
0.7.0
```

## 功能概览

本插件为 Neo-MoFox 提供**文件操作**与**电脑操控**两大能力，可通过 QQ 指令直接调用，也可由主 actor 自动委托执行。

### 文件操作

- 浏览、读取、创建、修改、重命名、删除白名单目录内的文件
- 压缩文件夹为 zip 并发送到 QQ 聊天
- 支持大文件限制、删除扩展名白名单等安全策略

### 浏览器自动化

- 使用 Playwright 打开和控制独立浏览器会话
- 通过页面快照生成 `ref`，按元素引用点击/输入，而不是依赖截图坐标
- 支持打开 URL、页面元素快照、点击、输入、按键、截图和关闭浏览器
- 网页任务优先使用浏览器自动化，速度和准确度都高于桌面视觉坐标点击

### 桌面操控 (Computer Use)

- 优先通过系统打开方式启动应用、文件、文件夹或 URL
- 保留截图、鼠标、键盘工具作为兜底能力
- 不再推荐优先使用“截图识图 + 坐标点击”的方式操作网页或常规桌面任务

> 桌面视觉控制依赖主模型视觉能力，适合作为兜底，不适合作为高频精确操作方案。
## 使用方式

### 1. 命令式

直接在 QQ 中发送 `/code` 指令：

```text
/code help                          查看帮助
/code roots                         查看允许访问的根目录
/code model                         查看当前模型
/code ls <path>                     列出目录内容
/code read <path>                   读取文件
/code write <path> <content>        写入文件
/code append <path> <content>       追加文件
/code send <path>                   发送文件到聊天
/code zip <source_dir> <output_zip> 压缩文件夹
/code delete <path>                 删除文件
/code screenshot [output_path]      截取桌面
```

### 2. Agent 委托

插件注册了 Agent 组件 `mofox_code_agent:agent:mofox_code`，主 actor 会在用户提出文件/代码/电脑操作需求时自动调用。

Agent 使用私有工具完成任务，通过 `finish_task` 把结果交回主 actor。

用户只需自然语言描述需求即可，例如：

```text
帮我把桌面上的 project 文件夹压缩成 project.zip 发给我
打开网易云音乐
截个图看看现在屏幕是什么
帮我看一下项目根目录下有哪些文件
```

## 私有工具列表

| 工具 | 说明 |
|------|------|
| `get_allowed_roots` | 查看允许访问的根目录 |
| `list_directory` | 列出目录内容 |
| `read_file` | 读取文本文件 |
| `write_file` | 写入或覆盖文本文件 |
| `append_file` | 追加文本文件 |
| `rename_path` | 重命名文件或文件夹（仅同目录内） |
| `zip_folder` | 压缩文件夹为 zip |
| `send_file` | 发送文件到当前 QQ 聊天 |
| `delete_path` | 删除文件（默认仅允许 .zip） |
| `search_files` | 在白名单目录内按 glob 模式搜索文件 |
| `grep_text` | 在白名单目录内搜索文本关键字 |
| `run_command` | 在白名单目录内执行安全白名单命令 |
| `diagnose_environment` | 检查 workspace、依赖、Playwright 等环境状态 |
| `browser_open` | 打开 Playwright 浏览器并访问 URL |
| `browser_snapshot` | 获取当前网页可交互元素列表并生成 ref |
| `browser_click` | 按 ref 点击网页元素 |
| `browser_type` | 按 ref 向网页输入元素写入文字 |
| `browser_press` | 向浏览器页面发送按键 |
| `browser_tabs` | 列出浏览器标签页 |
| `browser_switch_tab` | 切换当前浏览器标签页 |
| `browser_wait` | 等待页面加载、指定文本或固定时间 |
| `browser_screenshot` | 截取当前浏览器页面 |
| `browser_close` | 关闭浏览器会话 |
| `screenshot_desktop` | 截取桌面并保存为 png |
| `screenshot_and_look` | 截图并自动将图片交给主模型识图 |
| `mouse_click` | 按坐标点击鼠标（左/右/中键，单击/双击） |
| `mouse_move` | 移动鼠标到指定坐标 |
| `mouse_drag` | 拖拽鼠标 |
| `mouse_scroll` | 滚动鼠标滚轮 |
| `keyboard_type` | 输入文字（中文自动剪贴板粘贴） |
| `keyboard_press` | 按键或组合键（如 ctrl+c、alt+f4） |
| `open_application` | 打开应用、文件、文件夹或 URL |
| `finish_task` | 结束任务并返回结果 |

## 路径自动适配

插件**开箱即用**，所有路径均自动推断，无需手动配置：

| 配置项 | 为空时的默认值 |
|--------|---------------|
| `project_root` | 插件所在目录向上两级（即 Neo-MoFox 项目根目录） |
| `desktop_dir` | 当前系统用户的 `~/Desktop` |
| `workspace_dir` | `{project_root}/data/workspace` |
| `allowed_roots` | 自动包含 `project_root`、`desktop_dir`、`workspace_dir` |

插件加载时会自动创建 `workspace_dir` 及其 `screenshots/` 子目录，并将 `workspace_dir` 追加到 `allowed_roots`。

如需覆盖，在配置文件中填入对应值即可。

## 配置说明

```toml
[plugin]
enabled = true

[permission]
master_user_ids = []           # 允许使用的 master QQ 号列表；为空时仅 master 账号可用
allow_private_chat = true      # 是否允许私聊使用
allow_group_chat = true        # 是否允许群聊使用
allowed_group_ids = []         # 允许使用的群号列表；为空表示不限制群号
deny_non_master_silently = false  # 非 master 是否静默拒绝

[workspace]
project_root = ""              # Neo-MoFox 项目根目录；为空时自动推断
desktop_dir = ""               # 用户桌面目录；为空时自动推断
workspace_dir = ""             # 工作区目录；为空时自动推断
allowed_roots = []             # 允许访问的根目录列表；为空时自动填充
max_read_bytes = 20000         # 单次读取最大字节数
max_write_bytes = 50000        # 单次写入最大字节数
max_send_file_bytes = 10485760 # 单次发送文件最大字节数（10MB）
send_path_mode = "wsl"         # 发送文件路径模式：windows 或 wsl
allowed_commands = ["git", "python", "pip", "npm", "pnpm", "node", "pytest"] # run_command 命令白名单
max_command_seconds = 60      # run_command 最大执行秒数
max_command_output_bytes = 20000 # run_command 最大输出字节数
max_zip_bytes = 104857600      # 单次压缩源文件总大小上限（100MB）
allow_create_file = true       # 是否允许创建新文件
allow_overwrite_file = true    # 是否允许覆盖已有文件
allow_delete_file = true       # 是否允许删除文件
allow_delete_directory = false # 是否允许删除目录
deletable_extensions = [".zip"] # 允许删除的文件扩展名

[browser]
enabled = true                 # 是否启用 Playwright 浏览器自动化
headless = false               # 是否使用无头浏览器
browser_profile_dir = ""       # 浏览器用户数据目录；为空时使用 workspace/browser_profile
default_timeout_ms = 10000     # 浏览器操作默认超时（毫秒）

[model]
model_name = ""                # 插件执行模型；为空时继承主程序 actor
temperature = 0.2              # 模型温度（仅 model_name 非空时生效）
max_tokens = 8192              # 最大输出 token（仅 model_name 非空时生效）
```

## WSL 文件发送

如果 NapCat 运行在 WSL 中，保持 `send_path_mode = "wsl"`，插件会自动将 Windows 路径转换为 WSL 路径：

```text
C:/Users/&lt;you&gt;/Desktop/file.zip -> /mnt/c/Users/&lt;you&gt;/Desktop/file.zip
```

如果 NapCat 运行在 Windows 本地，设置为 `"windows"`。

## 浏览器自动化说明

浏览器自动化基于 Playwright，适合网页任务，例如搜索、点击按钮、填写表单、提交内容等。

推荐流程：

```text
browser_open 打开 URL
  -> browser_snapshot 获取页面元素 ref
  -> browser_click / browser_type / browser_press 操作 ref
```

注意事项：

- 首次使用前必须执行 `python -m playwright install chromium` 安装浏览器运行时。
- 浏览器自动化主要适用于网页，不适合控制普通桌面软件。
- `browser_snapshot` 依赖网页 DOM/可访问性信息；canvas、游戏、远程桌面、复杂自绘页面可能无法获取可点击元素。
- 如果页面元素无法通过 ref 操作，可临时使用 `browser_screenshot` 或桌面截图工具辅助判断。

## 桌面控制策略

桌面控制现在以“系统打开”为主，而不是优先使用视觉坐标点击：

- 打开应用、文件、文件夹、URL：优先使用 `open_application`。
- 网页操作：优先使用 `browser_*` 工具。
- 鼠标坐标点击、桌面截图识图：仅作为兜底能力。
- 对需要高精度点击的网页任务，不建议使用 `mouse_click`，应使用 `browser_click(ref=...)`。
## 截图识图机制

桌面截图工具 `screenshot_and_look` 截图后，图片会自动注入到主模型的下一轮请求中，由主模型直接识图分析，无需单独配置视觉模型。

流程：

```text
Agent 调用 screenshot_and_look
  -> 截图保存到 workspace/screenshots/
  -> 截图路径标记返回
  -> Agent 将图片注入 LLM 上下文
  -> 主模型看到截图并继续操作
```

> 要求：主模型必须支持多模态输入（图片），否则截图无法被理解。

## 安全边界

- 不执行任意 shell 命令
- 所有文件操作仅限 `allowed_roots` 白名单内
- `rename_path` 只允许同目录内改名，不允许跨目录移动
- `delete_path` 默认只允许删除 `.zip` 文件
- `allow_delete_directory = false` 时禁止删除文件夹
- `send_file` 只发送真实存在且位于白名单内的文件
- Computer Use 禁止执行关机、格式化、批量删除等高风险操作

## 依赖

- `pyautogui` — 鼠标键盘控制
- `pyperclip` — 剪贴板操作（中文输入）
- `Pillow` (PIL) — 截图（ImageGrab）
- `playwright` — 浏览器自动化
- `mss` — 备用截图方案（ImageGrab 不可用时）

```bash
pip install pyautogui pyperclip Pillow mss playwright
python -m playwright install chromium
```

## 安装

将 `mofox_code_agent` 文件夹放入 Neo-MoFox 的 `plugins/` 目录，启动 Neo-MoFox 即可自动加载。

```text
Neo-MoFox/
  plugins/
    mofox_code_agent/
      __init__.py
      plugin.py
      config.py
      command.py
      agent/
        __init__.py
        mofox_code_agent.py
      tools/
        __init__.py
        file_tools.py
        browser_tools.py
        command_tools.py
        computer_use_tools.py
        diagnose_tools.py
        search_tools.py
```

## 示例

**文件操作：**

```text
帮我把桌面上的 project 文件夹压缩成 project.zip，发给我，然后删除这个 zip
```

```text
/code zip C:/Users/&lt;you&gt;/Desktop/project C:/Users/&lt;you&gt;/Desktop/project.zip
/code send C:/Users/&lt;you&gt;/Desktop/project.zip
/code delete C:/Users/&lt;you&gt;/Desktop/project.zip
```

```text
帮我打开 GitHub 并搜索 Neo-MoFox
```

```text
截个图看看现在屏幕上有什么
```

```text
帮我在浏览器地址栏输入 https://github.com
```
