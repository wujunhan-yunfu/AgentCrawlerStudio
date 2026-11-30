"""backend.services.agent.core (llm / fs / text) 测试。"""

from __future__ import annotations

import pytest


# --------------------------------------------------------------------------- llm


def test_resolve_base_url():
    from backend.services.agent.core.llm import resolve_base_url

    cfg = _cfg()
    cfg.llm_base_url = " https://gate.example.com/v1/ "
    assert resolve_base_url(cfg) == "https://gate.example.com/v1"
    cfg.llm_base_url = ""
    cfg.llm_provider = "deepseek"
    assert resolve_base_url(cfg) == "https://api.deepseek.com/v1"
    cfg.llm_provider = "dashscope"
    assert resolve_base_url(cfg) == "https://dashscope.aliyuncs.com/compatible-mode/v1"
    cfg.llm_provider = "openai"
    assert resolve_base_url(cfg) is None
    cfg.llm_provider = "unknown"
    assert resolve_base_url(cfg) is None


def test_llm_default_headers_disable_zstd():
    from backend.services.agent.core.llm import llm_default_headers

    headers = llm_default_headers()
    # 网关可能错误标记 zstd, 客户端不能声明支持, 否则 httpx 解码会抛
    # DecodingError: zstd decompressor error: Unknown frame descriptor
    assert "zstd" not in headers["Accept-Encoding"]
    # br 需要 brotli 解码器(brotli 已是项目依赖), 安装后 CDN 的 brotli 响应才能被解压
    assert headers["Accept-Encoding"] == "gzip, deflate, br"

    import httpx._decoders as decoders

    assert "br" in decoders.SUPPORTED_DECODERS, "brotli 解码器缺失, 模型请求不能声明 br"


def test_build_chat_model_no_key():
    from backend.services.agent.core.llm import build_chat_model

    cfg = _cfg()
    cfg.llm_api_key = ""
    with pytest.raises(RuntimeError, match="LLM API Key"):
        build_chat_model(cfg)
    cfg.llm_api_key = "   "
    with pytest.raises(RuntimeError, match="LLM API Key"):
        build_chat_model(cfg)


def test_build_chat_model(monkeypatch):
    from backend.services.agent.core.llm import build_chat_model

    captured = {}

    class FakeChatOpenAI:
        def __init__(self, **kwargs):
            captured.update(kwargs)

    # langchain_openai 在 build_chat_model 内部 import
    import langchain_openai as _lo

    monkeypatch.setattr(_lo, "ChatOpenAI", FakeChatOpenAI)

    cfg = _cfg()
    cfg.llm_api_key = "sk-123"
    cfg.llm_model = "deepseek-v4-flash"
    cfg.llm_provider = "deepseek"
    cfg.llm_temperature = 0.5
    model = build_chat_model(cfg)
    assert model is not None
    assert captured["model"] == "deepseek-v4-flash"
    assert captured["temperature"] == 0.5
    assert captured["base_url"] == "https://api.deepseek.com/v1"
    accept_encoding = captured["default_headers"]["Accept-Encoding"]
    assert "zstd" not in accept_encoding
    assert "gzip" in accept_encoding


# --------------------------------------------------------------------------- fs


def test_agent_fs_paths():
    from backend.services.agent.core.fs import (
        AGENT_BACKEND_DIR,
        AGENT_SAVED_DIR,
        agent_real_path,
        agent_virtual_path,
    )

    real = agent_real_path(AGENT_SAVED_DIR)
    assert str(real).endswith("agent_saved")
    real2 = agent_real_path(AGENT_BACKEND_DIR)
    assert str(real2).endswith("agent_backend")

    # 虚拟路径 <-> 真实路径互转
    vp = agent_virtual_path(real / "x.txt")
    assert vp == "/agent_saved/x.txt"
    assert agent_real_path(vp) == real / "x.txt"


def test_agent_virtual_path_outside_root():
    from backend.services.agent.core.fs import agent_virtual_path

    # tmp 目录之外的路径回退为文件名
    out = agent_virtual_path("/etc/passwd")
    assert out == "passwd"


def test_agent_sanitize():
    from backend.services.agent.core.fs import AGENT_TMP_ROOT, agent_sanitize

    real = str(AGENT_TMP_ROOT)
    text = f"路径: {real}/saved/content.txt 完成"
    out = agent_sanitize(text)
    assert real not in out
    assert "/saved/content.txt" in out


# --------------------------------------------------------------------------- text


def test_cap_text():
    from backend.services.agent.core.text import cap_text

    assert cap_text("hello", 10) == "hello"
    assert cap_text("hello", 3) == "hel\n...[已截断, 共 5 字符]"
    assert cap_text(12345, 100) == "12345"
    assert cap_text(None, 100) == "None"


def test_collapse_cr():
    from backend.services.agent.core.text import collapse_cr

    # 无 \r 原样返回
    assert collapse_cr("a\nb") == "a\nb"
    # tqdm 风格: 每行只保留最后一帧
    frames = "\r进度:   0%|  | 0/3\r进度:  50%|# | 1/3\r进度: 100%|##| 3/3\n结果: ok\n"
    assert collapse_cr(frames) == "进度: 100%|##| 3/3\n结果: ok\n"
    # CRLF 行不能被清空
    assert collapse_cr("a\r\nb\r\n") == "a\nb\n"
    # 非字符串入参
    assert collapse_cr(None) == "None"


def _cfg():
    from backend.config import Config

    return Config()
