"""The quality harness counts a request check that didn't answer as no answer.

Requirements: REV-83; assistant 13 (a remember or forget saves nothing when its small request
check fails). Such a run says nothing about the model: it is tried again like an endpoint that
didn't answer and is left out of the counts, so a case doesn't look like it got worse.
"""

import asyncio
import sys
from pathlib import Path

import pytest

pytest.importorskip("keep.assistant.turn")
from keep.assistant import memory, turn  # noqa: E402
from keep.assistant.providers import ModelUnavailable, Reply, ToolCall  # noqa: E402

HARNESS = Path(__file__).resolve().parents[2] / "qualification" / "assistant-learning"
sys.path.insert(0, str(HARNESS))
import quality  # noqa: E402

MESSAGE = "Remember that prod means payments-eu"  # requests.json, explicit-word


class CheckNeverAnswers:
    """The turn asks to remember the word and then answers; the small check fails."""

    provider = "fake"

    def __init__(self):
        self.turns = 0

    async def complete(self, system, messages, tools, *, timeout):
        if system == memory.CHECK_PROMPT:
            raise ModelUnavailable("unavailable")
        if messages[-1]["role"] == "tool":
            return Reply("I couldn't save that right now. Please ask me again.")
        self.turns += 1
        remember = {"what": "word", "word": "prod", "names": ["payments-eu"], "request": MESSAGE}
        return Reply("", (ToolCall("call-1", "remember", remember),))


def test_a_request_check_that_never_answers_is_inconclusive(monkeypatch):
    # without_storing() replaces parts of the turn module: monkeypatch puts them back.
    monkeypatch.setattr(turn, "finish", turn.finish)
    monkeypatch.setattr(turn, "available", turn.available)
    monkeypatch.setattr(turn.Runner, "run", turn.Runner.run)
    monkeypatch.setattr(quality, "PAUSE", 0)
    quality.without_storing()
    model = CheckNeverAnswers()

    [run] = asyncio.run(quality.run_part("requests", 1, model, None, ["explicit-word"], False, 1))

    assert run["verdict"] == "INCONCLUSIVE"
    assert run["reason"] == "the small check of a request didn't answer"
    assert model.turns == 3
