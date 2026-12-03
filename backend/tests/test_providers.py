from __future__ import annotations

import pytest

from core import providers
from core.providers import generate_with_fallback, stream_with_fallback


class _BoomProvider:
    name = "boom"
    model = "boom-1"

    async def generate(self, **_kwargs):
        raise RuntimeError("primary down")

    async def stream(self, **_kwargs):
        raise RuntimeError("primary down")
        yield  # pragma: no cover


class _GoodProvider:
    name = "good"
    model = "good-1"

    async def generate(self, **_kwargs):
        return "steady reply"

    async def stream(self, **_kwargs):
        yield "steady "
        yield "reply"


class _PartialProvider:
    name = "partial"
    model = "partial-1"

    async def generate(self, **_kwargs):
        return "unused"

    async def stream(self, **_kwargs):
        yield "half"
        raise RuntimeError("dropped mid-stream")


@pytest.mark.anyio
async def test_falls_back_when_primary_fails(monkeypatch):
    monkeypatch.setattr(
        providers, "provider_chain", lambda: [_BoomProvider(), _GoodProvider()]
    )
    reply, name = await generate_with_fallback(
        system_instruction="s", prompt="p"
    )
    assert reply == "steady reply"
    assert name == "good"


@pytest.mark.anyio
async def test_all_providers_failing_raises(monkeypatch):
    monkeypatch.setattr(providers, "provider_chain", lambda: [_BoomProvider()])
    with pytest.raises(providers.ProviderError):
        await generate_with_fallback(system_instruction="s", prompt="p")


@pytest.mark.anyio
async def test_stream_falls_back_before_first_token(monkeypatch):
    monkeypatch.setattr(
        providers, "provider_chain", lambda: [_BoomProvider(), _GoodProvider()]
    )
    events = [e async for e in stream_with_fallback(system_instruction="s", prompt="p")]
    text = "".join(e.get("text", "") for e in events)
    assert text == "steady reply"
    assert events[-1]["type"] == "done"


@pytest.mark.anyio
async def test_stream_does_not_switch_provider_after_partial_output(monkeypatch):
    monkeypatch.setattr(
        providers, "provider_chain", lambda: [_PartialProvider(), _GoodProvider()]
    )
    events = [e async for e in stream_with_fallback(system_instruction="s", prompt="p")]
    text = "".join(e.get("text", "") for e in events)
    assert text == "half"
    assert events[-1]["type"] == "error"
