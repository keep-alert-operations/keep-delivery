# ruff: noqa: F811 -- shared synthetic authenticated fixture
"""Requirements: REV-79, REV-81, REV-84; assistant 1, 5, 6, 7, 8 and 9.

The Keep assistant's core on real PostgreSQL through the Product API: chats, turns
with a scripted model (no network), proposals and approval of the alert operations.
Every unit runs as ``keep_api`` (``RestrictedDatabase``).
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
import hashlib
import json
from pathlib import Path
import secrets
from uuid import uuid4

import pytest

from keep.assistant import approval, store
from keep.assistant.providers import ModelUnavailable, Reply, ToolCall
from keep.assistant.runtime import Assistant
from keep.shared.errors import AppError
from test_incident_note_revision import RestrictedDatabase
from test_product import admit_alert, browser  # noqa: F401

pytestmark = pytest.mark.integration


@pytest.fixture
def browser_settings():
    return {"alert_dismissal_enabled": True}


# A scripted model: each entry is one reply ----------------------------------------


def say(text):
    return Reply(text, ())


def call(name, /, **arguments):
    return Reply("", (ToolCall("call-" + uuid4().hex[:8], name, arguments),))


class ScriptedModel:
    provider, model = "openai", "scripted"

    def __init__(self):
        self.script, self.calls = [], []
        # The call that names a new chat runs beside the answer, so it has its own reply.
        self.naming, self.named = say(""), 0

    async def complete(self, system, messages, tools, *, timeout):
        if [tool["name"] for tool in tools] == ["name_chat"]:
            self.named += 1
            return self.naming() if callable(self.naming) else self.naming
        self.calls.append(
            {"system": system, "messages": list(messages), "tools": [t["name"] for t in tools]}
        )
        reply = self.script.pop(0) if self.script else say("Done.")
        if callable(reply):  # something happens while the model thinks, then its reply
            reply = reply()
        if isinstance(reply, Exception):
            raise reply
        return reply

    async def close(self):
        pass


@pytest.fixture
def keep(browser, real_db, cipher, profile, v1):
    client, principal = browser
    model = ScriptedModel()
    original = client.app.state.db
    client.app.state.db = RestrictedDatabase(real_db)
    client.app.state.assistant = Assistant(model)
    try:
        yield Keep(client, str(principal), model, real_db, cipher, profile, v1)
    finally:
        client.app.state.assistant = None
        client.app.state.db = original


class Keep:
    def __init__(self, client, me, model, db, cipher, profile, v1):
        self.client, self.me, self.model, self.db = client, me, model, db
        self.cipher, self.profile, self.v1 = cipher, profile, v1
        self.tenant = None

    # Data

    def alerts(self, count):
        ids = []
        for _ in range(count):
            raw = dict(self.v1, application="test-" + uuid4().hex)
            self.tenant, alert = admit_alert(self.db, self.cipher, self.profile, raw)
            ids.append(alert)
        return ids

    def alert(self, alert_id):
        return self.client.get(f"/api/tenants/{self.tenant}/alerts/{alert_id}").json()

    def history(self, alert_id):
        answer = self.client.get(f"/api/tenants/{self.tenant}/alerts/{alert_id}/history")
        assert answer.status_code == 200, answer.text
        return answer.json()["data"]

    def command(self, alert_id, kind, value=None, **extra):
        current = self.alert(alert_id)
        body = {
            "command_id": str(uuid4()),
            "expected_revision": current["meta"]["revision"],
            "kind": kind,
            "value": value,
            **extra,
        }
        answer = self.client.post(
            f"/api/tenants/{self.tenant}/alerts/{alert_id}/commands", json=body
        )
        assert answer.status_code == 200, answer.text
        return answer.json()

    # Assistant

    def base(self, tenant=None):
        return f"/api/tenants/{tenant or self.tenant}/assistant"

    def chat(self, tenant=None):
        answer = self.client.post(self.base(tenant) + "/chats", json={"command_id": str(uuid4())})
        assert answer.status_code == 201, answer.text
        return answer.json()["data"]["id"]

    def send(
        self, chat_id, text, *script, tenant=None, command_id=None, context=None, replaces=None
    ):
        self.model.script.extend(script)
        body = {
            "command_id": command_id or str(uuid4()),
            "text": text,
            "context": context or {"section": "alerts"},
            **({"replaces_message_id": replaces} if replaces else {}),
        }
        answer = self.client.post(f"{self.base(tenant)}/chats/{chat_id}/messages", json=body)
        return answer, events(answer)

    def ask(self, text, *script, tenant=None):
        chat_id = self.chat(tenant)
        answer, stream = self.send(chat_id, text, *script, tenant=tenant)
        assert answer.status_code == 200, answer.text
        assert answer.headers["content-type"].startswith("text/event-stream")
        return chat_id, stream

    def propose(self, tool, *, tenant=None, **arguments):
        chat_id, stream = self.ask(
            "Please do it.", call(tool, **arguments), say("Here is the change."), tenant=tenant
        )
        assert "error" not in stream, stream
        return chat_id, stream["proposal"]["proposal"]

    def post(self, path, tenant=None, **body):
        return self.client.post(self.base(tenant) + path, json={"command_id": str(uuid4()), **body})

    def approve(self, proposal_id, tenant=None, **body):
        return self.post(f"/proposals/{proposal_id}/approve", tenant, **body)

    def stored_proposal(self, proposal_id):
        with self.db.transaction() as conn:
            return conn.execute(
                "SELECT * FROM assistant_proposals WHERE id=%s", (proposal_id,)
            ).fetchone()


def events(answer):
    """SSE body to {event: data}; a list when an event repeats."""
    result = {}
    if not answer.headers.get("content-type", "").startswith("text/event-stream"):
        return result
    for chunk in answer.text.split("\n\n"):
        lines = [line for line in chunk.split("\n") if line and not line.startswith(":")]
        if not lines:
            continue
        name = lines[0].removeprefix("event: ")
        data = json.loads(lines[1].removeprefix("data: "))
        if name in result:
            previous = result[name]
            result[name] = (previous if isinstance(previous, list) else [previous]) + [data]
        else:
            result[name] = data
    result["_order"] = [
        line.removeprefix("event: ")
        for line in answer.text.split("\n")
        if line.startswith("event: ")
    ]
    return result


def rows(fields):
    return {row["label"]: row for row in fields}


def marked(entry, proposal_id):
    context = (entry.get("evidence") or {}).get("context") or {}
    return context.get("via") == "assistant" and context.get("proposal_id") == proposal_id


@contextmanager
def as_other_user(keep, name="Omer Katz"):
    """The same app, signed in as a second synthetic user."""
    principal, handle, csrf = uuid4(), secrets.token_urlsafe(32), secrets.token_urlsafe(32)
    hashed = hashlib.sha256(handle.encode()).digest()
    with keep.db.transaction() as conn:
        conn.execute(
            "INSERT INTO principals(id,directory_source,object_id,kind,display_name,eligible,evidence_generation,verified_at) VALUES(%s,'test',%s,'user',%s,true,1,clock_timestamp())",
            (principal, str(principal), name),
        )
        conn.execute(
            "INSERT INTO auth_sessions(handle_hash,principal_id,csrf_hash,csrf_cipher,auth_time,absolute_at,deployment_epoch) VALUES(%s,%s,%s,%s,clock_timestamp(),clock_timestamp()+interval '1 day','test')",
            (
                hashed,
                principal,
                hashlib.sha256(csrf.encode()).digest(),
                keep.cipher.seal(csrf.encode(), "session-csrf:" + hashed.hex()),
            ),
        )
    client = keep.client
    cookie, token = client.cookies.get("__Host-keep_session"), client.headers["X-CSRF-Token"]
    client.cookies.set("__Host-keep_session", handle)
    client.headers["X-CSRF-Token"] = csrf
    try:
        yield str(principal)
    finally:
        client.cookies.set("__Host-keep_session", cookie)
        client.headers["X-CSRF-Token"] = token


def grant(keep, tenant, principal, role):
    with keep.db.transaction(tenant) as conn:
        conn.execute(
            "INSERT INTO tenant_grants(tenant_id,principal_id,role) VALUES(%s,%s,%s)"
            " ON CONFLICT (tenant_id,principal_id) DO UPDATE SET role=excluded.role",
            (tenant, principal, role),
        )


# A3, A5, A6: off; nothing changes before approval; approval runs real commands ---------


def test_status_is_off_without_settings(browser, real_db):
    """Requirements: REV-79; assistant 5 and 11 (A3)."""
    client, _ = browser
    with real_db.transaction() as conn:
        tenant = conn.execute("SELECT id FROM tenants WHERE kind='global'").fetchone()["id"]
    status = client.get(f"/api/tenants/{tenant}/assistant/status")
    assert status.status_code == 200
    assert status.json()["data"] == {"enabled": False, "provider": None, "can_change": True}
    off = client.get(f"/api/tenants/{tenant}/assistant/chats")
    assert off.status_code == 503 and off.json()["error"]["code"] == "assistant_not_configured"


def test_proposal_changes_nothing_and_approval_assigns_four_alerts(keep):
    """Requirements: REV-79; assistant 6 and 8 (A5, A6, A10 Global user)."""
    alerts = keep.alerts(4)
    before = {alert: keep.alert(alert) for alert in alerts}
    history = {alert: len(keep.history(alert)) for alert in alerts}
    chat_id, stream = keep.ask(
        "Assign these four alerts to me",
        call("get_alert", alert_id=alerts[0]),
        call("propose_alert_assign", alert_ids=alerts, assignee_id=keep.me),
        say(f"I prepared assigning [[alert:{alerts[0]}|the CPU alert]] and three more."),
    )
    assert stream["_order"][0] == "turn" and stream["_order"][-1] == "done"
    assert "propose_alert_assign" in keep.model.calls[0]["tools"]
    proposal = stream["proposal"]["proposal"]
    assert proposal["state"] == "pending" and proposal["icon"] == "assign"
    assert proposal["chat_id"] == chat_id and len(proposal["items"]) == 4
    # Nothing changed: revisions, owners and activity are as they were.
    for alert in alerts:
        assert keep.alert(alert)["meta"]["revision"] == before[alert]["meta"]["revision"]
        assert keep.alert(alert)["data"].get("assignee_id") is None
        assert len(keep.history(alert)) == history[alert]
    for item in proposal["items"]:
        stored = before[item["target"]["id"]]["data"]
        fields = rows(item["fields"])
        assert fields["Status"]["old"] == stored["status"] == "firing"
        assert fields["Status"]["new"] == "acknowledged"
        assert fields["Owner"]["old"] is None
        assert fields["Owner"]["new"] == {"id": keep.me, "name": "Synthetic user", "is_you": True}
        assert "command_id" not in item and "expected_revision" not in item
    # The reply links the alert a tool returned.
    paragraph = stream["message"]["message"]["blocks"][0]["segments"]
    assert {"text": "the CPU alert", "ref": {"type": "alert", "id": alerts[0]}} in paragraph
    with keep.db.transaction() as conn:
        generation = conn.execute(
            "SELECT view_generation FROM tenant_view_state WHERE tenant_id=%s", (keep.tenant,)
        ).fetchone()["view_generation"]

    answer = keep.approve(proposal["id"])
    assert answer.status_code == 200, answer.text
    result = answer.json()["data"]
    assert result["state"] == "applied" and result["can_undo"] is True
    assert [item["result"] for item in result["items"]] == [{"outcome": "applied"}] * 4
    for alert in alerts:
        assert keep.alert(alert)["data"]["assignee_id"] == keep.me
        entries = keep.history(alert)
        assert len(entries) == history[alert] + 1
        newest = max(entries, key=lambda entry: int(entry["change_order"]))
        assert newest["actor_id"] == keep.me and marked(newest, proposal["id"])
    with keep.db.transaction() as conn:
        assert (
            conn.execute(
                "SELECT view_generation FROM tenant_view_state WHERE tenant_id=%s", (keep.tenant,)
            ).fetchone()["view_generation"]
            > generation
        )


def test_one_item_meets_a_conflict_and_the_rest_apply(keep):
    """Requirements: REV-79; assistant 6 (A7)."""
    alerts = keep.alerts(4)
    _, proposal = keep.propose("propose_alert_assign", alert_ids=alerts, assignee_id=keep.me)
    with as_other_user(keep) as omer:
        keep.command(alerts[3], "set_assignee", omer)
    result = keep.approve(proposal["id"]).json()["data"]
    assert result["state"] == "partial"
    outcomes = [item["result"]["outcome"] for item in result["items"]]
    assert outcomes == ["applied", "applied", "applied", "not_applied"]
    failed = result["items"][3]["result"]
    assert failed["code"] == "revision_conflict"
    assert (
        failed["reason"].startswith("Omer Katz took it")
        and "before you approved" in failed["reason"]
    )
    assert rows(failed["now"])["Owner"]["new"]["id"] == omer
    assert keep.alert(alerts[3])["data"]["assignee_id"] == omer


# REV-80: the alerts selected in the list ------------------------------------------------


def select(keep, alert_ids, text, *script, tenant=None, chat_id=None):
    """One turn sent with ``alert_ids`` selected: (chat ID, events)."""
    chat_id = chat_id or keep.chat(tenant)
    context = {"section": "alerts", "selected_alert_ids": alert_ids}
    answer, stream = keep.send(chat_id, text, *script, tenant=tenant, context=context)
    assert answer.status_code == 200, answer.text
    return chat_id, stream


def tool_results(model_call):
    return [json.loads(m["content"]) for m in model_call["messages"] if m["role"] == "tool"]


def revisions(keep, alert_ids):
    return {alert: keep.alert(alert)["meta"]["revision"] for alert in alert_ids}


def bulk(keep, expected, kind, value):
    items = [{"alert_id": a, "expected_revision": r} for a, r in expected.items()]
    return keep.client.post(
        f"/api/tenants/{keep.tenant}/alerts/bulk-commands",
        json={"command_id": str(uuid4()), "kind": kind, "value": value, "items": items},
    )


def test_selected_alerts_are_assigned_after_approval(keep):
    """Requirements: REV-80; assistant 2, 4, 5 and 6; verification Keep assistant 19.
    REV-81: the card Prepare again stores replaces the one it was built from."""
    *selected, other = keep.alerts(4)
    before = revisions(keep, selected)
    _, stream = select(
        keep,
        selected,
        "Assign them to me",
        call("propose_alert_assign", alert_ids=["selected"], assignee_id=keep.me),
        say("I prepared assigning the 3 selected alerts."),
    )
    assert stream["turn"]["user_message"]["selected_alerts"] == 3
    # The model hears how many alerts are selected, never which.
    system = keep.model.calls[0]["system"]
    assert "The user selected 3 alerts in the list." in system
    assert not [alert for alert in selected if alert in system]
    proposal = stream["proposal"]["proposal"]
    assert proposal["state"] == "pending"
    assert [item["target"]["id"] for item in proposal["items"]] == selected
    assert revisions(keep, selected) == before
    stored = keep.stored_proposal(proposal["id"])
    assert '"selected"' not in json.dumps(stored, default=str)

    # Prepare again reads the stored IDs, not the selection of that moment.
    again = keep.post(f"/proposals/{proposal['id']}/prepare-again").json()["data"]["proposal"]
    assert [item["target"]["id"] for item in again["items"]] == selected
    refused = keep.approve(proposal["id"])  # replaced by the card prepared again
    assert refused.status_code == 409 and refused.json()["error"]["code"] == "proposal_not_pending"
    assert revisions(keep, selected) == before

    result = keep.approve(again["id"]).json()["data"]
    assert [item["result"] for item in result["items"]] == [{"outcome": "applied"}] * 3
    for alert in selected:
        assert keep.alert(alert)["data"]["assignee_id"] == keep.me
        assert sum(marked(entry, again["id"]) for entry in keep.history(alert)) == 1
    assert keep.alert(other)["data"].get("assignee_id") is None


def test_part_of_the_selection_makes_a_smaller_card(keep):
    """Requirements: REV-80; assistant 2 and 4; verification Keep assistant 19."""
    selected = keep.alerts(5)
    _, stream = select(
        keep,
        selected,
        "Resolve the first and the fourth",
        call("read_selected_alerts"),
        call("propose_alert_resolve", alert_ids=[selected[0], selected[3]]),
        say("Two of the five."),
    )
    (read,) = tool_results(keep.model.calls[1])
    assert [row["id"] for row in read["data"]["alerts"]] == selected
    items = stream["proposal"]["proposal"]["items"]
    assert [item["target"]["id"] for item in items] == [selected[0], selected[3]]


def test_selected_ids_the_user_cannot_read_are_dropped(keep, tenant):
    """Requirements: REV-80; assistant 5 and 9; verification Keep assistant 20."""
    readable, retired = keep.alerts(2)
    unknown = str(uuid4())
    with keep.db.transaction() as conn:
        conn.execute(
            "UPDATE alert_identities SET retired_at=clock_timestamp() WHERE id=%s", (retired,)
        )
    script = (
        call("read_selected_alerts", activity=True),
        call("propose_alert_resolve", alert_ids=["selected"]),
        say("One alert."),
    )
    chat_id, stream = select(keep, [retired, unknown, readable, readable], "Resolve them", *script)
    assert stream["turn"]["user_message"]["selected_alerts"] == 1
    items = stream["proposal"]["proposal"]["items"]
    assert [item["target"]["id"] for item in items] == [readable]
    with keep.db.transaction() as conn:
        stored = conn.execute(
            "SELECT * FROM assistant_messages WHERE chat_id=%s", (chat_id,)
        ).fetchall()
    proposal = keep.stored_proposal(stream["proposal"]["proposal"]["id"])
    seen = json.dumps([keep.model.calls, stored, proposal], default=str)
    assert readable in seen and retired not in seen and unknown not in seen

    # The same alert is another tenant's there: nothing of it is selected or sent.
    grant(keep, tenant, keep.me, "edit")
    keep.model.calls.clear()
    chat_id, stream = select(keep, [readable], "Resolve them", *script, tenant=tenant)
    assert "selected_alerts" not in stream["turn"]["user_message"]
    assert "proposal" not in stream
    assert "No alerts are selected." in keep.model.calls[0]["system"]
    with keep.db.transaction(tenant) as conn:
        stored = conn.execute(
            "SELECT * FROM assistant_messages WHERE chat_id=%s", (chat_id,)
        ).fetchall()
    assert stored and readable not in json.dumps([keep.model.calls, stored], default=str)


def test_selection_bounds_and_nothing_selected(keep):
    """Requirements: REV-80; assistant 4 and 5; verification Keep assistant 19 and 20."""
    keep.alerts(1)
    chat_id = keep.chat()
    for refused in ([str(uuid4()) for _ in range(101)], ["not-an-id"], ["selected"]):
        context = {"section": "alerts", "selected_alert_ids": refused}
        answer, _ = keep.send(chat_id, "Assign them to me", context=context)
        assert answer.status_code == 422, answer.text
    assert keep.client.get(f"{keep.base()}/chats/{chat_id}").json()["data"]["messages"] == []
    assert keep.model.calls == []

    _, stream = select(
        keep,
        [],
        "Assign them to me",
        call("propose_alert_assign", alert_ids=["selected"], assignee_id=keep.me),
        say("Which alerts do you mean?"),
        chat_id=chat_id,
    )
    (result,) = tool_results(keep.model.calls[1])
    assert "No alerts are selected" in result["error"] and "data" not in result
    assert "proposal" not in stream and "error" not in stream


@pytest.mark.parametrize("change", ["assign", "link", "resolve"])
def test_approve_returns_the_revisions_the_next_bulk_command_needs(keep, change):
    """Requirements: REV-80; assistant 5 and 6; verification Keep assistant 23.

    Linking alerts, and an incident that resolves because all its alerts did, also
    advance alert revisions, so they are read after the whole change ran.
    """
    *changed, bystander = keep.alerts(3)
    incident = keep.client.post(
        f"/api/tenants/{keep.tenant}/incidents",
        json={
            "command_id": str(uuid4()),
            "title": "Selected alerts " + uuid4().hex[:8],
            "severity": "high",
            "alert_ids": changed if change == "resolve" else [],
        },
    )
    assert incident.status_code == 201, incident.text
    incident_id = incident.json()["data"]["id"]
    tool, arguments = {
        "assign": ("propose_alert_assign", {"assignee_id": keep.me}),
        "link": ("propose_incident_link_alerts", {"incident_id": incident_id}),
        "resolve": ("propose_alert_resolve", {}),
    }[change]
    _, stream = select(
        keep, changed, "Do it", call(tool, alert_ids=["selected"], **arguments), say("Ready.")
    )
    proposal = stream["proposal"]["proposal"]
    # The list's selection now, which needn't be the message's: one more alert.
    selected = [*changed, bystander]
    ticked = revisions(keep, selected)
    body = {"command_id": str(uuid4()), "selected_alert_ids": [*selected, str(uuid4())]}
    answer = keep.approve(proposal["id"], **body)
    assert answer.status_code == 200 and answer.json()["data"]["state"] == "applied", answer.text
    current = answer.json()["meta"]["alert_revisions"]
    assert current == revisions(keep, selected)
    assert all(int(current[alert]) > int(ticked[alert]) for alert in changed)
    assert current[bystander] == ticked[bystander]
    if change == "resolve":
        found = keep.client.get(f"/api/tenants/{keep.tenant}/incidents/{incident_id}")
        assert found.json()["data"]["status"] == "resolved"

    # With the revisions from before the approval, the whole bulk command is refused.
    value = ("set_assignee", None) if change == "assign" else ("set_assignee", keep.me)
    assert bulk(keep, ticked, *value).status_code == 409
    done = bulk(keep, current, *value)
    assert done.status_code == 200, done.text

    # A replayed answer holds today's revisions; the receipt and the proposal hold none.
    replay = keep.approve(proposal["id"], **body)
    assert replay.json()["data"] == answer.json()["data"]
    latest = replay.json()["meta"]["alert_revisions"]
    assert latest == revisions(keep, selected) and latest != current
    # With nothing selected, the alerts on the card are still answered.
    plain = keep.approve(proposal["id"], command_id=body["command_id"])
    on_card = [] if change == "link" else changed
    assert plain.status_code == 200
    assert plain.json()["meta"].get("alert_revisions", {}) == revisions(keep, on_card)
    stored = json.dumps(keep.stored_proposal(proposal["id"]), default=str)
    assert "alert_revisions" not in stored and "selected_alert_ids" not in stored


def test_approve_bounds_the_selection_before_it_changes_anything(keep, tenant):
    """Requirements: REV-80; assistant 5 and 9; verification Keep assistant 20 and 23."""
    alerts = keep.alerts(1)
    _, proposal = keep.propose("propose_alert_resolve", alert_ids=alerts)
    for refused in ([str(uuid4()) for _ in range(101)], ["not-an-id"]):
        answer = keep.approve(proposal["id"], selected_alert_ids=refused)
        assert answer.status_code == 422, answer.text
    assert keep.alert(alerts[0])["data"]["status"] == "firing"
    # Another user's approve is refused before any revision is read.
    with as_other_user(keep):
        answer = keep.approve(proposal["id"], selected_alert_ids=alerts)
    assert answer.status_code == 404 and "alert_revisions" not in answer.text


# A8: retries -----------------------------------------------------------------------


def test_retried_approve_returns_the_stored_result_and_applies_once(keep):
    """Requirements: REV-79; assistant 5 and 6 (A8)."""
    alerts = keep.alerts(2)
    _, proposal = keep.propose("propose_alert_resolve", alert_ids=alerts)
    body = {"command_id": str(uuid4())}
    first = keep.client.post(f"{keep.base()}/proposals/{proposal['id']}/approve", json=body)
    again = keep.client.post(f"{keep.base()}/proposals/{proposal['id']}/approve", json=body)
    assert first.status_code == again.status_code == 200
    assert first.json() == again.json()
    for alert in alerts:
        assert sum(marked(entry, proposal["id"]) for entry in keep.history(alert)) == 1
    changed = keep.client.post(
        f"{keep.base()}/proposals/{proposal['id']}/approve",
        json={**body, "edits": [{"index": 0, "text": "x"}]},
    )
    assert changed.status_code == 409 and changed.json()["error"]["code"] == "idempotency_conflict"


def test_interrupted_approval_stays_approving_and_a_later_retry_finishes(keep, monkeypatch):
    """Requirements: REV-79; assistant 6 (A8: approving never expires)."""
    alerts = keep.alerts(4)
    _, proposal = keep.propose("propose_alert_assign", alert_ids=alerts, assignee_id=keep.me)
    real = approval.run_item
    ran = []

    def interrupted(request, ctx, item):
        if item["index"] == 2:
            raise AppError("database_unavailable", "Interrupted.", 503)
        ran.append(item["index"])
        return real(request, ctx, item)

    monkeypatch.setattr(approval, "run_item", interrupted)
    answer = keep.approve(proposal["id"])
    assert answer.status_code == 503
    stored = keep.stored_proposal(proposal["id"])
    assert stored["state"] == "approving"
    assert [item.get("result") for item in stored["items"]["items"]] == [
        {"outcome": "applied"},
        {"outcome": "applied"},
        None,
        None,
    ]
    # More than 60 minutes later the proposal still continues.
    with keep.db.transaction() as conn:
        conn.execute(
            "UPDATE assistant_proposals SET created_at=created_at-interval '3 hours',"
            "expires_at=expires_at-interval '3 hours' WHERE id=%s",
            (proposal["id"],),
        )
    replayed = []

    def counting(request, ctx, item):
        replayed.append(item["index"])
        return real(request, ctx, item)

    monkeypatch.setattr(approval, "run_item", counting)
    finished = keep.approve(proposal["id"])
    assert finished.status_code == 200, finished.text
    assert finished.json()["data"]["state"] == "applied"
    assert replayed == [2, 3]  # the first two kept their stored results
    for alert in alerts:
        assert keep.alert(alert)["data"]["assignee_id"] == keep.me
        assert sum(marked(entry, proposal["id"]) for entry in keep.history(alert)) == 1


def test_item_committed_before_its_result_was_stored_replays_from_its_receipt(keep, monkeypatch):
    """Requirements: REV-79; assistant 6 (A8: finished items replay from their receipts).

    The interruption comes after item 2's command committed and before its result was
    stored in the proposal: the retry runs item 2 again with the same ``command_id``,
    and the command answers from its own receipt instead of changing the alert twice.
    """
    alerts = keep.alerts(4)
    _, proposal = keep.propose("propose_alert_assign", alert_ids=alerts, assignee_id=keep.me)

    def activity():
        with keep.db.transaction(keep.tenant) as conn:
            found = conn.execute(
                "SELECT alert_id,count(*) AS total,"
                " count(*) FILTER (WHERE evidence->'context'->>'proposal_id'=%s) AS marked"
                " FROM alert_activity WHERE tenant_id=%s AND alert_id=ANY(%s::uuid[])"
                " GROUP BY alert_id",
                (proposal["id"], keep.tenant, alerts),
            ).fetchall()
        return {str(row["alert_id"]): (row["total"], row["marked"]) for row in found}

    before = activity()
    real = store.record_result

    def interrupted(conn, tenant, proposal_id, index, result):
        if index == 2:
            raise AppError("database_unavailable", "Interrupted.", 503)
        return real(conn, tenant, proposal_id, index, result)

    monkeypatch.setattr(store, "record_result", interrupted)
    answer = keep.approve(proposal["id"])
    assert answer.status_code == 503
    stored = keep.stored_proposal(proposal["id"])
    assert stored["state"] == "approving"
    assert [item.get("result") for item in stored["items"]["items"]] == [
        {"outcome": "applied"},
        {"outcome": "applied"},
        None,
        None,
    ]
    # Item 2's command committed although its result was not stored.
    assert keep.alert(alerts[2])["data"]["assignee_id"] == keep.me
    monkeypatch.setattr(store, "record_result", real)
    real_item, ran = approval.run_item, []

    def counting(request, ctx, item):
        ran.append(item["index"])
        return real_item(request, ctx, item)

    monkeypatch.setattr(approval, "run_item", counting)
    finished = keep.approve(proposal["id"])
    assert finished.status_code == 200, finished.text
    result = finished.json()["data"]
    assert result["state"] == "applied"
    assert [item["result"] for item in result["items"]] == [{"outcome": "applied"}] * 4
    assert ran == [2, 3]
    # One activity row per alert, each marked with the proposal: nothing applied twice.
    assert activity() == {alert: (before.get(alert, (0, 0))[0] + 1, 1) for alert in alerts}
    for alert in alerts:
        assert keep.alert(alert)["data"]["assignee_id"] == keep.me


def test_retried_message_replays_the_stored_turn(keep):
    """Requirements: REV-79; assistant 5 (A8)."""
    alerts = keep.alerts(1)
    chat_id = keep.chat()
    command_id = str(uuid4())
    first, stream = keep.send(
        chat_id,
        "Resolve it",
        call("propose_alert_resolve", alert_ids=alerts),
        say("Ready."),
        command_id=command_id,
    )
    calls = len(keep.model.calls)
    again, replay = keep.send(chat_id, "Resolve it", command_id=command_id)
    assert again.status_code == 200
    assert len(keep.model.calls) == calls  # the model was not called again
    assert replay["_order"] == stream["_order"]
    for name in ("turn", "message", "proposal", "done"):
        assert replay[name] == stream[name], name
    detail = keep.client.get(f"{keep.base()}/chats/{chat_id}").json()["data"]
    assert [m["role"] for m in detail["messages"]] == ["user", "assistant"]
    assert len(detail["proposals"]) == 1
    changed, _ = keep.send(chat_id, "Something else", command_id=command_id)
    assert changed.status_code == 409 and changed.json()["error"]["code"] == "idempotency_conflict"


def test_failed_turn_keeps_the_user_message(keep):
    """Requirements: REV-79; assistant 10 (A14)."""
    keep.alerts(1)
    chat_id = keep.chat()
    answer, stream = keep.send(chat_id, "Hello", ModelUnavailable("down"))
    assert answer.status_code == 200
    assert stream["error"]["code"] == "assistant_model_unavailable"
    assert stream["_order"][-2:] == ["error", "done"]
    detail = keep.client.get(f"{keep.base()}/chats/{chat_id}").json()["data"]
    assert [(m["role"], m.get("text")) for m in detail["messages"]] == [("user", "Hello")]
    assert detail["title"] == "Hello"


def shown(keep, chat_id):
    """The chat as its user reads it: each message's ID, and its text when it is theirs."""
    detail = keep.client.get(f"{keep.base()}/chats/{chat_id}").json()["data"]
    return [(message["id"], message.get("text")) for message in detail["messages"]]


