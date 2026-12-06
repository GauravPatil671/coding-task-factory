"""Shared optional LLM client supporting Gemini, Anthropic, and OpenAI via env vars."""

import json
import logging
import os
import re
from typing import Any

from dotenv import load_dotenv

logger = logging.getLogger("coding_task_factory.llm")

_JSON_BLOCK_RE = re.compile(r"```(?:json)?\s*(.*?)```", re.DOTALL | re.IGNORECASE)


class LLMClient:
    """Optional multi-provider LLM client.

    Reads API keys strictly from environment variables (or a gitignored .env file):
      1. GEMINI_API_KEY (recommended — uses google-genai)
      2. ANTHROPIC_API_KEY (uses anthropic)
      3. OPENAI_API_KEY (uses openai)
    """

    def __init__(self, enabled: bool = False, model_name: str | None = None) -> None:
        load_dotenv()
        self.enabled = enabled
        self.provider: str | None = None
        self.model_name: str | None = model_name
        self._api_key: str | None = None

        if not self.enabled:
            return

        if os.environ.get("GEMINI_API_KEY"):
            self.provider = "gemini"
            self._api_key = os.environ["GEMINI_API_KEY"]
            self.model_name = model_name or os.environ.get("CTF_LLM_MODEL", "gemini-3.5-flash-lite")
        elif os.environ.get("ANTHROPIC_API_KEY"):
            self.provider = "anthropic"
            self._api_key = os.environ["ANTHROPIC_API_KEY"]
            self.model_name = model_name or os.environ.get("CTF_LLM_MODEL", "claude-3-5-sonnet-latest")
        elif os.environ.get("OPENAI_API_KEY"):
            self.provider = "openai"
            self._api_key = os.environ["OPENAI_API_KEY"]
            self.model_name = model_name or os.environ.get("CTF_LLM_MODEL", "gpt-4o-mini")
        else:
            logger.warning(
                "LLM mode requested (--use-llm), but no GEMINI_API_KEY, ANTHROPIC_API_KEY, "
                "or OPENAI_API_KEY was found in environment/.env. Falling back to deterministic mode."
            )

    @property
    def is_available(self) -> bool:
        """Return True when LLM mode is enabled and an API key is configured."""
        return self.enabled and self._api_key is not None and self.provider is not None

    def generate_text(self, prompt: str, system_prompt: str = "") -> str | None:
        """Send a prompt to the configured LLM provider and return raw text."""
        if not self.is_available:
            return None

        try:
            if self.provider == "gemini":
                from google import genai
                from google.genai import types

                client = genai.Client(api_key=self._api_key)
                config = (
                    types.GenerateContentConfig(system_instruction=system_prompt)
                    if system_prompt
                    else None
                )
                resp = client.models.generate_content(
                    model=self.model_name or "gemini-3.5-flash-lite",
                    contents=prompt,
                    config=config,
                )
                return resp.text

            if self.provider == "anthropic":
                import anthropic

                client = anthropic.Anthropic(api_key=self._api_key)
                msg = client.messages.create(
                    model=self.model_name or "claude-3-5-sonnet-latest",
                    max_tokens=4096,
                    system=system_prompt or "You are a senior Python software architect.",
                    messages=[{"role": "user", "content": prompt}],
                )
                return "".join(block.text for block in msg.content if hasattr(block, "text"))

            if self.provider == "openai":
                import openai

                client = openai.OpenAI(api_key=self._api_key)
                messages: list[dict[str, str]] = []
                if system_prompt:
                    messages.append({"role": "system", "content": system_prompt})
                messages.append({"role": "user", "content": prompt})
                resp = client.chat.completions.create(
                    model=self.model_name or "gpt-4o-mini",
                    messages=messages,  # type: ignore[arg-type]
                )
                return resp.choices[0].message.content
        except Exception as exc:
            logger.warning("LLM request failed (%s): %s", self.provider, exc)
            return None

        return None

    def generate_json(self, prompt: str, system_prompt: str = "") -> Any | None:
        """Call generate_text and parse JSON from the response (stripping markdown fences)."""
        raw = self.generate_text(prompt, system_prompt=system_prompt)
        if not raw:
            return None
        match = _JSON_BLOCK_RE.search(raw)
        cleaned = match.group(1).strip() if match else raw.strip()
        try:
            return json.loads(cleaned)
        except json.JSONDecodeError as exc:
            logger.warning("Failed to parse LLM JSON output: %s", exc)
            return None
