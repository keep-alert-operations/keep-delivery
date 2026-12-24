"""Start the local stack from empty on a disposable Linux CI machine.

    python scripts/ci_stack.py checkout   check out the requested commits under --root
    python scripts/ci_stack.py start      start everything smoke.py needs
    python scripts/ci_stack.py collect    write the final report and publishable logs

This is the Linux counterpart of ``local-runtime.ps1``, ``local-identity.ps1`` and
``local-v2.ps1`` for a machine that starts with nothing and is thrown away. It calls the
same Python helpers, in the order of docs/local-runtime.md, "Fresh start after the Keep
rename", and writes the same process records, so ``smoke.py`` runs unchanged.
``tests/unit/test_ci_stack.py`` compares its ports, modules and roles with the launchers.

It refuses to run outside CI: it records the offline Kafka cutover and activates the
local v2 gate, which are reviewed steps on a stack that holds data.

``.github/workflows/smoke.yml`` runs ``checkout`` and ``collect`` from its own commit, so a
change under test can't alter how a request is checked or what is published. ``start``
runs from the keep-delivery under test. ``scripts/smoke_remote.py`` starts the workflow.

Every stage has a name. A stage that fails writes a smoke report naming it: ``blocked``
for a download, ``failed`` for anything the code under test can break. Logs of a public
repository's runs are public, so ``collect`` copies an allow-list of files and replaces
every generated credential with ``[redacted]``; failure output goes through the same filter.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import shutil
import socket
import ssl
import subprocess
import sys
import time
import urllib.error
import urllib.request
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parent))
import local_v2  # noqa: E402
import smoke  # noqa: E402
import smoke_state  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
FRONTEND = ROOT.parent / "keep-frontend"
LOCAL = ROOT / ".local"
COMPOSE = (
    "docker",
    "compose",
    "-p",
    "keep-local-stack",
    "-f",
    "deploy/local/compose.yaml",
    "-f",
    "deploy/local/compose.ci.yaml",
)
# Compose adds kong-db and kong-migrations. Smoke needs no logs, metrics or Grafana panels.
SERVICES = ("postgres", "elasticsearch", "redis", "kafka", "openldap", "kong", "grafana")
WORKERS = {
    "source": ("keep.processor.main", "59103"),
    "indexer": ("keep.search.main", "59104"),
    "correlation": ("keep.correlation.main", "59105"),
    "assistant_review": ("keep.assistant.review", "59106"),
}
APIS = {
    "Api": ("keep.main:create_app", "58000", "59101"),
    "Ingestion": ("keep.ingestion.main:create_app", "58001", "59102"),
}
ADAPI_PORT = "58092"
UI_PORT = "3443"
PRIVATE_PORT = 58444
PROOF_PORT = 58446
BLOCKED_STAGES = frozenset({"images"})
DEPENDENCY_FILES = frozenset({"pyproject.toml", "poetry.lock", "package.json", "package-lock.json"})
REQUEST = "smoke-request.json"
COMMIT = re.compile(r"[0-9a-f]{40}")
RUN_ID = re.compile(r"[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}")
MIN_SECRET = 8  # replacing shorter values would only damage the logs
SENDER_KEY = re.compile(r"vena_[A-Za-z0-9_-]{20,}")
LOG_TAIL_BYTES = 200_000


class StageError(RuntimeError):
    """A named stage failed."""

    def __init__(self, stage: str, reason: str):
        super().__init__(f"{stage}: {reason}")
        self.stage, self.reason = stage, reason


# --------------------------------------------------------------------- secrets


def _strings(value) -> list[str]:
    """Every string value, except display names."""
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        return [text for key, item in value.items() if key != "label" for text in _strings(item)]
    if isinstance(value, list):
        return [text for item in value for text in _strings(item)]
    return []


def secrets_in(local: Path) -> list[str]:
    """Every generated credential under ``.local``, longest first."""
    found: set[str] = set()
    for name in ("identity/credentials.json", "operators/credentials.json"):
        for text in _strings(smoke_state.read_json(local / name)):
            found.add(text)
    for path in (
        local / "postgres-password.txt",
        *sorted(local.glob("*/*password*.txt")),
    ):
        try:
            found.add(path.read_text(encoding="utf-8").strip())
        except OSError:
            continue
    return sorted((text for text in found if len(text) >= MIN_SECRET), key=len, reverse=True)


def redact(text: str, secrets: list[str]) -> str:
    text = SENDER_KEY.sub("[redacted]", text)  # made by the API, so in no credentials file
    for secret in secrets:
        for form in {
            secret,
            json.dumps(secret)[1:-1],
            json.dumps(secret, ensure_ascii=False)[1:-1],
        }:
            text = text.replace(form, "[redacted]")
    return text


def tail(path: Path, limit: int = LOG_TAIL_BYTES) -> str:
    try:
        with open(path, "rb") as handle:
            handle.seek(0, os.SEEK_END)
            size = handle.tell()
            handle.seek(max(size - limit, 0))
            data = handle.read()
    except OSError:
        return ""
    # Cut at a line start, so a secret is never split by the limit.
    if size > limit:
        data = data.partition(b"\n")[2]
    return data.decode("utf-8", errors="replace")


# --------------------------------------------------------------------- the request


def repositories() -> dict[str, str]:
    """``name -> URL`` of every workspace repository, from this checkout's manifest."""
    manifest = json.loads((ROOT / "workspace/manifest.json").read_text(encoding="utf-8"))
    return {name: entry["url"] for name, entry in manifest["repositories"].items()}


