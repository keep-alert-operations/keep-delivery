# ruff: noqa: F811 -- shared synthetic authenticated fixture
"""Requirements: REV-82; assistant 5, 13, 14 and 15.

What the assistant learns, on real PostgreSQL: the memory a user asks for, its receipts,
Undo and Clear everything through the Product API (as ``keep_api``), and the review
service with a scripted model (as ``keep_assistant_review``).
"""

from __future__ import annotations

import json
from uuid import uuid4

import pytest

from keep.assistant import memory
from test_assistant_core import Keep, as_other_user, browser_settings, grant, keep, say  # noqa: F401
from test_assistant_core import Reply, ToolCall
from test_product import browser  # noqa: F401

pytestmark = pytest.mark.integration

ASK = "Remember that prod means payments-eu"


def calls(*requested):
    """One model reply with several tool calls."""
    return Reply(
        "", tuple(ToolCall("call-" + uuid4().hex[:8], name, args) for name, args in requested)
    )


def remember(request, **fact):
    return calls(("remember", {"request": request, **fact}))


def verdict(remember=False, forget=False):
    return calls(("verdict", {"remember": remember, "forget": forget}))


@pytest.fixture
def known(keep):
    with keep.db.transaction() as conn:
        row = conn.execute("SELECT id FROM tenants WHERE kind='global'").fetchone()
        keep.tenant = str(row["id"])
        conn.execute("DELETE FROM assistant_memory_resets")
    return keep


def items(keep, tenant=None):
    answer = keep.client.get(keep.base(tenant) + "/memory")
    assert answer.status_code == 200, answer.text
    return answer.json()["data"]["items"]


def names(keep, tenant=None):
    return [item["name"] + item["text"] for item in items(keep, tenant)]


def receipt(stream):
    (block,) = [b for b in stream["message"]["message"]["blocks"] if b["kind"] == "memory"]
    return stream["message"]["message"]["id"], block


def tell(keep, chat=None, text=ASK, **fact):
    """The user asks to remember one thing: (chat, message id, receipt)."""
    fact = fact or {"what": "word", "word": "prod", "meaning": "payments-eu"}
    chat = chat or keep.chat()
    _, stream = keep.send(chat, text, remember(text, **fact), verdict(remember=True), say(""))
    assert "error" not in stream, stream
    return chat, *receipt(stream)


def undo(keep, message_id, block):
    return keep.post("/memory/undo", message_id=message_id, change_id=block["id"])


# What the user asks for (A11, A12) ------------------------------------------------------


def test_remember_change_and_forget_each_leave_a_receipt_that_undo_takes_back(known):
    """Requirements: REV-82; assistant 13; plan A11."""
    chat, first_id, first = tell(known)
    assert (first["action"], first["state"]) == ("remembered", "saved")
    assert first["name"] + first["text"] == "“prod” means payments-eu"
    assert names(known) == ["“prod”: payments-eu"]

    both = {"what": "word", "word": "Prod", "names": ["payments-eu", "payments-us"]}
    _, second_id, second = tell(known, chat, "Change prod to payments-eu and payments-us", **both)
    assert second["action"] == "changed"
    assert names(known) == ["“Prod”: payments-eu and payments-us"]
    # The first receipt can't take back what changed since.
    refused = undo(known, first_id, first)
    assert refused.status_code == 409 and refused.json()["error"]["code"] == "memory_changed"
    assert undo(known, second_id, second).json()["data"]["state"] == "undone"
    assert names(known) == ["“prod”: payments-eu"]

    request = "Forget what I mean by prod"
    _, stream = known.send(
        chat,
        request,
        calls(("forget", {"request": request, "what": "word", "word": "prod"})),
        verdict(forget=True),
        say("Done."),
    )
    third_id, third = receipt(stream)
    assert third["action"] == "forgotten" and third["text"] == " was payments-eu"
    assert items(known) == []
    with known.db.transaction() as conn:  # the key stays, so it isn't learned again
        row = conn.execute(
            "SELECT key,value,state FROM assistant_memory WHERE principal_id=%s", (known.me,)
        ).fetchone()
    assert row == {"key": "prod", "value": None, "state": "forgotten"}
    body = {"command_id": str(uuid4()), "message_id": third_id, "change_id": third["id"]}
    once = known.client.post(known.base() + "/memory/undo", json=body)
    assert once.status_code == 200, once.text
    assert known.client.post(known.base() + "/memory/undo", json=body).json() == once.json()
    assert names(known) == ["“prod”: payments-eu"]
    # A new Undo of the same receipt has nothing to take back, and a first item is removed.
    assert undo(known, third_id, third).status_code == 409
    _, message_id, block = tell(known, text="Remember short answers", what="length", length="short")
    assert undo(known, message_id, block).status_code == 200
    assert names(known) == ["“prod”: payments-eu"]
    states = [
        block["state"]
        for message in known.client.get(f"{known.base()}/chats/{chat}").json()["data"]["messages"]
        for block in message.get("blocks", [])
        if block["kind"] == "memory"
    ]
    assert states == ["saved", "undone", "undone"]


