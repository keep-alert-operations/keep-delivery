"""The local fake model speaks both assistant APIs through Keep's own model clients.

Requirements: REV-79, REV-80, REV-82, REV-84; assistant 4, 9, 11, 13 and 14 (the local
endpoint for both providers, for the panel and the review service).
"""

import asyncio
import json
import sys
import threading
from datetime import UTC, datetime
from http.server import ThreadingHTTPServer
from pathlib import Path
from uuid import uuid4

import pytest

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import local_assistant_model  # noqa: E402

assistant = pytest.importorskip("keep.assistant.providers")
from keep.assistant import chat_name, habits, memory, problems  # noqa: E402
from keep.assistant.selection import NOTHING_SELECTED  # noqa: E402
from keep.config import AssistantEndpoint  # noqa: E402

ME = str(uuid4())
SYSTEM = f"You are the Keep assistant.\nUser: Dana (person ID {ME}). Role in this tenant: edit."
TOOLS = [
    {"name": name, "description": name, "parameters": {"type": "object", "properties": {}}}
    for name in ("search_alerts", "count_alerts", "propose_alert_assign")
]


@pytest.fixture
def fake():
    server = ThreadingHTTPServer(("127.0.0.1", 0), local_assistant_model.Handler)
    server.daemon_threads = True
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_address[1]}"
    finally:
        server.shutdown()
        server.server_close()


def client(provider, base):
    url = base + "/v1" if provider == "openai" else base
    return assistant.build_client(AssistantEndpoint(provider, url, "fake", None, None))


def result(name, data):
    return json.dumps({"tool": name, "data": data})


async def turn(provider, base, text, tools=TOOLS, results=()):
    """Run the model loop the way a turn does, answering tool calls from ``results``."""
    model = client(provider, base)
    messages = [{"role": "user", "text": text}]
    replies, answers = [], dict(results)
    try:
        for _ in range(4):
            reply = await model.complete(SYSTEM, messages, tools, timeout=10)
            replies.append(reply)
            if not reply.tool_calls:
                break
            messages.append(
                {"role": "assistant", "text": reply.text, "tool_calls": list(reply.tool_calls)}
            )
            for call in reply.tool_calls:
                content = answers[call.name](call.arguments)
                messages.append(
                    {"role": "tool", "id": call.id, "name": call.name, "content": content}
                )
    finally:
        await model.close()
    return replies


@pytest.mark.parametrize("provider", ["openai", "anthropic"])
def test_assign_flow_searches_then_proposes_the_first_alerts_to_the_user(fake, provider):
    alerts = [{"id": str(uuid4()), "name": f"Disk {n}"} for n in range(6)]
    replies = asyncio.run(
        turn(
            provider,
            fake,
            "Assign 4 firing alerts to me",
            results={
                "search_alerts": lambda args: result(
                    "search_alerts", {"total": 6, "alerts": alerts}
                ),
                "propose_alert_assign": lambda args: result(
                    "propose_alert_assign", {"proposal": "p"}
                ),
            },
        )
    )
    search, propose, done = replies
    assert [(c.name, c.arguments) for c in search.tool_calls] == [
        ("search_alerts", {"cel": 'display_status == "firing"', "limit": 4})
    ]
    assert [(c.name, c.arguments) for c in propose.tool_calls] == [
        ("propose_alert_assign", {"alert_ids": [a["id"] for a in alerts[:4]], "assignee_id": ME})
    ]
    assert not done.tool_calls and "approve" in done.text


@pytest.mark.parametrize("provider", ["openai", "anthropic"])
def test_assign_them_uses_the_selection_and_asks_without_one(fake, provider):
    """Requirements: REV-80; assistant 2 and 4."""

    def run(answer):
        results = {"propose_alert_assign": lambda args: answer}
        return asyncio.run(turn(provider, fake, "Assign them to me", results=results))

    propose, done = run(result("propose_alert_assign", {"proposal": "p"}))
    assert [(c.name, c.arguments) for c in propose.tool_calls] == [
        ("propose_alert_assign", {"alert_ids": ["selected"], "assignee_id": ME})
    ]
    assert not done.tool_calls and "approve" in done.text
    error = json.dumps({"tool": "propose_alert_assign", "error": NOTHING_SELECTED})
    _, ask = run(error)
    assert ask.text == "Which alerts do you mean?"