def test_try_again_replaces_the_failed_turn(keep):
    """Requirements: REV-79 (user decision 2026-12-25); assistant 4, 5 and 10;
    verification Keep assistant 44."""
    keep.alerts(1)
    chat_id, before = keep.ask("What is firing?", say("One alert."))
    text = "What changed today?"
    _, failed = keep.send(chat_id, text, call("search_alerts"), ModelUnavailable("down"))
    old = [failed["turn"]["user_message"]["id"], failed["message"]["message"]["id"]]
    assert failed["error"]["code"] == "assistant_model_unavailable"

    command_id = str(uuid4())
    again = {"command_id": command_id, "replaces": old[0]}
    answer, stream = keep.send(chat_id, text, say("Nothing changed."), **again)
    assert answer.status_code == 200, answer.text
    assert stream["turn"]["replaced_message_ids"] == old
    # The model reads the message once, and nothing of the attempt that failed.
    assert keep.model.calls[-1]["messages"] == [
        {"role": "user", "text": "What is firing?"},
        {"role": "assistant", "text": "One alert."},
        {"role": "user", "text": text},
    ]
    now = [
        (before["turn"]["user_message"]["id"], "What is firing?"),
        (before["message"]["message"]["id"], None),
        (stream["turn"]["user_message"]["id"], text),
        (stream["message"]["message"]["id"], None),
    ]
    assert shown(keep, chat_id) == now

    # The same command replays the same events and runs nothing.
    calls = len(keep.model.calls)
    _, replay = keep.send(chat_id, text, **again)
    assert replay["turn"] == stream["turn"] and replay["message"] == stream["message"]
    assert len(keep.model.calls) == calls and shown(keep, chat_id) == now


