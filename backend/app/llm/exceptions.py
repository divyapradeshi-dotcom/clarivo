class LLMError(Exception):
    """Base exception for all LLM integration errors."""


class LLMConfigurationError(LLMError):
    """Raised when LLM provider configuration is missing or invalid."""


class LLMAuthenticationError(LLMError):
    """Raised when provider authentication fails (e.g., invalid API key)."""


class LLMRateLimitError(LLMError):
    """Raised when the provider rejects a request due to rate or quota limits."""


class LLMTimeoutError(LLMError):
    """Raised when an LLM request exceeds the configured timeout."""


class LLMNetworkError(LLMError):
    """Raised on transient network or upstream server failures."""


class LLMResponseValidationError(LLMError):
    """Raised when the LLM returns an empty, malformed, or schema-invalid response."""
