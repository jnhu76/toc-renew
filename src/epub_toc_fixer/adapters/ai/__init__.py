"""AI provider factory."""

from __future__ import annotations

import logging

from ...config import config
from ...ports.ai_reconciler import AiReconciler
from .disabled import DisabledAiReconciler
from .fake import FakeAiReconciler

logger = logging.getLogger(__name__)


def create_ai_reconciler(
    provider: str | None = None,
    model: str | None = None,
    base_url: str | None = None,
    api_key: str | None = None,
) -> AiReconciler:
    """Create an AI reconciler based on configuration.

    Args:
        provider: AI provider name (off, openai, openai-compatible, ollama).
        model: Model name.
        base_url: Custom base URL for OpenAI-compatible APIs.
        api_key: API key.

    Returns:
        AI reconciler instance.
    """
    provider = provider or config.ai_provider
    model = model or config.ai_model
    base_url = base_url or config.ai_base_url
    api_key = api_key or config.ai_api_key

    if provider == "off":
        return DisabledAiReconciler()

    if provider == "fake":
        return FakeAiReconciler()

    if provider in ("openai", "openai-compatible", "ollama"):
        try:
            from .pydantic_ai_provider import PydanticAiProvider

            model_name = model or "gpt-4o-mini"
            if provider == "ollama":
                model_name = f"ollama:{model_name}"
            elif provider == "openai-compatible":
                model_name = f"openai:{model_name}"
            else:
                model_name = f"openai:{model_name}"

            return PydanticAiProvider(
                model=model_name,
                base_url=base_url,
                api_key=api_key,
                temperature=config.ai_temperature,
                max_retries=config.ai_max_retries,
                timeout=config.ai_timeout_seconds,
            )
        except ImportError:
            logger.warning("pydantic-ai 未安装, 回退到 disabled provider")
            return DisabledAiReconciler()

    logger.warning("未知 AI provider: %s, 使用 disabled", provider)
    return DisabledAiReconciler()
