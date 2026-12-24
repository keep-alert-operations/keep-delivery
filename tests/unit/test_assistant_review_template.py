"""The assistant's review service Deployment template (REV-82), checked as rendered.

Requirements: REV-82; worker scope 7. There is no cluster here, so only the template and
a local substitution are checked.
"""

import json

from test_directory_refresh_template import DEPLOY, MIGRATION, PARAMETER, REQUIRED, process

TEMPLATE = json.loads((DEPLOY / "assistant-review.template.json").read_text(encoding="utf-8"))
VALUES = {**REQUIRED, "CONFIG_SECRET": "keep-assistant-review-env"}


def rendered(values=None):
    (deployment,) = process(TEMPLATE, {**VALUES, **(values or {})})
    return deployment["spec"]


def test_every_parameter_is_used_and_allocations_are_the_operators_choice():
    assert set(PARAMETER.findall(json.dumps(TEMPLATE["objects"]))) == {
        p["name"] for p in TEMPLATE["parameters"]
    }
    assert {p["name"] for p in TEMPLATE["parameters"] if "value" not in p} == set(REQUIRED)


def test_it_runs_one_copy_of_the_review_command_with_its_own_settings():
    spec = rendered()
    assert spec["replicas"] == 1 and rendered({"REPLICAS": "0"})["replicas"] == 0
    pod = spec["template"]
    (container,) = pod["spec"]["containers"]
    assert container["image"] == VALUES["PRODUCT_API_IMAGE"]
    assert container["command"] == ["python", "-m", "keep.assistant.review"]
    assert container["envFrom"] == [{"secretRef": {"name": "keep-assistant-review-env"}}]
    assert {item["name"]: item["value"] for item in container["env"]} == {
        "KEEP_ROLE": "assistant-review",
        "KEEP_POOL_SIZE": "2",  # one for the review, one for the heartbeat
        "KEEP_WORKER_HEALTH_PATH": "/tmp/worker-health.json",
        "KEEP_METRICS_HOST": "0.0.0.0",
        "KEEP_METRICS_PORT": "9464",
    }
    assert container["ports"] == [{"name": "metrics", "containerPort": 9464}]
    assert pod["metadata"]["annotations"]["prometheus.io/port"] == "9464"
    assert pod["metadata"]["labels"]["app"] == "keep-assistant-review"  # for network policy
    (migration,) = MIGRATION["objects"]
    expected = migration["spec"]["template"]["spec"]["containers"][0]["securityContext"]
    assert container["securityContext"] == expected
    assert pod["spec"]["automountServiceAccountToken"] is False
