"""The local fake model speaks both assistant APIs through Keep's own model clients.

Requirements: REV-79, REV-80; assistant 4 and 11 (the local endpoint for both providers);
plan A19 (fixture for the local journey).
"""

import asyncio
import json
import sys
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path
from uuid import uuid4

import pytest

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import local_assistant_model  # noqa: E402

assistant = pytest.importorskip("keep.assistant.providers")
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


def test_unknown_requests_get_help_and_paths_404(fake):
    (reply,) = asyncio.run(turn("openai", fake, "hello"))
    assert "assign 4 firing alerts to me" in reply.text
    import urllib.error
    import urllib.request

    with pytest.raises(urllib.error.HTTPError) as error:
        urllib.request.urlopen(urllib.request.Request(fake + "/other", data=b"{}", method="POST"))
    assert error.value.code == 404
