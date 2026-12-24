# ruff: noqa: F811 -- shared synthetic authenticated fixture
"""Requirements: REV-79; assistant 3, 5, 6, 7 and 8.

The assistant's configuration change operations on real PostgreSQL through the
Product API: maintenance windows, presets, dashboards and correlation rules. A
scripted model proposes; each preview's old values are checked against the stored
row, approval runs the real command and history carries the ``via`` marker (A9,
A18). Every unit runs as ``keep_api`` (``RestrictedDatabase``). Without a search
service the cards have no "Matches N alerts now" row.
"""

from __future__ import annotations

from datetime import date, datetime, time, timedelta
from uuid import uuid4
from zoneinfo import ZoneInfo

import pytest

from keep.assistant.providers import Reply, ToolCall
from test_assistant_core import (  # noqa: F401
    as_other_user,
    browser_settings,
    call,
    grant,
    keep,
    rows,
    say,
)
from test_product import browser  # noqa: F401

pytestmark = pytest.mark.integration

LONDON = ZoneInfo("Europe/London")


@pytest.fixture
def editor(keep, tenant):
    grant(keep, tenant, keep.me, "edit")
    keep.tenant = str(tenant)
    return keep


# Helpers ------------------------------------------------------------------------


def api(keep, method, path, expected=200, **body):
    url = f"/api/tenants/{keep.tenant}{path}"
    if method == "get":
        answer = keep.client.get(url)
    else:
        answer = getattr(keep.client, method)(url, json={"command_id": str(uuid4()), **body})
    assert answer.status_code == expected, answer.text
    return answer.json()


def propose(keep, tool, /, **arguments):
    """``keep.propose`` for arguments that include ``name`` (``call`` takes it)."""
    reply = Reply("", (ToolCall("call-" + uuid4().hex[:8], tool, arguments),))
    _, stream = keep.ask("Please do it.", reply, say("Here is the change."))
    assert "error" not in stream, stream
    return stream.get("_order"), stream["proposal"]["proposal"]


def approve(keep, proposal, state="applied"):
    answer = keep.approve(proposal["id"])
    assert answer.status_code == 200, answer.text
    result = answer.json()["data"]
    assert result["state"] == state, result
    return result


def undo(keep, proposal):
    """Press Undo: the inverse comes back approving and the panel runs it at once."""
    answer = keep.post(f"/proposals/{proposal['id']}/undo")
    assert answer.status_code == 200, answer.text
    inverse = answer.json()["data"]["proposal"]
    assert inverse["state"] == "approving" and inverse["icon"] == "undo"
    return inverse


def old_text(diff):
    return "".join(part["text"] for part in diff if part["op"] != "ins")


def new_text(diff):
    return "".join(part["text"] for part in diff if part["op"] != "del")


def one(keep, query, *params):
    with keep.db.transaction(keep.tenant) as conn:
        return conn.execute(query, params).fetchone()


def configuration_via(keep, kind, resource):
    found = one(
        keep,
        "SELECT revision,via,actor_id FROM configuration_activity WHERE tenant_id=%s"
        " AND resource_kind=%s AND resource_id=%s ORDER BY revision DESC LIMIT 1",
        keep.tenant,
        kind,
        resource,
    )
    history = api(keep, "get", f"/{kind}s/{resource}/history/{found['revision']}")
    assert history["data"]["activity"]["via"] == found["via"]
    assert str(found["actor_id"]) == keep.me
    return found["via"]


def maintenance_via(keep, window):
    stored = one(
        keep,
        "SELECT via,actor_id FROM maintenance_revisions WHERE tenant_id=%s AND window_id=%s"
        " ORDER BY revision DESC LIMIT 1",
        keep.tenant,
        window,
    )
    newest = api(keep, "get", f"/maintenance/{window}/history")["data"][0]
    assert newest["via"] == stored["via"] and str(stored["actor_id"]) == keep.me
    return stored["via"]


def rule_via(keep, rule):
    stored = one(
        keep,
        "SELECT via,actor_id,reset_reason FROM correlation_rule_revisions WHERE tenant_id=%s"
        " AND rule_id=%s ORDER BY revision DESC LIMIT 1",
        keep.tenant,
        rule,
    )
    newest = api(keep, "get", f"/correlation-rules/{rule}/history")["data"][0]
    assert newest["activity"]["via"] == stored["via"] and str(stored["actor_id"]) == keep.me
    return stored["via"]


def preset(keep, name="Payments critical", cel='severity == "critical"'):
    return api(
        keep,
        "post",
        "/presets",
        201,
        name=name,
        cel=cel,
        sort=[{"field": "timestamp", "direction": "desc"}],
        columns=["severity", "message", "display_status", "node_name"],
    )["data"]


def window_day():
    return date.today() + timedelta(days=3)


