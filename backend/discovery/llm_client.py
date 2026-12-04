"""Optional LLM integration layer using environment variables only (never hardcoded keys)."""

import logging
import os

logger = logging.getLogger("coding_task_factory.discovery.llm")


class OptionalLLMClient:
    """Thin, optional wrapper for LLM-assisted discovery when explicitly enabled.

    The pipeline remains 100% functional without an LLM via deterministic analysis.
    """

    def __init__(self, enabled: bool = False, model_name: str = "gemini-2.5-flash") -> None:
        self.enabled = enabled
        self.model_name = model_name
        self.provider: str | None = None
        self._api_key: str | None = None

        if not self.enabled:
            return

        if os.environ.get("GEMINI_API_KEY"):
            self.provider = "gemini"
            self._api_key = os.environ["GEMINI_API_KEY"]
        elif os.environ.get("ANTHROPIC_API_KEY"):
            self.provider = "anthropic"
            self._api_key = os.environ["ANTHROPIC_API_KEY"]
        elif os.environ.get("OPENAI_API_KEY"):
            self.provider = "openai"
            self._api_key = os.environ["OPENAI_API_KEY"]
        else:
            logger.info("No LLM API key found in environment; using deterministic discovery.")

    @property
    def is_available(self) -> bool:
        """Return True only if LLM mode is enabled and an API key is configured."""
        return self.enabled and self._api_key is not None and self.provider is not None

    def generate_suggestions(self, summary_prompt: str) -> str | None:
        """Optional hook to request additional feature ideas without sending private secrets."""
        if not self.is_available:
            return None
        # Only high-level public architecture metadata is ever passed; never credentials or raw secrets.
        logger.info("LLM provider '%s' (%s) available for optional enrichment.", self.provider, self.model_name)
        return None
