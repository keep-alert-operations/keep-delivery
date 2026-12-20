# ruff: noqa: F811 -- pytest fixtures imported by name
"""Real PostgreSQL preset and dashboard deletion (REV-87); only evidence is synthetic.

Deletes commit in one transaction without recovery evidence. The protected path stays
only for jobs accepted before REV-87, which these tests seed by SQL.
"""

from hashlib import sha256
from uuid import uuid4

import pytest

from keep.configuration.deletion import resume_delete, router
from keep.ingestion.native import canonical
from keep.models import Command
from keep.recovery.evidence import DurableAck
from keep.shared.errors import unavailable
from test_product import browser  # noqa: F401

pytestmark = pytest.mark.integration


class EvidenceFixture:
    def close(self):
        pass

    def __init__(self):
        self.calls = []
        self.fail = None
        self.callback = None
        self.bad_ack = False

    def append(self, evidence):
        self.calls.append(evidence)
        if self.callback:
            callback, self.callback = self.callback, None
            callback()
        if evidence.state == self.fail:
            raise unavailable("recovery_protection_unavailable")
        return DurableAck(
            evidence.id, "fixture", "checkpoint", "0" * 64 if self.bad_ack else evidence.digest
        )


def _include(client):
    if not any(getattr(route, "name", "") == "delete_presets" for route in client.app.routes):
        client.app.include_router(router)


@pytest.fixture
def configuration(browser, real_db):
    """Shared by other modules: recovery gate ready and a synthetic evidence store."""
    client, actor = browser
    _include(client)
    store = EvidenceFixture()
    client.app.state.recovery_store = store
    with real_db.transaction() as conn:
        conn.execute("UPDATE capability_gates SET ready=true WHERE capability='recovery'")
        tenant = conn.execute("SELECT id FROM tenants WHERE kind='global'").fetchone()["id"]
    return client, f"/api/tenants/{tenant}", store, tenant, actor


@pytest.fixture
def ungated(browser, real_db):
    """As every environment runs today: recovery gate off and no evidence store."""
    client, actor = browser
    _include(client)
    client.app.state.recovery_store = None
    with real_db.transaction() as conn:
        conn.execute("UPDATE capability_gates SET ready=false WHERE capability='recovery'")
        tenant = conn.execute("SELECT id FROM tenants WHERE kind='global'").fetchone()["id"]
    return client, f"/api/tenants/{tenant}", tenant, actor


def create(configuration, kind="presets", *, preset=None, name=None):
    client, base, *_ = configuration
    body = {"command_id": str(uuid4()), "name": name or str(uuid4())}
    if kind == "presets":
        body.update(
            cel="true", sort=[{"field": "timestamp", "direction": "desc"}], columns=["message"]
        )
    else:
        body["panels"] = [
            {
                "id": str(uuid4()),
                "preset_id": preset,
                "title": None,
                "x": 0,
                "y": 0,
                "w": 3,
                "h": 2,
                "thresholds": [],
            }
        ]
    response = client.post(base + "/" + kind, json=body)
    assert response.status_code == 201, response.text
    return response.json()["data"], body


def headers(revision="1", command=None):
    return {"If-Match": '"' + revision + '"', "Idempotency-Key": command or str(uuid4())}


def job(real_db, resource):
    with real_db.transaction() as conn:
        return conn.execute(
            "SELECT * FROM configuration_delete_jobs WHERE resource_id=%s ORDER BY created_at DESC LIMIT 1",
            (resource,),
        ).fetchone()


def written(real_db, resource):
    """Revisions, activity and delete jobs recorded for one resource."""
    with real_db.transaction() as conn:
        return tuple(
            conn.execute(query, (resource,)).fetchone()["n"]
            for query in (
                "SELECT count(*) AS n FROM preset_revisions WHERE id=%s",
                "SELECT count(*) AS n FROM configuration_activity WHERE resource_id=%s",
                "SELECT count(*) AS n FROM configuration_delete_jobs WHERE resource_id=%s",
            )
        )


def seed_protected(real_db, tenant, actor, resource, command):
    """A protected job accepted before REV-87, exactly as the old API recorded it."""
    payload = {
        **Command(command_id=command, expected_revision="1").model_dump(),
        "resource_id": resource,
        "resource_kind": "preset",
    }
    with real_db.transaction() as conn:
        return conn.execute(
            "INSERT INTO configuration_delete_jobs(id,tenant_id,resource_kind,resource_id,scope,command_id,fingerprint,expected_revision,actor_id,actor_label,intent_id,final_id,cancel_id,digest,state) VALUES(%s,%s,'preset',%s,%s,%s,%s,1,%s,'Synthetic user',%s,%s,%s,%s,'prepared') RETURNING *",
            (
                uuid4(),
                tenant,
                resource,
                f"{tenant}:{actor}:presets:delete:{resource}",
                command,
                sha256(canonical(payload)).digest(),
                actor,
                uuid4(),
                uuid4(),
                uuid4(),
                "0" * 64,
            ),
        ).fetchone()