def local(day, hour):
    return datetime.combine(day, time(hour)).isoformat(timespec="seconds")


def shown(day, hour):
    at = datetime.combine(day, time(hour), LONDON)
    return f"{at:%Y-%m-%d %H:%M} {at.tzname()}"


# Maintenance windows --------------------------------------------------------------


def test_maintenance_create_edit_and_undo_make_exactly_the_previewed_change(editor):
    """Requirements: REV-79; assistant 3, 5, 6, 7 and 8; maintenance 3 (A9, A18)."""
    keep, day = editor, window_day()
    _, created = propose(
        keep,
        "propose_maintenance_create",
        name="Settlement deploy",
        reason="Release 4.2",
        cel='application == "settlement"',
        timezone="Europe/London",
        start_local=local(day, 20),
        end_local=local(day, 22),
    )
    assert created["title"] == "New maintenance window" and created["icon"] == "maintenance"
    [item] = created["items"]
    fields = rows(item["fields"])
    assert list(fields) == ["Name", "Reason", "Matches", "Starts", "Ends", "Time zone"]
    assert fields["Matches"]["diff"] == [{"op": "same", "text": 'application == "settlement"'}]
    assert (fields["Starts"]["new"], fields["Ends"]["new"]) == (shown(day, 20), shown(day, 22))
    assert "Test" not in fields  # no search service: no count, and the proposal stands
    assert (
        one(keep, "SELECT count(*) AS n FROM maintenance_windows WHERE tenant_id=%s", keep.tenant)[
            "n"
        ]
        == 0
    )
    assert approve(keep, created)["can_undo"] is False
    window = one(keep, "SELECT * FROM maintenance_windows WHERE tenant_id=%s", keep.tenant)
    assert (window["name"], window["reason"], window["cel"]) == (
        "Settlement deploy",
        "Release 4.2",
        'application == "settlement"',
    )
    assert window["enabled"] is True
    assert window["start_at"] == datetime.combine(day, time(20), LONDON)
    assert maintenance_via(keep, window["id"]) == "assistant"

    _, edit = propose(
        keep,
        "propose_maintenance_edit",
        window_id=str(window["id"]),
        end_local=local(day, 23),
        cel='application == "settlement" || application == "payouts"',
    )
    assert edit["title"] == "Change “Settlement deploy”"
    assert edit["actions"] == [
        {
            "kind": "open",
            "label": "Open window",
            "ref": {"type": "maintenance", "id": str(window["id"])},
        }
    ]
    [item] = edit["items"]
    fields = rows(item["fields"])
    assert old_text(fields["Matches"]["diff"]) == window["cel"]
    assert (fields["Ends"]["old"], fields["Ends"]["new"]) == (shown(day, 22), shown(day, 23))
    assert item["unchanged_fields"] == ["name", "reason", "start", "time zone"]
    approve(keep, edit)
    changed = one(keep, "SELECT * FROM maintenance_windows WHERE id=%s", window["id"])
    assert changed["revision"] == window["revision"] + 1
    assert changed["end_at"] == datetime.combine(day, time(23), LONDON)
    assert changed["cel"] == new_text(fields["Matches"]["diff"])
    assert changed["start_at"] == window["start_at"] and changed["name"] == window["name"]
    assert maintenance_via(keep, window["id"]) == "assistant"

    inverse = undo(keep, edit)
    assert [entry["kind"] for entry in inverse["items"]] == ["maintenance.edit"]
    approve(keep, inverse)
    restored = one(keep, "SELECT * FROM maintenance_windows WHERE id=%s", window["id"])
    assert (restored["end_at"], restored["cel"]) == (window["end_at"], window["cel"])


def test_maintenance_turn_off_and_on_swap_and_skip_windows_already_so(editor):
    """Requirements: REV-79; assistant 3, 5, 7 and 8; maintenance 3 (A9, A18)."""
    keep, day = editor, window_day()
    windows = []
    for name in ("Deploy A", "Deploy B"):
        windows.append(
            api(
                keep,
                "post",
                "/maintenance",
                201,
                name=name,
                cel="true",
                timezone="UTC",
                start_local=local(day, 10),
                end_local=local(day, 11),
            )["data"]
        )
    first, second = (window["id"] for window in windows)
    stored = api(keep, "get", f"/maintenance/{second}")
    api(
        keep, "post", f"/maintenance/{second}/disable", expected_revision=stored["meta"]["revision"]
    )

    _, off = propose(keep, "propose_maintenance_disable", window_ids=[first, second])
    assert off["title"] == "Turn off 2 maintenance windows" and off["icon"] == "power"
    assert off["footnote"] == "1 window already turned off was left out."
    [item] = off["items"]
    assert item["target"]["id"] == first
    assert item["fields"] == [{"label": "Turned on", "kind": "text", "old": "Yes", "new": "No"}]
    approve(keep, off)
    assert (
        one(keep, "SELECT enabled FROM maintenance_windows WHERE id=%s", first)["enabled"] is False
    )
    assert maintenance_via(keep, first) == "assistant"

    inverse = undo(keep, off)
    assert [entry["kind"] for entry in inverse["items"]] == ["maintenance.enable"]
    assert rows(inverse["items"][0]["fields"])["Turned on"]["new"] == "Yes"
    approve(keep, inverse)
    assert (
        one(keep, "SELECT enabled FROM maintenance_windows WHERE id=%s", first)["enabled"] is True
    )
    assert maintenance_via(keep, first) == "assistant"