def test_the_next_message_uses_what_was_told(known):
    """Requirements: REV-82; assistant 4 and 13; plan A10."""
    tell(known)
    chat = known.chat()
    _, stream = known.send(chat, "What is firing on PROD?", say("Nothing."))
    assert stream["step"]["label"] == "Used what I know"
    assert stream["step"]["detail"] == "“prod” means payments-eu"
    assert "payments-eu" in known.model.calls[-1]["system"]
    # Another chat, another word: nothing is said about the user's words.
    _, stream = known.send(chat, "What is firing?", say("Nothing."))
    assert "step" not in stream and "payments-eu" not in known.model.calls[-1]["system"]


def test_a_stopped_or_failed_turn_remembers_nothing(known):
    """Requirements: REV-82; assistant 13."""
    from keep.assistant.providers import ModelUnavailable

    chat = known.chat()
    fact = {"what": "word", "word": "prod", "meaning": "payments-eu"}
    _, stream = known.send(
        chat, ASK, remember(ASK, **fact), verdict(remember=True), ModelUnavailable("test")
    )
    assert stream["error"]["code"] == "assistant_model_unavailable"
    assert items(known) == []


def stored(keep):
    """Every stored assistant message and receipt of the user, as text."""
    with keep.db.transaction() as conn:
        bodies = conn.execute(
            "SELECT m.body FROM assistant_messages m JOIN assistant_chats c ON c.id=m.chat_id"
            " WHERE c.principal_id=%s AND m.role='assistant'",
            (keep.me,),
        ).fetchall()
        receipts = conn.execute(
            "SELECT result FROM command_receipts WHERE scope LIKE %s",
            (f"%{keep.me}:assistant-memory%",),
        ).fetchall()
    return json.dumps([row["body"] for row in bodies]), json.dumps([r["result"] for r in receipts])


def test_clear_everything_leaves_no_value_behind_also_with_a_turn_running(known):
    """Requirements: REV-82; assistant 13; plan A12."""
    chat, message_id, block = tell(known)
    known.send(chat, "What is firing on prod?", say("Nothing is firing."))
    other = known.chat()
    tell(known, other, "Remember that tonight means 20 to 6", what="word", word="tonight",
         meaning="20:00 to 06:00")
    assert known.post(f"/memory/{items(known)[1]['id']}/forget").status_code == 200
    bodies, receipts = stored(known)
    assert "payments-eu" in bodies and "20:00" in bodies
    assert "payments-eu" not in receipts and "prod" not in receipts

    def cleared_meanwhile():
        with known.db.transaction(known.tenant) as conn:
            conn.execute("SET LOCAL ROLE keep_api")
            memory.clear(conn, known.tenant, known.me)
        return say("Saved.")

    fact = {"what": "detail", "detail": "numbers first"}
    request = "Remember numbers first on prod"
    _, stream = known.send(
        chat, request, remember(request, **fact), verdict(remember=True), cleared_meanwhile
    )
    _, late = receipt(stream)
    assert late["action"] == "not_saved" and "cleared" in late["text"]
    assert items(known) == []
    with known.db.transaction() as conn:
        left = conn.execute(
            "SELECT count(*) AS n FROM assistant_memory WHERE principal_id=%s", (known.me,)
        ).fetchone()
    assert left["n"] == 0  # forgotten keys too
    bodies, _ = stored(known)
    for value in ("payments-eu", "20:00", "umbers first"):
        assert value not in bodies, value
    assert "Nothing is firing." in bodies  # the chats stay
    # An old receipt can't bring a cleared value back.
    refused = undo(known, message_id, block)
    assert refused.status_code == 409 and refused.json()["error"]["code"] == "memory_changed"
    # And the route does the same, after which remembering works again.
    tell(known)
    assert known.post("/memory/clear").json()["data"] == {"state": "cleared"}
    assert items(known) == []
    tell(known)
    assert names(known) == ["“prod”: payments-eu"]


def test_nobody_else_and_no_other_tenant_gets_any_of_it(known, tenant):
    """Requirements: REV-82; assistant 13; plan A12."""
    _, message_id, block = tell(known)
    (item,) = items(known)
    grant(known, tenant, known.me, "view")
    assert items(known, tenant) == []
    # A viewer is offered the memory tools, and what they say there stays there.
    chat = known.chat(tenant)
    text = "Remember that prod means the Madrid site"
    fact = {"what": "word", "word": "prod", "meaning": "the Madrid site"}
    _, stream = known.send(
        chat, text, remember(text, **fact), verdict(remember=True), say(""), tenant=tenant
    )
    assert receipt(stream)[1]["action"] == "remembered"
    assert names(known, tenant) == ["“prod”: the Madrid site"]
    assert names(known) == ["“prod”: payments-eu"]
    with as_other_user(known):
        assert items(known) == []
        assert known.post(f"/memory/{item['id']}/forget").status_code == 404
        assert undo(known, message_id, block).status_code == 404
        _, stream = known.send(known.chat(), "What is firing on prod?", say("Nothing."))
        assert "step" not in stream
        assert known.post("/memory/clear").status_code == 200
    assert names(known) == ["“prod”: payments-eu"]


def test_no_memory_text_reaches_the_log(known, caplog):
    """Requirements: REV-82; assistant 12; observability 4; plan A13."""
    with caplog.at_level("DEBUG", logger="keep"):
        _, message_id, block = tell(known)
        undo(known, message_id, block)
        known.post("/memory/clear")
    written = [record for record in caplog.records if "assistant_memory" in record.getMessage()]
    assert len(written) == 3
    for record in caplog.records:
        text = json.dumps(record.__dict__, default=str)
        assert "payments-eu" not in text and "“prod”" not in text, record.getMessage()