def test_try_again_hides_no_answer_card_or_running_turn(keep):
    """Requirements: REV-79 (user decision 2026-12-25); assistant 4; verification Keep
    assistant 44. A cut-off turn can have finished on the server, or still be marked
    running after the API restarted: then the message is added and nothing goes."""
    alerts = keep.alerts(1)
    chat_id, answered = keep.ask("What is firing?", say("One alert."))
    elsewhere, failed = keep.ask("Hello", ModelUnavailable("down"))
    card, proposed = keep.ask(
        "Resolve it", call("propose_alert_resolve", alert_ids=alerts), say("Ready.")
    )
    running, cut = keep.ask("Hello", ModelUnavailable("down"))
    with keep.db.transaction() as conn:
        for stream, state in ((proposed, "cancelled"), (cut, "running")):
            conn.execute(
                "UPDATE assistant_messages SET body=jsonb_set(jsonb_set(body,'{turn,state}',%s),"
                "'{turn,started_at}',to_jsonb(clock_timestamp())) WHERE id=%s",
                (f'"{state}"', stream["turn"]["user_message"]["id"]),
            )
    for chat, stream in (
        (chat_id, answered),
        (chat_id, failed),  # a message of another chat
        (card, proposed),
        (running, cut),
    ):
        before, there = shown(keep, chat), shown(keep, elsewhere)
        target = stream["turn"]["user_message"]["id"]
        answer, again = keep.send(chat, "Once more", say("Done."), replaces=target)
        assert answer.status_code == 200, answer.text
        assert "replaced_message_ids" not in again["turn"]
        assert shown(keep, chat)[:-2] == before and shown(keep, elsewhere) == there


