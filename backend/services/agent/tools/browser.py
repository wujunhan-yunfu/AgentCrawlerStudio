"""浏览器控制工具: 导航 / 页面分析 / JS 求值 / 截图 / 整体运行爬虫脚本。

依赖 BrowserBridge 把真实浏览器能力暴露给 Agent。
"""

from __future__ import annotations

import asyncio
import base64
import io
import json

from langchain_core.tools import tool

from ...browser import BrowserBusy
from ..core.fs import agent_sanitize, agent_saved_summary
from ..core.text import cap_text, collapse_cr
from ..session.model import AgentSession
from ..bridge import BrowserBridge
from ..login import LoginGate

_MAX_BODY = 6000
_MAX_SHOT_WIDTH = 1280
_SHOT_JPEG_QUALITY = 72


def _encode_shot(data: bytes) -> tuple[str, str]:
    """把原始截图压缩成适合模型查看的 (base64, mime)。

    PNG 截图体积大, 优先缩放并转 JPEG 以降低 token/带宽; Pillow 处理失败时
    回退为原始 PNG, 保证截图仍能交给模型。
    """
    try:
        from PIL import Image

        with Image.open(io.BytesIO(data)) as im:
            im = im.convert("RGB")
            if im.width > _MAX_SHOT_WIDTH:
                ratio = _MAX_SHOT_WIDTH / im.width
                im = im.resize((_MAX_SHOT_WIDTH, max(1, int(im.height * ratio))))
            buf = io.BytesIO()
            im.save(buf, "JPEG", quality=_SHOT_JPEG_QUALITY)
        return base64.b64encode(buf.getvalue()).decode(), "image/jpeg"
    except Exception:  # noqa: BLE001
        return base64.b64encode(data).decode(), "image/png"