def test_maintenance_turn_on_makes_exactly_the_previewed_change_and_skips_windows_on(editor):
    """Requirements: REV-79; assistant 3, 6 and 8; maintenance 3 (A9)."""
    keep, day = editor, window_day()
    created = [
        api(
            keep,
            "post",
            "/maintenance",
            201,
            name=name,
            cel="true",
            timezone="UTC",
            start_local=local(day, 10),
            end_local=local(day, 11),
        )
        for name in ("Deploy A", "Deploy B")
    ]
    off, on = (answer["data"]["id"] for answer in created)
    api(
        keep,
        "post",
        f"/maintenance/{off}/disable",
        expected_revision=created[0]["meta"]["revision"],
    )

    def stored():
        return {
            window: one(keep, "SELECT * FROM maintenance_windows WHERE id=%s", window)
            for window in (off, on)
        }

    before = stored()
    _, proposal = propose(keep, "propose_maintenance_enable", window_ids=[off, on])
    assert proposal["title"] == "Turn on 2 maintenance windows" and proposal["icon"] == "power"
    assert proposal["footnote"] == "1 window already turned on was left out."
    [item] = proposal["items"]
    assert (item["kind"], item["target"]["id"]) == ("maintenance.enable", off)
    assert item["fields"] == [{"label": "Turned on", "kind": "text", "old": "No", "new": "Yes"}]
    # The preview's old value is the stored state, and nothing changed before approval.
    assert (before[off]["enabled"], before[on]["enabled"]) == (False, True)
    assert stored() == before

    approve(keep, proposal)
    after = stored()
    assert after[on] == before[on]  # left out, untouched
    changed = {key for key, value in before[off].items() if after[off][key] != value}
    assert changed == {"enabled", "revision", "updated_at"}, changed
    assert after[off]["enabled"] is True
    assert after[off]["revision"] == before[off]["revision"] + 1
    assert maintenance_via(keep, off) == "assistant"


# Presets ----------------------------------------------------------------------------


def test_preset_create_edit_and_undo_make_exactly_the_previewed_change(editor):
    """Requirements: REV-79; assistant 3, 5, 6, 7 and 8; shared views 3 (A9, A18)."""
    keep = editor
    _, created = propose(
        keep,
        "propose_preset_create",
        name="Payments critical",
        cel='severity == "critical"',
        columns=["severity", "message", "display_status"],
    )
    assert (created["title"], created["icon"]) == ("New preset", "preset")
    fields = rows(created["items"][0]["fields"])
    assert list(fields) == ["Name", "Filter", "Sort", "Columns", "Group by", "Sound"]
    assert fields["Sort"]["new"] == "Last received, newest first"
    assert fields["Columns"]["new"] == {
        "added": [],
        "removed": [],
        "kept": ["Severity", "Alert", "Status"],
    }
    assert (fields["Group by"]["new"], fields["Sound"]["new"]) == ("No grouping", "Off")
    approve(keep, created)
    stored = one(keep, "SELECT * FROM presets WHERE tenant_id=%s", keep.tenant)
    assert (stored["name"], stored["cel"], stored["columns"]) == (
        "Payments critical",
        'severity == "critical"',
        ["severity", "message", "display_status"],
    )
    assert stored["sort"] == [{"field": "timestamp", "direction": "desc"}]
    assert configuration_via(keep, "preset", stored["id"]) == "assistant"

    board = api(
        keep,
        "post",
        "/dashboards",
        201,
        name="NOC overview",
        panels=[
            {"id": str(uuid4()), "x": 0, "y": 0, "w": 3, "h": 2, "preset_id": str(stored["id"])}
        ],
    )["data"]
    _, edit = propose(
        keep,
        "propose_preset_edit",
        preset_id=str(stored["id"]),
        cel='severity in ["critical", "high"]',
        columns=["severity", "message", "assignee_id"],
        noisy=True,
    )
    assert edit["title"] == "Change “Payments critical”"
    [item] = edit["items"]
    fields = rows(item["fields"])
    assert old_text(fields["Filter"]["diff"]) == stored["cel"]
    assert fields["Columns"]["new"] == {
        "added": ["Assignee"],
        "removed": ["Status"],
        "kept": ["Severity", "Alert"],
    }
    assert (fields["Sound"]["old"], fields["Sound"]["new"]) == (
        "Off",
        "Noisy: alarm while it has alerts",
    )
    assert fields["Used by"]["new"] == "1 dashboard: " + board["name"]
    assert item["unchanged_fields"] == ["name", "sort", "grouping"]
    approve(keep, edit)
    changed = one(keep, "SELECT * FROM presets WHERE id=%s", stored["id"])
    assert changed["cel"] == new_text(fields["Filter"]["diff"])
    assert changed["columns"] == ["severity", "message", "assignee_id"] and changed["noisy"] is True
    assert changed["revision"] == stored["revision"] + 1
    assert configuration_via(keep, "preset", stored["id"]) == "assistant"

    approve(keep, undo(keep, edit))
    restored = one(keep, "SELECT * FROM presets WHERE id=%s", stored["id"])
    for key in ("name", "cel", "sort", "columns", "group_by", "noisy"):
        assert restored[key] == stored[key], key


