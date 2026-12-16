from abc import ABC, abstractmethod
from typing import TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T", bound=BaseModel)


class LLMGenerationConfig(BaseModel):
    """Provider-agnostic generation configuration."""

    temperature: float = Field(default=0.0, ge=0.0, le=2.0)
    max_output_tokens: int | None = Field(default=None, ge=1)
    timeout_seconds: float | None = Field(default=None, gt=0.0)
    max_retries: int | None = Field(default=None, ge=0)


class LLMProvider(ABC):
    """Abstract base class for structured-output LLM providers."""

    @abstractmethod
    def generate_structured_output(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_model: type[T],
        config: LLMGenerationConfig | None = None,
    ) -> T:
        """Generate and validate a structured response against a Pydantic model."""