def build_browser_tools(session: AgentSession, bridge: BrowserBridge) -> list:
    """浏览器相关工具: 导航/列页/求值/截图/分析/整体运行。"""

    @tool
    async def browser_navigate(url: str, new_page: bool = False) -> str:
        """控制项目内置的浏览器导航到指定 URL。

        这是 Agent 操控浏览器的基础工具。导航成功后浏览器会停留在该页面,
        可用 page_analyze / browser_evaluate 继续分析页面源码。
        若判断目标站需要登录, 请先用 page_analyze 判断, 再考虑登录流程。
        Args:
            url: 要导航的目标 URL。
            new_page: 是否在新标签页打开, 默认 False(当前活动页)。
        Returns:
            成功返回当前页面 URL 与标题, 失败返回错误信息。
        """
        try:
            result = await bridge.navigate(url, new_page)
            return f"已导航到 {result.get('url')}, 标题: {result.get('title') or '(无标题)'}"
        except Exception as exc:  # noqa: BLE001
            return f"导航失败: {exc}"

    @tool
    async def browser_pages() -> str:
        """列出浏览器当前打开的所有标签页(URL 与标题)。

        用于了解当前浏览器状态, 判断是否已有目标页面, 或是否需要打开新页面。
        Args:
            无参数, 直接获取当前浏览器所有标签页。
        Returns:
            列表字符串, 每行一个标签页: "- 标题: URL"。
        """
        try:
            pages = await bridge.pages()
            if not pages:
                return "当前没有打开的标签页"
            return "\n".join(
                f"- {p.get('title') or '(无标题)'}: {p.get('url')}" for p in pages
            )
        except Exception as exc:  # noqa: BLE001
            return f"获取标签页失败: {exc}"

    @tool
    async def browser_evaluate(expression: str) -> str:
        """在当前活动页面执行一段 JavaScript 表达式, 返回执行结果。

        用于读取页面动态数据(如 window 全局变量、localStorage、接口返回值、
        渲染后的 DOM 内容等), 适合处理需登录或 JS 动态渲染后才能获取的数据。
        表达式结果必须是 JSON 可序列化或字符串; 返回 JSON.stringify 的结果。
        Args:
            expression: JavaScript 表达式, 可直接访问 window / document / DOM。
        Returns:
            执行结果字符串, 或错误信息。
        """
        result = await bridge.evaluate(expression)
        if not result.get("ok"):
            return f"执行失败: {result.get('error') or '未知错误'}"
        item = result.get("item") or {}
        return cap_text(item.get("v") or item.get("description") or "", _MAX_BODY)

    @tool
    async def page_analyze() -> str:
        """分析当前页面结构, 返回 JSON(URL/标题/链接/表单/按钮/脚本/是否需登录等)。

        用于判断: (1) 该站是否需要登录(密码输入框/登录 URL/鉴权); (2) 数据是
        静态 HTML 还是 JS 动态渲染(决定用 httpx 直接抓还是用浏览器渲染);
        (3) 候选数据入口(列表链接/翻页/接口)。返回 JSON 字符串。
        Args:
            无参数, 直接分析当前浏览器活动页面。
        Returns:
            JSON 字符串, 包括 URL/标题/链接/表单/按钮/脚本/是否需登录等信息, 或错误信息。
        """
        result = await bridge.analyze_page()
        if not result.get("ok"):
            return f"页面分析失败: {result.get('error')}"
        return json.dumps(result.get("analysis"), ensure_ascii=False, indent=2)

    @tool
    async def browser_network(limit: int = 50, url_filter: str = "") -> str:
        """查看当前页面最近的网络请求(XHR/Fetch 等), 用于发现数据接口。

        在页面加载/翻页/点击后调用, 可按 URL 片段过滤。返回方法/URL/状态/类型/
        大小/耗时摘要; 只用于定位接口, 不要把它当作全量抓包。发现接口后可用
        api_request 带着必要请求头进一步验证, 能直连接口时优先走 HTTP, 减少浏览器渲染。
        Args:
            limit: 最多返回条数, 默认 50, 最大 200。
            url_filter: 可选 URL 子串过滤(如 /api/、list)。
        Returns:
            JSON 数组字符串; 无记录时返回空数组提示。
        """
        try:
            items = bridge.network_recent(limit, url_filter)
        except Exception as exc:  # noqa: BLE001
            return f"获取网络请求失败: {exc}"
        if not items:
            return "[]（当前没有匹配的网络请求，请先导航/触发页面请求）"
        return json.dumps(items, ensure_ascii=False, indent=2)

    @tool
    async def browser_screenshot() -> list:
        """截取当前浏览器活动页面的画面, 作为图片直接交给模型查看(多模态)。

        当仅凭 DOM/文本无法确定前端真实情况时使用: 页面布局错位、元素被遮挡或不可见、
        弹窗/验证/登录框的具体样式、渲染结果与预期不符、不确定该点击画面哪个位置等。
        这是"用眼睛看"的手段, 不要用它替代 page_analyze / browser_evaluate:
        能用 DOM/文本确定的信息优先用那些工具, 只在确实需要看画面时截图。
        返回的截图会压缩后随工具结果一起给你, 你可在下一轮直接看到画面内容。
        Args:
            无参数, 直接截取当前浏览器活动页面。
        Returns:
            图片内容块列表(含页面说明), 截取失败时返回错误说明字符串。
        """
        try:
            data = await bridge.screenshot()
        except Exception as exc:  # noqa: BLE001
            return f"截图失败: {exc}"
        if not data:
            return "截图失败: 未获取到画面(浏览器可能尚未打开页面)"
        b64, mime = _encode_shot(data)
        return [
            {
                "type": "text",
                "text": f"当前活动页面截图({mime}, 原始 {len(data)} 字节), 请结合画面判断:",
            },
            {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}},
        ]

    @tool
    async def browser_run_code(code: str, restart: bool = True) -> str:
        """执行一段完整的 Python 爬虫脚本(playwright 自动化代码)。

        用于复杂爬取流程的整体运行: 登录->翻页->提取->保存。
        默认(restart=True)每次执行会重启全新无痕浏览器; 代码内可直接使用
        page / context / browser 对象, 以及内置函数 save_page() / save_content() /
        limit_items() / get_login_ticket() / set_login_ticket() / verify_check()。
        脚本为 async 风格, 使用这些对象/函数时需加 await(如 `await page.goto(url)`、
        `await save_page()`; verify_check 用 `async with verify_check() as vc:` 包裹),
        顶层 await 直接可用。小范围验证/试错优先用 debug_code
        只跑最小代码块, 代码块拼接完成后再用本工具整体运行确认与正式抓取。
        **代码运行在受限沙箱**: 禁止使用 open(), 禁止导入 importlib / os / pathlib /
        shutil / subprocess / io / tempfile / glob / sys / builtins / pkgutil 等被禁模块,
        也禁止用 __import__ 绕过; 文件读写只能通过 save_content / save_page,
        查看已保存内容用 read_content / search_content。命中禁用能力会直接运行失败。
        **验证/跑通测试严禁全量运行**: 列表 ≤2 页(或 ≤20 条)、详情 ≤5 条、请求尽量
        ≤20 次; 存在多类型(多栏目/多分类/多套模板)时每种各抽 2~3 条; 循环/分页用
        limit_items 或显式上限截断; 只有用户明确要求"正式跑全量"时才可全量。
        多次"分批"验证也算变相全量, 同样要按抽样量控制。
        人机验证(滑块/我是真人/点选等)运行期过检: 把易触发验证的动作(登录提交、
        翻页/加载更多等)包进 `async with verify_check(...)`——触发即在运行中自动尝试通过,
        不弹窗; 限次未过抛 VerificationFailed 结束本次运行; 按页降级用外层
        try/except VerificationFailed 捕获后跳过该页(详见 verify_check 用法)。
        restart=False 时复用当前浏览器(不重启), 保留登录态/已打开页面, 用于登录后
        探查凭据、注入测试等需在"同一浏览器内连续操作"的场景(见登录必选流程)。
        开发测试模式只约束遍历/抽样(用 limit_items 限制循环长度),
        save_content / save_page 始终保存全量数据; 保存内容不进入上下文,
        工具结果只返回虚拟路径与大小, 需要查看时用 read_content 分批读取或
        search_content 检索关键词, 禁止把完整大文件塞进对话。
        代码里的 print 输出会随结果返回, 保存的内容只记录虚拟路径。
        保存纪律: 用户未明确要求时每个页面/同一份数据只保存一次, 默认用 JSON 一种格式
        (save_content fmt="json"), 仅当 JSON 无法表达或用户明确指定时才改用其它格式;
        直接抓取多媒体文件时转 base64 存入 JSON 并附源文件地址。
        脚本内可直接调用 page_login(method) 引导用户交互登录(扫码/账密/验证码),
        method 必填且必须显式指定 qr/account/sms 之一, 不支持 auto;
        以及 get_login_ticket(host) / set_login_ticket(ticket, host)
        复用与保存登录凭据: get_login_ticket 只从 MongoDB 读取指定 host 下储存的
        ticket 返回(返回 None 表示无凭据), 不注入浏览器、不做任何处理;
        set_login_ticket 只把传入的 ticket 值直接储存在指定 host 下(crawler_id 关联),
         不提取浏览器登录态、不做任何处理; ticket 如何注入浏览器由业务代码自行实现,
         直接用 playwright 对象:
         cookies 用 `await context.add_cookies(...)`, localStorage/sessionStorage 用
         `await page.evaluate("localStorage.setItem(...)")` 注入;
         登录成功后提取凭据建议用 `await capture_login_state()`(含 HttpOnly cookie 多路径
         采集 + credentials 分类, 覆盖 cookie 与 localStorage/sessionStorage 中的
         token/jwt, 鉴权头来源不一定是 cookie)。
         保存凭据必须先过滤: 存储中的 cookie/storage 常混有临时凭据(一次性 nonce/防跨站
         token)、已过期或即将过期的凭据、统计埋点类无关字段, 整套快照原样保存后下次注入
         会导致登录失败甚至被风控识别为异常; 应只保留真正出现在带权限请求里的鉴权凭据
         (核心会话 cookie + token), 剔除统计/第三方域/空值 cookie 与无关 storage 键,
         过滤后的凭据用 restart=True 全新浏览器注入验证无用户干预登录成功后再定稿保存。
        需要登录时脚本登录段必须按**登录必选流程**编写: 先 get_login_ticket(host) 复用凭据 →
        取到则访问目标站→注入→page.reload() 刷新生效→校验; 取不到或凭据失效(先清空已注入信息
        context.clear_cookies() / localStorage.clear())则 page_login 自动导航登录页交互登录 →
         每次登录成功后都用 playwright 提取凭据(先过滤临时/失效/无关项, 再保存)并
         set_login_ticket(ticket, host) 保存, 这样脚本
         只需登录一次, 之后每次运行自动复用凭据。page_login 仅负责唤起用户登录, 不会自动保存凭据,
         保存必须由业务代码显式调用 set_login_ticket 完成。
        注意: get_login_ticket 读取的凭据不完全可信, 注入刷新后需在目标站页面校验登录是否
        生效; 同一份旧凭据连续 3 次无法正常登录应立即弃用并清空注入, 改走 page_login 重新登录。
        Args:
            code: Python 源码字符串, 可直接使用内置浏览器对象与函数
            restart: 是否在运行前重启全新无痕浏览器, 默认 True; False 时复用当前浏览器
        Returns:
            执行结果字符串, 包括 ok/输出/错误/已保存文件的虚拟路径等(不含文件内容)
        """
        try:
            result = await bridge.run_code(
                code, login_gate=LoginGate(session, bridge), restart=restart
            )
        except asyncio.TimeoutError:
            return (
                f"运行失败: 脚本执行超时({bridge.code_timeout:g}s), "
                "请缩小验证范围或调整 --agent-code-timeout 后重试"
            )
        except BrowserBusy as exc:
            return f"运行失败: {exc}"
        except Exception as exc:  # noqa: BLE001
            return f"运行失败: {type(exc).__name__}: {exc}"
        saved = result.get("saved") or []
        if saved:
            session.emit({"type": "saved", "saved": saved})
        out = agent_sanitize(collapse_cr(result.get("output") or ""))
        err = agent_sanitize(collapse_cr(result.get("error") or ""))
        parts = [f"ok={result.get('ok')}"]
        if out:
            parts.append(f"输出:\n{cap_text(out, 3000)}")
        if err:
            parts.append(f"错误:\n{cap_text(err, 3000)}")
        if saved:
            parts.append(
                f"已保存 {len(saved)} 项内容(完整内容不进入上下文, 仅返回路径):\n"
                f"{agent_saved_summary(saved)}"
            )
        return "\n".join(parts)

    return [
        browser_navigate,
        browser_pages,
        browser_evaluate,
        page_analyze,
        browser_network,
        browser_screenshot,
        browser_run_code,
    ]