def read_request(env, names) -> tuple[str | None, dict[str, str]]:
    """The run ID and exact commits from the workflow's inputs; ValueError when malformed."""
    run_id, commits = env.get("SMOKE_RUN_ID") or None, env.get("SMOKE_COMMITS") or ""
    if run_id is None and not commits:
        # Not started by smoke_remote.py: main everywhere, with the workflow's own commit.
        run_id, wanted = None, {"keep-delivery": env.get("GITHUB_SHA", "")}
    else:
        if not isinstance(run_id, str) or not RUN_ID.fullmatch(run_id):
            raise ValueError("the run ID is not a UUID")
        wanted = json.loads(commits)
        if not isinstance(wanted, dict) or set(wanted) != set(names):
            raise ValueError("the request must name each workspace repository once")
    for name, commit in wanted.items():
        if not isinstance(commit, str) or not COMMIT.fullmatch(commit):
            raise ValueError(f"{name}: not a full commit ID")
    return run_id, wanted


def checkout(root: Path, env=os.environ, urls: dict[str, str] | None = None) -> dict:
    """Clone every repository side by side at the requested commits and record them."""
    urls = urls or repositories()
    run_id, wanted = read_request(env, urls)
    git = smoke_state.git
    request: dict = {"run_id": run_id, "commits": {}, "fingerprints": {}, "snapshots": []}
    dependencies = False
    for name, url in urls.items():
        path = root / name
        git(root, "clone", "--quiet", url, str(path))
        commit = wanted.get(name) or git(path, "rev-parse", "origin/main").strip()
        try:
            git(path, "cat-file", "-e", commit + "^{commit}")
        except RuntimeError:  # a snapshot, which no branch holds
            git(path, "fetch", "--quiet", "origin", f"refs/smoke/{run_id}")
        git(path, "checkout", "--quiet", "--detach", commit)
        head = git(path, "rev-parse", "HEAD").strip()
        if head != commit:
            raise ValueError(f"{name} is at {head}, not at the requested {commit}")
        request["commits"][name] = head
        if name not in smoke_state.NON_APP_REPOS:
            # Now, because the install and the dev server write files into the checkouts.
            request["fingerprints"][name] = smoke_state.fingerprint(
                smoke_state.Checkout(path, name, True)
            )
        changed = git(path, "diff", "--name-only", "origin/main...HEAD").splitlines()
        if changed:
            request["snapshots"].append(name)
            dependencies |= any(Path(item).name in DEPENDENCY_FILES for item in changed)
    request["dependencies_changed"] = dependencies
    (root / REQUEST).write_text(json.dumps(request, indent=2), encoding="utf-8")
    return request


