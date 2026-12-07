"""Research-agent-specific middleware: forced tool choice, and the research limits.

Shared middleware (the image budget) lives in `app/middleware.py`.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any

from langchain.agents.middleware import AgentMiddleware, hook_config
from langchain.agents.middleware.types import AgentState, ModelRequest, ModelResponse
from langchain_core.messages import BaseMessage
from langgraph.runtime import Runtime

from dial_deep_research.app.middleware import ImageBudgetMiddleware

from .limits import ResearchLimits, estimate_next_call_tokens


class ForceToolChoiceMiddleware(AgentMiddleware):
    """Re-issue every model call with `tool_choice="any"`.

    `create_agent` always calls the model with `tool_choice=None`. We override that to
    `"any"` so research-agent can never emit a free-form assistant message — every step
    is either an MCP tool call or `finish_iteration`. This removes any path for the model
    to write a premature summary or report; the report is a separate node.
    """

    async def awrap_model_call(
        self,
        request: ModelRequest,
        handler: Callable[[ModelRequest], Awaitable[ModelResponse]],
    ) -> Any:
        return await handler(request.override(tool_choice="any"))


class ResearchLimitsMiddleware(ImageBudgetMiddleware):
    """Research-agent's image budget and research limits, in one `before_model` hook.

    One hook, because `create_agent` makes each `before_model` hook a node of the agent loop, and
    each node run is one super-step of `max_research_graph_steps`: a second hook would add a
    super-step to every model call and so cut the model calls that the budget allows.

    The image budget runs first, with `ImageBudgetMiddleware`'s own code. The limits are then
    checked over the messages after its substitution, which are the messages the call would send.
    On a stop, the hook ends the agent loop before the model call, so every tool call in the
    transcript already has its result. The stop is recorded in `limits`, which the research-agent
    node reads when the agent returns.

    `prefix_tokens` is the approximate size of the system prompt and the tool schemas, which the
    estimate needs when no message carries the provider's count.
    """

    def __init__(self, *, image_limit: int, limits: ResearchLimits, prefix_tokens: int) -> None:
        super().__init__(limit=image_limit)
        self._limits = limits
        self._prefix_tokens = prefix_tokens

    @hook_config(can_jump_to=["end"])
    def before_model(self, state: AgentState, runtime: Runtime[Any]) -> dict[str, Any] | None:
        update = super().before_model(state, runtime)
        substitutes = {message.id: message for message in (update or {}).get("messages", [])}
        messages: list[BaseMessage] = [
            substitutes.get(message.id, message) for message in state["messages"]
        ]
        stop = self._limits.check(
            next_call_tokens=lambda: estimate_next_call_tokens(
                messages, prefix_tokens=self._prefix_tokens
            )
        )
        if stop is None:
            return update
        # The substitutes still go into the state, so the report reads the same images that the
        # call would have read.
        return {**(update or {}), "jump_to": "end"}