def test_delete_needs_no_recovery_evidence_and_is_atomic_retained_and_replayable(ungated, real_db):
    """Requirements: REV-87; presets 10, 13 and 15."""
    client, base, tenant, actor = ungated
    preset, definition = create(ungated)
    path = base + "/presets/" + preset["id"]
    hint = "SELECT generation FROM live_hint_outbox WHERE tenant_id=%s"
    with real_db.transaction() as conn:
        generation = conn.execute(hint, (tenant,)).fetchone()["generation"]
    command = headers()
    result = client.delete(path, headers=command)
    assert result.status_code == 200, result.text
    assert result.headers["etag"] == '"2"'
    assert result.json()["data"] == {"id": preset["id"], "deleted": True, "revision": "2"}
    with real_db.transaction() as conn:
        assert conn.execute(hint, (tenant,)).fetchone()["generation"] > generation
    assert client.delete(path, headers=command).json() == result.json()
    assert written(real_db, preset["id"]) == (2, 2, 1)
    assert client.get(path).status_code == 404
    history = client.get(path + "/history/2")
    assert history.status_code == 200, history.text
    assert history.json()["data"]["definition"]["cel"] == "true"
    assert history.json()["data"]["definition"]["deleted_at"]
    conflict = client.delete(path, headers={**command, "If-Match": '"2"'})
    assert conflict.status_code == 409
    assert conflict.json()["error"]["code"] == "idempotency_conflict"
    replacement, _ = create(ungated, name=definition["name"])
    assert replacement["id"] != preset["id"]
    committed = job(real_db, preset["id"])
    assert committed["state"] == "committed" and committed["actor_label"] == "Synthetic user"
    assert committed["expected_revision"] == 1
    assert [
        committed[column]
        for column in (
            "intent_id",
            "final_id",
            "cancel_id",
            "digest",
            "intent_ack",
            "final_ack",
            "cancel_ack",
            "receipt",
        )
    ] == [None] * 8
    with real_db.transaction(tenant) as conn:
        conn.execute("SET LOCAL ROLE keep_api")
        assert conn.execute(
            "SELECT state FROM configuration_delete_jobs WHERE id=%s", (committed["id"],)
        ).fetchone() == {"state": "committed"}
        assert (
            conn.execute(
                "SELECT count(*) AS n FROM configuration_activity WHERE resource_id=%s AND actor_id=%s AND kind='deleted'",
                (preset["id"], actor),
            ).fetchone()["n"]
            == 1
        )
    with real_db.transaction() as conn:
        assert conn.execute(
            "SELECT configuration_delete_id FROM command_retention WHERE scope=%s AND command_id=%s",
            (committed["scope"], committed["command_id"]),
        ).fetchone() == {"configuration_delete_id": committed["id"]}
        assert conn.execute(
            "SELECT ready FROM capability_gates WHERE capability='recovery'"
        ).fetchone() == {"ready": False}


def test_dashboard_reference_blocks_preset_then_both_delete_without_evidence(ungated, real_db):
    """Requirements: REV-87; presets 13; dashboards 13."""
    client, base, *_ = ungated
    preset, _ = create(ungated)
    dashboard, _ = create(ungated, "dashboards", preset=preset["id"])
    blocked = client.delete(base + "/presets/" + preset["id"], headers=headers())
    assert blocked.status_code == 409 and blocked.json()["error"]["code"] == "preset_in_use"
    assert blocked.json()["error"]["fields"] == {
        "reference_count": "1",
        "references": base + "/presets/" + preset["id"] + "/references",
    }
    assert written(real_db, preset["id"]) == (1, 1, 0)
    response = client.delete(base + "/dashboards/" + dashboard["id"], headers=headers())
    assert response.status_code == 200, response.text
    assert response.json()["data"] == {"id": dashboard["id"], "deleted": True, "revision": "2"}
    assert job(real_db, dashboard["id"])["state"] == "committed"
    historical = client.get(base + "/dashboards/" + dashboard["id"] + "/history/2")
    assert historical.json()["data"]["definition"]["panels"][0]["preset_id"] == preset["id"]
    assert client.get(base + "/presets/" + preset["id"]).status_code == 200
    assert client.delete(base + "/presets/" + preset["id"], headers=headers()).status_code == 200
    with real_db.transaction() as conn:
        assert (
            conn.execute(
                "SELECT count(*) AS n FROM dashboard_panels WHERE dashboard_id=%s",
                (dashboard["id"],),
            ).fetchone()["n"]
            == 0
        )


def test_refused_deletes_write_nothing(ungated, real_db):
    """Requirements: REV-87; presets 10, 13 and 16."""
    client, base, *_ = ungated
    preset, _ = create(ungated)
    path = base + "/presets/" + preset["id"]
    stale = client.delete(path, headers=headers("2"))
    assert stale.status_code == 409 and stale.json()["error"]["code"] == "revision_conflict"
    unquoted = {"If-Match": "1", "Idempotency-Key": str(uuid4())}
    assert client.delete(path, headers=unquoted).status_code == 422
    assert client.delete(path, headers={**headers(), "X-CSRF-Token": "wrong"}).status_code == 403
    assert written(real_db, preset["id"]) == (1, 1, 0)
    assert client.get(path).json()["data"]["revision"] == "1"