# --------------------------------------------------------------------- reports


def stage_report(stage: str, reason: str, started: float, result: str | None = None) -> dict:
    """A smoke report for a run whose stack never became ready."""
    result = result or ("blocked" if stage in BLOCKED_STAGES else "failed")
    note = f"stack stage {stage} {result}: {reason}"
    return {
        "run_id": str(uuid4()),
        "result": result,
        "failed_stage": stage,
        "algorithm_version": smoke_state.ALGORITHM_VERSION,
        "started_at": datetime.fromtimestamp(started, timezone.utc).isoformat(timespec="seconds"),
        "finished_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "scenarios": {
            name: {"result": "blocked", "reason": note} for name in ("S1", "S2", "S3", "S4")
        },
    }


def final_report(root: Path, steps: dict, started: float) -> dict:
    """The run's one report: what happened, at which commits, and what the stack ran."""
    delivery = root / "keep-delivery"
    request = smoke_state.read_object(root / REQUEST) or {}
    stages = smoke_state.read_json(delivery / ".local/ci/stages.json") or []
    report = smoke_state.read_object(delivery / ".local/smoke/latest.json")

    def ok(step: str) -> bool:
        return (steps.get(step) or {}).get("outcome") == "success"

    if report is None:
        if not ok("checkout"):
            report = stage_report(
                "checkout", "the commits were not checked out", started, "blocked"
            )
        elif not ok("python") or not ok("node"):
            report = stage_report("tools", "Python or Node.js was not set up", started, "blocked")
        elif not ok("install"):
            own = bool(request.get("dependencies_changed"))
            reason = "the install failed" + (" and this change edits dependencies" if own else "")
            report = stage_report("install", reason, started, "failed" if own else "blocked")
        else:
            stage = "smoke" if ok("start") else "start"
            report = stage_report(stage, "it ended without a report", started)
    elif report.get("result") == "blocked" and ok("start"):
        # smoke.py blocks on a stack that isn't ready. Here the stack had just started, so
        # something in it stopped working.
        report = {**report, "result": "failed", "failed_stage": "readiness"}
    python = [
        name for name in request.get("commits", {}) if (root / name / "pyproject.toml").exists()
    ]
    return {
        **report,
        "run_id": request.get("run_id") or report["run_id"],
        "remote": {
            "commits": request.get("commits", {}),
            "fingerprints": request.get("fingerprints", {}),
            "snapshots": request.get("snapshots", []),
            # keep-delivery is the environment's own project, so it has no package to check.
            "installed_from_checkout": {
                name: smoke.editable_source(delivery, name) == smoke_state.path_key(root / name)
                for name in python
                if name != "keep-delivery"
            },
            "stages": stages,
        },
    }


def write_report(report: dict, local: Path = LOCAL) -> Path:
    path = local / "smoke/latest.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    return path


# --------------------------------------------------------------------- the stack


def listener_ports() -> list[int]:
    """Every fixed port of the stack, from the constants that start and check it."""
    started = [port for _, *ports in (*APIS.values(), *WORKERS.values()) for port in ports]
    return sorted({*local_v2.FIXED_PORTS, *local_v2.PORTS.values(), *map(int, started)})


