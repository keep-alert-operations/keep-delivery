# ruff: noqa: F811 -- shared synthetic authenticated fixture
"""Requirements: REV-79; assistant 3, 5, 6, 7 and 8; incident operations 1-9 and 15.

The assistant's twelve incident operations on real PostgreSQL through the Product API:
a scripted model proposes, the stored preview's old values match the stored incident,
approval makes exactly the previewed change through the incident command, and the
incident activity it writes carries ``via: "assistant"`` and the proposal id (A9, A18).
Every unit runs as ``keep_api`` (``RestrictedDatabase``).
"""

from __future__ import annotations

from uuid import uuid4

import pytest

from keep.assistant.operations.alerts import target_of
from test_assistant_core import as_other_user, call, grant, keep, rows, say  # noqa: F401
from test_product import admit_alert, browser  # noqa: F401

pytestmark = pytest.mark.integration

SERVICENOW = "https://acme.service-now.com"
TICKET = SERVICENOW + "/incident.do?sys_id=9d385017c611228701d22104cc95c371"
QUOTE = "“{}”"


@pytest.fixture
def browser_settings():
    return {"servicenow_url": SERVICENOW + "/"}


# Incidents through the Product API ----------------------------------------------------


def use_global(keep):
    if keep.tenant is None:
        with keep.db.transaction() as conn:
            found = conn.execute("SELECT id FROM tenants WHERE kind='global'").fetchone()
        keep.tenant = str(found["id"])
    return keep.tenant


def path(keep, suffix=""):
    return f"/api/tenants/{use_global(keep)}/incidents{suffix}"


def named(keep, *messages):
    """Firing Global alerts whose titles are these messages."""
    ids = []
    for message in messages:
        raw = dict(keep.v1, application="test-" + uuid4().hex, message=message)
        keep.tenant, alert = admit_alert(keep.db, keep.cipher, keep.profile, raw)
        ids.append(alert)
    return ids


def new_incident(keep, title=None, severity="high", alert_ids=()):
    answer = keep.client.post(
        path(keep),
        json={
            "command_id": str(uuid4()),
            "title": title or "Incident " + uuid4().hex[:8],
            "severity": severity,
            "alert_ids": list(alert_ids),
        },
    )
    assert answer.status_code == 201, answer.text
    return answer.json()["data"]["id"]


def incident(keep, incident_id):
    answer = keep.client.get(path(keep, f"/{incident_id}"))
    assert answer.status_code == 200, answer.text
    body = answer.json()
    return {**body["data"], "revision": body["meta"]["revision"]}


def command(keep, incident_id, suffix, **body):
    revision = incident(keep, incident_id)["revision"]
    answer = keep.client.post(
        path(keep, f"/{incident_id}{suffix}"),
        json={"command_id": str(uuid4()), "expected_revision": revision, **body},
    )
    assert answer.status_code in (200, 201), answer.text
    return answer.json()["data"]


def activity(keep, incident_id):
    answer = keep.client.get(path(keep, f"/{incident_id}/activity"))
    assert answer.status_code == 200, answer.text
    return answer.json()["data"]


def linked(keep, incident_id):
    answer = keep.client.get(path(keep, f"/{incident_id}/alerts"))
    assert answer.status_code == 200, answer.text
    return sorted(row["reference_id"] for row in answer.json()["data"])


def notes(keep, incident_id):
    return keep.client.get(path(keep, f"/{incident_id}/notes")).json()["data"]


def marked(keep, incident_id, proposal_id):
    """Activity entries the approved proposal wrote: the user, via assistant (I5)."""
    return [
        entry
        for entry in activity(keep, incident_id)
        if (entry.get("evidence") or {}).get("via") == "assistant"
        and entry["evidence"].get("proposal_id") == proposal_id
    ]


def alert_title(keep, alert_id):
    with keep.db.transaction() as conn:
        return target_of(conn.execute("SELECT * FROM alerts WHERE id=%s", (alert_id,)).fetchone())[
            "title"
        ]