def test_conflict_names_who_changed_the_preset(editor):
    """Requirements: REV-79; assistant 6 (A7); shared views 3."""
    keep = editor
    stored = preset(keep)
    _, edit = propose(keep, "propose_preset_edit", preset_id=stored["id"], noisy=True)
    with as_other_user(keep) as other:
        grant(keep, keep.tenant, other, "edit")
        current = api(keep, "get", f"/presets/{stored['id']}")
        definition = {
            key: current["data"][key]
            for key in ("name", "cel", "sort", "columns", "group_by", "noisy")
        }
        api(
            keep,
            "put",
            f"/presets/{stored['id']}",
            expected_revision=current["meta"]["revision"],
            **{**definition, "cel": "true"},
        )
    result = approve(keep, edit, "not_applied")
    outcome = result["items"][0]["result"]
    assert outcome["code"] == "revision_conflict"
    assert outcome["reason"].startswith("Omer Katz changed it ")
    assert outcome["reason"].endswith(" before you approved.")


# Dashboards -------------------------------------------------------------------------


def test_undo_keeps_what_someone_changed_in_the_preset_since(editor):
    """Requirements: REV-79; assistant 7 (A12); shared views 3.

    Undo of a preset edit restores the whole definition, so a later change to another
    field counts too: nothing is replaced and the card says who changed it.
    """
    keep = editor
    stored = preset(keep)
    _, edit = propose(keep, "propose_preset_edit", preset_id=stored["id"], noisy=True)
    approve(keep, edit)
    with as_other_user(keep) as other:
        grant(keep, keep.tenant, other, "edit")
        current = api(keep, "get", f"/presets/{stored['id']}")
        definition = {
            key: current["data"][key]
            for key in ("name", "cel", "sort", "columns", "group_by", "noisy")
        }
        api(
            keep,
            "put",
            f"/presets/{stored['id']}",
            expected_revision=current["data"]["revision"],
            **{**definition, "columns": ["severity", "message"]},
        )
    result = approve(keep, undo(keep, edit), "not_applied")
    outcome = result["items"][0]["result"]
    assert outcome["code"] == "revision_conflict"
    assert outcome["reason"].endswith(" before you pressed Undo.")
    kept = one(keep, "SELECT * FROM presets WHERE id=%s", stored["id"])
    assert kept["noisy"] is True and kept["columns"] == ["severity", "message"]