@dataclass
class Stack:
    python: Path = ROOT / ".venv/bin/python"

    def __post_init__(self) -> None:
        self.stage = "setup"
        self.processes: dict[str, subprocess.Popen] = {}

    # ---- commands

    def settings(self) -> dict[str, str]:
        """The processes' environment, without the log transport this stack doesn't run."""
        values = smoke_state.read_object(LOCAL / "identity/app-environment.json") or {}
        return {key: str(value) for key, value in values.items() if key != "KEEP_LOG_SHIP_URL"}

    def environment(self, *, worker: bool = False, extra: dict | None = None) -> dict[str, str]:
        env = {**os.environ, **self.settings()}
        if worker:
            env["KEEP_DATABASE_URL"] = env["KEEP_LOCAL_WORKER_DATABASE_URL"]
            env["KEEP_POOL_SIZE"] = "1"
        env.update(extra or {})
        return env

    def run(
        self,
        *args: str,
        env: dict | None = None,
        cwd: Path = ROOT,
        timeout: int = 300,
        tries: int = 1,
    ) -> None:
        log = LOCAL / "ci" / f"{self.stage}.log"
        log.parent.mkdir(parents=True, exist_ok=True)
        code: int | None = None
        for attempt in range(1, tries + 1):
            with open(log, "a", encoding="utf-8") as out:
                try:
                    code = subprocess.run(
                        args,
                        cwd=cwd,
                        env=env,
                        stdout=out,
                        stderr=subprocess.STDOUT,
                        stdin=subprocess.DEVNULL,
                        timeout=timeout,
                        check=False,
                    ).returncode
                except subprocess.TimeoutExpired:
                    code = None
            if code == 0:
                return
            if attempt < tries:
                time.sleep(10)
        shown = " ".join(Path(arg).name if arg.startswith("/") else arg for arg in args[:4])
        raise StageError(
            self.stage, f"{shown} " + ("timed out" if code is None else f"exited with {code}")
        )

    def helper(self, *args: str, **options) -> None:
        self.run(str(self.python), *args, **options)

    # ---- processes

    def spawn(
        self, role: str, args: list[str], *, env: dict, folder: str, cwd: Path = ROOT
    ) -> dict:
        state = LOCAL / folder
        state.mkdir(parents=True, exist_ok=True)
        with (
            open(state / f"{role}.out.log", "wb") as out,
            open(state / f"{role}.err.log", "wb") as err,
        ):
            process = subprocess.Popen(
                args,
                cwd=cwd,
                env=env,
                stdout=out,
                stderr=err,
                stdin=subprocess.DEVNULL,
                start_new_session=True,  # outlives this CI step
            )
        self.processes[role] = process
        return {
            "Role": role,
            "Id": process.pid,
            "StartTime": datetime.now(timezone.utc).isoformat(),
        }

    def check_alive(self) -> None:
        for role, process in self.processes.items():
            if process.poll() is not None:
                raise StageError(self.stage, f"{role} exited with {process.returncode}")

    def wait_http(self, url: str, expected: int, seconds: int) -> None:
        context = ssl.create_default_context()
        context.check_hostname = False  # the generated development certificate, loopback only
        context.verify_mode = ssl.CERT_NONE
        status = None
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            self.check_alive()
            try:
                with urllib.request.urlopen(url, timeout=30, context=context) as response:
                    status = response.status
            except urllib.error.HTTPError as error:
                status = error.code
            except (urllib.error.URLError, OSError):
                status = None
            if status == expected:
                return
            time.sleep(1)
        raise StageError(self.stage, f"{url} answered {status}, expected {expected}")

    def wait_port(self, port: int, seconds: int = 60) -> None:
        """``verify`` takes a refused connection for a required client certificate."""
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            self.check_alive()
            try:
                socket.create_connection(("127.0.0.1", port), timeout=3).close()
                return
            except OSError:
                time.sleep(1)
        raise StageError(self.stage, f"nothing listens on port {port}")

    @staticmethod
    def save(path: str, records: list[dict]) -> None:
        (LOCAL / path).write_text(json.dumps(records, indent=2) + "\n", encoding="utf-8")

    # ---- stages, in order

    def images(self) -> None:
        self.run(
            *COMPOSE,
            "pull",
            "--quiet",
            *SERVICES,
            "kong-db",
            "kong-migrations",
            timeout=900,
            tries=3,
        )

    def prepare(self) -> None:
        # These ports lie in the range the kernel takes outgoing connections' ports from. A
        # connection that got one would stop the listener that starts later (errno 98).
        ports = ",".join(map(str, listener_ports()))
        self.run("sudo", "sysctl", "-w", f"net.ipv4.ip_local_reserved_ports={ports}")
        for folder in ("runtime", "identity", "operators"):
            (LOCAL / folder).mkdir(parents=True, exist_ok=True)
        self.helper("scripts/local_identity.py", "prepare")
        self.helper("scripts/local_v2.py", "prepare")

    def containers(self) -> None:
        self.run(*COMPOSE, "up", "-d", *SERVICES, timeout=600)
        # The helpers expect healthy services. Without --no-deps, Compose would also wait for
        # kong-migrations, which has finished and never becomes healthy.
        self.run(*COMPOSE, "up", "-d", "--no-deps", "--wait", *SERVICES, timeout=600)

    def migrations(self) -> None:
        self.helper("scripts/local_identity.py", "database")
        self.helper("scripts/local_identity.py", "environment")

    def directory(self) -> None:
        env = self.environment()
        self.identity = [
            self.spawn(
                "Adapi",
                [
                    str(self.python),
                    "scripts/local_adapi.py",
                    "--host",
                    "127.0.0.1",
                    "--port",
                    ADAPI_PORT,
                    "--data",
                    str(LOCAL / "identity/adapi-directory.json"),
                    "--client-id-env",
                    "KEEP_ADAPI_CLIENT_ID",
                ],
                env=env,
                folder="identity",
            )
        ]
        self.helper("scripts/local_identity.py", "wait", env=env)
        self.helper("scripts/local_identity.py", "configure", env=env)
        self.helper(
            "-m",
            "keep.worker",
            "directory",
            "--once",
            env=self.environment(worker=True, extra={"KEEP_DIRECTORY_BOOTSTRAP_QUALIFIED": "true"}),
        )

    def kafka(self) -> None:
        env = self.environment(worker=True)
        self.helper("scripts/local_runtime.py", "probe", env=env)
        # A new broker can still be loading its group coordinator: one documented retry.
        self.helper(
            "-m",
            "keep.kafka_cutover",
            "--ingress-and-legacy-workers-stopped",
            "--local-config",
            ".local/runtime/kafka-protocol.json",
            env=env,
            tries=2,
        )
        self.helper("scripts/local_runtime.py", "require-kafka-cutover", env=env)

    def search(self) -> None:
        env = self.environment(worker=True)
        self.helper("scripts/local_runtime.py", "migrate-search", env=env, timeout=660)
        self.helper(
            "-m",
            "keep.search.local_bootstrap",
            "--evidence",
            "qualification/pytest-local-runtime-es.xml",
            env=env,
        )

    def gateway(self) -> None:
        self.helper("scripts/local_v2.py", "configure")
        # Again, now with the admission setting and the operator binding, before the API
        # starts: an API started without the Grafana token answers 503 to operator setup.
        self.helper("scripts/local_identity.py", "environment")

    def services(self) -> None:
        for role, (factory, port, metrics) in APIS.items():
            self.identity.append(
                self.spawn(
                    role,
                    [
                        str(self.python),
                        "-m",
                        "uvicorn",
                        factory,
                        "--factory",
                        "--host",
                        "127.0.0.1",
                        "--port",
                        port,
                        "--no-access-log",
                    ],
                    env=self.environment(extra={"KEEP_METRICS_PORT": metrics}),
                    folder="identity",
                )
            )
        tls = LOCAL / "identity/tls"
        self.identity.append(
            self.spawn(
                "Frontend",
                [
                    shutil.which("node") or "node",
                    "node_modules/next/dist/bin/next",
                    "dev",
                    "--hostname",
                    "127.0.0.1",
                    "--port",
                    UI_PORT,
                    "--experimental-https",
                    "--experimental-https-cert",
                    str(tls / "localhost.pem"),
                    "--experimental-https-key",
                    str(tls / "localhost-key.pem"),
                ],
                env=self.environment(),
                folder="identity",
                cwd=FRONTEND,
            )
        )
        self.save("identity/processes.json", self.identity)
        for _, port, _ in APIS.values():
            self.wait_http(f"http://127.0.0.1:{port}/livez", 200, 120)
        self.wait_http(f"https://localhost:{UI_PORT}/auth/session", 401, 180)

    def workers(self) -> None:
        records = []
        for role, (module, metrics) in WORKERS.items():
            env = self.environment(
                worker=True,
                extra={
                    "KEEP_WORKER_HEALTH_PATH": str(LOCAL / f"runtime/{role}.health.json"),
                    "KEEP_METRICS_PORT": metrics,
                },
            )
            if role == "assistant_review":  # its own login and pool, as in local-runtime.ps1
                env["KEEP_DATABASE_URL"] = env["KEEP_LOCAL_ASSISTANT_REVIEW_DATABASE_URL"]
                env["KEEP_POOL_SIZE"] = "2"
            record = self.spawn(role, [str(self.python), "-m", module], env=env, folder="runtime")
            records.append({**record, "WorkerId": record["Id"]})
        self.save("runtime/workers.json", records)
        self.helper("scripts/local_runtime.py", "wait-workers", env=self.environment(worker=True))
        self.check_alive()

    def tenant(self) -> None:
        """S1's spec creates Local Demo and its grants, which the sender setup needs."""
        for page in ("sign-in", ""):  # compiles the first pages before a test times them
            self.warm(page)
        self.run(
            shutil.which("node") or "node",
            "node_modules/@playwright/test/cli.js",
            "test",
            "--config",
            "playwright.local-identity.config.ts",
            "--reporter=list",
            env={
                **os.environ,
                "KEEP_LOCAL_IDENTITY_TEST": "1",
                "KEEP_LOCAL_IDENTITY_PYTHON": str(self.python),
                "KEEP_LOCAL_DELIVERY_DIR": str(ROOT),
                "NO_COLOR": "1",
            },
            cwd=FRONTEND,
            timeout=420,
        )

    def warm(self, page: str) -> None:
        context = ssl.create_default_context()
        context.check_hostname = False
        context.verify_mode = ssl.CERT_NONE
        try:
            urllib.request.urlopen(
                f"https://localhost:{UI_PORT}/{page}", timeout=120, context=context
            ).read()
        except (urllib.error.URLError, OSError):
            pass  # the tests report a page that doesn't work

    def sender(self) -> None:
        records = [
            self.spawn(
                role,
                [str(self.python), "scripts/local_v2.py", role],
                # Kong reaches the private listener from its container. It still requires
                # Kong's client certificate, and this machine has no inbound network.
                env={**os.environ, "KEEP_LOCAL_PRIVATE_BIND_HOST": "0.0.0.0"},
                folder="operators",
            )
            for role in ("private", "proof")
        ]
        self.save("operators/processes.json", records)
        self.wait_port(PRIVATE_PORT)
        self.wait_port(PROOF_PORT)
        self.helper("scripts/local_v2.py", "setup-operator")
        self.helper("scripts/local_v2_verify.py", "verify")

    STAGES = (
        "prepare",
        "images",
        "containers",
        "migrations",
        "directory",
        "kafka",
        "search",
        "gateway",
        "services",
        "workers",
        "tenant",
        "sender",
    )

    def perform(self, stages: tuple[str, ...], local: Path = LOCAL) -> None:
        done: list[dict] = []
        for stage in stages:
            self.stage = stage
            started = time.monotonic()
            print(f"{stage} ...", flush=True)
            try:
                getattr(self, stage)()
            except StageError:
                raise
            except Exception as error:  # noqa: BLE001 - every failure names its stage
                raise StageError(stage, f"{type(error).__name__}: {error}") from error
            seconds = round(time.monotonic() - started)
            print(f"{stage} done in {seconds} s", flush=True)
            done.append({"stage": stage, "seconds": seconds})
            (local / "ci").mkdir(parents=True, exist_ok=True)
            (local / "ci/stages.json").write_text(json.dumps(done), encoding="utf-8")