def approve_and_check(keep, proposal, *incidents, kind=None, **body):
    result = keep.approve(proposal["id"], **body).json()["data"]
    assert result["state"] == "applied", result
    for incident_id in incidents:
        entries = marked(keep, incident_id, proposal["id"])
        assert len(entries) == 1, entries
        assert entries[0]["actor_id"] == keep.me
        if kind:
            assert entries[0]["kind"] == kind
    return result


def undo(keep, proposal):
    """Press Undo: the inverse comes back approving and the panel runs it at once."""
    answer = keep.post(f"/proposals/{proposal['id']}/undo")
    assert answer.status_code == 200, answer.text
    inverse = answer.json()["data"]["proposal"]
    assert inverse["state"] == "approving" and inverse["undo_of"] == proposal["id"]
    return inverse


def created_by(keep, proposal_id):
    with keep.db.transaction() as conn:
        found = conn.execute(
            "SELECT incident_id FROM incident_activity WHERE kind='created'"
            " AND evidence->>'proposal_id'=%s",
            (proposal_id,),
        ).fetchall()
    return [str(row["incident_id"]) for row in found]


# Create (A9) ----------------------------------------------------------------------------


def test_create_with_a_stated_severity_links_the_alerts_and_names_one_left_out(keep):
    """Requirements: REV-79; assistant 3, 6 and 8; incident operations 1, 5 and 6 (A9, A18)."""
    *free, taken = named(keep, "Settlement batch failed", "DB replica lag", "Card auth latency")
    other = new_incident(keep, title="Card auth slow", alert_ids=[taken])
    _, proposal = keep.propose(
        "propose_incident_create",
        title="EU settlement failing",
        description="Settlement batch failed at 01:08.",
        severity="critical",
        alert_ids=[free[0], taken, free[1]],
    )
    assert proposal["title"] == "New incident" and proposal["icon"] == "incident"
    (item,) = proposal["items"]
    assert item["kind"] == "incident.create" and "editable" not in item
    fields = rows(item["fields"])
    assert fields["Title"]["new"] == "EU settlement failing"
    assert fields["Severity"] == {"label": "Severity", "kind": "severity", "new": "critical"}
    assert fields["Status"]["new"] == "open"
    assert fields["Description"]["new"] == "Settlement batch failed at 01:08."
    assert fields["Alerts"]["new"]["added"] == [alert_title(keep, a) for a in free]
    left_out = fields["Left out"]["text"]
    assert QUOTE.format(alert_title(keep, taken)) in left_out
    assert QUOTE.format("Card auth slow") in left_out and left_out.endswith("move it.")
    assert created_by(keep, proposal["id"]) == []  # nothing yet

    result = keep.approve(proposal["id"]).json()["data"]
    assert result["state"] == "applied" and result["can_undo"] is False
    (created,) = created_by(keep, proposal["id"])
    stored = incident(keep, created)
    assert (stored["title"], stored["severity"], stored["status"]) == (
        "EU settlement failing",
        "critical",
        "open",
    )
    assert linked(keep, created) == sorted(free)
    assert linked(keep, other) == [taken]
    (entry,) = marked(keep, created, proposal["id"])
    assert entry["kind"] == "created" and entry["actor_id"] == keep.me


def test_create_without_a_severity_is_chosen_on_the_card(keep):
    """Requirements: REV-79; assistant 5, 6 and 8; incident operations 1 (A9)."""
    use_global(keep)
    title = "Payments degraded " + uuid4().hex[:6]
    _, proposal = keep.propose("propose_incident_create", title=title)
    (item,) = proposal["items"]
    assert item["editable"] == "severity" and "Severity" not in rows(item["fields"])
    # Approving without a choice runs nothing (incident severity is never defaulted).
    refused = keep.approve(proposal["id"]).json()["data"]
    assert refused["state"] == "not_applied"
    assert refused["items"][0]["result"]["code"] == "severity_required"
    assert created_by(keep, proposal["id"]) == []

    _, proposal = keep.propose("propose_incident_create", title=title)
    result = keep.approve(proposal["id"], edits=[{"index": 0, "severity": "low"}]).json()["data"]
    assert result["state"] == "applied", result
    assert rows(result["items"][0]["fields"])["Severity"]["new"] == "low"
    (created,) = created_by(keep, proposal["id"])
    assert incident(keep, created)["severity"] == "low"
    assert len(marked(keep, created, proposal["id"])) == 1


