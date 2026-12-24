"""The local stack's UI profile starts only what the UI needs (local tooling, no REV).

Criteria: plan `.plans/2026-12-09-local-stack-ui-profile.md` A1, A10, A11.
"""

from contextlib import contextmanager
import importlib.util
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "scripts/local_runtime.py"
spec = importlib.util.spec_from_file_location("local_runtime", SOURCE)
runtime = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runtime)
IDENTITY = (ROOT / "scripts/local-identity.ps1").read_text(encoding="utf-8")
RUNTIME = (ROOT / "scripts/local-runtime.ps1").read_text(encoding="utf-8")
UI_SERVICES = {"postgres", "elasticsearch", "redis", "openldap"}


def stack(monkeypatch, *, admin):
    """Fake PostgreSQL, Elasticsearch and Redis that respond; `admin` stands in for Kafka."""

    class Database:
        def __init__(self, *args, **kwargs):
            pass

        @contextmanager
        def transaction(self):
            yield Mock(execute=Mock(return_value=Mock(fetchone=lambda: {"enabled": False})))

        def close(self):
            pass

    class Elasticsearch:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def info(self):
            return {"version": {"number": "8.0.0"}}

    class Redis:
        @classmethod
        def from_url(cls, *args, **kwargs):
            return cls()

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def ping(self):
            return True

    secret = SimpleNamespace(get_secret_value=lambda: "postgresql://")
    settings = SimpleNamespace(
        environment="development",
        database_url=secret,
        redis_url=secret,
        elasticsearch_url="http://127.0.0.1:59201",
        kafka_bootstrap="127.0.0.1:19093",
        deployment_epoch="local",
    )
    monkeypatch.setattr("keep.config.Settings", lambda: settings)
    monkeypatch.setattr("keep.db.Database", Database)
    monkeypatch.setattr("elasticsearch.Elasticsearch", Elasticsearch)
    monkeypatch.setattr("redis.Redis", Redis)
    monkeypatch.setattr("confluent_kafka.admin.AdminClient", admin)


def test_probe_without_kafka_never_builds_a_kafka_client(monkeypatch, capsys):
    """Plan A10: the UI profile probes PostgreSQL, Elasticsearch and Redis only."""

    def admin(*args, **kwargs):
        raise AssertionError("a Kafka client was built")

    stack(monkeypatch, admin=admin)
    runtime.probe(kafka=False)
    output = capsys.readouterr().out
    assert "PostgreSQL, Elasticsearch 8.0.0 and Redis responded" in output
    assert "Kafka skipped" in output


def test_probe_still_requires_kafka_by_default(monkeypatch, capsys):
    """Plan A10: the full profile's probe is unchanged and checks Kafka topics."""
    built = []
    topics = {f"keep.development.alerts.{name}": None for name in ("received", "changed")}

    def admin(config):
        built.append(config)
        return Mock(list_topics=Mock(return_value=SimpleNamespace(topics=topics)))

    stack(monkeypatch, admin=admin)
    runtime.probe()
    assert built == [{"bootstrap.servers": "127.0.0.1:19093"}]
    assert "Redis and Kafka responded" in capsys.readouterr().out


def test_without_kafka_flag_belongs_to_probe_only(monkeypatch):
    """Plan A10: `probe --without-kafka` parses; the flag with another action is refused."""
    calls = []
    monkeypatch.setattr(runtime, "probe", lambda kafka=True: calls.append(kafka))
    runtime.main(["probe", "--without-kafka"])
    runtime.main(["probe"])
    assert calls == [False, True]
    monkeypatch.setattr(runtime, "wait_workers", lambda: calls.append("waited"))
    with pytest.raises(SystemExit) as refused:
        runtime.main(["wait-workers", "--without-kafka"])
    assert refused.value.code == 2
    assert "waited" not in calls


def compose_services():
    text = (ROOT / "deploy/local/compose.yaml").read_text(encoding="utf-8")
    block = text[text.index("\nservices:\n") : text.index("\nsecrets:\n")]
    return set(re.findall(r"^  ([a-z][a-z0-9-]*):\s*$", block, re.MULTILINE))


def powershell_list(source, name):
    match = re.search(rf"^\${name} = @\(([^)]*)\)", source, re.MULTILINE)
    assert match, f"${name} is not declared"
    return re.findall(r"'([^']+)'", match.group(1))


