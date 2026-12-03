"""编辑器读写工具: 读取/回写前端编辑器代码 + 临时脚本调试。"""

from __future__ import annotations

import asyncio
import uuid

from langchain_core.tools import tool

from ...browser import BrowserBusy
from ..core.fs import (
    AGENT_BACKEND_DIR,
    agent_real_path,
    agent_sanitize,
    agent_saved_summary,
    agent_virtual_path,
)
from ..core.text import cap_text, collapse_cr
from ..session.model import AgentSession, EditorState
from ..bridge import BrowserBridge
from ..login import LoginGate


def build_editor_tools(
    session: AgentSession, bridge: BrowserBridge, editor: EditorState | None = None
) -> list:
    """编辑器相关工具: 读代码 / 临时脚本调试 / 回写代码。"""

    @tool
    async def get_editor_code() -> str:
        """读取用户当前在前端代码编辑器中的完整代码。

        统一 Agent 的第一步: 先读编辑器里的代码, 再判断用户是要采集数据还是要
        修改/优化这段代码。返回的是 Python 源码字符串。
        Args:
            无参数, 直接读取前端编辑器中的代码。
        Returns:
            Python 源码字符串, 或提示编辑器为空。
        """
        code = editor.get() if editor is not None else ""
        if not code:
            return "(编辑器当前为空, 无代码)"
        return code

    @tool
    async def debug_code(code: str, filename: str = "") -> str:
        """把一段待验证的 Python 代码写成临时调试脚本并立即在项目浏览器中运行。

        这是 Agent 修改编辑器前的「临时脚本调试」工具: 在改动编辑器之前, 先把
        待验证/待调试的代码写到虚拟文件系统 /agent_backend/ 下的临时脚本里运行,
        通过输出/报错反复迭代; 确认跑通后再用 set_editor_code 一次性同步到编辑器。
        临时脚本不会影响前端编辑器内容。脚本为 async 风格, 使用 page/context/
        browser 及内置函数时需加 await(如 `await page.goto(url)`)。
        调试片段输出保持精简(只 print 关键结果/断言即可), 不需要加进度条。
        **代码运行在受限沙箱**: 禁止使用 open(), 禁止导入 importlib / os / pathlib /
        shutil / subprocess / io / tempfile / glob / sys / builtins / pkgutil 等被禁模块,
        也禁止用 __import__ 绕过; 文件读写只能通过 save_content / save_page。
        保存内容不进入上下文, 结果只返回虚拟路径;
        需要查看保存内容时用 read_content 分批读取或 search_content 检索。
        验证/跑通测试必须小范围抽样, 严禁全量运行: 列表 ≤2 页(或 ≤20 条)、详情 ≤5 条,
        存在多类型(多栏目/多分类/多套模板)时每种各抽 2~3 条; 循环/分页用 limit_items
        或显式上限截断, 不要为了验证把整站/全量数据跑一遍。
        Args:
            code: Python 源码字符串, 可直接使用内置浏览器对象与函数。
            filename: 可选临时脚本文件名(默认自动生成 debug_*.py)。
        Returns:
            临时脚本路径与运行结果(ok/输出/错误)。
        """
        name = (filename or "").strip() or f"debug_{uuid.uuid4().hex[:6]}.py"
        if not name.endswith(".py"):
            name += ".py"
        try:
            real = agent_real_path(AGENT_BACKEND_DIR) / name
            real.parent.mkdir(parents=True, exist_ok=True)
            real.write_text(code, encoding="utf-8")
            vpath = agent_virtual_path(real)
        except Exception as exc:  # noqa: BLE001
            return f"临时脚本生成失败: {exc}"
        session.emit({"type": "debug_script", "path": vpath, "name": name})
        try:
            result = await bridge.run_code(
                code, login_gate=LoginGate(session, bridge)
            )
        except asyncio.TimeoutError:
            return (
                f"临时脚本: {vpath}\n运行失败: 执行超时({bridge.code_timeout:g}s, "
                "可用 --agent-code-timeout 调整)"
            )
        except BrowserBusy as exc:
            return f"临时脚本: {vpath}\n运行失败: {exc}"
        except Exception as exc:  # noqa: BLE001
            return f"临时脚本: {vpath}\n运行失败: {type(exc).__name__}: {exc}"
        saved = result.get("saved") or []
        if saved:
            session.emit({"type": "saved", "saved": saved})
        out = agent_sanitize(collapse_cr(result.get("output") or ""))
        err = agent_sanitize(collapse_cr(result.get("error") or ""))
        parts = [f"临时脚本: {vpath}", f"ok={result.get('ok')}"]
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

    @tool
    async def set_editor_code(code: str) -> str:
        """把最终/优化后的代码写回用户的前端代码编辑器。

        无论采集还是改代码, 任务交付都必须调用本工具把完整可复用的脚本写回编辑器,
        用户可立即查看/再运行。code 为完整的 Python 源码。
        注意: 只有在临时脚本(debug_code)验证跑通后才调用本工具一次性同步到编辑器,
        不要在调试过程中反复回写; 前端会展示每次写回相对上一次修改/源文件的差异。
        Args:
            code: Python 源码字符串, 由 Agent 修改/调试后生成。
        Returns:
            提示已写回编辑器, 及代码长度。
        """
        if editor is None:
            return "编辑器不可用"
        editor.set(code)
        session.emit(
            {
                "type": "editor_code",
                "code": code,
                "base": getattr(editor, "base_code", ""),
            }
        )
        return f"已写回编辑器, 共 {len(code)} 字符"

    return [get_editor_code, debug_code, set_editor_code]
