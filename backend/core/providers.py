"""LLM provider abstraction.

Gemini is the primary provider and OpenAI is the automatic fallback. The rest
of the application only talks to :func:`generate_with_fallback` and
:func:`stream_with_fallback`, so swapping or removing a provider is a config
change, not a code change.

Fallback rules:

* ``generate_with_fallback`` tries each configured provider in order and
  returns the first successful reply together with the provider/model that
  produced it.
* ``stream_with_fallback`` only falls back **before** the first token has been
  emitted; once text is on the wire switching providers would corrupt the
  response.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import AsyncIterator
from typing import Any, Protocol

from .config import (
    GEMINI_API_KEY,
    GEMINI_CHAT_MODEL,
    LLM_FALLBACK_PROVIDER,
    LLM_PRIMARY_PROVIDER,
    LLM_TIMEOUT_SECONDS,
    OPENAI_API_KEY,
    OPENAI_BASE_URL,
    OPENAI_MODEL,
)

logger = logging.getLogger(__name__)


class ProviderError(RuntimeError):
    """Raised when a provider cannot serve a request."""


class LLMProvider(Protocol):
    name: str
    model: str

    async def generate(
        self,
        *,
        system_instruction: str,
        prompt: str,
        temperature: float = 0.4,
        max_output_tokens: int = 512,
    ) -> str: ...

    def stream(
        self,
        *,
        system_instruction: str,
        prompt: str,
        temperature: float = 0.4,
        max_output_tokens: int = 512,
    ) -> AsyncIterator[str]: ...


class GeminiProvider:
    name = "gemini"

    def __init__(self) -> None:
        self.model = GEMINI_CHAT_MODEL
        self._client: Any = None

    def _get_client(self) -> Any:
        if self._client is None:
            if not GEMINI_API_KEY:
                raise ProviderError("GEMINI_API_KEY is not configured")
            from google import genai

            self._client = genai.Client(api_key=GEMINI_API_KEY)
        return self._client

    def _config(self, system_instruction: str, temperature: float, max_tokens: int) -> dict:
        return {
            "system_instruction": system_instruction,
            "temperature": temperature,
            "max_output_tokens": max_tokens,
        }

    async def generate(
        self,
        *,
        system_instruction: str,
        prompt: str,
        temperature: float = 0.4,
        max_output_tokens: int = 512,
    ) -> str:
        client = self._get_client()
        response = await asyncio.wait_for(
            client.aio.models.generate_content(
                model=self.model,
                config=self._config(system_instruction, temperature, max_output_tokens),
                contents=prompt,
            ),
            timeout=LLM_TIMEOUT_SECONDS,
        )
        text = (getattr(response, "text", None) or "").strip()
        if not text:
            raise ProviderError("Gemini returned an empty response")
        return text

    async def stream(
        self,
        *,
        system_instruction: str,
        prompt: str,
        temperature: float = 0.4,
        max_output_tokens: int = 512,
    ) -> AsyncIterator[str]:
        client = self._get_client()
        stream = await client.aio.models.generate_content_stream(
            model=self.model,
            config=self._config(system_instruction, temperature, max_output_tokens),
            contents=prompt,
        )
        async for chunk in stream:
            text = getattr(chunk, "text", None)
            if text:
                yield text


class OpenAIProvider:
    name = "openai"

    def __init__(self) -> None:
        self.model = OPENAI_MODEL
        self._client: Any = None

    def _get_client(self) -> Any:
        if self._client is None:
            if not OPENAI_API_KEY:
                raise ProviderError("OPENAI_API_KEY is not configured")
            from openai import AsyncOpenAI

            self._client = AsyncOpenAI(
                api_key=OPENAI_API_KEY,
                base_url=OPENAI_BASE_URL or None,
            )
        return self._client

    @staticmethod
    def _messages(system_instruction: str, prompt: str) -> list[dict[str, str]]:
        return [
            {"role": "system", "content": system_instruction},
            {"role": "user", "content": prompt},
        ]

    async def generate(
        self,
        *,
        system_instruction: str,
        prompt: str,
        temperature: float = 0.4,
        max_output_tokens: int = 512,
    ) -> str:
        client = self._get_client()
        response = await asyncio.wait_for(
            client.chat.completions.create(
                model=self.model,
                messages=self._messages(system_instruction, prompt),
                temperature=temperature,
                max_tokens=max_output_tokens,
            ),
            timeout=LLM_TIMEOUT_SECONDS,
        )
        text = (response.choices[0].message.content or "").strip()
        if not text:
            raise ProviderError("OpenAI returned an empty response")
        return text

    async def stream(
        self,
        *,
        system_instruction: str,
        prompt: str,
        temperature: float = 0.4,
        max_output_tokens: int = 512,
    ) -> AsyncIterator[str]:
        client = self._get_client()
        stream = await client.chat.completions.create(
            model=self.model,
            messages=self._messages(system_instruction, prompt),
            temperature=temperature,
            max_tokens=max_output_tokens,
            stream=True,
        )
        async for chunk in stream:
            if not chunk.choices:
                continue
            delta = chunk.choices[0].delta.content
            if delta:
                yield delta


_PROVIDER_CLASSES: dict[str, type] = {
    "gemini": GeminiProvider,
    "openai": OpenAIProvider,
}

_instances: dict[str, LLMProvider] = {}


def supported_providers() -> list[str]:
    return sorted(_PROVIDER_CLASSES)


def get_provider(name: str) -> LLMProvider:
    key = (name or "").strip().lower()
    if key not in _PROVIDER_CLASSES:
        raise ProviderError(f"Unknown LLM provider: {name!r}")
    if key not in _instances:
        _instances[key] = _PROVIDER_CLASSES[key]()
    return _instances[key]


def provider_chain() -> list[LLMProvider]:
    """Return the primary provider followed by any distinct fallback."""

    names = [LLM_PRIMARY_PROVIDER]
    if LLM_FALLBACK_PROVIDER and LLM_FALLBACK_PROVIDER not in names:
        names.append(LLM_FALLBACK_PROVIDER)

    chain: list[LLMProvider] = []
    for name in names:
        try:
            chain.append(get_provider(name))
        except ProviderError:
            logger.warning("Skipping unsupported provider %r", name)
    if not chain:
        raise ProviderError("No LLM provider is configured")
    return chain


async def generate_with_fallback(
    *,
    system_instruction: str,
    prompt: str,
    temperature: float = 0.4,
    max_output_tokens: int = 512,
) -> tuple[str, str]:
    """Return ``(reply, provider_name)`` using the first healthy provider."""

    last_error: Exception | None = None
    for provider in provider_chain():
        try:
            reply = await provider.generate(
                system_instruction=system_instruction,
                prompt=prompt,
                temperature=temperature,
                max_output_tokens=max_output_tokens,
            )
            return reply, provider.name
        except Exception as exc:  # noqa: BLE001 - any provider failure falls back
            last_error = exc
            logger.warning("Provider %s failed: %s", provider.name, exc)
    raise ProviderError("All LLM providers failed") from last_error


async def stream_with_fallback(
    *,
    system_instruction: str,
    prompt: str,
    temperature: float = 0.4,
    max_output_tokens: int = 512,
) -> AsyncIterator[dict[str, Any]]:
    """Yield normalised stream events.

    Event shapes::

        {"type": "delta", "text": "...", "provider": "gemini"}
        {"type": "done", "provider": "gemini", "model": "gemini-2.5-flash"}
        {"type": "error", "message": "..."}
    """

    last_error: Exception | None = None
    chain = provider_chain()
    for provider in chain:
        emitted = False
        try:
            async for chunk in provider.stream(
                system_instruction=system_instruction,
                prompt=prompt,
                temperature=temperature,
                max_output_tokens=max_output_tokens,
            ):
                emitted = True
                yield {"type": "delta", "text": chunk, "provider": provider.name}
            yield {"type": "done", "provider": provider.name, "model": provider.model}
            return
        except Exception as exc:  # noqa: BLE001 - provider errors are handled
            last_error = exc
            logger.warning("Streaming provider %s failed: %s", provider.name, exc)
            if emitted:
                # Partial output already reached the client; do not restart.
                break
    yield {
        "type": "error",
        "message": str(last_error) if last_error else "No provider available",
    }
