# ruff: noqa: F811, F401
"""REV-85 environment on v2 alerts: identity, detail, Feed search, maintenance and correlation."""

import os
from uuid import uuid4

import pytest
from elasticsearch import Elasticsearch

from keep.ingestion.native import identity
from keep.search.projection import index_mapping
from keep.worker import projection_turn

from test_alert_name_rules import created, named_receipt, operator, v2, window
from test_correlation_configuration import definition, rules  # noqa: F401
from test_kafka_maintenance_inline import consume, incidents, receive, setup
from test_product import browser  # noqa: F401
from test_search_pipeline import real_db  # noqa: F401

pytestmark = pytest.mark.integration


def admit(db, setup, op, payload, offset):
    """Admit one v2 payload through Kafka-first admission and apply it."""
    _, _, tenant, config = setup
    changed = receive(db, config, None, offset, named_receipt(config, tenant, op, payload))
    return consume(db, config, changed, offset)


def stored(db, tenant, alert):
    with db.transaction(tenant) as conn:
        return conn.execute(
            "SELECT * FROM alerts WHERE tenant_id=%s AND id=%s", (tenant, alert)
        ).fetchone()


def shown(client, tenant, alert):
    response = client.get(f"/api/tenants/{tenant}/alerts/{alert}")
    assert response.status_code == 200, response.text
    return response.json()["data"]


def test_a_stage_alert_is_another_alert_and_production_keeps_its_key(setup, real_db):
    """Requirements: REV-85; alert operations 3, 5 (A1, A2)."""
    _, client, tenant, _ = setup
    op = operator(real_db, tenant)
    payload = v2()
    production = admit(real_db, setup, op, payload, 0)
    stage = admit(real_db, setup, op, dict(payload, environment="stage"), 1)
    assert stage != production
    # Production sent explicitly is the same alert as production left out.
    again = dict(payload, environment="production", message="Still failing")
    assert admit(real_db, setup, op, again, 2) == production
    rows = {
        "production": stored(real_db, tenant, production),
        "stage": stored(real_db, tenant, stage),
    }
    # Production is stored as NULL; its key is the one from before REV-85.
    assert rows["production"]["environment"] is None
    assert rows["production"]["key_field"] == identity(payload, "v2", op)[0]
    assert rows["stage"]["environment"] == "stage"
    assert rows["stage"]["key_field"] != rows["production"]["key_field"]
    assert shown(client, tenant, production)["environment"] == "production"
    assert shown(client, tenant, stage)["environment"] == "stage"


def test_a_stage_maintenance_window_suppresses_only_stage_alerts(setup, real_db):
    """Requirements: REV-85; maintenance 6; alert operations 3 (A7)."""
    _, client, tenant, _ = setup
    op = operator(real_db, tenant)
    window(client, tenant, 'environment == "stage"')
    payload = v2()
    production = admit(real_db, setup, op, payload, 0)
    stage = admit(real_db, setup, op, dict(payload, environment="stage"), 1)
    assert shown(client, tenant, production)["suppressed"] is False
    assert shown(client, tenant, stage)["suppressed"] is True
    with real_db.transaction(tenant) as conn:
        snapshots = {
            alert: [
                item["after_snapshot"]
                for item in conn.execute(
                    "SELECT after_snapshot FROM maintenance_alert_inputs WHERE tenant_id=%s AND alert_id=%s",
                    (tenant, alert),
                ).fetchall()
            ]
            for alert in (production, stage)
        }
    # Proof of a production alert has no environment key, as before REV-85.
    assert snapshots[production] and all("environment" not in s for s in snapshots[production])
    assert [s["environment"] for s in snapshots[stage]] == ["stage"]


def test_a_rule_grouped_by_environment_keeps_stage_out_of_production(setup, real_db):
    """Requirements: REV-85; correlation 3 (A8)."""
    rules_, client, tenant, _ = setup
    op = operator(real_db, tenant)
    body = definition()
    body["conditions"] = [{"id": str(uuid4()), "label": "Match", "cel": "true"}]
    body["group_by"] = ["application", "environment"]
    created(client, rules_[3], body)
    payload = v2()
    admit(real_db, setup, op, payload, 0)
    assert incidents(real_db, tenant) == 1
    admit(real_db, setup, op, dict(payload, environment="stage"), 1)
    assert incidents(real_db, tenant) == 2
    # Another production alert of the same application joins the first incident.
    admit(real_db, setup, op, dict(payload, component="db"), 2)
    assert incidents(real_db, tenant) == 2


def test_the_feed_filters_and_groups_by_environment(setup, real_db, monkeypatch):
    """Requirements: REV-85; alert operations 3; preset operations 6 (A5, A6)."""
    if not os.getenv("KEEP_TEST_ELASTICSEARCH_URL"):
        pytest.skip("Requires real Elasticsearch URL")
    _, client, tenant, _ = setup
    settings = client.app.state.settings
    settings.elasticsearch_url = os.environ["KEEP_TEST_ELASTICSEARCH_URL"]
    settings.elasticsearch_index = "keep-environment-test-" + uuid4().hex
    with Elasticsearch(settings.elasticsearch_url, request_timeout=5, max_retries=0) as es:
        es.indices.create(
            index=settings.elasticsearch_index,
            mappings=index_mapping(),
            settings={"number_of_shards": 1, "number_of_replicas": 0},
        )
        monkeypatch.setattr(client.app.state, "search_client", es, raising=False)
        try:
            op = operator(real_db, tenant)
            payload = v2()
            production = admit(real_db, setup, op, payload, 0)
            stage = admit(real_db, setup, op, dict(payload, environment="stage"), 1)
            with real_db.transaction() as conn:
                conn.execute("UPDATE capability_gates SET ready=true WHERE capability='search'")
                conn.execute(
                    "UPDATE tenant_view_state SET index_epoch=%s WHERE tenant_id=%s",
                    (uuid4().hex, tenant),
                )
            projection_turn(real_db, settings)
            base = f"/api/tenants/{tenant}/alerts"

            def listed(expression):
                response = client.get(base, params={"cel": expression})
                assert response.status_code == 200, response.text
                return [row["id"] for row in response.json()["data"]]

            assert listed('environment == "stage"') == [str(stage)]
            # Production is stored as NULL and still matches production.
            assert listed('environment == "production"') == [str(production)]
            assert listed('environment == "test"') == []
            groups = client.post(base + "/groups", json={"group_by": "environment"})
            assert groups.status_code == 200, groups.text
            assert {g["key"]: g["total"] for g in groups.json()["data"]} == {
                "production": "1",
                "stage": "1",
            }
        finally:
            es.indices.delete(index=settings.elasticsearch_index)