# Edit and assignment (A9, Undo) ---------------------------------------------------------


def test_edit_shows_word_changes_and_undo_restores_the_title(keep):
    """Requirements: REV-79; assistant 5, 6, 7 and 8; incident operations 2 and 9 (A9, A12)."""
    target = new_incident(keep, title="EU settlement failing")
    before = incident(keep, target)
    _, proposal = keep.propose(
        "propose_incident_edit", incident_id=target, title="EU acquirer settlement failing"
    )
    (item,) = proposal["items"]
    assert proposal["title"] == "Edit incident" and item["unchanged_fields"] == ["Description"]
    diff = rows(item["fields"])["Title"]
    assert diff["kind"] == "text_diff"
    old = "".join(part["text"] for part in diff["diff"] if part["op"] != "ins")
    assert old == before["title"]
    assert incident(keep, target)["revision"] == before["revision"]

    approve_and_check(keep, proposal, target, kind="content")
    assert incident(keep, target)["title"] == "EU acquirer settlement failing"

    inverse = undo(keep, proposal)
    assert [item["kind"] for item in inverse["items"]] == ["incident.edit"]
    approve_and_check(keep, inverse, target)
    assert incident(keep, target)["title"] == "EU settlement failing"


def test_assign_and_undo_restore_the_previous_owner(keep):
    """Requirements: REV-79; assistant 6, 7 and 8; incident operations 3 and 9 (A9, A12)."""
    target = new_incident(keep)
    assert incident(keep, target)["assignee_id"] is None
    _, proposal = keep.propose(
        "propose_incident_assign", incident_ids=[target], assignee_id=keep.me
    )
    owner = rows(proposal["items"][0]["fields"])["Owner"]
    assert owner["old"] is None
    assert owner["new"] == {"id": keep.me, "name": "Synthetic user", "is_you": True}
    approve_and_check(keep, proposal, target, kind="assignment")
    assert incident(keep, target)["assignee_id"] == keep.me

    inverse = undo(keep, proposal)
    owner = rows(inverse["items"][0]["fields"])["Owner"]
    assert owner["old"]["id"] == keep.me and owner["new"] is None
    approve_and_check(keep, inverse, target)
    assert incident(keep, target)["assignee_id"] is None


# Status (A9, Undo) ----------------------------------------------------------------------


def test_investigate_makes_the_previewed_change(keep):
    """Requirements: REV-79; assistant 6 and 8; incident operations 4 and 9 (A9)."""
    target = new_incident(keep)
    _, proposal = keep.propose("propose_incident_investigate", incident_ids=[target])
    status = rows(proposal["items"][0]["fields"])["Status"]
    assert status["old"] == incident(keep, target)["status"] == "open"
    assert status["new"] == "investigating"
    assert proposal["title"] == "Change incident status"
    approve_and_check(keep, proposal, target, kind="status")
    assert incident(keep, target)["status"] == "investigating"