def test_target_scopes_expired_results_and_auth_are_not_bypassed(ungated, real_db):
    """Requirements: REV-87; presets 10."""
    client, base, tenant, actor = ungated
    a, _ = create(ungated)
    b, _ = create(ungated)
    command = headers()
    assert client.delete(base + "/presets/" + a["id"], headers=command).status_code == 200
    assert client.delete(base + "/presets/" + b["id"], headers=command).status_code == 200
    committed = job(real_db, a["id"])
    with real_db.transaction() as conn:
        conn.execute(
            "UPDATE command_receipts SET result=NULL WHERE scope=%s AND command_id=%s",
            (committed["scope"], committed["command_id"]),
        )
    expired = client.delete(base + "/presets/" + a["id"], headers=command)
    assert (
        expired.status_code == 409 and expired.json()["error"]["code"] == "command_result_expired"
    )
    with real_db.transaction() as conn:
        conn.execute("UPDATE principals SET eligible=false WHERE id=%s", (actor,))
    assert client.delete(base + "/presets/" + b["id"], headers=command).status_code == 401


def test_jobs_and_activity_stay_inside_their_tenant(ungated, real_db, tenant):
    """Requirements: REV-87; presets 16 (no disclosure across tenants)."""
    client, base, own, _ = ungated
    preset, _ = create(ungated)
    assert client.delete(base + "/presets/" + preset["id"], headers=headers()).status_code == 200
    with real_db.transaction(tenant) as conn:
        conn.execute("SET LOCAL ROLE keep_api")
        for table in ("configuration_delete_jobs", "configuration_activity"):
            assert (
                conn.execute(
                    f"SELECT * FROM {table} WHERE tenant_id=%s",
                    (own,),
                ).fetchall()
                == []
            )


def test_protected_job_from_before_rev87_keeps_its_gated_path(configuration, real_db):
    """Requirements: REV-87 (earlier jobs); system completion 20."""
    client, base, store, tenant, actor = configuration
    preset, _ = create(configuration)
    path = base + "/presets/" + preset["id"]
    command = str(uuid4())
    pending = seed_protected(real_db, tenant, actor, preset["id"], command)
    other = client.delete(path, headers=headers())
    assert other.status_code == 409 and other.json()["error"]["code"] == "deletion_pending"
    assert written(real_db, preset["id"]) == (1, 1, 1)
    # Its own command keeps the old gate: 503 while recovery is not ready.
    client.app.state.recovery_store = None
    with real_db.transaction() as conn:
        conn.execute("UPDATE capability_gates SET ready=false WHERE capability='recovery'")
    own = client.delete(path, headers=headers(command=command))
    assert own.status_code == 503 and own.json()["error"]["code"] == "recovery_not_ready"
    assert job(real_db, preset["id"])["state"] == "prepared"
    # With the gate and a store, the same command resumes through both evidence writes.
    client.app.state.recovery_store = store
    with real_db.transaction() as conn:
        conn.execute("UPDATE capability_gates SET ready=true WHERE capability='recovery'")
    resumed = client.delete(path, headers=headers(command=command))
    assert resumed.status_code == 200, resumed.text
    assert resumed.json()["data"] == {"id": preset["id"], "deleted": True, "revision": "2"}
    assert [call.state for call in store.calls] == ["intent", "final"]
    assert job(real_db, preset["id"])["id"] == pending["id"]
    assert job(real_db, preset["id"])["state"] == "final_protected"
    assert written(real_db, preset["id"]) == (2, 2, 1)


def test_resume_finishes_prepared_and_deleted_protected_jobs(configuration, real_db):
    """Requirements: REV-87 (earlier jobs); system completion 20; alert history 24."""
    client, base, store, tenant, actor = configuration
    preset, _ = create(configuration)
    pending = seed_protected(real_db, tenant, actor, preset["id"], str(uuid4()))
    store.fail = "final"
    with pytest.raises(Exception) as failure:
        resume_delete(real_db, store, tenant, pending["id"])
    assert getattr(failure.value, "code", None) == "recovery_protection_unavailable"
    deleted = job(real_db, preset["id"])
    assert deleted["state"] == "deleted" and deleted["receipt"]["meta"]["revision"] == "2"
    assert client.get(base + "/presets/" + preset["id"]).status_code == 404
    store.fail = None
    receipt = resume_delete(real_db, store, tenant, pending["id"])
    assert receipt["data"] == {"id": preset["id"], "deleted": True, "revision": "2"}
    assert [call.state for call in store.calls] == ["intent", "final", "final"]
    assert store.calls[1] == store.calls[2]
    assert job(real_db, preset["id"])["state"] == "final_protected"
    assert written(real_db, preset["id"]) == (2, 2, 1)
