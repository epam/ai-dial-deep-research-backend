"""The research limits: when research stops before it has finished, and which limit stopped it.

Research stops at the first of two limits (see the research-wind-down spec): it has run for
`max_research_minutes` in this turn, or research-agent's next model call would send at least
`max_research_context_fraction` of the model's context window. One `ResearchLimits` per research
run holds both limits and the first stop. Research-agent's limits middleware and the research-review
node check it, and the node that ends research on the stop copies it into the graph state.
"""

from __future__ import annotations

import logging
import math
import time
from collections.abc import Callable, Sequence
from typing import Any, Literal

from aidial_client import AsyncDial
from langchain_core.messages import AIMessage, BaseMessage, SystemMessage
from langchain_core.messages.utils import count_tokens_approximately
from langchain_core.tools import BaseTool
from pydantic import BaseModel

logger = logging.getLogger(__name__)

StopLimit = Literal["time", "context"]

# The estimate's cost of one image block: about the largest cost a probe measured for the research
# model (a wide image; a page-sized one costs about 1,000), rounded up, so the estimate is never low
# for an image. `count_tokens_approximately` would count 85, the low-resolution cost.
TOKENS_PER_IMAGE = 1_800

# The failure kinds of the read of the model's limits, as its warning names them.
_KIND_NO_LIMIT = "no_limit"
_KIND_REQUEST_FAILED = "request_failed"


class TimeStop(BaseModel):
    """Research ran for the configured minutes."""

    limit: Literal["time"] = "time"
    elapsed_minutes: float
    max_minutes: int


class ContextStop(BaseModel):
    """Research-agent's next call would have sent at least the token limit."""

    limit: Literal["context"] = "context"
    next_call_tokens: int
    token_limit: int
    context_window: int


ResearchStop = TimeStop | ContextStop


def approximate_tokens(
    messages: Sequence[BaseMessage], *, tools: Sequence[BaseTool] | None = None
) -> int:
    """About four characters per token, and `TOKENS_PER_IMAGE` for each image block."""
    schemas: list[BaseTool | dict[str, Any]] | None = list(tools) if tools else None
    return count_tokens_approximately(messages, tokens_per_image=TOKENS_PER_IMAGE, tools=schemas)


def request_prefix_tokens(*, system_prompt: str, tools: Sequence[BaseTool]) -> int:
    """The approximate size of what every research-agent call sends before its messages: the
    system prompt and the tool schemas."""
    return approximate_tokens([SystemMessage(content=system_prompt)], tools=tools)


def _reported_size(message: BaseMessage) -> int | None:
    """The prompt plus completion tokens the provider reported for one model call, or `None`.

    `langchain_openai` sets `input_tokens` to 0 when the response gives no prompt count, so 0 is
    no count.
    """
    if not isinstance(message, AIMessage) or not message.usage_metadata:
        return None
    usage = message.usage_metadata
    if usage["input_tokens"] <= 0:
        return None
    return usage["input_tokens"] + usage["output_tokens"]


def estimate_next_call_tokens(messages: Sequence[BaseMessage], *, prefix_tokens: int) -> int:
    """The size of research-agent's next model call over `messages`.

    The provider's count for the latest model call that carries one covers everything up to that
    call, the system prompt and the tool schemas included, so only the messages after it are
    approximated. A transcript with no counted call, such as one restored without counts, is
    approximated whole, with `prefix_tokens` for the system prompt and the tool schemas.
    """
    for position in range(len(messages) - 1, -1, -1):
        reported = _reported_size(messages[position])
        if reported is not None:
            return reported + approximate_tokens(messages[position + 1 :])
    return prefix_tokens + approximate_tokens(messages)


class ResearchLimits:
    """Both research limits of one research run, and the first stop.

    `start` sets the clock when the research graph starts. A window of `None` turns the context
    check off. The first stop is kept: once it is recorded, `check` returns it and reads neither
    the clock nor the estimate again, so a later check cannot replace it.
    """

    def __init__(
        self,
        *,
        max_minutes: int,
        context_fraction: float,
        context_window: int | None,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._max_minutes = max_minutes
        self._clock = clock
        self._started_at: float | None = None
        self.context_window = context_window
        self.token_limit = (
            math.floor(context_fraction * context_window) if context_window is not None else None
        )
        self.stop: ResearchStop | None = None

    def start(self) -> None:
        """Start the clock. Called when the research graph starts in the turn."""
        self._started_at = self._clock()

    def check(self, *, next_call_tokens: Callable[[], int]) -> ResearchStop | None:
        """The stop, when research has reached a limit, else `None`.

        `next_call_tokens` gives the size of research-agent's next call. It is called only when
        the context check is on and the time limit is not reached.
        """
        if self.stop is not None:
            return self.stop
        if self._started_at is None:
            raise RuntimeError("The research limits were checked before research started")
        elapsed_minutes = (self._clock() - self._started_at) / 60
        if elapsed_minutes >= self._max_minutes:
            self.stop = TimeStop(elapsed_minutes=elapsed_minutes, max_minutes=self._max_minutes)
        elif self.token_limit is not None and self.context_window is not None:
            tokens = next_call_tokens()
            if tokens >= self.token_limit:
                self.stop = ContextStop(
                    next_call_tokens=tokens,
                    token_limit=self.token_limit,
                    context_window=self.context_window,
                )
        return self.stop


async def read_context_window(*, dial: AsyncDial, deployment: str) -> int | None:
    """The context window of `deployment` as DIAL Core reports it, or `None`.

    The window is `max_prompt_tokens` when DIAL Core reports it, because it bounds the input, and
    `max_total_tokens` otherwise. A model with neither, and a request that fails, give `None` and
    one WARNING naming the failure kind: the run then has no context check, and the time check
    still applies.
    """
    try:
        info = await dial.model.get(deployment)
    except Exception as error:
        logger.warning(
            "Context window could not be read; research runs without the context check:"
            " kind=%s model=%s error=%s",
            _KIND_REQUEST_FAILED,
            deployment,
            type(error).__name__,
        )
        return None
    limits = info.limits
    window = None
    if limits is not None:
        window = limits.max_prompt_tokens or limits.max_total_tokens
    if not window:
        logger.warning(
            "Context window could not be read; research runs without the context check:"
            " kind=%s model=%s",
            _KIND_NO_LIMIT,
            deployment,
        )
        return None
    return window
