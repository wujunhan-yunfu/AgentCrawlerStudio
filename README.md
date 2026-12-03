<div align="center">

[简体中文](./README.md) | [English](./README.en.md)

# 🖥️ AgentCrawlerStudio

**Xvfb 虚拟显示器 + 有头 Chrome 真实窗口 + Pillow 抓屏，通过 WebSocket 推流的浏览器远程控制台**

无 ffmpeg 依赖 · 亚 20ms 端到端延迟 · 实时画面可直接鼠标/键盘远程操控 · 内置 Playwright / Pyright LSP / 源码版本管理 / 爬虫 Agent

![Python](https://img.shields.io/badge/Python-3.12%2B-blue)
![FastAPI](https://img.shields.io/badge/FastAPI-0.150%2B-009688)
![React](https://img.shields.io/badge/React-18-61DAFB)
![WebSocket](https://img.shields.io/badge/Transport-WebSocket-purple)
![No ffmpeg](https://img.shields.io/badge/No%20dependency-ffmpeg-red)
![Tests](https://img.shields.io/badge/Tests-~830%20passing-brightgreen)

</div>

---

一个把 **真实浏览器窗口**（含标签栏 / 地址栏）以**毫秒级延迟**实时推送到网页的控制台项目：

- Xvfb 虚拟显示器上运行**有头 Chrome**，Pillow 直接抓取屏幕并 JPEG 编码，经 WebSocket 推流——**全程不依赖 ffmpeg**。
- 放大悬浮实时画面即可**直接以鼠标 / 滚轮 / 键盘远程操控**这台真实浏览器（支持中文输入），无需编写任何代码。
- 内置 **Playwright 代码编辑器**（Monaco + Pyright LSP），可直接写脚本控制浏览器，执行过程 **stdout 流式回显**、可随时**停止执行**。
- 内置 **DevTools 风格面板**（Console / Elements / Network / Application）。
- 内置 **源码版本管理**：编辑器代码按 `crawler_id` 提交 / 历史 / 检出（MongoDB 持久化），未提交草稿自动三方合并。
- 内置 **爬虫 Agent**（LangChain + DeepAgents），会话式多轮对话，自动编写并交付爬虫脚本；支持截图视觉判断与**人机验证自动处理**。
- 支持 **`dev` / `login` / `run` 三种运行模式**：开发容器、只跑登录并保存凭据、以及无界面的定时/一次性执行 + webhook 回调，可直接被 K8s / 调度平台复用。

## 📑 目录

- [✨ 特性](#-特性)
- [🖼️ 界面预览](#️-界面预览)
- [🏗️ 架构](#️-架构)
- [⚡ 毫秒级延迟](#-毫秒级延迟)
- [🚀 快速开始](#-快速开始)
  - [环境要求](#环境要求)
  - [安装与启动](#安装与启动)
  - [前端开发模式](#前端开发模式)
  - [界面功能一览](#界面功能一览)
- [⚙️ 配置参数](#️-配置参数)
- [🧭 运行模式（dev / login / run）](#-运行模式dev--login--run)
- [🔌 HTTP/WS 接口](#-httpws-接口)
- [📖 使用指南](#-使用指南)
  - [Playwright 代码控制](#playwright-代码控制)
  - [爬虫编码器内置函数](#爬虫编码器内置函数)
  - [登录凭据复用](#登录凭据复用)
  - [人机验证自动处理](#人机验证自动处理)
  - [浏览器远程控制](#浏览器远程控制)
  - [源码版本管理](#源码版本管理)
  - [导出脚本（独立运行包）](#导出脚本独立运行包)
  - [爬虫 Agent](#爬虫-agent)
- [🧪 测试](#-测试)
- [❓ 常见问题](#-常见问题)
- [🤝 参与贡献](#-参与贡献)
- [📄 License](#-license)

## ✨ 特性

| 能力 | 说明 |
|------|------|
| **毫秒级实时画面** | 30fps 连续抓屏 + WebSocket 推送最新帧，静态页末帧延迟稳定在 ~20ms |
| **画面远程操控** | 放大悬浮画面后，鼠标 / 滚轮 / 键盘 / 中文输入直接驱动真实浏览器（CDP Input 注入），无需写代码 |
| **单窗口独占连接** | 实时画面**同一时刻仅允许一个窗口**连接观看与操控；第二个窗口连入会弹窗"接管 / 取消" |
| **无 ffmpeg 依赖** | Pillow `ImageGrab` 直读 X11 屏幕，JPEG 编码单帧 ~25ms，全异步不阻塞 |
| **真实浏览器窗口** | 有头 Chrome（含地址栏 / 标签栏）渲染在画面上；导航 / 远程操控 / DevTools 共用**同一常驻窗口**，执行代码时自动重启**全新浏览器**（全新临时配置目录） |
| **Playwright 控制台** | Monaco 编辑器 + 输出栏"执行代码"（或 `Ctrl+Enter`）运行，预置 `page` / `context` / `browser`；stdout **SSE 流式回显**（带时间戳 + 闪烁光标），执行中可一键**停止执行** |
| **Pyright LSP** | 内联类型推断 / 补全 / 悬停 / 定义跳转 / 诊断，等价 Pylance 精度 |
| **DevTools 面板** | Console / Elements / Network / Application 四个面板贴近 Chrome DevTools |
| **代码辅助** | black 格式化、isort 整理导入、auto-import 快速修复、inlay hints |
| **源码版本管理** | 编辑器代码按 `crawler_id` 提交 / 历史 / 检出（MongoDB 持久化提交），未提交草稿存于浏览器 localStorage，刷新时与远端变更自动三方合并 |
| **导出脚本** | 编辑器代码一键导出为可直接 `uv` 运行的独立工程 zip（pyproject.toml + README + main.py + runtime），不依赖 Xvfb，支持立即运行 / cron 定时运行与 cron 校验，可选无头 / 有头默认模式 |
| **爬虫 Agent** | 会话式多轮对话，自动规划 → 调试 → 写回脚本，支持交互式登录、截图视觉判断与过程叙述 |
| **登录凭据复用** | ticket 按 host + crawler_id 存 MongoDB，登录一次自动复用 |
| **三种运行模式** | `dev` 完整 IDE；`login` 只自动执行 Mongo HEAD 代码到「登录成功并保存凭据」；`run` 不启动 Web 服务，一次性 / cron 定时执行并回调 webhook |
| **人机验证自动处理** | 滑块（含缺口）/ 「我是真人」勾选框 / 图片点选：开发期用 `detect_verification` / `solve_verification` 判型求解，产物脚本用 `verify_check` 运行期自动过验（不弹窗、限次未过即结束运行） |
| **视觉判断** | Agent 工具 `browser_screenshot` 截取当前页面并作为图片交给多模态主模型直接查看，DOM/文本无法判断时用「眼睛」确认 |
| **主题与界面语言** | 浅色 / 深色 / 跟随系统主题，中文 / English 界面一键切换 |
| **结果下载** | 输出栏「已保存内容」支持直接下载本次运行保存的 HTML / JSON / CSV / 图片等产物 |

## 🖼️ 界面预览

> 页面为 VSCode 风格布局：左侧活动栏 → 侧边面板 / Monaco 代码编辑器 → 底部输出栏（输出 / 问题 / 浏览器控制台）/ 底部状态栏（Xvfb / Chrome / 抓屏帧率 / 末帧延迟），右上角悬浮真实 Chrome 实时画面（点击放大后可直接操控）。

![主界面](docs/mainpage.png)

## 🏗️ 架构

```
+-----------+    X11    +----------------+               +--------------+
|   Xvfb    |<----------| Chrome(有头)    |  <---CDP----  |  Playwright  |
| :99 虚拟屏 |           | 真实窗口含顶栏  |  (ws 9222)     |  (代码执行)   |
+-----+-----+           +----------------+               +--------------+
      ^ Pillow ImageGrab (XGetImage 直读)   ^
      |                                    | CDP Input 注入
      |                                    | (鼠标/滚轮/键盘/触控/文本)
      v JPEG 编码 (Pillow, ~25ms/帧)        |
+------------------------------------+     |
| FastAPI (全异步)                    |     |
|  /ws/live  实时画面(仅最新帧,单窗口) | <---+
|  /ws/input 远程操控双向通道          |
+------------------------------------+
```

- **Xvfb**：虚拟显示器 `:99`（1280x800x24），供有头 Chrome 渲染。
- **Chrome**：有头模式运行，**真实浏览器窗口（含标签栏 / 地址栏）**显示在画面上，无 URL 参数、落在默认空白页。导航 / 远程操控 / 实时画面 / DevTools 面板共用**同一个常驻浏览器**（全新临时 `--user-data-dir` 配置，非无痕模式——无痕下 CDP 的 Cookie API 会失效）；每次 `POST /run` 执行代码时自动重启**全新浏览器**（重新分配临时配置目录与 CDP 端口），`--remote-debugging-port` 暴露 CDP 供 Playwright 与各通道控制，不残留历史记录 / Cookie。
- **抓屏**：Pillow `ImageGrab` 直接读虚拟屏 → JPEG 编码，**不经过 ffmpeg**；抓屏跑在后端 asyncio 后台任务中，单帧抓取 / 编码放入默认执行器（`asyncio.to_thread`），事件循环始终空闲。
- **FastAPI**：全异步（async/await）实现，**无线程**——所有接口与 WebSocket 均不阻塞事件循环；独立 asyncio 抓屏任务按 30fps 连续抓屏编码，WebSocket 只推送最新帧。实时画面 `/ws/live` 为**单窗口独占**：同一时刻仅一个连接，新窗口连入先收到 `conflict`，由客户端决定取消或 `kick` 接管原连接（同页刷新静默接管）。按 `--mode` 只挂载对应路由：`dev` 全部；`login` 仅控制台 + 实时画面/DevTools 流 + 模式/登录状态；`run` 不构建 Web 应用，直接进入 CLI 执行器。所有 Web 模式都提供 `GET /healthz` 就绪探针。
- **远程操控**：实时画面放大后是一层覆盖物，把鼠标 / 滚轮 / 键盘 / 中文输入事件通过 `/ws/input` 送到后端，后端用 **CDP Input 域**注入到常驻浏览器（坐标自动换算去掉浏览器顶栏偏移）。
- **全异步依赖**：浏览器控制走 **Playwright async API**，网络请求走 `httpx` async client，MongoDB 走 **motor** 异步驱动，LSP 桥接走 `asyncio.create_subprocess_exec` + 异步 stdio。
- **代码执行**：`POST /run` 以 **SSE 流式**回传（`start → stdout… → done`，空闲时 `heartbeat`），脚本中的 `print` 实时逐行推送到页面，客户端可随时中止请求实现**停止执行**；脚本在 worker 线程 + 独立事件循环中运行，不阻塞事件循环。
- **爬虫与后处理**：后端内置 `httpx`、`BeautifulSoup` / `lxml`，代码编辑器可直接在脚本中 `import` 使用；基于 **pyright** 的类型分析以 `.venv/bin/python` 为解释器，基于 venv 中实际安装的包提供补全 / 签名提示 / 悬停文档（同时保留 `frontend/src/libApi.json` 作为变量语义高亮的类库索引）。除第三方库外，还覆盖 `os` / `os.path` / `sys` / `re` / `json` / `time` / `datetime` / `math` / `random` / `pathlib` / `html` / `hashlib` / `base64` / `csv` / `collections` / `itertools` / `functools` / `subprocess` / `glob` / `shutil` / `string` / `urllib.parse` / `urllib.request` 等常用标准库。
- **持久化**：MongoDB 存放会话 / 消息 / 检查点（爬虫 Agent）、登录凭据 ticket（`login_tickets`）、代码提交快照（`code_commits` / `code_repos`），均按 `crawler_id` 隔离；编辑器未提交内容（源码管理草稿）由浏览器 `localStorage` 保存。

### ⚡ 毫秒级延迟

- 连续抓屏（30fps）保证画面恒新，**静态页面"末帧延迟"也稳定在 ~20ms**，不会越滚越大。
- WebSocket 推送最新帧、慢客户端自动丢旧帧，无缓冲积压。
- 实测（1280x800）：约 **30fps，端到端延迟 p50 ≈ 16ms，p90 ≈ 21ms**。

## 🚀 快速开始

### 环境要求

| 依赖 | 说明 |
|------|------|
| `uv` | Python 包管理器 |
| `Xvfb`、`chromium` / `google-chrome` | 系统工具 |
| 中文字体 | 网页中文显示为方框时需安装 |

```bash
# Debian/Ubuntu
apt install xvfb chromium fonts-noto-cjk
# Fedora/Rocky
dnf install xorg-x11-server-Xvfb chromium google-noto-sans-cjk-ttc-fonts
```

### 安装与启动

```bash
# 1. 安装后端依赖 (Python 3.12+)
uv sync

# 2. 构建前端 (首次或改前端后执行; 同时重新生成代码补全索引)
./build.sh

# 3. 启动 (后台运行, 日志 .app.log)
./run.sh
# 或前台运行:
uv run python -m backend.main

# 停止
./stop.sh
```

启动后访问：**http://\<主机IP\>:8080**

> 所有 API/WS 接口均挂在可配置前缀下，默认 **`/api/v1`**（如 `/api/v1/status`、`/api/v1/ws/live`），仅网页控制台 `GET /` 例外。API/WS 前缀通过 `--api-prefix` 或环境变量 `API_PREFIX` 修改，前端页面会从后端注入的 `acs-api-prefix` meta 自动读取该前缀发起请求（无需重新构建）。网页控制台入口与静态资源的前缀通过 `--web-prefix` 或环境变量 `WEB_PREFIX` 修改（默认 `/`，子路径部署时设为如 `/studio`）：此时网页、静态资源、API 与 WS 一起挂在 `/studio` 下（如 `/studio/api/v1/status`、`/studio/api/v1/ws/live`），前端会自动带上该前缀（meta 中的前缀已包含 `web_prefix`），可同时适配「反向代理保留/剥离子路径」两种方式；裸 `/api/v1` 仍保留可用（兼容旧脚本/探针）。

> 以上命令默认以 `dev` 模式启动完整 IDE；`login` / `run` 模式（自动登录、定时/一次性执行 + webhook）见[运行模式](#-运行模式dev--login--run)。

### 前端开发模式

前端为 React + Vite，代码编辑器基于 monaco-editor/react + monaco-languageclient，通过 WebSocket 桥接后端启动的 **pyright 语言服务器**，构建产物输出到 `static/`。

```bash
cd frontend && npm run dev    # 热更新, 自动代理后端 8080, 打开 http://127.0.0.1:5173
```

后端代码位于 `backend/`，按层拆分：

```
backend/
├── main.py          # 入口: FastAPI 应用工厂 + 生命周期
├── config.py        # 配置层: Config / 命令行参数 / 工具函数
├── schemas.py       # Schema 层: 接口输入输出约束(Pydantic 模型)
├── services/        # 服务层: 抓屏、Xvfb/Chrome 链路、Playwright 控制、远程操控、LSP 桥接
│   ├── capture.py   #   Subscriber / ScreenCapture 抓屏 asyncio 任务
│   ├── browser.py   #   BrowserStream 子进程与浏览器控制(异步 Playwright)
│   ├── cdp.py       #   CDPManager: 通用 CDP 会话/频道/事件分发
│   ├── input.py     #   InputInjector: 远程操控(鼠标/滚轮/键盘/触控/文本 经 CDP Input 注入)
│   ├── console.py   #   ConsoleChannel: DevTools Console 同步
│   ├── network.py   #   NetworkChannel: 网络请求记录与响应体
│   ├── dom.py       #   DOMChannel: DOM 树与元素盒模型(高亮)
│   ├── storage.py   #   StorageChannel: Local/Session Storage/Cookies/IndexedDB
│   ├── code_version.py # CodeStore: 编辑器代码提交快照(MongoDB, 按 crawler_id)
│   ├── lsp.py       #   LspManager / LspSession: 浏览器 WebSocket <-> pyright 子进程桥接
│   ├── crawler.py   #   代码执行环境注入的爬虫默认函数(save_page/save_content/登录凭据/verify_check 等)
│   ├── sandbox.py   #   受限沙箱 safe_builtins: 禁 open/os/pathlib/shutil/subprocess 等
│   ├── save.py      #   save_content 多格式序列化(txt/json/jsonl/csv/img)与字节截断
│   ├── cron.py      #   cron 表达式校验与下次运行时间(纯标准库, 导出包内复用同一份源码)
│   ├── exporter.py  #   导出独立运行包: 组装 uv 工程 zip(pyproject.toml/README/main/runtime/crawler)
│   ├── runmode/     #   运行模式: login_mode(自动登录到凭据保存) run_mode(once/cron 执行器)
│   │                #   runtime(独立 Playwright 运行环境) webhook/heartbeat/data_webhook(回调/心跳/数据推送)
│   └── agent/       #   爬虫 Agent: agent(create_deep_agent) runner(会话编排/事件持久化)
│                      #   core/(LLM + 虚拟文件系统) session/(store/event/model) tools/(浏览器/HTTP/
│                      #   编辑器/规划/保存/人机验证) verify/(证据采集/判型/求解) login + run_login
│                      #   (登录闸口) middleware prompts checkpointer
└── routers/         # 路由层: HTTP/WS 接口定义
    ├── console.py   #   GET /
    ├── control.py   #   /status /pages /navigate /screenshot /run(SSE) /restart /console/* /network/* /dom/* /storage/* /format /organize-imports
    ├── input.py     #   /ws/input (远程操控双向 WebSocket)
    ├── versions.py  #   /code/repo /code/commit /code/commits /code/checkout (源码版本)
    ├── export.py    #   /code/validate-cron /code/export (cron 校验 + 导出独立运行包)
    ├── runmode.py   #   /mode /login/status (运行模式信息 + login 模式状态)
    ├── lsp.py       #   /ws/lsp WebSocket + /lsp/info
    ├── stream.py    #   /ws/live + /ws/console + /ws/network + /ws/dom + /ws/storage + /live.mjpg
    └── agent.py     #   Agent 会话管理 / 多轮对话 / 问卷 / 登录 / /ws/agent / /editor/code
```

### 界面功能一览

- 页面主体为 **VSCode 风格布局**：最左侧活动栏（Activity Bar）→ 侧边面板 / **占据整个页面的代码编辑器**、**底部输出栏**、底部状态栏（Xvfb / Chrome / 抓屏帧率 / 末帧延迟）。
- **Playwright 代码编辑器**（monaco-editor）：**占据整个页面**，执行代码会自动重启全新浏览器（全新临时配置目录），支持 `Ctrl+Enter` 运行；运行期间右下角"执行代码"按钮变为 **"执行中…（悬停即"停止执行"）**，可随时中止脚本。
- **活动栏图标弹出侧边面板**（位于编辑器左侧，可拖拽右边线调整宽度；再次点击图标或点 × 关闭）：
  - **浏览器控制**：地址栏 **跳转 / 新标签打开 / 刷新** 当前常驻浏览器；
  - **状态**：Xvfb / Chrome + CDP / 抓屏运行状态、fps、已推帧数、末帧延迟、错误；
  - **打开页面**：当前浏览器打开的标签页列表；
  - **工具**：对当前页面 **截图**（PNG 预览）、**重启推流**（重启 Xvfb + Chrome + 抓屏整条链路）；
  - **爬虫 Agent**：会话式多轮对话智能体面板（详见下文）；
  - **源码管理**：代码 提交 / 历史 / 检出 面板（详见下文）。
- **主题与界面语言**：活动栏底部**齿轮菜单**可切换 **浅色 / 深色 / 跟随系统** 主题，以及 **中文 / English** 界面语言（分别记忆在本地）。
- **代码检查与编码辅助（LSP）**：编辑器内联 **pyright**（以 `.venv/bin/python` 为分析核心，等价 Pylance 的推理精度）——后端 `/api/v1/ws/lsp` 桥接 pyright 子进程，提供准确的类型推断、`对象.` 补全 / 悬停 / 签名提示、定义 / 引用跳转与静态检查；`page` / `context` / `browser` 三个注入全局由后端桩模块解析，不会误报未定义。
- **Pylance 风格编码辅助**：内置 **inlay hints（参数名提示）**，调用已知 API 时在位置实参前显示参数名，关键字实参自动跳过；语义高亮区分 **变量 / 参数** 两种 token。
- **代码快速修复（auto-import）**：当诊断报"未定义 `X`"且 `X` 命中类库索引时，编辑器小灯泡（💡）提供 "添加 import" 快速修复。
- **整理导入**：`Shift+Alt+O` 或底部输出栏的 **"整理导入"** 按钮，调用后端 isort 排序 / 分组导入语句。
- **问题栏（VSCode 风格）**：底部输出栏的 **"问题"** 标签页展示 pyright 检查结果（错误 / 警告计数、点击跳转），编辑器内同时有对应波浪线标注。
- **Python 代码美化**：`Shift+Alt+F` 或 **"格式化代码"** 按钮，调用后端 **black** 一键美化。
- **执行与输出（终端风格流式）**：输出栏 **"输出"** 标签页实时展示运行日志——每行带时间戳、未结束的半个行带闪烁光标、执行开始 / 结束用样式化标记（▶/✓/✗ + 耗时），出错时红色显示；`tqdm` 进度条在同一行原地刷新。结束后下方列出**已保存内容**（点击展开查看路径 / 内容详情，也可直接**下载**保存的文件）。输出栏高度可拖动其上边缘或左角调整。
- **交互式登录浮窗**：独立运行（输出栏执行代码）的脚本调用 `page_login` 后，页面弹出可拖动的登录卡片（二维码登录自动**放大实时画面**便于扫码，提供"已完成扫码，继续 / 刷新二维码"；账密 / 短信验证码表单含"发送验证码"倒计时等），提交后脚本自动恢复执行。
- **悬浮实时画面（远程操控）**：右上角悬浮 **真实 Chrome 窗口**（含顶栏），毫秒级延迟、**始终置顶**；默认缩在右上角（高度 ≤ 页面高度的 1/4，点击放大），无活跃浏览器时显示默认 logo：
  - **点击放大**后居中悬浮、背景压暗，变成**远程操控台**：鼠标移动 / 点击 / 拖拽 / 滚轮滚动 / 键盘输入直接操作真实浏览器；可直接在画面内键入**中文（IME）**，或用底部文本输入框发送整段文本（支持输入法实时预览、Enter 发送）；
  - 顶角工具条可**关闭 / 开启远程操控**（🖱/🚫）或 **缩小还原**；脚本 / Agent 执行期间自动暂停操控并在左上角提示原因（"脚本执行中，远程控制已暂停" / "Agent 执行中，远程控制已暂停" 等），等待用户输入时自动释放；
  - 底部状态条显示 实时画面 / 延迟 / fps / 是否"可操控"；Elements 面板选中元素时，高亮框会叠加在画面上。
- **单窗口独占连接**：实时画面**同一时刻仅允许一个窗口**观看与操控。第二个页面连入时后端推送 `conflict`，页面弹出"已有连接"提示，可选 **接管连接**（原窗口被断开、显示"已被其他窗口接管"提示条）或 **取消**；同一页面刷新重连（`client_id` 相同）则静默接管，不弹提示。
- **浏览器控制台**：底部输出栏内置 **DevTools 面板**（点击"浏览器控制台"标签弹出子菜单）：
  - 子菜单含 **控制台 / Elements / Network / Application** 四项；
  - **Elements**：实时 DOM 树（自动跟随页面导航刷新），点击节点在**实时画面**上叠加高亮框，右侧显示元素属性；
  - **Console**：JS 求值（`Enter` 执行、`↑/↓` 翻历史）、对象逐层展开、`console.table` 表格、`%s/%d/%o/%c` 格式符、`console.group/count/time/assert/clear`、未捕获异常堆栈、级别 / 文本筛选、时间戳、错误 / 警告计数、清空控制台；
  - **Network**：请求表（名称 / 方法 / 状态 / 类型 / 大小 / 耗时 / 时间线），点击查看请求 / 响应头、请求负载、**响应正文**，类型与文本筛选、"保留日志"、清空；
  - **Application**：Local / Session Storage（双击单元格编辑、增删）、Cookies（增删改）、IndexedDB（数据库 → 对象仓库 → 数据浏览），存储变更实时刷新；
  - 每次执行代码会重启全新浏览器，各面板自动跟随新实例。

## ⚙️ 配置参数

| 参数 | 环境变量 | 默认值 | 说明 |
|------|----------|--------|------|
| `--display` | `XFB_DISPLAY` | `:99` | Xvfb 显示器编号 |
| `--width` / `--height` | `XFB_WIDTH` / `XFB_HEIGHT` | `1280` / `800` | 虚拟屏幕/窗口尺寸 |
| `--framerate` | `FPS` | `30` | 抓屏帧率上限(受编码耗时约束) |
| `--quality` | `JPEG_QUALITY` | `70` | JPEG 画质 1-100, 越高越清晰但带宽越大 |
| `--cdp-port` | `CDP_PORT` | `9222` | Chrome CDP 端口(占用时自动+1) |
| `--host` / `--port` | `WEB_HOST` / `WEB_PORT` | `0.0.0.0` / `8080` | Web 服务监听 |
| `--web-prefix` | `WEB_PREFIX` | `/` | 网页控制台、静态资源、API/WS 的统一访问前缀(子路径部署用, 如 `/studio` → API 为 `/studio/api/v1`); 裸 `/api/v1` 仍兼容可用 |
| `--api-prefix` | `API_PREFIX` | `/api/v1` | 后端 API/WS 接口前缀(相对 `web_prefix` 挂载; 前端页面自动读取, 无需重新构建) |
| `--chrome` | `CHROME_PATH` | 自动探测 | Chrome/Chromium 可执行文件路径 |
| `--crawler-id` | `CRAWLER_ID` | 空（回退 `"default"`） | 当前爬虫 ID, Agent 会话 / 登录凭据 ticket / 代码提交快照均据此隔离并持久化到 MongoDB |
| `--mongo-uri` | `MONGO_URI` | `mongodb://127.0.0.1:27017` | MongoDB 连接地址 |
| `--mongo-db` | `MONGO_DB` | `crawler` | MongoDB 数据库名 |
| `--llm-provider` | `LLM_PROVIDER` | `deepseek` | LLM 服务商: deepseek / dashscope / openai / 其他 OpenAI 兼容接口 |
| `--llm-model` | `LLM_MODEL` | `deepseek-v4-flash` | LLM 模型名, 如 deepseek-v4-flash / qwen-plus / gpt-4o |
| `--llm-api-key` | `LLM_API_KEY` | 空 | LLM API Key (爬虫 Agent 必需) |
| `--llm-base-url` | `LLM_BASE_URL` | 空 | LLM 兼容接口 base URL, 留空按 provider 自动推断 |
| `--llm-temperature` | `LLM_TEMPERATURE` | `0.2` | LLM 采样温度 |
| `--agent-code-timeout` | `AGENT_CODE_TIMEOUT` | `300` | Agent 单次执行代码的最长时长（秒），超时返回运行失败 |
| `--dev-limit` / `--no-dev-limit` | `DEV_LIMIT` | `1`（开启） | 开发测试模式用 `limit_items` 限制遍历/抽样；上线时用 `--no-dev-limit`（或 `DEV_LIMIT=0`）取消 |
| `--max-items` | `MAX_ITEMS` | `50` | 开发模式下 `limit_items` 对列表/迭代的默认最大条数 |
| `--max-bytes` | `MAX_BYTES` | `524288`（512KB） | 导出脚本 `--dev-limit` 模式下的单次保存字节上限（平台在线运行始终全量保存） |

**人机验证处理**（默认开启）：

| 参数 | 环境变量 | 默认值 | 说明 |
|------|----------|--------|------|
| `--verify-enabled` / `--no-verify-enabled` | `VERIFY_ENABLED` | `1`（开启） | 人机验证处理开关（状态随 `verify_status` 暴露；自动过验链默认启用） |
| `--verify-max-attempts` | `VERIFY_MAX_ATTEMPTS` | `3` | 单次验证触发的自动尝试上限（超限抛 `VerificationFailed` 结束本次运行） |
| `--verify-slider-only-right` / `--no-verify-slider-only-right` | `VERIFY_SLIDER_ONLY_RIGHT` | `1` | 无缺口纯滑块优先拖到最右 |
| `--verify-vision-provider` | `VERIFY_VISION_PROVIDER` | 空 | 多模态模型 provider（类型判定 / 图片点选共用，留空复用主模型配置） |
| `--verify-vision-model` | `VERIFY_VISION_MODEL` | 空 | 看图模型名（留空则按规则判定） |
| `--verify-vision-base-url` | `VERIFY_VISION_BASE_URL` | 空 | 多模态模型兼容网关 base URL |
| `--verify-rule-fallback` / `--no-verify-rule-fallback` | `VERIFY_RULE_FALLBACK` | `1` | 没有视觉模型时允许规则「强命中」兜底判定 |
| `--no-verify-runtime-exit` | `VERIFY_RUNTIME_EXIT` | 开启 | 产物运行期自动解超限时**不**结束本次运行（仅调试用，仍不弹窗） |

**运行模式（CDC 编排）**：

| 参数 | 环境变量 | 默认值 | 说明 |
|------|----------|--------|------|
| `--mode` | `MODE` | `dev` | 运行模式：`dev` 完整 IDE / `login` 只跑登录 / `run` 无界面执行器 |
| `--run-type` | `RUN_TYPE` | `once` | `run` 模式：`once` 一次性 / `cron` 定时 |
| `--cron` | `CRON` | 空 | `run` 模式的 cron 表达式（`--run-type cron` 时必填） |
| `--run-id` | `RUN_ID` | 空 | 本次运行 ID（CDC 生成，随 webhook 回传；留空自动生成） |
| `--webhook-url` | `WEBHOOK_URL` | 空 | 运行事件回调地址（为空则不发送） |
| `--webhook-secret` | `WEBHOOK_SECRET` | 空 | webhook HMAC 签名密钥 |
| `--heartbeat-url` | `HEARTBEAT_URL` | 由 webhook 推导 | cron 常驻进程心跳地址（默认同源 `/heartbeat`） |
| `--heartbeat-interval` | `HEARTBEAT_INTERVAL` | `30` | 心跳间隔（秒），仅 `run` + `cron` 生效 |
| `--data-webhook-url` | `DATA_WEBHOOK_URL` | 由 webhook 推导 | 爬取数据推送地址（`save_content` 逐条推送；为空则关闭） |
| `--data-inline-max-bytes` | `DATA_INLINE_MAX_BYTES` | `1048576` | 数据内联阈值（超过预留预签名直传） |
| `--data-webhook-sync` / `--no-data-webhook-sync` | `DATA_WEBHOOK_SYNC` | 关闭（异步） | `save_content` 是否同步等待 CDC 确认 |
| `--login-timeout` | `LOGIN_TIMEOUT` | `300` | `login` 模式总超时（秒） |
| `--source` | `SOURCE` | `editor` | 代码来源标记（当前 `login` / `run` 固定读取 Mongo HEAD） |
| `--headless` / `--no-headless` | `HEADLESS` | 按模式（`run` 默认无头） | 无头模式运行 |
| `--serve` / `--no-serve` | `SERVE` | 关闭 | `login` 模式的实时画面服务标记（CDC 编排用，随 `/mode` 返回） |

**带宽参考**（1280x800）：`--quality 70` 约 3~5 Mbps。带宽紧张可降低 `--quality` 或分辨率。

## 🧭 运行模式（dev / login / run）

同一份代码 / 镜像通过 `--mode`（或环境变量 `MODE`）切换用途，便于被 K8s / 调度平台分别当作**开发容器 / 登录容器 / 运行容器**复用：

| 模式 | Web 服务 | 行为 |
|------|----------|------|
| `dev`（默认） | 完整 IDE | 挂载全部路由：编辑器 / Agent / 版本管理 / 导出 / DevTools / 实时画面 |
| `login` | 精简控制台 | 启动后自动读取 MongoDB 中当前 `crawler_id` 的 **HEAD 代码**并运行，只挂载控制台 + 实时画面/DevTools 流 + 模式/登录状态接口；运行到 `set_login_ticket` 成功保存凭据即结束 |
| `run` | 不启动（CLI） | 直接执行 Mongo HEAD 代码（一次性 / cron 定时），默认无头，通过 webhook 回传运行事件与爬取数据 |

所有 Web 模式（`dev` / `login`）都提供 `GET /healthz` 就绪探针：仅当 Xvfb / Chrome / CDP 就绪时返回 `ok: true`，可直接用于 K8s probe。

### login 模式

```bash
MODE=login uv run python -m backend.main \
  --crawler-id demo --login-timeout 300      # --serve 标记 CDC 场景(随 /mode 返回)
curl http://127.0.0.1:8080/api/v1/login/status
```

- `GET /login/status` 返回 `status`（`pending` / `running` / `succeeded` / `failed`）、`error`、`run_id`、起止时间，供 CDC 轮询判定；
- **结束判定**：脚本内任意一次 `set_login_ticket(...)` 保存成功即触发 `LoginComplete`，本次登录运行直接结束（不会继续执行后续爬取逻辑）；脚本正常结束但未保存凭据记为 `login_not_saved`，超时记为失败；
- 交互式登录沿用 `/run` 的登录链路（`RunLoginManager` + `page_login`）：CDC 可内嵌实时画面，用户在其中扫码 / 观察登录过程，扫码成功由页面跳转自动判定并继续；当前 `crawler_id` 在 Mongo 中没有 HEAD 提交时直接失败并给出原因。

### run 模式

```bash
# 一次性运行(无头, 运行事件回调 CDC)
MODE=run RUN_TYPE=once CRAWLER_ID=demo \
WEBHOOK_URL=https://cdc.example.com/api/v1/webhooks/runs WEBHOOK_SECRET=xxx \
uv run python -m backend.main

# 定时运行(cron + 心跳 + save_content 数据逐条推送)
MODE=run RUN_TYPE=cron CRON="*/10 * * * *" CRAWLER_ID=demo \
WEBHOOK_URL=https://cdc.example.com/api/v1/webhooks/runs \
DATA_WEBHOOK_URL=https://cdc.example.com/api/v1/webhooks/data \
uv run python -m backend.main
```

- **代码来源**：始终读取当前 `crawler_id` 的 Mongo HEAD 提交；没有可用提交或 Mongo 不可达时退出码 `2` 并回调 `run.failed`（`error.type=no_code`）；
- **运行事件**：`run.started` / `run.succeeded` / `run.failed`；登录失败、人机验证超限分别归类为 `login_failed` / `verification_failed`，其余为 `code_error`；
- **webhook 协议**：JSON body + `X-Webhook-Event` / `X-Webhook-Delivery` / `X-Webhook-Timestamp` / `X-Webhook-Signature`（`sha256=HMAC_SHA256(secret, timestamp + "." + body)`），失败按指数退避重试；
- **数据推送**：开启数据 webhook 后，脚本每次 `save_content(...)` 都会推送一条 `data.saved`（默认异步有界队列；`--data-webhook-sync` 可改为同步等待确认），运行结束事件在数据队列 flush 后发送；
- **心跳**：`cron` 常驻进程按 `--heartbeat-interval` 周期上报进程状态、`next_run_at` / `last_run` / health，进程退出前发送 `stopping`；
- **模式差异**：默认无头（需要人工登录时用 `--no-headless`）；`page_login` 不弹前端登录框，只在终端打印扫码 / 登录提示并轮询页面跳转；
- **退出码**：`0` 成功 / `1` 运行失败 / `2` 无代码或 cron 表达式非法 / `130` 收到中断。

## 🔌 HTTP/WS 接口

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/`（默认；设 `--web-prefix` 后为 `/{web-prefix}` 及 `/{web-prefix}/`） | 网页控制台（静态资源在 `/assets` 与 `/{web-prefix}/assets`） |
| GET | `/healthz` | 就绪探针：Xvfb / Chrome / CDP 就绪时返回 `ok: true`（含 `mode` / `crawler_id`），供 K8s probe / CDC 判定 |
| WS  | `/api/v1/ws/live` | 实时画面 WebSocket（**单窗口独占**：第二窗口收到 `conflict`，可回 `kick` 接管原连接；同页刷新 `?client_id=` 相同则静默接管）。二进制帧 = float64 时间戳 + JPEG；控制消息 `hello` / `conflict` / `kicked` |
| WS  | `/api/v1/ws/input` | 远程操控双向 WebSocket：客户端上报 鼠标(`move/down/up/wheel`) / 键盘(`down/up/char`) / 触控 / 文本(`insert/compose/commit`) 事件，后端经 CDP Input 注入浏览器；返回 `hello {viewport,offset,enabled}` / `ok` / `disabled` / `error` |
| GET | `/api/v1/live.mjpg` | MJPEG 兼容接口(兼容旧 `<img>` 播放, 不受单窗口限制) |
| WS  | `/api/v1/ws/console` | 浏览器控制台实时同步 WebSocket（通过 CDP 监听 `consoleAPICalled`/`exceptionThrown`/`Log.entryAdded`，支持格式符/对象展开/分组/表格） |
| WS  | `/api/v1/ws/network` | 网络请求实时记录 WebSocket（op 为 request/response/finished/failed/nav/clear） |
| WS  | `/api/v1/ws/dom` | DOM 变更通知 WebSocket（导航/文档更新时触发，前端自动重取 DOM 树） |
| WS  | `/api/v1/ws/storage` | 存储变更通知 WebSocket |
| POST | `/api/v1/console/eval` | 在浏览器活动页面执行 JS 表达式，对象含 `objectId` 可展开 |
| POST | `/api/v1/console/properties` | 展开对象: 按 `object_id` 获取属性列表 |
| POST | `/api/v1/network/body` | 获取请求响应体 |
| POST | `/api/v1/network/clear` | 清空网络记录 |
| POST | `/api/v1/dom/tree` | 获取当前页面整棵 DOM 树 |
| POST | `/api/v1/dom/box` | 获取元素盒模型（供实时画面高亮） |
| POST | `/api/v1/storage/origin` | 当前页面 origin |
| POST | `/api/v1/storage/items` | 读 Local/Session Storage |
| POST | `/api/v1/storage/set` / `/remove` | 写入/删除 Storage 条目 |
| POST | `/api/v1/storage/cookies` | 读 Cookies |
| POST | `/api/v1/storage/cookie/set` / `/delete` | 设置/删除 Cookie |
| POST | `/api/v1/storage/idb/databases` / `stores` / `data` | IndexedDB 数据库/对象仓库/数据浏览 |
| GET | `/api/v1/status` | 进程/抓屏/页面状态 JSON |
| GET | `/api/v1/mode` | 当前运行模式 / `crawler_id` / `serve` 标记（供 CDC 感知模式） |
| GET | `/api/v1/login/status` | `login` 模式运行状态（`pending` / `running` / `succeeded` / `failed` + 错误与起止时间） |
| GET | `/api/v1/pages` | 当前打开的标签页列表 |
| POST | `/api/v1/navigate` | 导航常驻浏览器 `{"url":"...","new_page":bool}` |
| POST | `/api/v1/screenshot` | 返回当前页面 PNG 截图 |
| POST | `/api/v1/restart` | 重启 Xvfb+Chrome+抓屏整条链路 |
| POST | `/api/v1/run` | **SSE 流式**执行 Playwright 代码：事件序列 `start → stdout…（→ heartbeat）→ done`，需要时穿插 `run_login / run_login_success / run_login_timeout`；执行前自动重启全新浏览器，代码内可用 `page`/`context`/`browser` 及爬虫默认函数；客户端可随时断开中止执行，`done` 含 `{ok, output, error, saved}` |
| GET | `/api/v1/run/{run_id}/login` | 轮询当前独立运行的登录请求（`page_login` 挂起时） |
| POST | `/api/v1/run/{run_id}/login-answer` | 提交独立运行的登录答案, 恢复被 `page_login` 挂起的脚本 |
| POST | `/api/v1/run/{run_id}/login-action` | 独立运行登录框内的浏览器动作（`send_code` / `refresh_captcha` / `refresh_qr`） |
| GET | `/api/v1/code/repo` | 源码仓库状态: 是否已有提交 + HEAD 摘要（MongoDB 不可达时优雅降级） |
| POST | `/api/v1/code/commit` | 把工作区代码固化为一次提交（内容无变化返回 400；MongoDB 不可达返回 503） |
| GET | `/api/v1/code/commits` | 提交历史（按时间倒序, 可选 `before` 分页）, 每条含相对父提交的增删统计 |
| GET | `/api/v1/code/commits/{commit_id}` | 单次提交详情（含全量源码, 供检出/对比） |
| POST | `/api/v1/code/checkout` | 检出某次提交内容到工作区（不动 HEAD） |
| POST | `/api/v1/code/validate-cron` | 校验 cron 表达式, 合法时返回接下来 5 次运行时间 |
| POST | `/api/v1/code/export` | 把编辑器代码导出为可直接 `uv` 运行的独立 zip 包（含 pyproject.toml / README / main.py） |
| WS  | `/api/v1/ws/lsp` | LSP WebSocket: 桥接 pyright, 提供补全/悬停/签名/诊断/定义跳转 |
| GET | `/api/v1/lsp/info` | LSP 工作区信息, 前端据此建立模型 URI |
| POST | `/api/v1/format` | 用 black 格式化 Python 代码 |
| POST | `/api/v1/organize-imports` | 用 isort 排序/分组 Python 导入语句 |
| POST | `/api/v1/agent/session` | 新建会话（可多轮对话） |
| GET | `/api/v1/agent/sessions` | 当前 `crawler_id` 的会话列表（按更新时间倒序） |
| POST | `/api/v1/agent/session/{id}/message` | 向会话发送一条消息, 驱动 Agent 执行一轮多轮对话 |
| GET | `/api/v1/agent/session/{id}/messages` | 读取会话消息历史（用于恢复/续聊） |
| PATCH | `/api/v1/agent/session/{id}` | 重命名会话（手动改名后不再被自动标题覆盖） |
| DELETE | `/api/v1/agent/session/{id}` | 删除会话及其全部消息 |
| POST | `/api/v1/agent/session/{id}/finalize` | 按 MongoDB 实际消息重建会话汇总（二次兜底同步） |
| GET | `/api/v1/agent/info` | 返回后端配置的 `crawler_id`（会话隔离标识） |
| POST | `/api/v1/agent/start` | 兼容旧接口: 新建会话并立即以任务作为第一条消息 |
| WS  | `/api/v1/ws/agent` | Agent 执行事件实时推送, 可选 `?session=<id>` 只看某会话 |
| POST | `/api/v1/agent/answer` | 提交问卷答案, 恢复被打断的 Agent |
| POST | `/api/v1/agent/login-answer` | 提交模拟登录框的答案, 恢复被 `page_login` 挂起的脚本 |
| POST | `/api/v1/agent/login-action` | 模拟登录框内的浏览器动作 |
| POST | `/api/v1/agent/stop` | 停止当前轮次 |
| GET | `/api/v1/agent/status` | 兼容旧接口: 当前 `crawler_id` 的会话列表 |
| GET | `/api/v1/editor/code` | 读取前端编辑器当前代码(Agent 的后端镜像) |
| POST | `/api/v1/editor/code` | 前端同步编辑器代码, 供 Agent 读取/回写 |

> 接口详情与请求体示例见 [docs/api.md](docs/api.md)（待补充）。

## 📖 使用指南

### Playwright 代码控制

控制台内置**代码编辑器**，点击输出栏"执行代码"（或 `Ctrl+Enter`）会自动重启全新浏览器（全新临时配置目录），并预置 `page` / `context` / `browser` 对象。`print` 输出经 **SSE 流式实时回显**到输出栏（终端风格、带时间戳）；运行期间右下角按钮变为 **"停止执行"**，可随时中止长时间卡住的脚本；脚本调用 `page_login` 时页面会弹出登录浮窗并暂停等待。
脚本为 **async 风格**：使用 `page` / `context` / `browser` 及内置函数（`save_page` / `save_content` / `get_login_ticket` / `set_login_ticket`）时需加 `await`，顶层 `await` 直接可用。示例：

```python
await page.goto("https://example.com")
await page.wait_for_load_state("domcontentloaded")
print("标题:", await page.title())
print("URL:", page.url)
```

代码环境还可直接使用后端安装的爬虫与后处理库（`httpx` / `bs4` / `lxml` / `re` / `json` 等），配合 Monaco 自动补全使用（网络请求建议用 async httpx，避免阻塞事件循环）：

```python
import httpx
from bs4 import BeautifulSoup

async with httpx.AsyncClient() as client:
    r = await client.get("https://example.com")
soup = BeautifulSoup(r.text, "lxml")
for link in soup.select("a[href]"):
    print(link.get("href"))
```

脚本里只要有**循环 / 翻页 / 逐条请求**，建议用 `tqdm` 显示进度（同步 `from tqdm.auto import tqdm`，异步 `from tqdm.asyncio import tqdm_asyncio`），输出栏与 Agent 调试结果都能原地刷新进度条；`tqdm` 已内置在执行环境与导出包中，无需额外安装。

### 爬虫编码器内置函数

代码执行环境额外内置以下函数（后端 LSP 桩模块同步提供补全/签名/悬停提示），每次运行代码前会**清空上一轮保存的内容**：

| 函数 | 说明 |
|------|------|
| `save_page()` | 保存当前页面的完整 HTML 到 `tmp/saved/`，返回文件绝对路径 |
| `save_content(data, fmt="txt")` | 保存数据到 `tmp/saved/`，返回文件绝对路径；`fmt` 支持 `txt`（默认）/ `json` / `jsonl` / `csv` / `img` |
| `limit_items(data, n=None)` | 开发测试模式限制遍历长度：列表/元组取前 `n` 条（默认 `max_items`），迭代器/生成器走 `islice` 惰性截取；生产模式原样返回 |
| `get_login_ticket(host)` | 从 MongoDB 读取指定 `host` 下储存的 ticket 并原样返回，未找到返回 `None`；**只负责读取，不做任何处理**，ticket 的获取与如何使用由用户脚本自行实现（用 playwright 对象直接注入） |
| `set_login_ticket(ticket, host)` | 将 `ticket` 值直接储存在指定的 `host` 下（不存在则新建，关联当前 `crawler_id`）；**只负责存储，不做任何处理**，返回写入的 `ticket` |
| `page_login(method, ...)` | 交互式登录（**需在爬虫 Agent 会话、独立运行 `/run` 脚本或 `login` 模式中调用**，脚本会暂停并等待用户完成登录）：`method` **必填，必须显式指定** `qr`（扫码）/ `account`（账密）/ `sms`（验证码），**不支持 `auto`**；返回 `{"ok","method","url","error"}`。**仅负责唤起用户登录，不保存凭据** |
| `capture_login_state()` | 读取浏览器 cookies / localStorage / sessionStorage 返回完整快照，附带 `credentials` 字段分类鉴权凭据（token/jwt 等） |
| `restore_login_state(state)` | 把登录态快照恢复进当前浏览器，新浏览器也能直接拿到登录态 |
| `verify_check(...)` | **产物运行期人机验证**：`async with verify_check(...)` 包裹易触发验证的代码段，触发即在运行中自动尝试通过（不弹窗）；限次未过抛 `VerificationFailed` 结束本次运行。详见[人机验证自动处理](#人机验证自动处理) |
| `VerificationFailed` | `verify_check` 自动解超限时抛出的异常，可在外层 `try/except` 做按页降级 |

`save_content` 的 `fmt` 说明：

| 格式 | 说明 |
|------|------|
| `txt`（默认） | 纯文本，传字符串直接保存 |
| `json` | JSON 数据，传 `dict`/`list` 自动序列化（或直接传 JSON 字符串） |
| `jsonl` | 逐行 JSON，传 `list[dict]` 每行一条 |
| `csv` | 表格数据，传 `list[dict]` 或 `list[list]`，首行为表头 |
| `img` | base64 图片，`data` 传 data URI 或纯 base64 字符串，文件后缀从图片 mime 类型自动读取 |

代码执行环境运行在**受限沙箱**中：除了 `save_content` / `save_page` 外的一切文件读写手段（`open` 内建函数、`importlib` / `os` / `pathlib` / `shutil` / `subprocess` / `io` / `tempfile` 等模块）均被禁用，执行前还会做 AST 静态检查，直接拒绝 `open()`、`importlib`、`__import__` 等写法，确保数据只能通过这两个函数保存，查看保存内容只能用 Agent 的 `read_content` / `search_content` 工具。

**保存内容始终是全量**：`save_content` / `save_page` 不按 `max_items` / `max_bytes` 截断，完整内容只落盘；运行结果和 Agent 工具结果只返回文件虚拟路径与大小，事件/前端只展示截断后的预览，完整文件可通过下载接口获取（`GET /saved/{name}`）。Agent 查看保存内容时使用 `read_content(path, offset, limit)` 按行分块读取，或 `search_content(path, query, context_lines, max_matches)` 检索关键词及周边切片，避免把大文件整段塞进上下文。

**开发测试模式限制**（`--dev-limit`，默认开启）只约束遍历/抽样，不再截断保存内容：

- `limit_items(items)` 对列表/元组取前 `max_items` 条，迭代器/生成器惰性截取；
- 需要保存全量时直接 `save_content`/`save_page` 即可，开发模式也会完整落盘；
- 同步上线时启动加 `--no-dev-limit`（或环境变量 `DEV_LIMIT=0`），`limit_items` 也会原样返回所有数据。

运行结束后，`/run` 返回的 `saved` 数组中包含本次保存的内容对象（`id` / `kind` / `name` / `path` / `size` / `content`，其中 `content` 只是预览），前端"输出"栏会列出这些已保存内容，点击可查看预览或下载完整文件。

### 登录凭据复用

登录凭据按 `host` 存取（关联当前 `crawler_id`），需要在启动后端时通过 `--crawler-id` 指定（或环境变量 `CRAWLER_ID`）。示例：

```python
await page.goto("https://example.com/login")
# ... 登录操作 ...

# 用 playwright 提取登录态后存入指定 host(只做 MongoDB 存取, 不处理):
cookies = await context.cookies()                          # 用 playwright 提取登录态
await set_login_ticket(ticket=cookies, host="example.com") # 直接存入该 host

# 下次运行读取(仅返回, 不处理)后用 playwright 对象自行注入
ticket = await get_login_ticket(host="example.com")   # 读取该 host 下的 ticket
if ticket:
    await context.add_cookies(ticket)                       # 自行注入 cookies
print("登录凭据:", ticket)

html = await page.content()
await save_page()                            # 保存当前页面 HTML
await save_content(soup.get_text(strip=True))  # 保存提取出的文本内容
```

**推荐登录流程**（交互式登录需在爬虫 Agent 会话（`browser_run_code`/`debug_code`）或独立运行（输出栏执行）中调用 `page_login`，脚本会在此暂停、前端弹出登录框等待用户操作）。需要登录时脚本登录段按**必选流程**固定编写：**始终先 `get_login_ticket` 尝试复用凭据 → 取到则访问对应网站、注入页面后刷新生效 → 取不到或凭据失效（先清空已注入信息）则 `page_login` 自动导航到登录页交互登录 → 每次 `page_login` 登录成功都一定用 playwright 提取凭据并 `set_login_ticket` 保存**：

```python
# 1) 始终先尝试复用已保存凭据
ticket = await get_login_ticket(host="example.com")
logged_in = False
if ticket:                                          # 2a) 取到凭据 → 注入 + 刷新生效
    await page.goto("https://example.com/需要登录的页面")  # 先访问对应网站
    await context.add_cookies(ticket)               #    注入(按保存的 ticket 结构)
    await page.reload()                             #    刷新生效
    logged_in = await page.evaluate("!document.querySelector('.login-btn')")  # 2b) 校验
if not logged_in:                                   # 取不到 / 凭据失效 → page_login
    if ticket:                                      # 2c) 凭据无效 → 先清空已注入信息
        await context.clear_cookies()
        await page.evaluate("localStorage.clear(); sessionStorage.clear()")
    await page.goto("https://example.com/login")    # 或 page_login(url=登录页URL)
    r = await page_login(method="qr")               # 3) page_login 自动导航登录页登录
    # r = await page_login(method="account", account_selector="input[name=username]",
    #                      password_selector="input[name=password]",
    #                      submit_selector="button[type=submit]")   # 账密: 弹出模拟登录框
    # r = await page_login(method="sms", account_selector="input[name=phone]",
    #                      send_selector="button:has-text('获取验证码')")  # 验证码登录
    if not r["ok"]:
        raise SystemExit(r["error"])
    # 4) 每次登录成功都必须用 playwright 提取登录态并保存
    cookies = await context.cookies()
    await set_login_ticket(ticket=cookies, host="example.com")
```

### 人机验证自动处理

项目内置「证据采集 → 类型判定 → 自动求解 → 出口复核」的人机验证链路，**全程不弹窗**，分开发期与产物运行期两个阶段使用：

| 阶段 | 使用方式 | 说明 |
|------|----------|------|
| 开发期（Agent 会话） | `detect_verification()` / `solve_verification(max_attempts=3)` / `verify_status()` | 只在怀疑被拦截时调用：先判型，命中后限次自动求解；失败转 `ask_user` 询问用户（实时画面手动完成 / 换方式 / 交付已生成结果） |
| 产物运行期（编辑器执行 / Agent 脚本 / `login` 模式） | `async with verify_check(...)` | 把易触发验证的代码段包进上下文；触发即在运行中自动尝试通过，限次未过抛 `VerificationFailed` |

支持范围：**滑块（含缺口拼图）**、**「我是真人 / 我不是机器人」勾选框**、**图片点选（含网格）**；OCR 类验证码只做类型判定、不自动破解。判定以多模态模型为主、规则强命中兜底：通过 `--verify-vision-provider` / `--verify-vision-model` / `--verify-vision-base-url` 指定看图模型（留空则按规则判定）。

运行期用法：

```python
# hints 可传开发期采集到的验证画像(类型/容器/目标物/网格), 不传也能跑
hints = {"expected": ["checkbox", "slider_gap"],
         "vendor": {"hcaptcha": True},
         "container": {"selector": "#captcha-root"}}
try:
    async with verify_check(attempts=3, hints=hints) as vc:
        await page.click(SUBMIT)              # 登录提交 / 翻页 / 加载更多等易触发动作
        await page.wait_for_url(SUCCESS_URL)
        await vc.passed()                     # 可选: 显式等绿灯再继续
except VerificationFailed:
    logger("本页被验证拦截且自动解未通过, 跳过本页")   # 按页降级: continue / 记录后跳过
```

`verify_check(timeout=0, attempts=None, wait_on_exit=True, hints=None)`：

- `timeout`：包裹段最长监听时长（秒，`0` = 直到离开代码块）；
- `attempts`：单次验证触发的自动尝试上限，缺省取 `--verify-max-attempts`；
- `wait_on_exit`：离开代码块前再复核一次，仍被拦截则在剩余预算内继续解；
- `hints`：开发期采集的验证画像（类型 / 容器 / 目标物 / 网格），用于加速判定；
- 作用域对象 `vc` 提供 `vc.passed()`（显式等待绿灯）与 `vc.status()`。

开关与限制：`--no-verify-runtime-exit` 让运行期超限时只放弃本次自动解、不结束运行（仅调试用）；`--verify-slider-only-right` 控制无缺口纯滑块优先拖到最右；`--no-verify-rule-fallback` 关闭无视觉模型时的规则兜底。**自动过验仅在 `dev` 模式的编辑器执行 / Agent 脚本与 `login` 模式中生效**；导出的独立运行包与 `run` 模式的 `verify_check` 为占位实现（不启用自动过验，需在脚本中自行处理验证）。开发期的 `detect_verification` / `solve_verification` / `verify_status` 不在脚本运行环境中，交付脚本只能使用 `verify_check`。

### 浏览器远程控制

不写代码也能直接操控真实浏览器——把右上角悬浮的**实时画面放大**，它就成了远程操控台：

1. 点击右上角悬浮画面将其**放大**（居中悬浮、背景压暗；再次点击画面或暗色遮罩缩小还原）。
2. 放大后画面进入**可操控**状态（底部状态条出现"可操控"角标）：鼠标移动 / 单击 / 拖拽、**滚轮滚动**、键盘输入（含 `Ctrl/Cmd/Alt/Shift` 组合键与方向键）都会直接作用于真实浏览器。
3. 需要输入文字时：可直接在画面内聚焦后**键入中文**（IME 组合结束后整段提交），或使用画面底部**文本输入框**发送长文本（支持输入法实时预览，`Enter` 发送）。
4. 顶部工具条可 **🖱 / 🚫 开关远程操控**、**⤡ 缩小还原**；左上有黄字提示当前不可操控的原因（如"脚本执行中，远程控制已暂停"）。

说明与限制：

- 远程操控作用于后端的**常驻浏览器**（导航 / DevTools / 代码执行共用同一实例）；执行代码会把它替换为全新实例，故**脚本运行期间远程操控自动暂停**；
- 实时画面**同一时刻仅一个窗口**可连接观看与操控——第二个窗口打开本平台时会弹"已有连接"提示，可选择**接管连接**（把原窗口断开）或取消；被接管后原窗口顶部出现"连接已由其他窗口接管"提示条，刷新页面即可重新连接；
- 实现上由 `/api/v1/ws/input` 双向 WebSocket 承载（`backend/services/input.py`），后端经 CDP `Input` 域把事件注入浏览器，画面坐标到浏览器可视区坐标已自动换算（扣除浏览器顶栏偏移，dpr 视为 1）。

### 源码版本管理

活动栏的**分支图标**打开**源码管理**面板。编辑器内的整份 Python 代码作为一个"文件"参与版本管理，提交内容按 `crawler_id` 隔离、持久化到 MongoDB（`code_commits` / `code_repos` 集合）：

- **未提交变更**：实时显示当前代码相对最新提交（HEAD）的增删统计（`+n −m`），可展开查看 VSCode 风格 diff；
- **提交**：填写**提交信息**（≤200 字，`Enter` 提交）与**提交人**（本地记忆）后，把当前工作区内容固化为一次快照；内容相对 HEAD 无变化时后端返回"无变更"错误，MongoDB 不可达时提交返回 503；
- **历史**：倒序时间线列出全部提交（每条含 提交信息 / 作者 / 时间 / 相对父提交的 +− 统计），点击展开查看该次提交的完整差异，展开后可一键**检出**——用该版本覆盖工作区（HEAD 不动，检出前会二次确认）；
- **仓库状态**：显示当前 `crawler_id`、HEAD（short hash + 提交信息）。

草稿与刷新合并：

- 未提交的工作区内容由浏览器 **localStorage** 按 `crawler_id` 实时暂存（自动保存，无需手动操作；存储容量不足时面板提示"草稿未保存"）；
- 页面刷新 / 重开时，若本机暂存草稿与远端"最新权威代码"不一致（他端的新提交，或 Agent 回写到后端镜像的代码），会自动做**三方合并**：无冲突则自动合并并提示"已合并暂存草稿与刷新后的最新变更"；有冲突则进入**逐段解决**界面——每段可选择 保留草稿 / 保留最新 / 保留两者（或一键统一保留某一方），**绝不在加载时静默覆盖本地草稿**；
- Agent `set_editor_code` 写回的代码会进入工作区成为"未提交变更"，可在面板中直接提交。

配套接口：`/api/v1/code/repo`、`/api/v1/code/commit`、`/api/v1/code/commits`、`/api/v1/code/commits/{commit_id}`、`/api/v1/code/checkout`。

### 导出脚本（独立运行包）

输出栏的 **"导出脚本"** 按钮把编辑器中的当前代码打包为一个**可直接用 uv 运行的独立工程 zip**。弹窗内可填写包名、可选填 **cron 表达式**（点"校验"即时校验并预览接下来 5 次运行时间），并选择脚本 `--headless` 的**默认值**。cron 填写后即成为导出包默认值，运行时 `--cron` 可省略表达式；留空则运行时必须用 `--cron` 提供。

导出脚本**直接使用 Playwright 自带的无头 / 有头浏览器，不依赖 Xvfb**。默认无头或有头由导出时选择（嵌入 `DEFAULT_HEADLESS`），运行时可用 `--headless` / `--no-headless` 覆盖。`page_login` **不弹任何窗口**：仅在终端打印扫码 / 登录提示，请用户在浏览器窗口中扫码或输入账号完成登录，脚本轮询页面跳转、检测到登录完成后自动继续（需要人工登录时请用有头模式 `--no-headless`）。

导出包结构：

```
<crawler>/
├── pyproject.toml # uv 工程定义(依赖 playwright)
├── README.md      # 运行说明(立即运行 / 定时运行 / cron 校验)
├── main.py        # 入口: 立即运行或按 cron 定时运行
├── runtime.py     # Playwright 运行环境与注入函数(page/context/browser + save_* 等)
├── crawler.py     # 编辑器脚本(包成 async def run(...), 由 main.py 直接 import 运行)
└── cron.py        # cron 表达式校验(纯标准库)
```

导出时会把脚本包成 `crawler.py` 中可直接导入的 `async def run(page, context, ...)` 函数（不再以字符串 `exec` 运行），并**静态扫描脚本中的 `import`，把检测到的第三方依赖自动追加到 `pyproject.toml`**（`bs4`→`beautifulsoup4`、`PIL`→`pillow` 等常见别名会自动归一化）。

解压后运行：

```bash
uv sync
uv run playwright install chromium

uv run python main.py                        # 立即运行一次
uv run python main.py --cron "*/5 * * * *"   # 按 cron 定时运行(先校验)
uv run python main.py --cron                 # 使用导出时配置的默认表达式(未配置则报错)
uv run python main.py --validate-cron "0 8 * * *"  # 仅校验并预览下次运行时间
```

`main.py` 支持 `--headless` / `--no-headless` / `--dev-limit` / `--max-items` / `--max-bytes` 等参数；脚本内可直接使用 `page` / `context` / `browser` 与 `save_page` / `save_content` / `limit_items` / `page_login` / `get_login_ticket` / `set_login_ticket` / `capture_login_state` / `restore_login_state` / `verify_check`，保存内容输出到 `output/`（登录凭据存本地 `login_tickets.json`）。注意导出包中的 `verify_check` 为**占位实现**（不启用自动过验），验证需在脚本里自行处理。cron 表达式支持 `*` `,` `-` `/`、`JAN-DEC` / `SUN-SAT` 及 `@daily` 等宏。

配套接口：`/api/v1/code/validate-cron`、`/api/v1/code/export`。

### 爬虫 Agent

活动栏的**蜘蛛图标**打开**爬虫 Agent**面板。它基于 **langchain + deepagents**（`create_deep_agent` + `AgentMiddleware` + 结构化工具）构建，是**统一的会话式多轮对话智能体**——不再区分"爬虫采集 / 编码调试"两种类型，意图由 Agent 自行判断；无论采集数据、修改/优化编辑器脚本，最终都以**把完整可复用的脚本写回编辑器**为交付目标。

#### 会话式多轮对话

- **会话持久化**：会话与消息按 `crawler_id` 隔离并持久化到 MongoDB，支持多轮续聊；后端重启后自动从 MongoDB 注入历史再继续。会话下拉菜单可**新建 / 切换 / 删除 / 重命名**，面板一次只执行一个会话——某会话运行 / 等待登录时，其余会话显示"被占用"、输入框旁提供**停止**按钮可随时终止当前轮次。
- **单 Agent 运行锁**：同一后端实例全局只允许一个 Agent 运行；任意会话处于运行 / 等待确认时，新建会话或发送新消息会返回 `409`，前端同步禁用新建与发送。`ask_user` 不设超时；问题会写入会话文档，刷新页面、重新打开窗口或切换会话后仍可恢复问卷并继续原轮次；`page_login` 仍按登录载荷超时。
- **自动标题**：新建会话默认标题"新会话"，发送第一条消息后由 LLM 根据消息内容自动生成简短标题；用户也可随时手动改名（点击标题栏铅笔按钮或会话下拉菜单中每条会话的铅笔图标），手动改名后自动标题不再覆盖。
- 在面板输入框发送任务即可；也可用兼容接口 `POST /api/v1/agent/start` `{"task":"..."}` 快速发起。

#### Agent 能力

- **操控项目浏览器**：`browser_navigate` / `browser_evaluate` / `page_analyze` / `browser_network` / `browser_run_code` 直接驱动项目内置的 Xvfb + Chrome 链路，**浏览器操作由 Agent 自主完成**；需要账号/密码/验证码等私有信息时通过 `page_login` 模拟登录框询问并由系统自动回填（`browser_run_code` 可传 `restart=false` 复用当前浏览器以保住登录态）。
- **判断爬取方式**：先 `http_request` 试探能否直抓（静态页、无鉴权走 HTTP），判断是否需要登录、是否 JS 动态渲染、反爬强度，再决定用浏览器渲染抓取；需要真正读写 REST / 开放接口时用 `api_request`（GET/POST/PUT/PATCH/DELETE，可带请求头 / 查询参数 / JSON / 表单 / Cookie）。
- **视觉判断**：`browser_screenshot` 截取当前页面并作为图片返回给多模态主模型，直接在下一轮「看到」真实渲染结果——用于确认布局 / 遮挡 / 弹窗 / 登录框 / 验证样式，或 DOM 与文本无法判断的场景（能用 DOM / 文本确定时仍优先用 `page_analyze` / `browser_evaluate`）。
- **人机验证处理**：怀疑被滑块 / 「我是真人」/ 图片点选拦截时，先 `detect_verification` 判型，命中后再 `solve_verification` 限次自动求解（不弹窗），失败转 `ask_user`；交付脚本时把验证画像通过 `verify_check(hints=...)` 写入产物。
- **过程叙述**：每批工具调用前简述「要做什么 + 为什么 + 预期结果」，拿到结果后说明关键发现与下一步；这些文字实时展示并作为多轮上下文持久化，用户能看清 Agent 的判断依据。
- **先规划再实施**：复杂任务先用 `record_plan` 记录结构化规划（`goal / candidate_sites / scope / method / login_required / data_fields / steps`，展示在面板"📋 爬取规划"卡片），再用 `write_todos` 建立任务清单（面板"✅ 任务清单"实时显示进度，含进度条），中途遇到意外（页面结构变化、接口被封、方案走不通等）可主动修订规划与清单。
- **小步调试再交付**：修改代码前先把待验证片段用 `debug_code`（临时脚本，写入虚拟文件系统 `/agent_backend/` 下）小范围运行验证，拼接跑通后再 `set_editor_code` 一次性写回编辑器；前端会展示**每次写回相对上一次修改/源文件的代码差异（diff 卡片）**。
- **验证/跑通只抽样，不全量**：脚本有效性验证与跑通测试一律小范围抽样（列表 ≤2 页 / ≤20 条、详情 ≤5 条、请求尽量 ≤20 次），循环 / 分页必须用 `limit_items` 或显式上限截断；目标站存在多类型（多栏目 / 多分类 / 多套模板）时**每种类型各抽 2~3 条**逐一验证。只有用户明确要求"正式跑全量"时才全量，且必须先抽样通过再分批限速执行。
- **登录处理**：需要登录时用 `page_analyze` / `browser_evaluate` 判断登录类型（二维码/账密/验证码）与选择器，多种方式时 `ask_user` 询问用户；交付脚本的登录段按**登录必选流程**固定转译（见上文）。
- **无法抉择时弹问卷**：`ask_user` 在多个备选网站/方案间无法取舍时打断 Agent，前端弹出问卷表单（单选/多选/填空），用户填写提交后 Agent 恢复继续。
- **风控阻断后交付已生成结果**：遇到无法跳过的风控/反爬拦截时**不无限重试**——至多换思路再尝试一次，仍被阻断则用 `ask_user` 询问用户「直接交付已生成的结果 / 换方式继续 / 停止任务」，用户选择交付时把已保存数据与脚本写回编辑器并如实说明部分完成。
- **结果保存**：爬取结果数据在脚本里用 `save_page()`（HTML）与 `save_content(data, fmt)`（文本/JSON/CSV/JSONL/图片）保存到 `tmp/saved/`（虚拟路径 `/saved/`，随运行结果返回）；辅助脚本/中间产物用 `archive_content` 归档到 `/agent_saved/`。前端「已保存内容」可直接展开查看与**下载**。
- **保存纪律**：用户未明确要求时，每个页面 / 同一份数据只保存一次，默认用 JSON（`fmt="json"`）；仅当 JSON 无法表达或用户明确指定时才改用其它格式；直接抓取的多媒体文件转 base64 存入 JSON 并附源文件地址。
- **进度显示**：交付脚本中只要有循环 / 翻页 / 逐条请求，就使用 `tqdm` 显示进度（同步 `tqdm.auto`、异步 `tqdm.asyncio`）；调试用的 `debug_code` 保持精简 `print`，避免进度帧淹没报错。

前端通过 `/api/v1/ws/agent` 实时展示执行情况：流式文本、工具调用与结果、规划卡片、任务清单、已保存内容、登录请求，以及问卷表单。编辑器内容会防抖同步到后端（`/api/v1/editor/code`），Agent 据此读取/回写编辑器。

#### 虚拟文件系统

Agent 的工具基于虚拟文件系统，根目录 `/` 对应磁盘上的 `tmp/`：

| 虚拟路径 | 磁盘位置 | 用途 |
|----------|----------|------|
| `/` | `tmp/` | 虚拟文件系统根目录（`ls`/`read`/`glob`/`write_file` 等操作范围） |
| `/agent_backend/` | `tmp/agent_backend/` | `debug_code` 临时调试脚本 / `write_file` 归档脚本 |
| `/agent_saved/` | `tmp/agent_saved/` | `archive_content` 归档的辅助内容 |
| `/saved/` | `tmp/saved/` | `browser_run_code` 脚本内 `save_page`/`save_content` 保存的爬取结果 |

#### 启用方式

```bash
# 启动后端时指定 LLM(未配置 Key 时 Agent 会返回明确的 400 提示)
LLM_API_KEY=sk-xxx uv run python -m backend.main
# 或命令行参数
uv run python -m backend.main --llm-api-key sk-xxx --llm-model deepseek-v4-flash
```

- 支持任意 OpenAI 兼容接口：`--llm-provider deepseek`（默认，base_url 自动推断）、`--llm-provider dashscope`（通义千问）、`--llm-provider openai`，或自定义 `--llm-base-url`。
- 会话、消息与登录凭据按 `crawler_id` 隔离，未设置时回退 `"default"`；不同爬虫实例可用 `--crawler-id`（或 `CRAWLER_ID`）区分，各自的会话与登录凭据互不影响。

## 🧪 测试

```bash
uv run pytest                        # 全部测试 (~830 个)
uv run pytest --cov=backend --cov-report=term   # 覆盖率报告 (90%+)
```

- 后端单元测试在 `tests/`（pytest + pytest-asyncio，mongomock 模拟 Mongo），**无需真实 Xvfb / Chrome / MongoDB**。
- 路由器通过 `tests/conftest.py` 的 fake-service 应用工厂（`make_test_app`）配合 `httpx.ASGITransport` 测试。
- Agent（`runner.py` / `run_login.py` / tools/login/middleware）使用内存版 fake store/agent，LLM/Mongo 均被 mock。

## ❓ 常见问题

- **延迟大/画面卡**：多为带宽不足。降低 `--quality`（如 50）或调小分辨率。实时画面同一时刻只有一个窗口连接，不存在"多人观看"带来的额外带宽。
- **多窗口打开被提示"已有连接"**：本平台实时画面**同时仅允许一个窗口**观看与操控（非共享平台）。若第二个窗口是本页面刷新重开，会自动接管、不弹提示；否则可点击"接管连接"抢占或取消。
- **执行很久没反应**：`/run` 为 SSE 流式输出，运行中输出栏可看到实时 `print`（空闲 5s 发一次心跳）。想终止脚本直接点 **"停止执行"**。
- **源码管理 / Agent 会话 / 登录凭据不生效**：这些功能依赖 MongoDB（默认 `mongodb://127.0.0.1:27017`，库 `crawler`），确认已启动 Mongo；源码提交、Agent 会话等都会按 `--crawler-id`（缺省 `default`）隔离存储。
- **`login` / `run` 模式提示「没有已提交代码」**：这两种模式只执行 MongoDB 中当前 `crawler_id` 的 **HEAD 提交**。请先在 `dev` 模式里把可用脚本提交到源码管理（或调 `POST /api/v1/code/commit`），并确保启动参数使用同一个 `--crawler-id`。
- **`run` 模式启动后没有网页 / 看不到实时画面**：`run` 是无界面的 CLI 执行器，只通过 webhook / 心跳回传状态；需要观察画面请用 `dev` 或 `login` 模式（`login` 提供精简控制台与实时画面）。需要人工扫码或输密码时给 `run` 加 `--no-headless`。
- **人机验证一直无法自动通过**：确认脚本把易触发动作包进了 `verify_check`；图片点选 / 复杂滑块建议配置 `--verify-vision-model`（多模态模型）以提高判定准确率。自动解有次数预算（默认 3 次），失败后应改走人工处理，不要无限重试。
- **root 环境**：Chrome 已带 `--no-sandbox`，容器/CI 下可直接运行。
- **多显示器冲突**：若 `:99` 已被其他进程的存活 Xvfb 占用（如上次实例崩溃遗留），后端会自动复用该 Xvfb 并同步清理遗留的 Chrome 窗口，状态栏的 Xvfb 指示灯反映真实运行状态，无需手动干预。

## 🤝 参与贡献

欢迎提交 Issue 与 PR。开发注意事项：

1. 前端代码改动后需运行 `./build.sh` 重新构建（会重新生成 `frontend/src/libApi.json` / `playwrightApi.json` 代码补全索引——**生成文件，勿手动编辑**）。
2. 后端改动请补充 / 更新 `tests/` 下对应测试，并保证全量通过：`uv run pytest`。
3. Chrome 以**有头 + `--no-sandbox`** 运行（root / CI 安全）；每次 `/run` 都会拉起全新临时 `user-data-dir` 浏览器。
4. 本项目无 lint / typecheck 脚本，请保持代码风格与既有文件一致。

## 📄 License

本项目采用 [MIT License](./LICENSE)。

---

**如果你觉得这个项目有用，欢迎 ⭐ Star 与分享！**