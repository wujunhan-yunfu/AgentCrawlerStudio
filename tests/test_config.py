"""backend.config 测试。"""

from __future__ import annotations

import socket
from unittest import mock

import pytest


def test_config_defaults():
    from backend.config import Config

    c = Config()
    assert c.display == ":99"
    assert c.width == 1280
    assert c.height == 800
    assert c.framerate == 30
    assert c.jpeg_quality == 70
    assert c.cdp_port == 9222
    assert c.web_host == "0.0.0.0"
    assert c.web_port == 8080
    assert c.web_prefix == "/"
    assert c.api_prefix == "/api/v1"
    assert c.chrome is None
    assert c.crawler_id == "dev_test"
    assert c.mongo_uri == ""
    assert c.mongo_db == "crawler"
    assert c.llm_provider == "deepseek"
    assert c.llm_model == "deepseek-v4-flash"
    assert c.llm_api_key == ""
    assert c.llm_base_url == ""
    assert c.llm_temperature == 0.2
    assert c.agent_code_timeout == 300.0
    assert c.dev_limit is True
    assert c.max_items == 50
    assert c.max_bytes == 512 * 1024
    # 运行模式(CDC 编排)
    assert c.mode == "dev"
    assert c.run_type == "once"
    assert c.cron == ""
    assert c.run_id == ""
    assert c.webhook_url == ""
    assert c.webhook_secret == ""
    assert c.heartbeat_url == ""
    assert c.heartbeat_interval == 30
    assert c.data_webhook_url == ""
    assert c.data_inline_max_bytes == 1024 * 1024
    assert c.data_webhook_sync is False
    assert c.login_timeout == 300.0
    assert c.source == "editor"
    assert c.headless is None
    assert c.serve is False


def test_static_dir():
    from backend.config import STATIC_DIR

    assert STATIC_DIR.name == "static"


def test_find_chrome_found(monkeypatch):
    from backend.config import find_chrome

    monkeypatch.setattr(
        "backend.config.shutil.which",
        lambda name: "/usr/bin/google-chrome" if name == "google-chrome" else None,
    )
    assert find_chrome() == "/usr/bin/google-chrome"


def test_find_chrome_second(monkeypatch):
    from backend.config import find_chrome

    def fake_which(name):
        return "/usr/bin/chromium" if name == "chromium" else None

    monkeypatch.setattr("backend.config.shutil.which", fake_which)
    assert find_chrome() == "/usr/bin/chromium"


def test_find_chrome_missing(monkeypatch):
    from backend.config import find_chrome

    monkeypatch.setattr("backend.config.shutil.which", lambda name: None)
    with pytest.raises(SystemExit):
        find_chrome()


def test_find_free_port(monkeypatch):
    from backend.config import find_free_port

    class FakeSocket:
        def __init__(self, results):
            self._results = results

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def settimeout(self, t):
            pass

        def connect_ex(self, addr):
            return next(self._results)

        def close(self):
            pass

    # 端口空闲(connect_ex != 0) -> 直接返回 preferred
    monkeypatch.setattr(
        "backend.config.socket.socket", lambda *args: FakeSocket(iter([111]))
    )
    assert find_free_port(9222) == 9222

    # preferred 被占用(connect_ex == 0) -> 递增找到下一个空闲
    results = iter([0, 111])
    monkeypatch.setattr(
        "backend.config.socket.socket", lambda *args: FakeSocket(results)
    )
    assert find_free_port(9000) == 9001


def test_build_config_env(monkeypatch):
    import backend.config as config_mod
    from backend.config import Config, build_config

    monkeypatch.setattr(
        config_mod,
        "PROJECT_ROOT",
        config_mod.PROJECT_ROOT,
    )
    monkeypatch.setenv("XFB_DISPLAY", ":77")
    monkeypatch.setenv("XFB_WIDTH", "1024")
    monkeypatch.setenv("XFB_HEIGHT", "768")
    monkeypatch.setenv("FPS", "15")
    monkeypatch.setenv("JPEG_QUALITY", "50")
    monkeypatch.setenv("CDP_PORT", "9333")
    monkeypatch.setenv("WEB_HOST", "127.0.0.1")
    monkeypatch.setenv("WEB_PORT", "9999")
    monkeypatch.setenv("WEB_PREFIX", "studio/")
    monkeypatch.setenv("API_PREFIX", "api/v2")
    monkeypatch.setenv("CHROME_PATH", "/opt/chrome")
    monkeypatch.setenv("CRAWLER_ID", "crawl_42")
    monkeypatch.setenv("MONGO_URI", "mongodb://x:1")
    monkeypatch.setenv("MONGO_DB", "mydb")
    monkeypatch.setenv("LLM_PROVIDER", "openai")
    monkeypatch.setenv("LLM_MODEL", "gpt-4o")
    monkeypatch.setenv("LLM_API_KEY", "sk-test")
    monkeypatch.setenv("LLM_BASE_URL", "https://example.com/v1/")
    monkeypatch.setenv("LLM_TEMPERATURE", "0.9")
    monkeypatch.setenv("AGENT_CODE_TIMEOUT", "120")
    monkeypatch.setenv("DEV_LIMIT", "0")
    monkeypatch.setenv("MAX_ITEMS", "5")
    monkeypatch.setenv("MAX_BYTES", "1024")
    monkeypatch.setattr("sys.argv", ["prog"])

    c = build_config()
    assert isinstance(c, Config)
    assert c.display == ":77"
    assert c.width == 1024
    assert c.height == 768
    assert c.framerate == 15
    assert c.jpeg_quality == 50
    assert c.cdp_port == 9333
    assert c.web_host == "127.0.0.1"
    assert c.web_port == 9999
    assert c.web_prefix == "/studio"
    assert c.api_prefix == "/api/v2"
    assert c.chrome == "/opt/chrome"
    assert c.crawler_id == "crawl_42"
    assert c.mongo_uri == "mongodb://x:1"
    assert c.mongo_db == "mydb"
    assert c.llm_provider == "openai"
    assert c.llm_model == "gpt-4o"
    assert c.llm_api_key == "sk-test"
    assert c.llm_base_url == "https://example.com/v1/"
    assert c.llm_temperature == 0.9
    assert c.agent_code_timeout == 120.0
    assert c.dev_limit is False
    assert c.max_items == 5
    assert c.max_bytes == 1024