# A9: every alert operation ---------------------------------------------------------


def approve_and_check(keep, proposal, alert):
    result = keep.approve(proposal["id"]).json()["data"]
    assert result["state"] == "applied", result
    entries = [entry for entry in keep.history(alert) if marked(entry, proposal["id"])]
    assert len(entries) == 1 and entries[0]["actor_id"] == keep.me
    return result


def test_assign_and_unassign_make_exactly_the_previewed_change(keep):
    """Requirements: REV-79; assistant 6 and 8; alert operations 18 (A9)."""
    (alert,) = keep.alerts(1)
    _, proposal = keep.propose("propose_alert_assign", alert_ids=[alert], assignee_id=keep.me)
    fields = rows(proposal["items"][0]["fields"])
    assert (
        fields["Owner"]["old"] is None
        and fields["Status"]["old"] == keep.alert(alert)["data"]["status"]
    )
    approve_and_check(keep, proposal, alert)
    assert keep.alert(alert)["data"]["assignee_id"] == keep.me

    _, proposal = keep.propose("propose_alert_unassign", alert_ids=[alert])
    fields = rows(proposal["items"][0]["fields"])
    assert fields["Owner"]["old"]["id"] == keep.me and fields["Owner"]["new"] is None
    assert fields["Status"]["old"] == "acknowledged" and fields["Status"]["new"] == "firing"
    approve_and_check(keep, proposal, alert)
    assert keep.alert(alert)["data"].get("assignee_id") is None


def test_resolve_and_reopen_make_exactly_the_previewed_change(keep):
    """Requirements: REV-79; assistant 6 and 8; alert operations 18 (A9)."""
    (alert,) = keep.alerts(1)
    _, proposal = keep.propose("propose_alert_resolve", alert_ids=[alert])
    fields = rows(proposal["items"][0]["fields"])
    assert fields["Status"]["old"] == "firing" and fields["Status"]["new"] == "resolved"
    approve_and_check(keep, proposal, alert)
    assert keep.alert(alert)["data"]["status"] == "resolved"

    _, proposal = keep.propose("propose_alert_reopen", alert_ids=[alert])
    fields = rows(proposal["items"][0]["fields"])
    assert fields["Status"]["old"] == "resolved" and fields["Status"]["new"] == "firing"
    approve_and_check(keep, proposal, alert)
    assert keep.alert(alert)["data"]["status"] == "firing"


def test_dismiss_and_end_dismissal_make_exactly_the_previewed_change(keep):
    """Requirements: REV-79; assistant 6 and 8; alert operations 27 (A9)."""
    (alert,) = keep.alerts(1)
    _, proposal = keep.propose(
        "propose_alert_dismiss", alert_ids=[alert], duration_minutes=90, reason="Known noise"
    )
    assert keep.alert(alert)["data"].get("dismissed_until") is None
    approve_and_check(keep, proposal, alert)
    dismissed = keep.alert(alert)["data"]
    assert dismissed["dismissed_until"] is not None

    _, proposal = keep.propose("propose_alert_end_dismissal", alert_ids=[alert])
    assert proposal["items"][0]["fields"]
    approve_and_check(keep, proposal, alert)
    assert keep.alert(alert)["data"].get("dismissed_until") is None


def test_dismissing_a_resolved_alert_is_left_out(keep):
    """Requirements: REV-79; assistant 6; alert operations 27."""
    alerts = keep.alerts(2)
    keep.command(alerts[1], "set_status", "resolved")
    _, proposal = keep.propose("propose_alert_dismiss", alert_ids=alerts, duration_minutes=30)
    assert [item["target"]["id"] for item in proposal["items"]] == [alerts[0]]
    assert "left out" in proposal["footnote"]


def test_note_add_and_note_edit_make_exactly_the_previewed_change(keep):
    """Requirements: REV-79; assistant 6 and 8; alert operations 18 (A9)."""
    (alert,) = keep.alerts(1)
    _, proposal = keep.propose("propose_alert_note_add", alert_ids=[alert], text="Checked the CPU.")
    assert proposal["items"][0]["editable"] == "text"
    assert rows(proposal["items"][0]["fields"])["Note"]["text"] == "Checked the CPU."
    result = keep.approve(
        proposal["id"], edits=[{"index": 0, "text": "Checked the CPU twice."}]
    ).json()["data"]
    assert result["state"] == "applied" and result["can_undo"] is False
    notes = keep.client.get(f"/api/tenants/{keep.tenant}/alerts/{alert}/notes").json()["data"]
    assert [note["text"] for note in notes] == ["Checked the CPU twice."]
    note_id = notes[0]["id"]
    assert any(marked(entry, proposal["id"]) for entry in keep.history(alert))

    _, proposal = keep.propose(
        "propose_alert_note_edit", alert_id=alert, note_id=note_id, text="Checked the CPU and disk."
    )
    diff = rows(proposal["items"][0]["fields"])["Note"]
    assert diff["kind"] == "text_diff"
    assert {"op": "ins", "text": "and disk."} in diff["diff"] or any(
        part["op"] == "ins" for part in diff["diff"]
    )
    approve_and_check(keep, proposal, alert)
    notes = keep.client.get(f"/api/tenants/{keep.tenant}/alerts/{alert}/notes").json()["data"]
    assert notes[0]["text"] == "Checked the CPU and disk."