def test_dashboard_create_and_resize_with_undo(editor):
    """Requirements: REV-79; assistant 3, 5, 6, 7 and 8; dashboards 3 and 4 (A9, A18)."""
    keep = editor
    payments = preset(keep)
    _, created = propose(
        keep,
        "propose_dashboard_create",
        name="Payments",
        panels=[
            {"preset_id": payments["id"]},
            {"type": "table", "preset_id": payments["id"], "title": "Latest critical"},
        ],
    )
    assert (created["title"], created["icon"]) == ("New dashboard “Payments”", "dashboard")
    fields = rows(created["items"][0]["fields"])
    layout = fields["Layout"]["new"]
    # The stored document goes through wire(), which writes integers other than
    # x/y/w/h as strings; the card reads any value but a number as 12 columns.
    assert int(layout.pop("columns")) == 12
    assert layout == {
        "panels": [
            {"x": 0, "y": 0, "w": 3, "h": 2, "title": "Payments critical", "state": "new"},
            {"x": 3, "y": 0, "w": 6, "h": 6, "title": "Latest critical", "state": "new"},
        ],
    }
    assert fields["Panels"]["new"] == "2 panels from the preset Payments critical"
    approve(keep, created)
    board = one(keep, "SELECT * FROM dashboards WHERE tenant_id=%s", keep.tenant)
    panels = api(keep, "get", f"/dashboards/{board['id']}")["data"]["panels"]
    count, table = sorted(panels, key=lambda panel: panel["x"])
    assert (count["type"], count["preset_id"], count["thresholds"]) == ("count", payments["id"], [])
    assert (table["type"], table["rows"], table["title"]) == ("table", 10, "Latest critical")
    assert configuration_via(keep, "dashboard", board["id"]) == "assistant"

    _, edit = propose(
        keep,
        "propose_dashboard_edit_panel",
        dashboard_id=str(board["id"]),
        panel_id=count["id"],
        w=4,
        thresholds=[{"lower_bound": 5, "color": "red"}],
    )
    assert edit["title"] == "Change panel “Payments critical”"
    [item] = edit["items"]
    fields = rows(item["fields"])
    assert [panel["state"] for panel in fields["Layout"]["new"]["panels"]] == ["changed", "changed"]
    assert (fields["Colour"]["old"], fields["Colour"]["new"]) == ("None", "Red from 5")
    assert (fields["Width"]["old"], fields["Width"]["new"]) == ("3 columns", "4 columns")
    assert fields["Moves"]["new"] == "“Latest critical” moves to make room"
    assert item["unchanged_fields"] == ["title", "preset"]
    approve(keep, edit)
    after = {p["id"]: p for p in api(keep, "get", f"/dashboards/{board['id']}")["data"]["panels"]}
    assert (after[count["id"]]["w"], after[count["id"]]["thresholds"]) == (
        4,
        [{"lower_bound": "5", "color": "red"}],
    )
    assert (after[table["id"]]["x"], after[table["id"]]["y"]) == (3, 2)
    assert configuration_via(keep, "dashboard", board["id"]) == "assistant"

    approve(keep, undo(keep, edit))
    restored = {
        p["id"]: p for p in api(keep, "get", f"/dashboards/{board['id']}")["data"]["panels"]
    }
    assert restored == {count["id"]: count, table["id"]: table}


def test_undo_of_a_resize_restores_where_the_panels_were(editor):
    """Requirements: REV-79; assistant 5 (layout row) and 7 (edits restore the previous
    values); dashboards 4.

    A panel at the right edge moves left to grow and pushes its neighbour down; Undo
    puts both back where they were, not just the old width.
    """
    keep = editor
    payments = preset(keep)
    left, side, edge = (str(uuid4()) for _ in range(3))
    board = api(
        keep,
        "post",
        "/dashboards",
        201,
        name="Edge layout",
        panels=[
            {
                "id": spot,
                "title": title,
                "x": x,
                "y": 0,
                "w": 3,
                "h": 2,
                "preset_id": payments["id"],
            }
            for spot, title, x in ((left, "Left", 0), (side, "Side", 6), (edge, "Edge", 9))
        ],
    )["data"]

    def layout():
        return {
            p["id"]: p for p in api(keep, "get", f"/dashboards/{board['id']}")["data"]["panels"]
        }

    before = layout()
    _, edit = propose(
        keep, "propose_dashboard_edit_panel", dashboard_id=board["id"], panel_id=edge, w=5
    )
    fields = rows(edit["items"][0]["fields"])
    assert fields["Moves"]["new"] == "“Side” moves to make room"
    approve(keep, edit)
    widened = layout()
    assert {key: widened[edge][key] for key in ("x", "y", "w")} == {"x": 7, "y": 0, "w": 5}
    assert (widened[side]["x"], widened[side]["y"]) == (6, 2)

    inverse = undo(keep, edit)
    fields = rows(inverse["items"][0]["fields"])
    # The Undo card shows the layout it will produce: the earlier one.
    assert [
        (p["title"], p["x"], p["y"], p["w"], p["h"], p["state"])
        for p in fields["Layout"]["new"]["panels"]
    ] == [
        ("Left", 0, 0, 3, 2, "same"),
        ("Side", 6, 0, 3, 2, "changed"),
        ("Edge", 9, 0, 3, 2, "changed"),
    ]
    assert (fields["Width"]["old"], fields["Width"]["new"]) == ("5 columns", "3 columns")
    approve(keep, inverse)
    assert layout() == before