def test_build_config_runmode_env(monkeypatch):
    from backend.config import build_config

    monkeypatch.setenv("MODE", "run")
    monkeypatch.setenv("RUN_TYPE", "cron")
    monkeypatch.setenv("CRON", "*/5 * * * *")
    monkeypatch.setenv("RUN_ID", "run_abc")
    monkeypatch.setenv("WEBHOOK_URL", "https://cdc/api/v1/webhooks/runs")
    monkeypatch.setenv("WEBHOOK_SECRET", "secret")
    monkeypatch.setenv("HEARTBEAT_INTERVAL", "15")
    monkeypatch.setenv("DATA_WEBHOOK_URL", "https://cdc/api/v1/webhooks/data")
    monkeypatch.setenv("DATA_WEBHOOK_SYNC", "1")
    monkeypatch.setenv("LOGIN_TIMEOUT", "120")
    monkeypatch.setenv("SOURCE", "mongo")
    monkeypatch.setenv("HEADLESS", "1")
    monkeypatch.setenv("SERVE", "1")
    monkeypatch.setattr("sys.argv", ["prog"])

    c = build_config()
    assert c.mode == "run"
    assert c.run_type == "cron"
    assert c.cron == "*/5 * * * *"
    assert c.run_id == "run_abc"
    assert c.webhook_url == "https://cdc/api/v1/webhooks/runs"
    assert c.webhook_secret == "secret"
    assert c.heartbeat_interval == 15
    assert c.data_webhook_url == "https://cdc/api/v1/webhooks/data"
    assert c.data_webhook_sync is True
    assert c.login_timeout == 120.0
    assert c.source == "mongo"
    assert c.headless is True
    assert c.serve is True


def test_build_config_runmode_cli(monkeypatch):
    from backend.config import build_config

    monkeypatch.setattr(
        "sys.argv",
        [
            "prog",
            "--mode", "login",
            "--run-type", "cron",
            "--cron", "0 8 * * *",
            "--webhook-url", "https://x/runs",
            "--login-timeout", "90",
            "--no-headless",
            "--no-serve",
        ],
    )
    c = build_config()
    assert c.mode == "login"
    assert c.run_type == "cron"
    assert c.cron == "0 8 * * *"
    assert c.webhook_url == "https://x/runs"
    assert c.login_timeout == 90.0
    assert c.headless is False
    assert c.serve is False


def test_build_config_cli_args(monkeypatch):
    from backend.config import build_config

    monkeypatch.setattr(
        "sys.argv",
        [
            "prog",
            "--display", ":55",
            "--width", "800",
            "--height", "600",
            "--api-prefix", "foo",
            "--web-prefix", "  panel ",
            "--agent-code-timeout", "45",
            "--no-dev-limit",
        ],
    )
    c = build_config()
    assert c.display == ":55"
    assert c.width == 800
    assert c.height == 600
    assert c.api_prefix == "/foo"
    assert c.web_prefix == "/panel"
    assert c.full_api_prefix == "/panel/foo"
    assert c.agent_code_timeout == 45.0
    assert c.dev_limit is False


def test_full_api_prefix():
    """API/WS 前缀随 web_prefix 一起下移(子路径部署), 默认仍为 /api/v1。"""
    from backend.config import Config

    assert Config().full_api_prefix == "/api/v1"
    assert Config(web_prefix="/").full_api_prefix == "/api/v1"
    assert Config(web_prefix="/studio").full_api_prefix == "/studio/api/v1"
    assert Config(web_prefix="/studio", api_prefix="/api/v2").full_api_prefix == "/studio/api/v2"
    assert Config(web_prefix="/a/b", api_prefix="v3").full_api_prefix == "/a/b/v3"
    # api_prefix 置空 = 不要 API 子前缀
    assert Config(api_prefix="/").full_api_prefix == ""
    assert Config(web_prefix="/studio", api_prefix="/").full_api_prefix == "/studio"


def test_join_prefix():
    from backend.config import join_prefix

    assert join_prefix("/", "/api/v1") == "/api/v1"
    assert join_prefix("", "/api/v1") == "/api/v1"
    assert join_prefix("/studio", "/api/v1") == "/studio/api/v1"
    assert join_prefix("/studio/", "api/v1") == "/studio/api/v1"
    assert join_prefix("/studio", "") == "/studio"
    assert join_prefix("/studio", "/") == "/studio"
    assert join_prefix("", "") == "/"