def show_failure(stage: str) -> None:
    """The failed stage's output and every process's last lines, without credentials."""
    secrets = secrets_in(LOCAL)
    logs = [LOCAL / "ci" / f"{stage}.log"]
    for folder in ("identity", "runtime", "operators"):
        logs += sorted((LOCAL / folder).glob("*.log"))
    for log in logs:
        text = redact(tail(log), secrets).strip().splitlines()
        if text:
            print(f"--- {log.relative_to(LOCAL)}")
            print("\n".join(text[-60:]))
    result = subprocess.run(
        [*COMPOSE, "ps", "-a"], cwd=ROOT, capture_output=True, text=True, check=False
    )
    print("--- containers")
    print(redact(result.stdout, secrets), flush=True)


# --------------------------------------------------------------------- results


def publishable(local: Path) -> list[Path]:
    """The only files that may leave the machine. Anything else under .local may hold keys."""
    files = []
    for run in sorted((local / "verification").glob("*")):
        files += sorted(run.glob("*.log")) + sorted(run.glob("*-playwright.json"))
        files += sorted(run.glob("*-artifacts/**/*.png"))
    files += sorted((local / "ci").glob("*.log"))
    for folder in ("identity", "runtime", "operators"):
        files += sorted((local / folder).glob("*.log"))
    files += [local / "runtime/alerts.png", local / "runtime/alert-detail.png"]
    return [path for path in files if path.is_file()]