def test_resolve_leaves_alerts_firing_and_undo_returns_to_investigating(keep):
    """Requirements: REV-79; assistant 5, 6, 7 and 8; incident operations 4 and 9 (A9, A12)."""
    (alert,) = keep.alerts(1)
    target = new_incident(keep, alert_ids=[alert])
    command(keep, target, "/status", status="investigating")
    _, proposal = keep.propose("propose_incident_resolve", incident_ids=[target])
    assert proposal["title"] == "Resolve incident" and proposal["icon"] == "resolve"
    fields = rows(proposal["items"][0]["fields"])
    assert fields["Status"]["old"] == "investigating" and fields["Status"]["new"] == "resolved"
    assert fields["Alerts"]["new"] == "1 of 1 still firing"
    assert proposal["actions"][0]["kind"] == "reply"
    assert proposal["actions"][0]["label"] == "Also resolve the alert"
    approve_and_check(keep, proposal, target, kind="status")
    assert incident(keep, target)["status"] == "resolved"
    assert keep.alert(alert)["data"]["status"] == "firing"

    inverse = undo(keep, proposal)
    (item,) = inverse["items"]
    assert item["kind"] == "incident.investigate"
    fields = rows(item["fields"])
    assert fields["Status"]["old"] == "resolved" and fields["Status"]["new"] == "investigating"
    assert fields["Resolved"]["new"].endswith("by Synthetic user")
    approve_and_check(keep, inverse, target)
    assert incident(keep, target)["status"] == "investigating"
    assert linked(keep, target) == [alert]


def test_reopen_makes_the_previewed_change(keep):
    """Requirements: REV-79; assistant 6 and 8; incident operations 4 and 9 (A9)."""
    target = new_incident(keep)
    command(keep, target, "/status", status="resolved")
    _, proposal = keep.propose("propose_incident_reopen", incident_ids=[target])
    assert proposal["title"] == "Reopen incident"
    fields = rows(proposal["items"][0]["fields"])
    assert fields["Status"]["old"] == incident(keep, target)["status"] == "resolved"
    assert fields["Status"]["new"] == "open"
    approve_and_check(keep, proposal, target, kind="status")
    assert incident(keep, target)["status"] == "open"


def test_status_already_set_is_left_out(keep):
    """Requirements: REV-79; assistant 6; incident operations 4."""
    done, active = new_incident(keep), new_incident(keep)
    command(keep, done, "/status", status="resolved")
    _, proposal = keep.propose("propose_incident_resolve", incident_ids=[done, active])
    assert proposal["title"] == "Resolve 2 incidents"
    assert [item["target"]["id"] for item in proposal["items"]] == [active]
    assert proposal["footnote"] == "1 incident already resolved was left out."


# Membership (A9, Undo) --------------------------------------------------------------------


def test_link_leaves_out_an_alert_in_another_incident_and_undo_unlinks(keep):
    """Requirements: REV-79; assistant 3, 5, 6, 7 and 8; incident operations 5 and 6 (A9)."""
    *free, taken = named(keep, "Fraud scoring 5xx", "Settlement retries", "Card auth latency")
    target = new_incident(keep, title="EU acquirer settlement failing")
    new_incident(keep, title="Card auth slow", alert_ids=[taken])
    _, proposal = keep.propose(
        "propose_incident_link_alerts", incident_id=target, alert_ids=[free[0], taken, free[1]]
    )
    assert proposal["title"] == "Link 2 alerts" and proposal["icon"] == "link"
    (item,) = proposal["items"]
    assert item["target"]["id"] == target
    fields = rows(item["fields"])
    assert fields["Alerts"]["new"] == {
        "added": [alert_title(keep, a) for a in free],
        "removed": [],
        "kept": [],
    }
    assert fields["Left out"]["text"] == (
        f"Left out: {QUOTE.format(alert_title(keep, taken))} is already in "
        f"{QUOTE.format('Card auth slow')}. Ask me to move it."
    )
    (reply,) = proposal["actions"]
    assert reply["kind"] == "reply" and reply["label"] == "Move the other one too"
    assert linked(keep, target) == []

    approve_and_check(keep, proposal, target, kind="link")
    assert linked(keep, target) == sorted(free)

    inverse = undo(keep, proposal)
    (item,) = inverse["items"]
    assert item["kind"] == "incident.unlink_alerts"
    assert sorted(rows(item["fields"])["Alerts"]["new"]["removed"]) == sorted(
        alert_title(keep, a) for a in free
    )
    approve_and_check(keep, inverse, target)
    assert linked(keep, target) == []