@pytest.mark.parametrize("provider", ["openai", "anthropic"])
def test_viewer_gets_no_change_and_counts_work(fake, provider):
    viewer_tools = [tool for tool in TOOLS if not tool["name"].startswith("propose_")]
    (refused,) = asyncio.run(turn(provider, fake, "assign 4 firing alerts to me", viewer_tools))
    assert not refused.tool_calls and "edit access" in refused.text
    count, answer = asyncio.run(
        turn(
            provider,
            fake,
            "How many alerts are firing?",
            results={"count_alerts": lambda args: result("count_alerts", {"count": 7})},
        )
    )
    assert count.tool_calls[0].name == "count_alerts"
    assert answer.text == "7 alerts are firing right now."


@pytest.mark.parametrize("provider", ["openai", "anthropic"])
def test_failure_phrases_reach_the_client_as_model_failures(fake, provider):
    for phrase in ("fake:down", "fake:malformed"):
        with pytest.raises(assistant.ModelUnavailable):
            asyncio.run(turn(provider, fake, f"please {phrase}"))


SAID = "My services are payments-api and checkout-api. How many alerts are firing?"


def said(seq, text, chat="a"):
    row = {"id": uuid4(), "chat_id": chat, "seq": seq, "role": "user", "text": text}
    return {**row, "body": {"text": text}, "created_at": datetime(2026, 12, 15, 9, seq, tzinfo=UTC)}


def review_call(base, system, question, tool):
    """The one answer of a review service call, as keep.assistant.review asks for it."""
    (reply, *_) = asyncio.run(
        turn("openai", base, question, [tool], {tool["name"]: lambda args: result(tool["name"], 1)})
    )
    (answer,) = reply.tool_calls
    assert answer.name == tool["name"]
    return answer.arguments


def test_the_review_service_gets_a_problem_and_a_learned_word(fake):
    """Requirements: REV-82; assistant 14. Read by the service's own code, so the local
    journey can show both on the page and in the panel."""
    rows = [
        said(0, SAID + " fake:wrong"),
        said(2, "That's not it.\nfake:down"),
        said(4, "fake:wrong"),
    ]
    chat, labels = problems.transcript(rows, [], 2, rows[-1]["created_at"])

    def report(listed):
        question = problems.question(chat, listed)
        answer = review_call(fake, problems.PROMPT, question, problems.REPORT)
        found = problems.entries(answer, "problems", problems.Found)
        return problems.accepted(found, labels, 2, {row["number"] for row in listed})

    (new,) = report([])
    assert (new.number, new.messages) == (None, [rows[2]])
    assert all(new.texts.values())
    row = {"number": 7, "state": "fixed", "type": new.type, **new.texts}
    assert [found.number for found in report([row])] == [7]

    question, labels = habits.question([said(0, SAID), said(0, "Hello", "b"), said(2, SAID, "b")])
    answer = review_call(fake, habits.PROMPT, question, habits.REPORT)
    ((habit, chats),) = habits.accepted(habits.read(answer), labels)
    assert (habit.word, habit.names) == ("My services", ["payments-api", "checkout-api"])
    assert chats == {"a", "b"}


def test_a_new_chat_gets_a_name_that_is_not_its_message(fake):
    """Requirements: REV-84; assistant 9. A turn that fails still names its chat."""
    asked = chat_name.messages("fake:down please, which alerts are firing?", "Alerts feed", 2)
    (reply, *_) = asyncio.run(
        turn("anthropic", fake, asked[0]["text"], [chat_name.TOOL], {"name_chat": lambda _: ""})
    )
    assert chat_name.name(reply) == "Fake name: fake:down please, which alerts"


def test_asking_to_remember_saves_the_word(fake):
    """Requirements: REV-82; assistant 13."""
    asked = "Remember that my services are payments-api and checkout-api"
    tools = [tool.spec() for tool in (memory.REMEMBER, memory.FORGET)]
    saved, done = asyncio.run(
        turn("anthropic", fake, asked, tools, {"remember": lambda args: result("remember", 1)})
    )
    (call,) = saved.tool_calls
    given = memory.RememberArgs.model_validate(call.arguments)
    assert (given.word, given.names) == ("my services", ["payments-api", "checkout-api"])
    assert given.request in asked and not done.tool_calls
    answer = review_call(
        fake, memory.CHECK_PROMPT, memory.check_messages(asked)[0]["text"], memory.VERDICT
    )
    assert answer == {"remember": True, "forget": False}


def test_unknown_requests_get_help_and_paths_404(fake):
    (reply,) = asyncio.run(turn("openai", fake, "hello"))
    assert "assign 4 firing alerts to me" in reply.text
    import urllib.error
    import urllib.request

    with pytest.raises(urllib.error.HTTPError) as error:
        urllib.request.urlopen(urllib.request.Request(fake + "/other", data=b"{}", method="POST"))
    assert error.value.code == 404