def collect(output: Path, local: Path = LOCAL) -> int:
    secrets = secrets_in(local)
    count = 0
    for path in publishable(local):
        target = output / path.relative_to(local)
        target.parent.mkdir(parents=True, exist_ok=True)
        if path.suffix == ".png":
            shutil.copyfile(path, target)
        elif path.suffix == ".json":
            text = path.read_text(encoding="utf-8", errors="replace")
            target.write_text(redact(text, secrets), encoding="utf-8")
        else:
            target.write_text(redact(tail(path), secrets), encoding="utf-8")
        count += 1
    return count


# --------------------------------------------------------------------- CLI


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    sub = parser.add_subparsers(dest="action", required=True)
    clone = sub.add_parser("checkout", help="check out the requested commits")
    clone.add_argument("--root", type=Path, required=True)
    sub.add_parser("start", help="start the stack from empty")
    copy = sub.add_parser("collect", help="write the final report and publishable logs")
    copy.add_argument("--root", type=Path, required=True)
    copy.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    if args.action == "checkout":
        try:
            request = checkout(args.root.resolve())
        except (ValueError, RuntimeError) as error:
            print(f"Refused: {error}", file=sys.stderr)
            return 2
        for name, commit in request["commits"].items():
            print(name, commit, "(under test)" if name in request["snapshots"] else "")
        return 0
    if args.action == "collect":
        root = args.root.resolve()
        local = root / "keep-delivery/.local"
        args.output.mkdir(parents=True, exist_ok=True)
        steps = json.loads(os.environ.get("SMOKE_STEPS") or "{}")
        report = final_report(root, steps, time.time())
        text = redact(json.dumps(report, indent=2), secrets_in(local))
        (args.output / "report.json").write_text(text, encoding="utf-8")
        print(f"{report['result']}; {collect(args.output, local)} files collected")
        return 0
    if os.environ.get("CI") != "true" or os.name == "nt":
        print(
            "ci_stack.py starts a throwaway stack and runs only on a Linux CI machine; "
            "use scripts/local-runtime.ps1 here.",
            file=sys.stderr,
        )
        return 2
    if (LOCAL / "identity/credentials.json").exists():
        print(
            "This machine already has a local stack; ci_stack.py only starts from empty.",
            file=sys.stderr,
        )
        return 2
    started = time.time()
    stack = Stack()
    try:
        stack.perform(Stack.STAGES)
    except StageError as error:
        print(f"FAILED {error}", flush=True)
        show_failure(error.stage)
        write_report(stage_report(error.stage, error.reason, started))
        return 1
    print("The stack is ready for scripts/smoke.py.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