def test_unlink_and_undo_link_again(keep):
    """Requirements: REV-79; assistant 6, 7 and 8; incident operations 5 (A9)."""
    alerts = named(keep, "Fraud scoring 5xx", "Settlement retries")
    target = new_incident(keep, alert_ids=alerts)
    _, proposal = keep.propose(
        "propose_incident_unlink_alerts", incident_id=target, alert_ids=[alerts[0]]
    )
    assert proposal["title"] == "Unlink 1 alert"
    removed = rows(proposal["items"][0]["fields"])["Alerts"]["new"]["removed"]
    assert removed == [alert_title(keep, alerts[0])]
    approve_and_check(keep, proposal, target, kind="unlink")
    assert linked(keep, target) == [alerts[1]]

    inverse = undo(keep, proposal)
    assert [item["kind"] for item in inverse["items"]] == ["incident.link_alerts"]
    approve_and_check(keep, inverse, target)
    assert linked(keep, target) == sorted(alerts)


def test_move_between_incidents_and_undo_moves_back(keep):
    """Requirements: REV-79; assistant 5, 6, 7 and 8; incident operations 6 (A9)."""
    (alert,) = named(keep, "Card auth latency")
    source = new_incident(keep, title="Card auth slow", alert_ids=[alert])
    destination = new_incident(keep, title="EU acquirer settlement failing")
    _, proposal = keep.propose(
        "propose_incident_move_alerts",
        source_id=source,
        destination_id=destination,
        alert_ids=[alert],
    )
    assert proposal["title"] == "Move 1 alert"
    (item,) = proposal["items"]
    assert item["target"]["id"] == destination
    fields = rows(item["fields"])
    assert fields["From"]["new"] == {"id": source, "title": "Card auth slow"}
    assert fields["Alerts"]["new"]["added"] == [alert_title(keep, alert)]
    assert fields["Empty"]["text"].startswith(QUOTE.format("Card auth slow") + " will have no")

    approve_and_check(keep, proposal, source, destination, kind="move")
    assert linked(keep, source) == [] and linked(keep, destination) == [alert]

    inverse = undo(keep, proposal)
    (item,) = inverse["items"]
    assert item["kind"] == "incident.move_alerts" and item["target"]["id"] == source
    approve_and_check(keep, inverse, source, destination)
    assert linked(keep, source) == [alert] and linked(keep, destination) == []


# Notes (A9) -------------------------------------------------------------------------------


def test_note_add_with_text_edited_on_the_card(keep):
    """Requirements: REV-79; assistant 6 and 8; incident operations 8 and 9 (A9)."""
    target = new_incident(keep)
    _, proposal = keep.propose(
        "propose_incident_note_add", incident_ids=[target], text="Batch rerun succeeded."
    )
    (item,) = proposal["items"]
    assert proposal["title"] == "Add a note" and item["editable"] == "text"
    assert rows(item["fields"])["Note"]["text"] == "Batch rerun succeeded."
    result = approve_and_check(
        keep,
        proposal,
        target,
        kind="note-created",
        edits=[{"index": 0, "text": "Batch rerun at 02:05 succeeded."}],
    )
    assert result["can_undo"] is False
    assert [note["text"] for note in notes(keep, target)] == ["Batch rerun at 02:05 succeeded."]


def test_note_edit_changes_own_note_and_undo_restores_it(keep):
    """Requirements: REV-79; assistant 3, 6, 7 and 8; incident operations 8 and 9 (A9)."""
    target = new_incident(keep)
    note = command(keep, target, "/notes", text="Payouts due by 09:00.")
    _, proposal = keep.propose(
        "propose_incident_note_edit",
        incident_id=target,
        note_id=note["id"],
        text="Payouts due by 10:00.",
    )
    diff = rows(proposal["items"][0]["fields"])["Note"]
    assert diff["kind"] == "text_diff"
    old = "".join(part["text"] for part in diff["diff"] if part["op"] != "ins")
    assert old == notes(keep, target)[0]["text"]
    approve_and_check(keep, proposal, target, kind="note-edited")
    assert notes(keep, target)[0]["text"] == "Payouts due by 10:00."

    inverse = undo(keep, proposal)
    approve_and_check(keep, inverse, target)
    assert notes(keep, target)[0]["text"] == "Payouts due by 09:00."


