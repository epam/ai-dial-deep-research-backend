"""A stand-in for the phrase guard's model, shared by the guard's tests and its callers' tests."""

from __future__ import annotations

import re
from collections.abc import Callable
from typing import Any

from langchain_core.messages import AIMessage
from langchain_core.runnables import Runnable, RunnableLambda

from dial_deep_research.app.phrase_guard import PartDecision, PartsAnswer

# What the fake answers for one part: the action, the source names, the quotations, and the
# reworded text.
Answer = tuple[str, list[str], list[str], str | None]
Responder = Callable[[str, str], Answer]

_PART = re.compile(r"<part number=\"(\d+)\">.*?<text>(.*?)</text>", re.DOTALL)


def reword(replacements: dict[str, str]) -> Responder:
    """Reword each part as `replacements` says, by plain substitution; keep any other part."""

    def respond(part: str, message: str) -> Answer:
        text = part
        for old, new in replacements.items():
            text = text.replace(old, new)
        return ("keep", [], [], None) if text == part else ("reword", [], [], text)

    return respond


class FakeGuardModel:
    """Answers each call with `responder`, called once per part with the part's text and the whole
    human message. `messages` keeps each call's messages; `fail` makes every call raise."""

    def __init__(self, responder: Responder, *, fail: Exception | None = None) -> None:
        self._responder = responder
        self._fail = fail
        self.messages: list[list[tuple[str, str]]] = []

    @property
    def calls(self) -> int:
        return len(self.messages)

    def parts_sent(self) -> list[str]:
        """The text of every part every call carried, in order."""
        return [text for messages in self.messages for _, text in _PART.findall(messages[1][1])]

    def parts_first_sent(self) -> list[str]:
        """The text of every part the first call carried, in order."""
        return [text for _, text in _PART.findall(self.messages[0][1][1])] if self.messages else []

    def with_structured_output(
        self, schema: type[Any], *, include_raw: bool = False
    ) -> Runnable[Any, Any]:
        async def call(messages: list[tuple[str, str]]) -> dict[str, Any]:
            self.messages.append(messages)
            if self._fail is not None:
                raise self._fail
            human = messages[1][1]
            decisions = []
            for number, text in _PART.findall(human):
                action, names, quotations, reworded = self._responder(text, human)
                decisions.append(
                    PartDecision(
                        number=int(number),
                        source_names=names,
                        quotations=quotations,
                        action=action,  # type: ignore[arg-type]
                        text=reworded,
                    )
                )
            return {
                "parsed": PartsAnswer(parts=decisions),
                "parsing_error": None,
                "raw": AIMessage(content=""),
            }

        return RunnableLambda(call)