def test_note_edit_only_for_own_notes(keep):
    """Requirements: REV-79; assistant 3."""
    (alert,) = keep.alerts(1)
    with as_other_user(keep):
        current = keep.alert(alert)
        note = keep.client.post(
            f"/api/tenants/{keep.tenant}/alerts/{alert}/notes",
            json={
                "command_id": str(uuid4()),
                "expected_revision": current["meta"]["revision"],
                "text": "Theirs",
            },
        )
        assert note.status_code == 201, note.text
    chat_id, stream = keep.ask(
        "Edit that note",
        call(
            "propose_alert_note_edit",
            alert_id=alert,
            note_id=note.json()["data"]["id"],
            text="Mine",
        ),
        say("I can't edit that note."),
    )
    assert "proposal" not in stream
    tool_result = keep.model.calls[-1]["messages"][-1]["content"]
    assert "edits only notes you wrote" in tool_result


# A10: roles ------------------------------------------------------------------------


def test_viewer_gets_answers_but_no_change_tools(keep, tenant):
    """Requirements: REV-79; assistant 1 (A10)."""
    grant(keep, tenant, keep.me, "view")
    chat_id, stream = keep.ask(
        "Assign everything to me",
        call("propose_alert_assign", alert_ids=[str(uuid4())], assignee_id=keep.me),
        say("You can view only here."),
        tenant=tenant,
    )
    assert not [name for name in keep.model.calls[0]["tools"] if name.startswith("propose_")]
    assert "find_people" not in keep.model.calls[0]["tools"]
    assert "This user can view only" in keep.model.calls[0]["system"]
    assert "proposal" not in stream and "error" not in stream
    with keep.db.transaction() as conn:
        assert (
            conn.execute(
                "SELECT count(*) AS n FROM assistant_proposals WHERE chat_id=%s", (chat_id,)
            ).fetchone()["n"]
            == 0
        )
    status = keep.client.get(keep.base(tenant) + "/status").json()["data"]
    assert status == {"enabled": True, "provider": "openai", "can_change": False}


def test_role_dropped_before_approval_is_forbidden_and_nothing_changes(keep, tenant):
    """Requirements: REV-79; assistant 6 (A10)."""
    from test_alert_name import Source, v2

    grant(keep, tenant, keep.me, "edit")
    alert = str(Source(keep.db, tenant).apply(v2()))
    keep.tenant = str(tenant)
    _, proposal = keep.propose("propose_alert_resolve", alert_ids=[alert])
    grant(keep, tenant, keep.me, "view")
    result = keep.approve(proposal["id"]).json()["data"]
    assert result["state"] == "not_applied"
    assert result["items"][0]["result"]["code"] == "forbidden"
    assert keep.alert(alert)["data"]["status"] == "firing"


# A11: isolation --------------------------------------------------------------------


def test_chats_and_proposals_belong_to_one_user_and_one_tenant(keep, tenant):
    """Requirements: REV-79; assistant 9 (A11)."""
    alerts = keep.alerts(1)
    chat_id, proposal = keep.propose("propose_alert_resolve", alert_ids=alerts)
    with as_other_user(keep):
        assert keep.client.get(f"{keep.base()}/chats/{chat_id}").status_code == 404
        assert chat_id not in [
            c["id"] for c in keep.client.get(f"{keep.base()}/chats").json()["data"]
        ]
        for action in ("approve", "cancel", "prepare-again", "undo"):
            answer = keep.post(f"/proposals/{proposal['id']}/{action}")
            assert answer.status_code == 404, action
        answer, _ = keep.send(chat_id, "Hi")
        assert answer.status_code == 404
    grant(keep, tenant, keep.me, "edit")
    assert keep.approve(proposal["id"], tenant=tenant).status_code == 404
    assert keep.client.get(f"{keep.base(tenant)}/chats/{chat_id}").status_code == 404
    # Read tools read only the current tenant.
    _, stream = keep.ask(
        "What about this alert?",
        call("get_alert", alert_id=alerts[0]),
        say("I can't see it."),
        tenant=tenant,
    )
    result = json.loads(keep.model.calls[-1]["messages"][-1]["content"])
    assert result["error"].startswith("not_found") and "data" not in result
    assert keep.stored_proposal(proposal["id"])["state"] == "pending"


# A12: lifecycle --------------------------------------------------------------------


def test_cancelled_or_expired_proposals_cannot_be_approved(keep):
    """Requirements: REV-79; assistant 6 (A12)."""
    alerts = keep.alerts(2)
    _, cancelled = keep.propose("propose_alert_resolve", alert_ids=alerts[:1])
    answer = keep.post(f"/proposals/{cancelled['id']}/cancel")
    assert answer.status_code == 200 and answer.json()["data"]["state"] == "cancelled"
    refused = keep.approve(cancelled["id"])
    assert refused.status_code == 409 and refused.json()["error"]["code"] == "proposal_not_pending"

    _, expired = keep.propose("propose_alert_resolve", alert_ids=alerts[1:])
    with keep.db.transaction() as conn:
        conn.execute(
            "UPDATE assistant_proposals SET created_at=created_at-interval '61 minutes',"
            "expires_at=expires_at-interval '61 minutes' WHERE id=%s",
            (expired["id"],),
        )
    refused = keep.approve(expired["id"])
    assert refused.status_code == 409 and refused.json()["error"]["code"] == "proposal_not_pending"
    assert keep.post(f"/proposals/{expired['id']}/cancel").status_code == 409
    for alert in alerts:
        assert keep.alert(alert)["data"]["status"] == "firing"


# REV-81: a new message cancels the waiting change -------------------------------------


def resolve(alert_ids, text="Here is the change."):
    return call("propose_alert_resolve", alert_ids=alert_ids), say(text)


def test_new_message_cancels_the_waiting_change(keep):
    """Requirements: REV-81; assistant 5 (`turn` event, Proposal) and 6; verification Keep
    assistant 25."""
    alerts = keep.alerts(2)
    chat_id, first = keep.propose("propose_alert_resolve", alert_ids=alerts[:1])
    command_id = str(uuid4())
    answer, stream = keep.send(
        chat_id, "make it the other alert", *resolve(alerts[1:]), command_id=command_id
    )
    assert answer.status_code == 200 and "error" not in stream, stream
    assert stream["turn"]["cancelled_proposal_ids"] == [first["id"]]
    second = stream["proposal"]["proposal"]
    assert second["state"] == "pending" and "cancelled_by" not in second
    stored = keep.stored_proposal(first["id"])
    assert stored["state"] == "cancelled" and stored["decided_at"] is not None
    assert stored["items"]["cancelled_by"] == "message"
    listed = keep.client.get(f"{keep.base()}/chats").json()["data"]
    assert next(c for c in listed if c["id"] == chat_id)["pending_proposals"] == 1

    # A retry of the same message replays its turn and cancels nothing more.
    again, replay = keep.send(chat_id, "make it the other alert", command_id=command_id)
    assert again.status_code == 200 and replay["turn"] == stream["turn"]
    assert keep.stored_proposal(second["id"])["state"] == "pending"

    refused = keep.approve(first["id"])
    assert refused.status_code == 409 and refused.json()["error"]["code"] == "proposal_not_pending"
    assert keep.alert(alerts[0])["data"]["status"] == "firing"  # nothing changed
    assert keep.approve(second["id"]).json()["data"]["state"] == "applied"
    assert keep.alert(alerts[1])["data"]["status"] == "resolved"

    detail = keep.client.get(f"{keep.base()}/chats/{chat_id}").json()["data"]
    cards = {card["id"]: card for card in detail["proposals"]}
    assert cards[first["id"]]["state"] == "cancelled"
    assert cards[first["id"]]["cancelled_by"] == "message"
    assert "cancelled_by" not in cards[second["id"]]
    listed = keep.client.get(f"{keep.base()}/chats").json()["data"]
    assert next(c for c in listed if c["id"] == chat_id)["pending_proposals"] == 0

    # The Cancel button cancels without a reason.
    _, third = keep.propose("propose_alert_resolve", alert_ids=alerts[:1])
    button = keep.post(f"/proposals/{third['id']}/cancel").json()["data"]
    assert button["state"] == "cancelled" and "cancelled_by" not in button