def test_ui_profile_runs_the_four_ui_services_and_no_ingestion():
    """Plan A11 (D3, D4, D7, D10): the UI service list and what stays full-only."""
    assert len(compose_services()) == 12
    ui = powershell_list(IDENTITY, "uiServices")
    assert set(ui) == UI_SERVICES and len(ui) == 4
    assert set(ui) <= compose_services()
    # Everything else is stopped, never removed; a new Compose service is full-only.
    assert "config --services" in IDENTITY
    assert "-f $compose stop @others" in IDENTITY
    assert "-f $compose up -d @uiServices" in IDENTITY
    assert " down" not in IDENTITY and " rm " not in IDENTITY
    assert powershell_list(IDENTITY, "fullOnlyRoles") == ["Ingestion"]
    # Ingestion's /livez is probed only in the full profile.
    assert "& $python -c $probe $profileName" in IDENTITY
    # Refresh publishes in the running stack's profile, not the default.
    refresh = IDENTITY[IDENTITY.index("if ($Action -eq 'Refresh')") :]
    assert refresh.index("Get-RunningProfile") < refresh.index("Import-Environment")


def test_ui_profile_runtime_skips_kafka_and_starts_the_indexer_and_review_service():
    """Plan A11 (D5, D8, D9): the UI branch of local-runtime.ps1; REV-82: both profiles
    run the assistant's review service."""
    roles = re.search(
        r"^\$profileRoles = @\{ full=@\(([^)]*)\); ui=@\(([^)]*)\) \}", RUNTIME, re.MULTILINE
    )
    assert roles, "$profileRoles is not declared"
    full, ui = (re.findall(r"'([^']+)'", group) for group in roles.groups())
    assert full == ["source", "indexer", "correlation", "assistant_review"]
    assert ui == ["indexer", "assistant_review"]
    cutover = next(line for line in RUNTIME.splitlines() if "require-kafka-cutover" in line)
    assert cutover.strip().startswith("if ($profileName -eq 'full')")
    assert "scripts/local_runtime.py probe --without-kafka" in RUNTIME
    for launcher in (IDENTITY, RUNTIME):
        assert "Remove-Item Env:KEEP_KAFKA_BOOTSTRAP, Env:KEEP_LOG_SHIP_URL" in launcher
        assert ". (Join-Path $PSScriptRoot 'local-profile.ps1')" in launcher
        assert "[ValidateSet('Full', 'Ui')][string]$Profile = 'Full'" in launcher
        assert "-Profile is only valid with -Action Start." in launcher
    assert "-Action Start -Restart:$restartManaged -Profile $Profile" in RUNTIME


PWSH = shutil.which("pwsh")