def test_dashboard_panels_the_assistant_does_not_own_are_carried_byte_for_byte(editor):
    """Requirements: REV-79; assistant 3 (dashboards) and 6; dashboards 3 (REV-57, REV-62)."""
    keep = editor
    payments = preset(keep)
    count, html, image = (str(uuid4()) for _ in range(3))
    board = api(
        keep,
        "post",
        "/dashboards",
        201,
        name="NOC overview",
        panels=[
            {"id": count, "x": 0, "y": 0, "w": 3, "h": 2, "preset_id": payments["id"]},
            {
                "id": html,
                "type": "html",
                "x": 0,
                "y": 2,
                "w": 6,
                "h": 4,
                "html": "<p>Runbook <b>here</b></p>",
                "link": {"url": "https://example.com/runbook", "label": "Runbook"},
            },
            {
                "id": image,
                "type": "image",
                "x": 6,
                "y": 0,
                "w": 6,
                "h": 4,
                "url": "https://example.com/map.png",
                "alt": "Site map",
                "fit": "cover",
            },
        ],
    )["data"]

    def protected():
        with keep.db.transaction(keep.tenant) as conn:
            return conn.execute(
                "SELECT id,type,preset_id,image_id,title,x,y,w,h,thresholds,content::text AS content"
                " FROM dashboard_panels WHERE tenant_id=%s AND id=ANY(%s::uuid[]) ORDER BY id",
                (keep.tenant, [html, image]),
            ).fetchall()

    before = protected()
    _, added = propose(
        keep,
        "propose_dashboard_add_panel",
        dashboard_id=board["id"],
        type="incident_count",
        preset_id=payments["id"],
        title="Open incidents",
        thresholds=[{"lower_bound": 3, "color": "red"}],
    )
    assert added["title"] == "Add a panel to “NOC overview”"
    [item] = added["items"]
    fields = rows(item["fields"])
    assert fields["Layout"]["new"]["panels"] == [
        {"x": 0, "y": 0, "w": 3, "h": 2, "title": "Payments critical", "state": "same"},
        {"x": 3, "y": 0, "w": 3, "h": 2, "title": "Open incidents", "state": "new"},
        {"x": 6, "y": 0, "w": 6, "h": 4, "title": "Site map", "state": "same"},
        {"x": 0, "y": 2, "w": 6, "h": 4, "title": "HTML", "state": "same"},
    ]
    assert fields["Type"]["new"] == "Incident count"
    assert fields["Counts"]["new"] == (
        "Incidents of “Payments critical” alerts · Firing and investigating"
    )
    assert fields["Colour"]["new"] == "Red from 3"
    approve(keep, added)
    assert protected() == before
    panels = {p["id"]: p for p in api(keep, "get", f"/dashboards/{board['id']}")["data"]["panels"]}
    assert len(panels) == 4 and panels[count]["x"] == 0
    [new] = [p for p in panels.values() if p["id"] not in (count, html, image)]
    assert (new["type"], new["x"], new["y"], new["incident_status"]) == (
        "incident_count",
        3,
        0,
        "both",
    )
    assert configuration_via(keep, "dashboard", board["id"]) == "assistant"

    def refusal(text, **arguments):
        """The tool result the model got back for a call that made no proposal."""
        keep.model.calls.clear()
        _, stream = keep.ask(
            text, call("propose_dashboard_edit_panel", **arguments), say("I can't.")
        )
        assert "proposal" not in stream
        [result] = [m for m in keep.model.calls[-1]["messages"] if m.get("role") == "tool"]
        return result["content"]

    # Widening the count panel would push the HTML panel down: refused, nothing changes.
    assert "would move the HTML panel" in refusal(
        "Make it wider", dashboard_id=board["id"], panel_id=count, w=4
    )
    # An HTML panel is never changed by the assistant.
    assert "changes only Count, Incident count and Alert table panels" in refusal(
        "Rename the HTML panel", dashboard_id=board["id"], panel_id=html, title="Notes"
    )
    assert protected() == before


# Correlation rules ------------------------------------------------------------------