def test_a_new_message_leaves_approving_expired_and_other_chats_cards(keep, monkeypatch):
    """Requirements: REV-81; assistant 6 (only pending, unexpired cards of the chat);
    verification Keep assistant 25."""
    alerts = keep.alerts(4)
    chat_id, approving = keep.propose("propose_alert_resolve", alert_ids=alerts[:1])
    real = approval.run_item

    def interrupted(request, ctx, item):
        raise AppError("database_unavailable", "Interrupted.", 503)

    monkeypatch.setattr(approval, "run_item", interrupted)
    assert keep.approve(approving["id"]).status_code == 503
    monkeypatch.setattr(approval, "run_item", real)
    assert keep.stored_proposal(approving["id"])["state"] == "approving"
    _, stream = keep.send(chat_id, "and the next one", *resolve(alerts[1:2]))
    assert "cancelled_proposal_ids" not in stream["turn"]  # approving is not waiting
    expired = stream["proposal"]["proposal"]
    with keep.db.transaction() as conn:
        conn.execute(
            "UPDATE assistant_proposals SET created_at=created_at-interval '61 minutes',"
            "expires_at=expires_at-interval '61 minutes' WHERE id=%s",
            (expired["id"],),
        )
    _, elsewhere = keep.propose("propose_alert_resolve", alert_ids=alerts[2:3])

    _, stream = keep.send(chat_id, "thanks", say("You're welcome."))
    assert "error" not in stream and "cancelled_proposal_ids" not in stream["turn"]
    assert keep.stored_proposal(approving["id"])["state"] == "approving"
    assert keep.stored_proposal(expired["id"])["state"] == "pending"  # reads expired
    detail = keep.client.get(f"{keep.base()}/chats/{chat_id}").json()["data"]
    states = {card["id"]: card["state"] for card in detail["proposals"]}
    assert states[expired["id"]] == "expired"
    assert keep.stored_proposal(elsewhere["id"])["state"] == "pending"
    # The interrupted approval still finishes.
    assert keep.approve(approving["id"]).json()["data"]["state"] == "applied"
    assert keep.alert(alerts[0])["data"]["status"] == "resolved"


def test_card_of_a_turn_that_ends_after_a_later_message_is_born_cancelled(keep):
    """Requirements: REV-81; assistant 6 (two tabs on two processes); verification Keep
    assistant 25."""
    alerts = keep.alerts(1)
    chat_id = keep.chat()

    def other_tab_writes():
        # Another process stores a message of this chat while this turn runs.
        with keep.db.transaction() as conn:
            row = conn.execute(
                "SELECT tenant_id,coalesce(max(seq)+1,0) AS seq FROM assistant_messages"
                " WHERE chat_id=%s GROUP BY tenant_id",
                (chat_id,),
            ).fetchone()
            conn.execute(
                "INSERT INTO assistant_messages(id,tenant_id,chat_id,seq,role,body,created_at)"
                " VALUES(%s,%s,%s,%s,'user',%s::jsonb,clock_timestamp())",
                (
                    uuid4(),
                    row["tenant_id"],
                    chat_id,
                    row["seq"],
                    json.dumps({"text": "other tab", "turn": {"state": "done"}}),
                ),
            )
        return call("propose_alert_resolve", alert_ids=alerts)

    answer, stream = keep.send(chat_id, "Resolve it", other_tab_writes, say("Ready."))
    assert answer.status_code == 200 and "error" not in stream, stream
    card = stream["proposal"]["proposal"]
    assert card["state"] == "cancelled" and card["cancelled_by"] == "message"
    refused = keep.approve(card["id"])
    assert refused.status_code == 409 and refused.json()["error"]["code"] == "proposal_not_pending"


def test_change_cancelled_by_a_failed_turn_can_be_prepared_again(keep):
    """Requirements: REV-81; assistant 6 and 10 (the model is down after the cancel);
    verification Keep assistant 25."""
    alerts = keep.alerts(1)
    chat_id, first = keep.propose("propose_alert_resolve", alert_ids=alerts)
    answer, stream = keep.send(chat_id, "make it later", ModelUnavailable("down"))
    assert answer.status_code == 200
    assert stream["turn"]["cancelled_proposal_ids"] == [first["id"]]
    assert stream["error"]["code"] == "assistant_model_unavailable"
    assert keep.stored_proposal(first["id"])["state"] == "cancelled"
    again = keep.post(f"/proposals/{first['id']}/prepare-again")
    assert again.status_code == 200, again.text
    fresh = again.json()["data"]["proposal"]
    assert fresh["state"] == "pending" and "cancelled_by" not in fresh
    assert "cancelled_proposal_ids" not in again.json()["data"]  # nothing else waited
    assert keep.approve(fresh["id"]).json()["data"]["state"] == "applied"
    assert keep.alert(alerts[0])["data"]["status"] == "resolved"


# REV-81: one waiting card per chat ------------------------------------------------------


def test_prepare_again_replaces_the_waiting_card(keep):
    """Requirements: REV-81; assistant 5 (prepare-again answer, Proposal `cancelled_by`)
    and 6 (one waiting card per chat); verification Keep assistant 27."""
    alerts = keep.alerts(2)
    chat_id, first = keep.propose("propose_alert_resolve", alert_ids=alerts[:1])
    _, stream = keep.send(chat_id, "make it the other alert", *resolve(alerts[1:]))
    second = stream["proposal"]["proposal"]
    assert second["state"] == "pending"
    # Prepare it again on the card the message cancelled: the new card replaces the one
    # that waits.
    body = {"command_id": str(uuid4())}
    answer = keep.post(f"/proposals/{first['id']}/prepare-again", **body)
    assert answer.status_code == 200, answer.text
    data = answer.json()["data"]
    fresh = data["proposal"]
    assert fresh["state"] == "pending" and "cancelled_by" not in fresh
    assert data["cancelled_proposal_ids"] == [second["id"]]
    stored = keep.stored_proposal(second["id"])
    assert stored["state"] == "cancelled" and stored["decided_at"] is not None
    assert stored["items"]["cancelled_by"] == "newer_change"
    # A retry replays the receipt and replaces nothing more.
    assert keep.post(f"/proposals/{first['id']}/prepare-again", **body).json() == answer.json()
    assert keep.stored_proposal(fresh["id"])["state"] == "pending"

    detail = keep.client.get(f"{keep.base()}/chats/{chat_id}").json()["data"]
    cards = {card["id"]: card for card in detail["proposals"]}
    assert len(cards) == 3
    assert cards[first["id"]]["cancelled_by"] == "message"
    assert cards[second["id"]]["state"] == "cancelled"
    assert cards[second["id"]]["cancelled_by"] == "newer_change"
    assert [card["id"] for card in cards.values() if card["state"] == "pending"] == [fresh["id"]]
    listed = keep.client.get(f"{keep.base()}/chats").json()["data"]
    assert next(c for c in listed if c["id"] == chat_id)["pending_proposals"] == 1

    refused = keep.approve(second["id"])
    assert refused.status_code == 409 and refused.json()["error"]["code"] == "proposal_not_pending"
    assert keep.alert(alerts[1])["data"]["status"] == "firing"  # nothing changed
    assert keep.approve(fresh["id"]).json()["data"]["state"] == "applied"
    assert keep.alert(alerts[0])["data"]["status"] == "resolved"
    # The model reads the replaced card apart from the one the message cancelled.
    keep.send(chat_id, "thanks", say("You're welcome."))
    history = json.dumps(keep.model.calls[-1]["messages"])
    assert "(replaced by a newer change)" in history
    assert "(cancelled when the user wrote again)" in history


def test_turn_card_replaces_a_card_prepared_again_while_it_ran(keep):
    """Requirements: REV-81; assistant 5 (`proposal` event `cancelled_proposal_ids`, a
    retried message replays the same stream) and 6 (one waiting card per chat);
    verification Keep assistant 27."""
    alerts = keep.alerts(2)
    chat_id, first = keep.propose("propose_alert_resolve", alert_ids=alerts[:1])
    prepared = str(uuid4())

    def prepared_again_meanwhile():
        # Prepare it again, pressed while this turn runs, stores a waiting card.
        with keep.db.transaction() as conn:
            conn.execute(
                "INSERT INTO assistant_proposals(id,tenant_id,chat_id,message_id,principal_id,"
                "state,title,items,created_at,expires_at) SELECT %s,tenant_id,chat_id,"
                "message_id,principal_id,'pending',title,items-'cancelled_by',"
                "clock_timestamp(),clock_timestamp()+interval '60 minutes'"
                " FROM assistant_proposals WHERE id=%s",
                (prepared, first["id"]),
            )
        return call("propose_alert_resolve", alert_ids=alerts[1:])

    command_id = str(uuid4())
    answer, stream = keep.send(
        chat_id,
        "make it the other alert",
        prepared_again_meanwhile,
        say("Ready."),
        command_id=command_id,
    )
    assert answer.status_code == 200 and "error" not in stream, stream
    assert stream["turn"]["cancelled_proposal_ids"] == [first["id"]]
    card = stream["proposal"]["proposal"]
    assert card["state"] == "pending" and "cancelled_by" not in card
    assert stream["proposal"]["cancelled_proposal_ids"] == [prepared]
    stored = keep.stored_proposal(prepared)
    assert stored["state"] == "cancelled" and stored["items"]["cancelled_by"] == "newer_change"

    # A retry replays the whole stream, the replaced IDs included, and replaces nothing.
    again, replay = keep.send(chat_id, "make it the other alert", command_id=command_id)
    assert again.status_code == 200 and replay == stream
    assert keep.stored_proposal(card["id"])["state"] == "pending"
    refused = keep.approve(prepared)
    assert refused.status_code == 409 and refused.json()["error"]["code"] == "proposal_not_pending"
    assert keep.approve(card["id"]).json()["data"]["state"] == "applied"
    assert keep.alert(alerts[1])["data"]["status"] == "resolved"


