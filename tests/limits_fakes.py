"""Stand-ins for the research limits and for the DIAL Core read of the model's limits."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

from aidial_client.types.model import ModelInfo, ModelLimits

from dial_deep_research.app.research.limits import ResearchLimits


def unreached_limits(*, context_window: int | None = None) -> ResearchLimits:
    """Started research limits that a test run never reaches: an hour, and no context check
    unless `context_window` is given."""
    limits = ResearchLimits(max_minutes=60, context_fraction=0.75, context_window=context_window)
    limits.start()
    return limits


def dial_reporting(limits: ModelLimits | None = None, *, error: Exception | None = None) -> Any:
    """An `AsyncDial` whose model read reports `limits`, or raises `error`."""

    async def get(model_name: str) -> ModelInfo:
        if error is not None:
            raise error
        return ModelInfo(id=model_name, model=model_name, limits=limits)

    return SimpleNamespace(model=SimpleNamespace(get=get))


def dial_with_window(window: int = 1_000_000) -> Any:
    """An `AsyncDial` that reports a prompt limit of `window` tokens."""
    return dial_reporting(ModelLimits(max_prompt_tokens=window, max_completion_tokens=1_000))