@pytest.mark.skipif(PWSH is None, reason="pwsh is not installed")
def test_profile_helper_and_parameter_checks_in_pwsh():
    """Plan A1, A5, A11 (D1, D2, D6, D12): helper results and early refusals in one pwsh call."""
    script = r"""
$ErrorActionPreference = 'Stop'
. (Join-Path $root 'scripts/local-profile.ps1')
function Refusal([scriptblock]$Command) {
    try { & $Command | Out-Null; return 'no error' } catch { return $_.Exception.Message }
}
$old = [pscustomobject]@{ Role='Api'; Id=1; StartTime='2026-12-09T00:00:00Z' }
$full = [pscustomobject]@{ Role='Api'; Id=1; StartTime='2026-12-09T00:00:00Z'; Profile='Full' }
$ui = [pscustomobject]@{ Role='indexer'; Id=2; StartTime='2026-12-09T00:00:00Z'; Profile='Ui' }
$uiLower = [pscustomobject]@{ Role='Adapi'; Id=3; StartTime='2026-12-09T00:00:00Z'; Profile='ui' }
$result = [ordered]@{
    old = Get-RecordProfile $old
    full = Get-RecordProfile $full
    ui = Get-RecordProfile $ui
    uiLower = Get-RecordProfile $uiLower
    none = Get-ProfileSummary @()
    onlyUi = Get-ProfileSummary @($ui, $uiLower)
    onlyFull = Get-ProfileSummary @($full, $old)
    mixed = Get-ProfileSummary @($old, $ui, $full, $uiLower)
    # Refresh follows the running API, or without one any other owned process.
    runningApi = Get-RunningProfile @($uiLower, $full) 'full'
    runningNoApi = Get-RunningProfile @($uiLower) 'full'
    runningOldApi = Get-RunningProfile @($ui, $old) 'ui'
    runningNone = Get-RunningProfile @() 'full'
}
# Only the read-only Status action: a regression must never start or stop a real stack.
foreach ($launcher in 'local-runtime', 'local-identity') {
    $path = Join-Path $root "scripts/$launcher.ps1"
    $result["$launcher-ui"] = Refusal { & $path -Action Status -Profile ui }
    $result["$launcher-full"] = Refusal { & $path -Action Status -Profile Full }
    $result["$launcher-invalid"] = Refusal { & $path -Action Status -Profile foo }
}
$result | ConvertTo-Json -Compress
"""
    assert PWSH is not None
    completed = subprocess.run(
        [PWSH, "-NoProfile", "-NonInteractive", "-Command", f"$root = '{ROOT}'\n{script}"],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert completed.returncode == 0, completed.stderr
    result = json.loads(completed.stdout.strip().splitlines()[-1])
    assert {key: result[key] for key in ("old", "full", "ui", "uiLower")} == {
        "old": "full",
        "full": "full",
        "ui": "ui",
        "uiLower": "ui",
    }
    assert result["none"] == "none running"
    assert result["onlyUi"] == "ui"
    assert result["onlyFull"] == "full"
    assert result["mixed"] == "mixed (full, ui)"
    assert result["runningApi"] == "full"
    assert result["runningNoApi"] == "ui"
    assert result["runningOldApi"] == "full"
    assert result["runningNone"] == "full"
    for launcher in ("local-runtime", "local-identity"):
        assert result[f"{launcher}-ui"] == "-Profile is only valid with -Action Start."
        assert result[f"{launcher}-full"] == "-Profile is only valid with -Action Start."
        assert "does not belong to the set" in result[f"{launcher}-invalid"]


@pytest.mark.skipif(PWSH is None, reason="pwsh is not installed")
def test_only_the_api_and_review_service_get_the_assistant_key():
    """A process inherits its launcher's environment, so the key is out of it except while
    the two processes that call the model start; the caller's shell gets it back."""
    for launcher in (IDENTITY, RUNTIME):
        starts = [line for line in launcher.splitlines() if "Start-Process" in line]
        assert len(starts) == 1 and "Invoke-WithAssistantKey" in starts[0]
        assert "} finally { Restore-AssistantKey $assistantKeys; Pop-Location }" in launcher
    script = r"""
$ErrorActionPreference = 'Stop'
. (Join-Path $root 'scripts/local-profile.ps1')
function Read-Child {
    & $python -c "import os; print(*(os.environ.get(n, '-') for n in ('KEEP_LOCAL_ASSISTANT_API_KEY', 'KEEP_ASSISTANT_API_KEY')))"
}
$result = [ordered]@{}
foreach ($case in @(@('local', 'key-1', $null), @('direct', $null, 'key-2'), @('both', 'key-1', 'key-2'), @('none', $null, $null))) {
    Remove-Item Env:KEEP_LOCAL_ASSISTANT_API_KEY, Env:KEEP_ASSISTANT_API_KEY -ErrorAction SilentlyContinue
    if ($case[1]) { $env:KEEP_LOCAL_ASSISTANT_API_KEY = $case[1] }
    if ($case[2]) { $env:KEEP_ASSISTANT_API_KEY = $case[2] }
    $keys = Hide-AssistantKey
    $seen = [ordered]@{ before = Read-Child }
    foreach ($role in 'Adapi', 'Api', 'Ingestion', 'Frontend', 'source', 'indexer', 'correlation', 'assistant_review') {
        $seen[$role] = Invoke-WithAssistantKey $role $keys { Read-Child }
    }
    $seen.after = Read-Child
    Restore-AssistantKey $keys
    $seen.restored = Read-Child
    $result[$case[0]] = $seen
}
$result | ConvertTo-Json -Compress
"""
    assert PWSH is not None
    prelude = f"$root = '{ROOT}'\n$python = '{sys.executable}'\n"
    completed = subprocess.run(
        [PWSH, "-NoProfile", "-NonInteractive", "-Command", prelude + script],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert completed.returncode == 0, completed.stderr
    result = json.loads(completed.stdout.strip().splitlines()[-1])
    expected = {"local": "key-1", "direct": "key-2", "both": "key-1", "none": "-"}
    restored = {"local": "key-1 -", "direct": "- key-2", "both": "key-1 key-2", "none": "- -"}
    for case, seen in result.items():
        assert seen.pop("restored") == restored[case]
        with_key = {role: seen.pop(role) for role in ("Api", "assistant_review")}
        assert set(with_key.values()) == {f"- {expected[case]}"}, case
        assert set(seen.values()) == {"- -"}, case