def test_a_newer_change_leaves_approving_expired_and_other_chats_cards(keep, monkeypatch):
    """Requirements: REV-81; assistant 6 (only pending, unexpired cards of the chat) and 7
    (Undo starts `approving` and replaces nothing); verification Keep assistant 27."""
    alerts = keep.alerts(4)
    chat_id, approving = keep.propose(
        "propose_alert_assign", alert_ids=alerts[:1], assignee_id=keep.me
    )
    real = approval.run_item

    def interrupted(request, ctx, item):
        raise AppError("database_unavailable", "Interrupted.", 503)

    monkeypatch.setattr(approval, "run_item", interrupted)
    assert keep.approve(approving["id"]).status_code == 503
    monkeypatch.setattr(approval, "run_item", real)
    _, stream = keep.send(chat_id, "and the next one", *resolve(alerts[1:2]))
    expired = stream["proposal"]["proposal"]
    with keep.db.transaction() as conn:
        conn.execute(
            "UPDATE assistant_proposals SET created_at=created_at-interval '61 minutes',"
            "expires_at=expires_at-interval '61 minutes' WHERE id=%s",
            (expired["id"],),
        )
    _, elsewhere = keep.propose("propose_alert_resolve", alert_ids=alerts[2:3])

    def untouched():
        assert keep.stored_proposal(approving["id"])["state"] == "approving"
        assert keep.stored_proposal(expired["id"])["state"] == "pending"  # reads expired
        assert keep.stored_proposal(elsewhere["id"])["state"] == "pending"

    # Prepare it again on the expired card: nothing else in the chat waits.
    answer = keep.post(f"/proposals/{expired['id']}/prepare-again")
    assert answer.status_code == 200, answer.text
    fresh = answer.json()["data"]["proposal"]
    assert fresh["state"] == "pending"
    assert "cancelled_proposal_ids" not in answer.json()["data"]
    untouched()
    # A turn's card: the message cancels the waiting card; the card replaces nothing more.
    _, stream = keep.send(chat_id, "and the last one", *resolve(alerts[3:]))
    assert stream["turn"]["cancelled_proposal_ids"] == [fresh["id"]]
    assert "cancelled_proposal_ids" not in stream["proposal"]
    latest = stream["proposal"]["proposal"]
    untouched()
    # Undo stores its change `approving`: the waiting card stays.
    assert keep.approve(approving["id"]).json()["data"]["state"] == "applied"
    undo = keep.post(f"/proposals/{approving['id']}/undo")
    assert undo.status_code == 200, undo.text
    assert undo.json()["data"]["proposal"]["state"] == "approving"
    assert "cancelled_proposal_ids" not in undo.json()["data"]
    assert keep.stored_proposal(latest["id"])["state"] == "pending"
    assert keep.approve(undo.json()["data"]["proposal"]["id"]).json()["data"]["state"] == "applied"


def test_prepare_again_uses_current_state(keep):
    """Requirements: REV-79; assistant 6 (A12). REV-81: the new card replaces the waiting
    card it was built from (one waiting card per chat)."""
    alerts = keep.alerts(3)
    chat_id, proposal = keep.propose("propose_alert_assign", alert_ids=alerts, assignee_id=keep.me)
    keep.command(alerts[0], "set_assignee", keep.me)
    answer = keep.post(f"/proposals/{proposal['id']}/prepare-again")
    assert answer.status_code == 200, answer.text
    again = answer.json()["data"]
    assert again["message"]["role"] == "assistant"
    fresh = again["proposal"]
    assert fresh["id"] != proposal["id"] and fresh["state"] == "pending"
    assert [item["target"]["id"] for item in fresh["items"]] == alerts[1:]
    assert fresh["footnote"] == "1 alert already assigned that way was left out."
    assert again["cancelled_proposal_ids"] == [proposal["id"]]
    stored = keep.stored_proposal(proposal["id"])
    assert stored["state"] == "cancelled" and stored["items"]["cancelled_by"] == "newer_change"


def test_undo_runs_the_inverse_without_approval_and_creates_offer_none(keep):
    """Requirements: REV-79; assistant 7 (A12).

    Pressing Undo is the approval: the inverse is stored ``approving``, so it can't be
    cancelled or expire, and the approve call the panel makes at once finishes it.
    """
    alerts = keep.alerts(2)
    _, proposal = keep.propose("propose_alert_assign", alert_ids=alerts, assignee_id=keep.me)
    assert keep.approve(proposal["id"]).json()["data"]["can_undo"] is True
    body = {"command_id": str(uuid4())}
    answer = keep.post(f"/proposals/{proposal['id']}/undo", **body)
    assert answer.status_code == 200, answer.text
    inverse = answer.json()["data"]["proposal"]
    assert inverse["state"] == "approving" and inverse["icon"] == "undo"
    assert inverse["undo_of"] == proposal["id"]
    assert {item["kind"] for item in inverse["items"]} == {"alert.unassign"}
    assert not {"direct", "planned", "changed_since"} & {*inverse, *inverse["items"][0]}
    # A retry is the same undo, not a second one.
    assert keep.post(f"/proposals/{proposal['id']}/undo", **body).json() == answer.json()
    assert keep.post(f"/proposals/{inverse['id']}/cancel").status_code == 409
    assert keep.approve(inverse["id"]).json()["data"]["state"] == "applied"
    for alert in alerts:
        assert keep.alert(alert)["data"].get("assignee_id") is None
        assert sum(marked(entry, inverse["id"]) for entry in keep.history(alert)) == 1

    _, note = keep.propose("propose_alert_note_add", alert_ids=alerts[:1], text="Seen.")
    assert keep.approve(note["id"]).json()["data"]["can_undo"] is False
    refused = keep.post(f"/proposals/{note['id']}/undo")
    assert refused.status_code == 409 and refused.json()["error"]["code"] == "nothing_to_undo"


def test_undo_leaves_an_alert_someone_took_since(keep):
    """Requirements: REV-79; assistant 6 and 7 (A7, A12).

    Nobody previews an undo, so it never replaces a later change: that alert keeps its
    new owner and the card says who took it. Prepare again shows the change and asks.
    """
    alerts = keep.alerts(2)
    _, proposal = keep.propose("propose_alert_assign", alert_ids=alerts, assignee_id=keep.me)
    keep.approve(proposal["id"])
    with as_other_user(keep) as omer:
        keep.command(alerts[0], "set_assignee", omer)
    inverse = keep.post(f"/proposals/{proposal['id']}/undo").json()["data"]["proposal"]
    result = keep.approve(inverse["id"]).json()["data"]
    assert result["state"] == "partial"
    taken, undone = result["items"]
    assert taken["target"]["id"] == alerts[0] and undone["result"] == {"outcome": "applied"}
    assert taken["result"]["code"] == "revision_conflict"
    assert taken["result"]["reason"].startswith("Omer Katz took it ")
    assert taken["result"]["reason"].endswith(" before you pressed Undo.")
    assert rows(taken["result"]["now"])["Owner"]["new"]["id"] == omer
    assert keep.alert(alerts[0])["data"]["assignee_id"] == omer
    assert keep.alert(alerts[1])["data"].get("assignee_id") is None

    again = keep.post(f"/proposals/{inverse['id']}/prepare-again").json()["data"]["proposal"]
    assert again["state"] == "pending" and len(again["items"]) == 1
    assert rows(again["items"][0]["fields"])["Owner"]["old"]["id"] == omer
    assert keep.approve(again["id"]).json()["data"]["state"] == "applied"
    assert keep.alert(alerts[0])["data"].get("assignee_id") is None


def test_undo_ignores_other_changes_and_ends_only_its_own_dismissal(keep):
    """Requirements: REV-79; assistant 7 (A12); alert operations 29."""
    alerts = keep.alerts(2)
    _, proposal = keep.propose("propose_alert_dismiss", alert_ids=alerts, duration_minutes=60)
    assert keep.approve(proposal["id"]).json()["data"]["state"] == "applied"
    # A later change to something else on the alert doesn't stop the undo.
    keep.command(alerts[0], "set_assignee", keep.me)
    with as_other_user(keep):
        until = (datetime.now(UTC) + timedelta(days=2)).strftime("%Y-%m-%dT%H:%M:%SZ")
        keep.command(alerts[1], "set_dismissal", {"until": until})
    inverse = keep.post(f"/proposals/{proposal['id']}/undo").json()["data"]["proposal"]
    result = keep.approve(inverse["id"]).json()["data"]
    assert [item["result"]["outcome"] for item in result["items"]] == ["applied", "not_applied"]
    with keep.db.transaction() as conn:
        ends = {
            str(row["id"]): row["dismissed_until"]
            for row in conn.execute(
                "SELECT id,dismissed_until FROM alerts WHERE id=ANY(%s::uuid[])", (alerts,)
            ).fetchall()
        }
    assert ends[alerts[0]] is None
    assert ends[alerts[1]].strftime("%Y-%m-%dT%H:%M:%SZ") == until


# A16: chats and retention ------------------------------------------------------------


def test_chat_list_window_and_final_cards(keep, tenant):
    """Requirements: REV-79; assistant 9 (A16)."""
    alerts = keep.alerts(1)
    old = keep.chat()
    first, proposal = keep.propose("propose_alert_resolve", alert_ids=alerts)
    keep.approve(proposal["id"])
    newest = keep.chat()
    listed = keep.client.get(f"{keep.base()}/chats").json()["data"]
    ids = [chat["id"] for chat in listed]
    assert ids.index(newest) < ids.index(first) < ids.index(old)
    entry = next(chat for chat in listed if chat["id"] == first)
    assert entry["applied_items"] == 1 and entry["pending_proposals"] == 0
    assert entry["title"] == "Please do it."
    detail = keep.client.get(f"{keep.base()}/chats/{first}").json()["data"]
    assert [m["role"] for m in detail["messages"]] == ["user", "assistant"]
    assert detail["proposals"][0]["state"] == "applied"
    assert detail["proposals"][0]["items"][0]["result"] == {"outcome": "applied"}

    with keep.db.transaction() as conn:
        conn.execute(
            "UPDATE assistant_chats SET created_at=clock_timestamp()-interval '32 days',"
            "updated_at=clock_timestamp()-interval '31 days' WHERE id=%s",
            (old,),
        )
    assert old not in [c["id"] for c in keep.client.get(f"{keep.base()}/chats").json()["data"]]
    assert keep.client.get(f"{keep.base()}/chats/{old}").status_code == 404
    with keep.db.transaction() as conn:  # hidden, not deleted
        assert conn.execute("SELECT 1 FROM assistant_chats WHERE id=%s", (old,)).fetchone()

    grant(keep, tenant, keep.me, "edit")
    other = keep.chat(tenant)
    assert [c["id"] for c in keep.client.get(f"{keep.base(tenant)}/chats").json()["data"]] == [
        other
    ]


