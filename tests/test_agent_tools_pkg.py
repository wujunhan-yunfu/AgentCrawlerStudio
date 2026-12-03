"""backend.services.agent.tools 与 backend.services.agent.agent 测试。"""

from __future__ import annotations

import pytest

from conftest import FakeStream
from backend.services.agent.session.event import EventHub
from backend.services.agent.session.model import AgentSession, EditorState


def make_session():
    return AgentSession(id="t1", crawler_id="c", title="T", hub=EventHub())


# --------------------------------------------------------------------------- build_tools


async def test_build_tools_returns_all():
    from backend.services.agent.bridge import BrowserBridge
    from backend.services.agent.tools import build_tools

    session = make_session()
    bridge = BrowserBridge(FakeStream())
    tools = build_tools(session, bridge, editor=EditorState())
    names = sorted(t.name for t in tools)
    assert "archive_content" in names
    assert "read_content" in names
    assert "search_content" in names
    assert "ask_user" in names
    assert "record_plan" in names
    assert "browser_navigate" in names
    assert "browser_pages" in names
    assert "browser_evaluate" in names
    assert "page_analyze" in names
    assert "browser_network" in names
    assert "browser_screenshot" in names
    assert "browser_run_code" in names
    assert "http_request" in names
    assert "api_request" in names
    assert "get_editor_code" in names
    assert "debug_code" in names
    assert "set_editor_code" in names
    assert "detect_verification" in names
    assert "solve_verification" in names
    assert "verify_status" in names
    assert len(tools) == 20


def test_validation_is_sampling_based():
    """验证/跑通必须小范围抽样, 多类型按类型抽样, 不得全量运行。"""
    from backend.services.agent.bridge import BrowserBridge
    from backend.services.agent.prompts import SYSTEM_PROMPT
    from backend.services.agent.tools import build_tools

    assert "小范围抽样" in SYSTEM_PROMPT
    assert "严禁全量运行" in SYSTEM_PROMPT
    assert "每种类型至少各抽 2~3 条" in SYSTEM_PROMPT

    tools = {
        t.name: t
        for t in build_tools(
            make_session(), BrowserBridge(FakeStream()), editor=EditorState()
        )
    }
    for name in ("browser_run_code", "debug_code"):
        desc = tools[name].description
        assert "严禁全量运行" in desc
        assert "每种各抽 2~3 条" in desc
    assert "验证阶段须小范围抽样" in tools["record_plan"].description


# --------------------------------------------------------------------------- build_agent


def test_build_agent(monkeypatch):
    from backend.services.agent import agent as agent_mod

    cfg = type("Cfg", (), {"llm_api_key": "sk-x"})()
    session = make_session()
    bridge = type("B", (), {})()
    calls = {}
    monkeypatch.setattr(agent_mod, "build_chat_model", lambda cfg: "MODEL")
    monkeypatch.setattr(
        agent_mod, "build_tools", lambda s, b, editor=None: ["TOOL"]
    )
    monkeypatch.setattr(agent_mod, "get_checkpointer", lambda cfg: "CHECKPOINTER")
    monkeypatch.setattr(
        agent_mod,
        "create_deep_agent",
        lambda **kw: (calls.update(kw), kw)[1],
    )
    result = agent_mod.build_agent(cfg, session, bridge, editor=None)
    assert result["model"] == "MODEL"
    assert result["tools"] == ["TOOL"]
    assert result["checkpointer"] == "CHECKPOINTER"
    assert result["system_prompt"] == agent_mod.SYSTEM_PROMPT
    assert result["backend"] is agent_mod.AGENT_BACKEND
    assert result["name"] == "crawler-agent"
    assert len(result["middleware"]) == 3
