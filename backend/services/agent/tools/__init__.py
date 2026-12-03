"""爬虫 Agent 工具集: 按职责拆分并统一组装。

- browser.py:   浏览器控制(导航/分析/求值/截图/整体运行)
- http.py:      HTTP 探测(http_request)与通用接口调用(api_request)
- save.py:      内容归档
- content.py:   已保存内容查看(分块读取 read_content / 关键词检索 search_content)
- planning.py:  规划与问卷
- editor.py:    编辑器读写与临时调试

工具基于 langchain_core.tools 构建, 供 deepagents 的 create_deep_agent 装配。
其中 record_plan 与 ask_user 需要访问当前会话, 由 build_tools(session, bridge) 工厂创建。
"""

from __future__ import annotations

from ..bridge import BrowserBridge
from ..session.model import AgentSession, EditorState
from .browser import build_browser_tools
from .content import build_content_tools
from .editor import build_editor_tools
from .http import build_http_tools
from .planning import build_planning_tools
from .save import build_save_tools
from .verify import build_verify_tools


def build_tools(
    session: AgentSession, bridge: BrowserBridge, editor: EditorState | None = None
) -> list:
    """按会话创建工具列表, 始终包含编辑器读写工具(统一 Agent 最终都要写回编辑器)。"""
    tools: list = []
    tools += build_browser_tools(session, bridge)
    tools += build_http_tools()
    tools += build_save_tools(session)
    tools += build_content_tools()
    tools += build_planning_tools(session)
    tools += build_editor_tools(session, bridge, editor)
    tools += build_verify_tools(bridge)
    return tools


__all__ = ["build_tools"]
