"""scripts/ci_stack.py: the Linux CI starter matches the launchers and publishes no secrets.

Requirements: .plans/2026-12-10-remote-smoke.md A2, A6 and its drift risk; development
runbook, "Repeatable verification workflow". Nothing here starts a service.
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import re
import sys
import time

import pytest

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"


@pytest.fixture(scope="module")
def ci():
    spec = importlib.util.spec_from_file_location("ci_stack", SCRIPTS / "ci_stack.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules["ci_stack"] = module
    spec.loader.exec_module(module)
    yield module
    sys.modules.pop("ci_stack", None)


def launcher(name: str) -> str:
    return (SCRIPTS / name).read_text(encoding="utf-8-sig")


def test_workers_match_the_windows_launcher(ci):
    text = launcher("local-runtime.ps1")
    modules = re.search(r"\$modules = @\{(.*?)\}", text).group(1)
    metrics = re.search(r"\$metrics = @\{(.*?)\}", text).group(1)
    pairs = dict(re.findall(r"(\w+)='([^']+)'", modules))
    ports = dict(re.findall(r"(\w+)='([^']+)'", metrics))
    assert ci.WORKERS == {role: (pairs[role], ports[role]) for role in pairs}


def test_only_the_review_service_signs_in_with_the_review_login(ci, monkeypatch):
    """Requirements: REV-82; worker scope 7 (its own login, two connections)."""
    urls = {
        "KEEP_LOCAL_WORKER_DATABASE_URL": "worker",
        "KEEP_LOCAL_ASSISTANT_REVIEW_DATABASE_URL": "review",
    }
    started = {}
    stack = ci.Stack()
    monkeypatch.setattr(stack, "settings", lambda: urls)
    monkeypatch.setattr(stack, "save", lambda *a: None)
    monkeypatch.setattr(stack, "helper", lambda *a, **k: None)
    monkeypatch.setattr(stack, "check_alive", lambda: None)
    monkeypatch.setattr(
        stack, "spawn", lambda role, args, *, env, folder: started.update({role: env}) or {"Id": 1}
    )
    stack.workers()
    logins = {
        role: (env["KEEP_DATABASE_URL"], env["KEEP_POOL_SIZE"]) for role, env in started.items()
    }
    assert logins.pop("assistant_review") == ("review", "2")
    assert set(logins) == {"source", "indexer", "correlation"}
    assert set(logins.values()) == {("worker", "1")}
    assert urls.keys() <= set(re.findall(r"\$env:(\w+)", launcher("local-runtime.ps1")))


def test_apis_ui_and_directory_match_the_windows_launcher(ci):
    text = launcher("local-identity.ps1")
    apis = {
        role: (factory, port, metrics)
        for role, metrics, factory, port in re.findall(
            r"Role='(\w+)'; Metrics='(\d+)'.*?uvicorn (\S+) --factory --host 127\.0\.0\.1 --port (\d+)",
            text,
        )
    }
    assert ci.APIS == apis
    assert f"next dev --hostname 127.0.0.1 --port {ci.UI_PORT} " in text
    assert f"local_adapi.py --host 127.0.0.1 --port {ci.ADAPI_PORT} " in text


def test_the_private_listener_stays_on_loopback_by_default(ci):
    text = (SCRIPTS / "local_v2.py").read_text(encoding="utf-8")
    assert 'os.environ.get("KEEP_LOCAL_PRIVATE_BIND_HOST", "127.0.0.1")' in text
    assert f'"KEEP_BIND_PORT": "{ci.PRIVATE_PORT}"' in text


def test_start_refuses_outside_linux_ci(ci, monkeypatch, capsys):
    monkeypatch.delenv("CI", raising=False)
    monkeypatch.setattr(ci.Stack, "perform", lambda *a: pytest.fail("started a stage"))
    assert ci.main(["start"]) == 2
    assert "local-runtime.ps1" in capsys.readouterr().err


def test_a_download_is_blocked_and_a_startup_is_failed(ci):
    assert ci.stage_report("images", "x", time.time())["result"] == "blocked"
    for stage in ci.Stack.STAGES:
        if stage != "images":
            report = ci.stage_report(stage, "Api exited with 1", time.time())
            assert report["result"] == "failed"
            assert report["failed_stage"] == stage
            assert stage in report["scenarios"]["S1"]["reason"]


def test_every_stage_exists_and_an_unexpected_error_names_it(ci, monkeypatch):
    assert all(callable(getattr(ci.Stack, stage)) for stage in ci.Stack.STAGES)

    def broken(self):
        raise ValueError("no")

    monkeypatch.setattr(ci.Stack, "services", broken)
    with pytest.raises(ci.StageError) as error:
        ci.Stack().perform(("services",))
    assert error.value.stage == "services"


@pytest.fixture
def local(tmp_path):
    tmp_path = tmp_path / "keep-delivery/.local"
    secrets = {
        "identity/credentials.json": {
            "wrapping_key": "d3JhcHBpbmcta2V5LXZhbHVl",
            "users": {"local-admin": {"password": 'שלום-Keep-"quoted"-1', "label": "Local Admin"}},
        },
        "operators/credentials.json": {"grafana_token": "glsa_0123456789abcdef"},
    }
    for name, value in secrets.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value), encoding="utf-8")
    (tmp_path / "postgres-password.txt").write_text("postgres-secret-value\n", encoding="utf-8")
    (tmp_path / "operators/kong-password.txt").write_text("kong-secret-value", encoding="utf-8")
    return tmp_path


def test_collect_copies_only_listed_files_without_any_credential(ci, local, tmp_path_factory):
    values = [
        "d3JhcHBpbmcta2V5LXZhbHVl",
        'שלום-Keep-"quoted"-1',
        "glsa_0123456789abcdef",
        "postgres-secret-value",
        "kong-secret-value",
        "vena_" + "k" * 43,
    ]
    noisy = "\n".join(f"Local Admin used {value} and {json.dumps(value)}" for value in values)
    run = local / "verification/run"
    run.mkdir(parents=True)
    (local / "ci").mkdir()
    (local / "runtime").mkdir()
    for path in (run / "S1.log", local / "ci/kafka.log", local / "identity/Api.err.log"):
        path.write_text(noisy, encoding="utf-8")
    ci.write_report({"run_id": "r", "result": "failed", "note": noisy}, local)
    (run / "S1-playwright.json").write_text(json.dumps({"error": noisy}), encoding="utf-8")
    for private in (
        "identity/app-environment.json",
        "operators/kong.env",
        "operators/binding.json",
    ):
        (local / private).write_text(noisy, encoding="utf-8")

    output = tmp_path_factory.mktemp("public")
    ci.main(["collect", "--root", str(local.parents[1]), "--output", str(output)])

    published = {p.relative_to(output).as_posix() for p in output.rglob("*") if p.is_file()}
    assert published == {
        "report.json",
        "verification/run/S1.log",
        "verification/run/S1-playwright.json",
        "ci/kafka.log",
        "identity/Api.err.log",
    }
    for name in published:
        text = (output / name).read_text(encoding="utf-8")
        assert "[redacted]" in text and "Local Admin" in text
        for value in values:
            assert value not in text
            assert json.dumps(value)[1:-1] not in text
    json.loads((output / "report.json").read_text(encoding="utf-8"))


def test_a_long_log_is_cut_at_a_line_start(ci, tmp_path):
    log = tmp_path / "x.log"
    log.write_bytes(b"secret-at-the-cut\nkept line\n")
    assert ci.tail(log, limit=15) == "kept line\n"
