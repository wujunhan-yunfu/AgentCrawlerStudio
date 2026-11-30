"""爬虫 Agent 的 LLM 构建: 基于配置创建 OpenAI 兼容聊天模型。

支持任意 OpenAI 兼容接口(deepseek / dashscope / openai / 自建网关),
通过 config 中的 provider / base_url / api_key / model / temperature 控制。
"""

from __future__ import annotations

from ....config import Config

_PROVIDER_BASE_URLS = {
    "deepseek": "https://api.deepseek.com/v1",
    "dashscope": "https://dashscope.aliyuncs.com/compatible-mode/v1",
    "openai": None,
}

# 模型调用显式声明 Accept-Encoding:
# - 声明 br: httpx 只有在能 import brotli 时才会解压 brotli; 项目已把 brotli 列为依赖,
#   否则 CDN 返回的 brotli 响应体(首字节常为 0x8b)会原样进入 JSON 解析, 报
#   UnicodeDecodeError: 'utf-8' codec can't decode byte 0x8b in position 0。
# - 不声明 zstd: 运行时若装了 zstandard, httpx 默认会带上 zstd; 而 DeepSeek 前置的
#   CDN/网关偶发把非 zstd 响应标记成 Content-Encoding: zstd, 解码时报
#   DecodingError: zstd decompressor error: Unknown frame descriptor。
LLM_ACCEPT_ENCODING = "gzip, deflate, br"


def llm_default_headers() -> dict[str, str]:
    """模型 HTTP 请求的默认头: 只声明客户端能可靠解码的压缩编码。"""
    return {"Accept-Encoding": LLM_ACCEPT_ENCODING}


def resolve_base_url(cfg: Config) -> str | None:
    """按 provider 推断默认 base URL, 用户显式指定时优先。"""
    if cfg.llm_base_url.strip():
        return cfg.llm_base_url.strip().rstrip("/")
    return _PROVIDER_BASE_URLS.get(cfg.llm_provider)


def build_chat_model(cfg: Config):
    """构建 ChatOpenAI 实例。

    Raises:
        RuntimeError: 未配置 API Key 或 provider 不支持。
    """
    api_key = cfg.llm_api_key.strip()
    if not api_key:
        raise RuntimeError(
            "未配置 LLM API Key, 无法启动爬虫 Agent。"
            "请在启动后端时通过 --llm-api-key 或环境变量 LLM_API_KEY 指定"
            "(示例: --llm-api-key sk-xxx --llm-model deepseek-chat)。"
        )
    from langchain_openai import ChatOpenAI
    from pydantic import SecretStr

    return ChatOpenAI(
        model=cfg.llm_model,
        api_key=SecretStr(api_key),
        base_url=resolve_base_url(cfg),
        temperature=cfg.llm_temperature,
        timeout=120,
        max_retries=2,
        default_headers=llm_default_headers(),
    )