def test_note_edit_only_for_own_notes(keep):
    """Requirements: REV-79; assistant 3."""
    target = new_incident(keep)
    with as_other_user(keep):
        theirs = command(keep, target, "/notes", text="Theirs")
    _, stream = keep.ask(
        "Edit that note",
        call("propose_incident_note_edit", incident_id=target, note_id=theirs["id"], text="Mine"),
        say("I can't edit that note."),
    )
    assert "proposal" not in stream
    assert "edits only notes you wrote" in keep.model.calls[-1]["messages"][-1]["content"]


# ServiceNow ticket (A9) -------------------------------------------------------------------


def test_ticket_links_the_pasted_ticket(keep):
    """Requirements: REV-79; assistant 3, 6 and 8; incident operations 15 (REV-70) (A9)."""
    target = new_incident(keep)
    _, proposal = keep.propose(
        "propose_incident_ticket", incident_id=target, url=TICKET, number="inc0048213"
    )
    assert proposal["title"] == "Link a ticket" and proposal["icon"] == "ticket"
    fields = rows(proposal["items"][0]["fields"])
    assert fields["Ticket"]["old"] == "None" and incident(keep, target)["ticket_url"] is None
    assert fields["Ticket"]["new"] == "INC0048213"
    assert fields["Check"]["kind"] == "test"
    result = approve_and_check(keep, proposal, target, kind="ticket")
    assert result["can_undo"] is False
    stored = incident(keep, target)
    assert (stored["ticket_url"], stored["ticket_number"]) == (TICKET, "INC0048213")


def test_ticket_from_a_bare_number_uses_the_link_the_incident_page_builds(keep):
    """Requirements: REV-79; assistant 3; incident operations 15 (REV-70)."""
    target = new_incident(keep)
    _, proposal = keep.propose("propose_incident_ticket", incident_id=target, number="INC0041235")
    approve_and_check(keep, proposal, target)
    assert incident(keep, target)["ticket_url"] == (
        SERVICENOW + "/nav_to.do?uri=task.do%3Fsysparm_query%3Dnumber%3DINC0041235"
    )
    _, stream = keep.ask(
        "Link this one",
        call("propose_incident_ticket", incident_id=target, url="https://evil.example/x"),
        say("I can't."),
    )
    assert "proposal" not in stream
    assert "Only links to " + SERVICENOW in keep.model.calls[-1]["messages"][-1]["content"]


# Conflicts and roles ----------------------------------------------------------------------


def test_conflict_says_who_changed_the_incident(keep):
    """Requirements: REV-79; assistant 6 (A7 for incidents)."""
    target = new_incident(keep)
    _, proposal = keep.propose(
        "propose_incident_assign", incident_ids=[target], assignee_id=keep.me
    )
    with as_other_user(keep):
        command(keep, target, "/status", status="investigating")
    result = keep.approve(proposal["id"]).json()["data"]
    assert result["state"] == "not_applied"
    failed = result["items"][0]["result"]
    assert failed["code"] == "revision_conflict"
    assert (
        failed["reason"].startswith("Omer Katz changed it")
        and "before you approved" in failed["reason"]
    )
    assert rows(failed["now"])["Status"]["new"] == "investigating"
    assert incident(keep, target)["assignee_id"] is None


def test_viewer_gets_no_incident_change_tools(keep, tenant):
    """Requirements: REV-79; assistant 1 (A10)."""
    grant(keep, tenant, keep.me, "view")
    _, stream = keep.ask(
        "Resolve every incident",
        call("propose_incident_resolve", incident_ids=[str(uuid4())]),
        say("You can view only here."),
        tenant=tenant,
    )
    offered = keep.model.calls[0]["tools"]
    assert not [name for name in offered if name.startswith("propose_incident_")]
    assert "proposal" not in stream