def test_rule_create_is_turned_off_with_a_test_and_turn_on_swaps_with_undo(editor):
    """Requirements: REV-79; assistant 3, 5, 6, 7 and 8; correlation 6 (A9, A18)."""
    from test_alert_name import Source, v2

    keep = editor
    alert = str(
        Source(keep.db, keep.tenant).apply(
            v2(application="settlement", name="Settlement batch failed")
        )
    )
    _, created = propose(
        keep,
        "propose_rule_create",
        name="Settlement with DB lag",
        severity="critical",
        conditions=[
            {"label": "Settlement failed", "cel": 'application == "settlement"'},
            {"label": "DB lag", "cel": 'component == "db"'},
        ],
        group_by=["site"],
        window_minutes=15,
        test_alert_ids=[alert],
    )
    assert (created["title"], created["icon"]) == ("New rule", "rule")
    fields = rows(created["items"][0]["fields"])
    assert list(fields) == [
        "Name",
        "Settlement failed",
        "DB lag",
        "Within",
        "Group by",
        "Creates",
        "Turned on",
        "Test",
    ]
    assert (fields["Within"]["new"], fields["Group by"]["new"]) == ("15 minutes", "Site")
    assert (fields["Creates"]["new"], fields["Turned on"]["new"]) == ("critical", "No")
    assert fields["Test"]["text"] == (
        "Tested: “Settlement batch failed” matches Settlement failed."
    )
    approve(keep, created)
    rule = one(keep, "SELECT * FROM correlation_rules WHERE tenant_id=%s", keep.tenant)
    assert rule["enabled"] is False and rule["name"] == "Settlement with DB lag"
    assert (rule["window_minutes"], rule["group_by"], rule["severity"]) == (
        15,
        ["site"],
        "critical",
    )
    assert rule_via(keep, rule["id"]) == "assistant"

    _, on = propose(keep, "propose_rule_enable", rule_ids=[str(rule["id"])])
    assert (on["title"], on["icon"]) == ("Turn on “Settlement with DB lag”", "power")
    assert on["items"][0]["fields"] == [
        {"label": "Turned on", "kind": "text", "old": "No", "new": "Yes"}
    ]
    approve(keep, on)
    assert (
        one(keep, "SELECT enabled FROM correlation_rules WHERE id=%s", rule["id"])["enabled"]
        is True
    )
    assert rule_via(keep, rule["id"]) == "assistant"
    inverse = undo(keep, on)
    assert [entry["kind"] for entry in inverse["items"]] == ["rule.disable"]
    approve(keep, inverse)
    assert (
        one(keep, "SELECT enabled FROM correlation_rules WHERE id=%s", rule["id"])["enabled"]
        is False
    )
    assert rule_via(keep, rule["id"]) == "assistant"


def test_rule_turn_off_makes_exactly_the_previewed_change_and_skips_rules_off(editor):
    """Requirements: REV-79; assistant 3, 6 and 8; correlation 6 (A9)."""
    keep = editor
    created = [
        api(
            keep,
            "post",
            "/correlation-rules",
            201,
            name=name,
            description="",
            severity="critical",
            conditions=[
                {"id": str(uuid4()), "label": "Failed", "cel": f'application == "{application}"'},
                {"id": str(uuid4()), "label": "DB lag", "cel": 'component == "db"'},
            ],
            group_by=["site"],
            window_minutes=15,
        )
        for name, application in (("Settlement failures", "settlement"), ("Payouts", "payouts"))
    ]
    on, off = (answer["data"]["id"] for answer in created)

    def stored():
        return {
            rule: one(keep, "SELECT * FROM correlation_rules WHERE id=%s", rule)
            for rule in (on, off)
        }

    def moved(old, new):
        return {key for key, value in old.items() if new[key] != value}

    # Turning a rule off by hand shows which columns the disable command moves.
    untouched = stored()[off]
    api(
        keep,
        "post",
        f"/correlation-rules/{off}/disable",
        expected_revision=created[1]["meta"]["revision"],
    )
    before = stored()
    by_hand = moved(untouched, before[off])
    assert {"enabled", "revision"} <= by_hand
    definition = api(keep, "get", f"/correlation-rules/{on}")["data"]
    _, proposal = propose(keep, "propose_rule_disable", rule_ids=[on, off])
    assert (proposal["title"], proposal["icon"]) == ("Turn off 2 rules", "power")
    assert proposal["footnote"] == "1 rule already turned off was left out."
    [item] = proposal["items"]
    assert (item["kind"], item["target"]["id"]) == ("rule.disable", on)
    assert item["fields"] == [{"label": "Turned on", "kind": "text", "old": "Yes", "new": "No"}]
    # The preview's old value is the stored state, and nothing changed before approval.
    assert (before[on]["enabled"], before[off]["enabled"]) == (True, False)
    assert stored() == before

    approve(keep, proposal)
    after = stored()
    assert after[off] == before[off]  # left out, untouched
    # Approval ran the same disable command: the same columns moved as by hand (the
    # switch, the revision and the evidence reset the command records), nothing else.
    assert moved(before[on], after[on]) == by_hand
    assert after[on]["last_reset_reason"] == before[off]["last_reset_reason"]
    assert after[on]["enabled"] is False
    assert after[on]["revision"] == before[on]["revision"] + 1
    assert rule_via(keep, on) == "assistant"
    # Only the switch moved: the rule's definition is the one that was previewed.
    current = api(keep, "get", f"/correlation-rules/{on}")["data"]
    for key in ("name", "description", "severity", "conditions", "group_by", "window_minutes"):
        assert current[key] == definition[key], key
    assert (definition["enabled"], current["enabled"]) == (True, False)