def test_rename_changes_the_name_and_nothing_else(keep, tenant):
    """Requirements: REV-84; assistant 5 and 9; verification Keep assistant 39. A user with
    view access can do it."""
    grant(keep, tenant, keep.me, "view")
    chat_id, _ = keep.chat(tenant), keep.chat(tenant)
    path = f"{keep.base(tenant)}/chats/{chat_id}/rename"

    def listed():
        return keep.client.get(f"{keep.base(tenant)}/chats").json()["data"]

    newest, before = listed()
    body = {"command_id": str(uuid4()), "title": "  Deploys\n of\x00  tonight "}
    answer = keep.client.post(path, json=body)
    assert answer.status_code == 200, answer.text
    assert answer.json()["data"] == {"id": chat_id, "state": "renamed"}
    # The same place in the list and the same last activity.
    assert listed() == [newest, {**before, "title": "Deploys of tonight"}]

    assert keep.client.post(path, json=body).json() == answer.json()
    changed = keep.client.post(path, json={**body, "title": "Another name"})
    assert changed.status_code == 409 and changed.json()["error"]["code"] == "idempotency_conflict"
    for title in ("", " \n ", "\x00\u200b", "x" * 61):
        assert keep.post(f"/chats/{chat_id}/rename", tenant, title=title).status_code == 422, title
    with as_other_user(keep) as other:
        grant(keep, tenant, other, "edit")
        refused = keep.post(f"/chats/{chat_id}/rename", tenant, title="Mine now")
        assert refused.status_code == 404
    assert listed()[1]["title"] == "Deploys of tonight"

    # The first message doesn't name a chat its user named.
    keep.send(chat_id, "What is firing?", say("Nothing."), tenant=tenant)
    assert listed()[0]["title"] == "Deploys of tonight"
    with keep.db.transaction() as conn:
        (receipt,) = conn.execute(
            "SELECT result FROM command_receipts WHERE scope=%s",
            (f"{tenant}:{keep.me}:assistant-chat-rename",),
        ).fetchall()
    assert "tonight" not in json.dumps(receipt["result"])


def test_the_assistant_names_a_chat_once_and_never_over_its_user(keep):
    """Requirements: REV-84; assistant 5 and 9; verification Keep assistant 39."""
    keep.alerts(1)

    def listed(chat_id):
        chats = keep.client.get(f"{keep.base()}/chats").json()["data"]
        return next(chat for chat in chats if chat["id"] == chat_id)

    keep.model.naming = call("name_chat", name="Firing alerts")
    chat_id, stream = keep.ask("What is firing?", say("One alert."))
    assert stream["chat"] == {"title": "Firing alerts"} and stream["_order"][-1] == "done"
    assert listed(chat_id)["title"] == "Firing alerts"
    keep.model.naming = call("name_chat", name="Another name")
    keep.send(chat_id, "And now?", say("The same."))
    assert keep.model.named == 1 and listed(chat_id)["title"] == "Firing alerts"

    # The user names the chat while its first message is being answered.
    named = keep.chat()

    def renamed_meanwhile():
        with keep.db.transaction() as conn:
            store.rename_chat(conn, keep.tenant, keep.me, named, "Night shift")
        return call("name_chat", name="Another name")

    keep.model.naming = renamed_meanwhile
    _, stream = keep.send(named, "What is firing?", say("One alert."))
    assert keep.model.named == 2 and "chat" not in stream and "error" not in stream
    assert listed(named)["title"] == "Night shift"


def left_of(keep, chat_id):
    """How many rows each table holds of a chat."""
    with keep.db.transaction() as conn:
        return {
            table: conn.execute(
                f"SELECT count(*) AS n FROM {table} WHERE {key}=%s", (chat_id,)
            ).fetchone()["n"]
            for table, key in (
                ("assistant_chats", "id"),
                ("assistant_messages", "chat_id"),
                ("assistant_proposals", "chat_id"),
                ("assistant_chat_reviews", "chat_id"),
            )
        }


def test_delete_removes_the_chat_and_keeps_what_it_changed(keep, tenant):
    """Requirements: REV-84; assistant 5 and 9; verification Keep assistant 40. A user with
    view access can do it."""
    grant(keep, tenant, keep.me, "view")
    assert keep.post(f"/chats/{keep.chat(tenant)}/delete", tenant).status_code == 200
    alerts = keep.alerts(2)
    chat_id, applied = keep.propose("propose_alert_resolve", alert_ids=alerts[:1])
    assert keep.approve(applied["id"]).status_code == 200
    _, stream = keep.send(chat_id, "And this one", *resolve(alerts[1:]))
    waiting = stream["proposal"]["proposal"]
    other = keep.chat()
    with keep.db.transaction() as conn:
        conn.execute(
            "INSERT INTO assistant_chat_reviews(chat_id,tenant_id) VALUES(%s,%s)",
            (chat_id, keep.tenant),
        )
    everything = left_of(keep, chat_id)
    assert everything == {
        "assistant_chats": 1,
        "assistant_messages": 4,
        "assistant_proposals": 2,
        "assistant_chat_reviews": 1,
    }

    grant(keep, tenant, keep.me, "edit")
    assert keep.post(f"/chats/{chat_id}/delete", tenant).status_code == 404
    with as_other_user(keep):
        assert keep.post(f"/chats/{chat_id}/delete").status_code == 404
    assert left_of(keep, chat_id) == everything

    path = f"{keep.base()}/chats/{chat_id}/delete"
    body = {"command_id": str(uuid4())}
    answer = keep.client.post(path, json=body)
    assert answer.status_code == 200, answer.text
    assert answer.json()["data"] == {"id": chat_id, "state": "deleted"}
    assert set(left_of(keep, chat_id).values()) == {0}
    assert keep.client.post(path, json=body).json() == answer.json()
    assert keep.post(f"/chats/{chat_id}/delete").status_code == 404
    assert keep.client.get(f"{keep.base()}/chats/{chat_id}").status_code == 404
    ids = [chat["id"] for chat in keep.client.get(f"{keep.base()}/chats").json()["data"]]
    assert other in ids and chat_id not in ids

    # What was approved stays, with its history; what waited can't be approved any more.
    assert keep.alert(alerts[0])["data"]["status"] == "resolved"
    assert any(marked(entry, applied["id"]) for entry in keep.history(alerts[0]))
    assert keep.approve(waiting["id"]).status_code == 404
    assert keep.alert(alerts[1])["data"]["status"] == "firing"


def test_a_chat_is_not_deleted_while_its_change_is_applied(keep, monkeypatch):
    """Requirements: REV-84; assistant 9; verification Keep assistant 40."""
    alerts = keep.alerts(1)
    chat_id, proposal = keep.propose("propose_alert_resolve", alert_ids=alerts)
    real, during = approval.run_item, []

    def interrupted(request, ctx, item):
        with keep.db.transaction(keep.tenant) as conn, pytest.raises(AppError) as refused:
            store.delete_chat(conn, keep.tenant, keep.me, chat_id)
        during.append(refused.value.code)
        raise AppError("database_unavailable", "Interrupted.", 503)

    monkeypatch.setattr(approval, "run_item", interrupted)
    assert keep.approve(proposal["id"]).status_code == 503
    assert during == ["assistant_change_running"]
    monkeypatch.setattr(approval, "run_item", real)
    refused = keep.post(f"/chats/{chat_id}/delete")
    assert refused.status_code == 409
    assert refused.json()["error"]["code"] == "assistant_change_running"
    assert left_of(keep, chat_id)["assistant_messages"] == 2

    assert keep.approve(proposal["id"]).json()["data"]["state"] == "applied"
    assert keep.post(f"/chats/{chat_id}/delete").status_code == 200
    assert keep.alert(alerts[0])["data"]["status"] == "resolved"


def test_a_delete_waits_for_an_approval_that_came_first(keep):
    """Requirements: REV-84; assistant 9; verification Keep assistant 40. The approval has
    its card and isn't committed yet, so the delete can't see it: it has to wait for it."""
    chat_id, proposal = keep.propose("propose_alert_resolve", alert_ids=keep.alerts(1))
    with ThreadPoolExecutor(1) as pool:
        with keep.db.transaction() as conn:
            conn.execute(
                "UPDATE assistant_proposals SET state='approving' WHERE id=%s", (proposal["id"],)
            )
            delete = pool.submit(keep.post, f"/chats/{chat_id}/delete")
            with pytest.raises(TimeoutError):
                delete.result(timeout=1)
        refused = delete.result(timeout=10)
    assert refused.status_code == 409, refused.text
    assert refused.json()["error"]["code"] == "assistant_change_running"
    assert left_of(keep, chat_id)["assistant_proposals"] == 1


def test_keep_deletes_a_chat_only_for_its_user():
    """Requirements: REV-79, REV-82, REV-84; assistant 9 (A16: one statement deletes a chat,
    and it names the user). What the assistant knows about a user is the one other thing
    the assistant's code deletes (13)."""
    import keep.assistant

    root = Path(keep.assistant.__file__).parent
    allowed = "delete from assistant_chats where tenant_id=%s and id=%s and principal_id=%s"
    found = 0
    for path in root.parent.rglob("*.py"):
        text = path.read_text(encoding="utf-8").lower()
        if path == root / "store.py":
            found = text.count(allowed)
            text = text.replace(allowed, "")
        if path.is_relative_to(root):
            text = text.replace("delete from assistant_memory ", "")
            assert "delete from assistant" not in text, path
        for table in ("assistant_chats", "assistant_messages", "assistant_proposals"):
            assert f"delete from {table}" not in text, path
    assert found == 1
