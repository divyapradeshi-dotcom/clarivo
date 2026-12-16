from app.config import Settings, get_settings
from app.llm.base import LLMProvider
from app.llm.exceptions import LLMConfigurationError
from app.llm.gemini_provider import GeminiProvider


def get_llm_provider(settings: Settings | None = None) -> LLMProvider:
    """Instantiate and return the configured LLM provider."""
    cfg = settings or get_settings()
    provider_name = (cfg.LLM_PROVIDER or "").strip().lower()

    if provider_name == "gemini":
        return GeminiProvider(
            api_key=cfg.GEMINI_API_KEY,
            model=cfg.GEMINI_MODEL,
            timeout_seconds=cfg.LLM_TIMEOUT_SECONDS,
            max_retries=cfg.LLM_MAX_RETRIES,
        )

    raise LLMConfigurationError(
        f"Unsupported LLM_PROVIDER '{cfg.LLM_PROVIDER}'. Supported providers: gemini."
    )