def test_rule_edits_warn_only_when_evidence_resets_and_undo_restores(editor):
    """Requirements: REV-79; assistant 3, 5, 6, 7 and 8; correlation 5; SC 9 (A9, A18)."""
    keep = editor
    created = api(
        keep,
        "post",
        "/correlation-rules",
        201,
        name="Settlement with DB lag",
        description="",
        severity="critical",
        conditions=[
            {
                "id": str(uuid4()),
                "label": "Settlement failed",
                "cel": 'application == "settlement"',
            },
            {"id": str(uuid4()), "label": "DB lag", "cel": 'component == "db"'},
        ],
        group_by=["site"],
        window_minutes=15,
    )["data"]
    rule = created["id"]
    settlement, lag = created["conditions"]

    # Name and description only: no warning, nothing resets.
    _, quiet = propose(
        keep,
        "propose_rule_edit",
        rule_id=rule,
        name="Settlement and DB lag",
        description="Pages payments.",
    )
    [item] = quiet["items"]
    fields = rows(item["fields"])
    assert list(fields) == ["Name", "Description"] and "Warning" not in fields
    assert fields["Name"]["old"] == created["name"]
    approve(keep, quiet)
    assert rule_via(keep, rule) == "assistant"
    stored = one(keep, "SELECT * FROM correlation_rules WHERE id=%s", rule)
    assert stored["name"] == "Settlement and DB lag" and stored["epoch"] == 1

    # A grouping change warns with its own reason (preview only).
    _, regroup = propose(keep, "propose_rule_edit", rule_id=rule, group_by=["site", "application"])
    warning = rows(regroup["items"][0]["fields"])["Warning"]
    assert warning["kind"] == "warning" and warning["text"].endswith(
        "Reset reason: grouping changed."
    )

    # Window and condition logic: the warning names the reset the rule reports.
    _, edit = propose(
        keep,
        "propose_rule_edit",
        rule_id=rule,
        window_minutes=30,
        conditions=[
            {
                "id": settlement["id"],
                "label": "Settlement failed",
                "cel": 'application in ["settlement", "payouts"]',
            },
            {"label": "DB lag", "cel": lag["cel"]},
        ],
    )
    assert edit["title"] == "Change “Settlement and DB lag”"
    [item] = edit["items"]
    fields = rows(item["fields"])
    assert (fields["Within"]["old"], fields["Within"]["new"]) == ("15 minutes", "30 minutes")
    assert old_text(fields["Settlement failed"]["diff"]) == settlement["cel"]
    assert fields["Warning"]["text"].startswith("This edit resets evidence")
    assert fields["Warning"]["text"].endswith("Reset reason: logic changed.")
    assert item["unchanged_fields"] == [
        "name",
        "description",
        "DB lag condition",
        "grouping",
        "severity",
        "turned on",
    ]
    approve(keep, edit)
    changed = one(keep, "SELECT * FROM correlation_rules WHERE id=%s", rule)
    assert changed["window_minutes"] == 30 and changed["last_reset_reason"] == "logic_changed"
    reasons = one(
        keep,
        "SELECT reset_reason FROM correlation_rule_revisions WHERE rule_id=%s ORDER BY revision DESC LIMIT 1",
        rule,
    )
    assert reasons["reset_reason"] == "logic_changed"
    assert rule_via(keep, rule) == "assistant"
    conditions = api(keep, "get", f"/correlation-rules/{rule}")["data"]["conditions"]
    assert [c["id"] for c in conditions] == [settlement["id"], lag["id"]]  # identities kept

    approve(keep, undo(keep, edit))
    restored = api(keep, "get", f"/correlation-rules/{rule}")["data"]
    assert restored["window_minutes"] == 15
    assert [(c["id"], c["cel"]) for c in restored["conditions"]] == [
        (settlement["id"], settlement["cel"]),
        (lag["id"], lag["cel"]),
    ]


# Roles ------------------------------------------------------------------------------


def test_viewer_gets_no_configuration_change_tools(keep, tenant):
    """Requirements: REV-79; assistant 1 and 3 (A10)."""
    grant(keep, tenant, keep.me, "view")
    keep.ask("Turn off the deploy window", say("You can view only here."), tenant=tenant)
    offered = keep.model.calls[0]["tools"]
    assert not [name for name in offered if name.startswith("propose_")]
    for prefix in ("maintenance", "preset", "dashboard", "rule"):
        assert not [name for name in offered if name.startswith(f"propose_{prefix}_")]
    assert {"list_maintenance", "list_presets", "list_rules"} <= set(offered)


def test_editors_are_offered_every_configuration_change_tool(editor):
    """Requirements: REV-79; assistant 1 and 3."""
    keep = editor
    keep.ask("What can you change?", say("Several things."))
    offered = set(keep.model.calls[0]["tools"])
    expected = (
        {"propose_maintenance_" + verb for verb in ("create", "edit", "enable", "disable")}
        | {"propose_preset_create", "propose_preset_edit"}
        | {"propose_dashboard_" + verb for verb in ("create", "add_panel", "edit_panel")}
        | {"propose_rule_" + verb for verb in ("create", "edit", "enable", "disable")}
    )
    assert expected <= offered
