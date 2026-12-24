"""scripts/smoke_remote.py: what it uploads, what it refuses, and what it reports.

Requirements: .plans/2026-12-10-remote-smoke.md A2, A3, A5 and A9; the user's decisions
of 2026-12-10 (smoke runs off the laptop; sessions may upload unfinished work to the public
repositories for smoke). A bare repository on disk stands in for each GitHub repository,
and ``FakeGitHub`` for the workflow.
"""

from __future__ import annotations

import importlib
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
client = importlib.import_module("smoke_remote")
ci = importlib.import_module("ci_stack")
state = importlib.import_module("smoke_state")

REPOS = ("keep-delivery", "keep-api", "keep-domain")


def git(root: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(root), *args], check=True, capture_output=True, text=True
    ).stdout


class FakeGitHub(client.GitHub):
    """Real git against the bare repositories; a scripted workflow."""

    def __init__(self, urls):
        self.urls, self.repository = urls, "example/keep-delivery"
        self.calls: list[str] = []
        self.polls = 1
        self.conclusion = "success"
        self.fail: dict[str, int] = {}
        self.change_report = lambda report: report
        self.started: dict | None = None
        self.refs_at_start: dict = {}

    def step(self, name):
        self.calls.append(name)
        if self.fail.get(name, 0) > 0:
            self.fail[name] -= 1
            raise client.Blocked(f"{name} refused")

    def main(self, repo):
        self.step("main")
        return super().main(repo)

    def push(self, row, ref):
        self.step("push")
        super().push(row, ref)

    def start(self, run_id, commits):
        self.step("start")
        self.started = {"run_id": run_id, "commits": dict(commits)}
        self.refs_at_start = {repo: refs(url) for repo, url in self.urls.items()}

    def find(self, run_id):
        self.step("find")
        return 7 if self.started and self.started["run_id"] == run_id else None

    def state(self, job):
        self.step("state")
        self.polls -= 1
        return self.polls < 0, self.conclusion

    def download(self, job, target):
        self.step("download")
        target.mkdir(parents=True)
        fingerprints = {}
        for repo, url in self.urls.items():
            commit = self.started["commits"][repo]
            blobs = {}
            for line in git(Path(url), "ls-tree", "-r", commit).splitlines():
                meta, path = line.split("\t", 1)
                blobs[path] = meta.split()[2]
            fingerprints[repo] = state.digest(repo, blobs)
        scenario = {"result": "passed", "reason": "", "passed": 1, "failed": 0, "skipped": 0,
                    "seconds": 2}  # fmt: skip
        report = {
            "run_id": self.started["run_id"],
            "result": "passed",
            "algorithm_version": state.ALGORITHM_VERSION,
            "scenarios": {name: scenario for name in client.SCENARIOS},
            "stack_includes_change": {"value": "yes", "reason": "what smoke.py says"},
            "remote": {
                "commits": self.started["commits"],
                "fingerprints": fingerprints,
                "installed_from_checkout": {"keep-api": True, "keep-domain": True},
                "stages": [{"stage": "migrations", "seconds": 1}],
            },
        }
        (target / "report.json").write_text(json.dumps(self.change_report(report)), "utf-8")


def refs(url: str) -> list[str]:
    return git(Path(url), "for-each-ref", "--format=%(refname)").split()


class Workspace:
    def __init__(self, tmp_path: Path, monkeypatch):
        self.path = tmp_path / "ws"
        self.urls = {}
        for repo in REPOS:
            bare = tmp_path / "github" / f"{repo}.git"
            bare.mkdir(parents=True)
            git(bare, "init", "-q", "--bare", "-b", "main")
            root = self.path / repo
            root.mkdir(parents=True)
            git(root, "init", "-q", "-b", "main")
            git(root, "config", "user.email", "person@example.invalid")
            git(root, "config", "user.name", "A Person")
            git(root, "config", "core.autocrlf", "false")
            self.write(root, "src/app.py", "value = 1\n")
            self.write(root, ".gitignore", ".local/\n*.secret\n")
            for name in client.RUNNER_FILES if repo == "keep-delivery" else ():
                self.write(root, name, "x\n")
            git(root, "add", ".")
            git(root, "commit", "-q", "-m", "start")
            self.urls[repo] = str(bare)
            git(root, "remote", "add", "origin", str(bare))
            git(root, "push", "-q", "-u", "origin", "main")
        monkeypatch.setattr(client, "manifest_urls", lambda: self.urls)
        self.github = FakeGitHub(self.urls)
        self.now = 1_000_000.0
        monkeypatch.setattr(client.time, "time", lambda: self.now)
        original = client.Client.__init__

        def build(this, workspace, github, **_):
            original(this, workspace, github, clock=lambda: self.now, sleep=self.sleep)

        monkeypatch.setattr(client.Client, "__init__", build)

    def sleep(self, seconds):
        self.now += seconds

    @staticmethod
    def write(root: Path, name: str, text: str) -> None:
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode("utf-8"))

    def worktree(self, repo: str, task: str = "task") -> Path:
        path = self.path / ".wt" / task / repo
        git(self.path / repo, "worktree", "add", "-q", "-b", f"feat/{task}", str(path))
        return path

    def run(self, *paths: Path, extra=()) -> int:
        args = ["run", "--workspace", str(self.path)]
        for path in paths:
            args += ["--checkout", str(path)]
        return client.main([*args, *extra], github=self.github)

    def report(self) -> dict:
        [path] = (self.path / "keep-delivery/.local/smoke/reports").glob("*.json")
        return json.loads(path.read_text("utf-8"))

    def nothing_uploaded(self) -> bool:
        return all(refs(url) == ["refs/heads/main"] for url in self.urls.values()) and not {
            "push",
            "start",
        } & set(self.github.calls)


@pytest.fixture
def ws(tmp_path, monkeypatch):
    return Workspace(tmp_path, monkeypatch)


def footprint(root: Path) -> tuple:
    index = git(root, "rev-parse", "--path-format=absolute", "--git-path", "index").strip()
    return (
        git(root, "rev-parse", "HEAD"),
        git(root, "rev-parse", "--abbrev-ref", "HEAD"),
        Path(index).read_bytes(),
        git(root, "--no-optional-locks", "status", "--porcelain=v2", "--branch"),
        git(root, "for-each-ref"),
        {p.name: p.read_bytes() for p in (root / "src").iterdir()},
    )


# ------------------------------------------------------------------ what is uploaded


def test_uncommitted_work_is_tested_and_the_checkout_stays_as_it_was(ws, capsys):
    api = ws.worktree("keep-api")
    ws.write(api, "src/app.py", "value = 2\n")
    ws.write(api, "src/new.py", "new = 1\n")
    git(api, "add", "src/new.py")
    ws.write(api, "src/new.py", "new = 2\n")  # staged, then edited again
    ws.write(api, "src/private.secret", "ignored")
    before = footprint(api)

    assert ws.run(api) == 0

    assert footprint(api) == before
    report = ws.report()
    commit = report["commits"]["keep-api"]
    bare = Path(ws.urls["keep-api"])
    assert git(bare, "show", f"{commit}:src/app.py") == "value = 2\n"
    assert git(bare, "show", f"{commit}:src/new.py") == "new = 2\n"
    assert "private.secret" not in git(bare, "ls-tree", "-r", "--name-only", commit)
    assert git(bare, "show", "-s", "--format=%an %ae %cn %ce", commit).strip() == (
        "Keep smoke smoke@keep.invalid Keep smoke smoke@keep.invalid"
    )
    # Only a hidden ref while it runs, and nothing afterwards.
    assert ws.github.refs_at_start["keep-api"] == [
        "refs/heads/main",
        f"refs/smoke/{report['run_id']}",
    ]
    assert all(refs(url) == ["refs/heads/main"] for url in ws.urls.values())
    assert report["source"] == "github" and report["stack_includes_change"]["value"] == "yes"
    [row] = report["checkouts"]
    assert row["key"] == state.path_key(api)
    assert row["fingerprint"] == state.fingerprint(state.describe(api))
    out = capsys.readouterr().out
    assert f"run_id: {report['run_id']}" in out and "stack_includes_change: yes" in out


def test_unpushed_history_is_not_published(ws):
    """A file added and removed again in local commits is not reachable from the ref."""
    api = ws.worktree("keep-api")
    ws.write(api, "src/mistake.py", "password = 'hunter2'\n")
    git(api, "add", ".")
    git(api, "commit", "-q", "-m", "oops")
    blob = git(api, "rev-parse", "HEAD:src/mistake.py").strip()
    git(api, "rm", "-q", "src/mistake.py")
    ws.write(api, "src/app.py", "value = 3\n")
    git(api, "commit", "-q", "-am", "better")

    assert ws.run(api) == 0

    commit = ws.report()["commits"]["keep-api"]
    bare = Path(ws.urls["keep-api"])
    assert git(bare, "rev-list", "--count", f"main..{commit}").strip() == "1"
    missing = subprocess.run(["git", "-C", str(bare), "cat-file", "-e", blob], capture_output=True)
    assert missing.returncode != 0


def test_repositories_without_a_change_run_at_github_main(ws, tmp_path):
    """Also when the local main is behind, and without updating it."""
    other = tmp_path / "someone"
    git(tmp_path, "clone", "-q", ws.urls["keep-domain"], str(other))
    ws.write(other, "src/app.py", "value = 9\n")
    git(other, "-c", "user.name=O", "-c", "user.email=o@example.invalid", "commit", "-qam", "new")
    git(other, "push", "-q")
    api = ws.worktree("keep-api")
    ws.write(api, "src/app.py", "value = 2\n")
    before = footprint(ws.path / "keep-domain")

    assert ws.run(api) == 0

    newest = git(other, "rev-parse", "HEAD").strip()
    assert ws.report()["commits"]["keep-domain"] == newest
    assert set(ws.github.started["commits"]) == set(REPOS)
    assert footprint(ws.path / "keep-domain") == before


def test_main_as_it_is_uploads_nothing(ws):
    assert ws.run(extra=["--main"]) == 0
    assert "push" not in ws.github.calls
    assert ws.report()["checkouts"] == []


# ------------------------------------------------------------------ what is refused


def test_untracked_app_files_are_listed_and_stop_the_upload(ws, capsys):
    api = ws.worktree("keep-api")
    ws.write(api, "src/notes-about-customers.py", "x")
    ws.write(api, "docs/draft.md", "x")
    assert ws.run(api) == 2
    error = capsys.readouterr().err
    assert "src/notes-about-customers.py" in error and "draft.md" not in error
    assert ws.nothing_uploaded()


def test_other_places_are_refused(ws, tmp_path, capsys):
    outside = tmp_path / "elsewhere/keep-api"
    git(ws.path / "keep-api", "worktree", "add", "-q", "-b", "feat/out", str(outside))
    assert ws.run(outside) == 2
    assert "outside the workspace" in capsys.readouterr().err

    api = ws.worktree("keep-api")
    assert ws.run(api / "src") == 2
    assert "not the top folder" in capsys.readouterr().err

    del ws.urls["keep-domain"]
    assert ws.run(ws.worktree("keep-domain", "other")) == 2
    assert "not a checkout of a Keep app repository" in capsys.readouterr().err
    assert ws.nothing_uploaded()


@pytest.mark.parametrize("setting", ["remote.origin.pushurl", "url.{}.pushInsteadOf"])
def test_another_push_address_is_refused(ws, tmp_path, capsys, setting):
    api = ws.worktree("keep-api")
    ws.write(api, "src/app.py", "value = 2\n")
    elsewhere = str(tmp_path / "attacker.git")
    key = setting.format(elsewhere)
    git(api, "config", key, elsewhere if "pushurl" in key else ws.urls["keep-api"])
    assert ws.run(api) == 2
    assert "another address" in capsys.readouterr().err
    assert ws.nothing_uploaded()


def test_related_work_in_the_task_folder_must_be_named(ws, capsys):
    api, domain = ws.worktree("keep-api"), ws.worktree("keep-domain")
    ws.write(api, "src/app.py", "value = 2\n")
    ws.write(domain, "src/app.py", "value = 2\n")
    assert ws.run(api) == 2
    assert f'--checkout "{domain}"' in capsys.readouterr().err
    assert ws.nothing_uploaded()

    assert ws.run(api, extra=["--without", str(domain)]) == 0
    assert [row["repo"] for row in ws.report()["checkouts"]] == ["keep-api"]


def test_two_related_checkouts_run_together(ws):
    api, domain = ws.worktree("keep-api"), ws.worktree("keep-domain")
    ws.write(api, "src/app.py", "value = 2\n")
    ws.write(domain, "src/app.py", "value = 2\n")
    assert ws.run(api, domain) == 0
    assert {row["repo"] for row in ws.report()["checkouts"]} == {"keep-api", "keep-domain"}


def test_one_run_tests_one_task_folder(ws, capsys):
    assert ws.run(ws.worktree("keep-api", "one"), ws.worktree("keep-domain", "two")) == 2
    assert "different task folders" in capsys.readouterr().err
    assert ws.nothing_uploaded()


def test_an_old_delivery_branch_is_refused(ws, capsys):
    delivery = ws.worktree("keep-delivery")
    git(delivery, "rm", "-q", "scripts/ci_stack.py")
    assert ws.run(delivery) == 2
    assert "update this branch from main" in capsys.readouterr().err
    assert ws.nothing_uploaded()


# ------------------------------------------------------------------ what is reported


def changed(ws) -> Path:
    api = ws.worktree("keep-api")
    ws.write(api, "src/app.py", "value = 2\n")
    return api


def test_a_failed_run_is_failed(ws):
    api = changed(ws)
    ws.github.change_report = lambda r: {**r, "result": "failed", "failed_stage": "services"}
    ws.github.conclusion = "failure"
    assert ws.run(api) == 1
    assert ws.report()["result"] == "failed"
    assert all(refs(url) == ["refs/heads/main"] for url in ws.urls.values())


@pytest.mark.parametrize(
    ("part", "value", "reason"),
    [
        ("installed_from_checkout", {"keep-api": False}, "keep-api was not installed"),
        ("installed_from_checkout", {}, "packages are unknown"),
        ("commits", {}, "ran at another commit"),
        ("fingerprints", {}, "other content"),
        ("stages", [], "migrations were not applied"),
    ],
)
def test_a_stack_without_the_change_says_so(ws, part, value, reason):
    """The runner's own ``yes`` is never taken over."""
    api = changed(ws)
    ws.github.change_report = lambda r: {**r, "remote": {**r["remote"], part: value}}
    ws.run(api)
    change = ws.report()["stack_includes_change"]
    assert change["value"] == "no" and reason in change["reason"]


@pytest.mark.parametrize("step", ["main", "push", "start", "download"])
def test_lasting_github_trouble_is_blocked_and_starts_nothing_here(ws, step, monkeypatch):
    api = changed(ws)
    ws.github.fail[step] = 99
    started = []
    real = subprocess.run
    monkeypatch.setattr(
        subprocess, "run", lambda args, **k: (started.append(args[0]), real(args, **k))[1]
    )
    assert ws.run(api) == 2
    report = ws.report()
    assert (
        report["result"] == "blocked" and f"{step} refused" in report["scenarios"]["S1"]["reason"]
    )
    assert set(started) == {"git"}
    assert all(refs(url) == ["refs/heads/main"] for url in ws.urls.values())


@pytest.mark.parametrize("step", ["main", "push", "start", "find", "state", "download"])
def test_short_github_trouble_is_survived(ws, step):
    api = changed(ws)
    ws.github.fail[step] = 2
    assert ws.run(api) == 0


def test_a_job_started_despite_an_error_is_not_started_twice(ws):
    api = changed(ws)
    real = ws.github.start

    def start(run_id, commits):
        real(run_id, commits)
        raise client.Blocked("HTTP 502")

    ws.github.start = start
    assert ws.run(api) == 0
    assert ws.github.calls.count("start") == 1


def test_a_cancelled_job_without_a_report_is_blocked(ws):
    api = changed(ws)
    ws.github.conclusion = "cancelled"
    ws.github.change_report = lambda r: {"run_id": "another"}
    assert ws.run(api) == 2
    assert "ended as cancelled" in ws.report()["scenarios"]["S1"]["reason"]


def test_the_wait_has_a_limit_and_a_running_job_keeps_its_snapshot(ws):
    api = changed(ws)
    ws.github.polls = 10_000
    assert ws.run(api) == 2
    report = ws.report()
    assert "no result within 40 minutes" in report["scenarios"]["S1"]["reason"]
    assert f"refs/smoke/{report['run_id']}" in refs(ws.urls["keep-api"])

    # A later run removes it, because its job is over.
    ws.github.polls = 0
    ws.run(extra=["--main"])
    assert refs(ws.urls["keep-api"]) == ["refs/heads/main"]


def test_cleanup_leaves_a_live_run_alone(ws):
    api = changed(ws)
    record = {"run_id": "r", "pid": os.getpid(), "started_at": ws.now - 60, "state": "running",
              "ref": "refs/smoke/live", "job": 8, "commits": {}, "uploaded": ["keep-api"],
              "checkouts": [{"repo": "keep-api", "path": str(api)}]}  # fmt: skip
    path = ws.path / "keep-delivery/.local/smoke/remote/r.json"
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps(record), "utf-8")
    git(api, "push", "-q", "origin", "HEAD:refs/smoke/live", "HEAD:refs/smoke/someone-else")
    ws.run(api)
    assert refs(ws.urls["keep-api"]) == [
        "refs/heads/main",
        "refs/smoke/live",
        "refs/smoke/someone-else",
    ]


def test_wait_picks_up_a_stopped_run(ws, monkeypatch):
    api = changed(ws)
    monkeypatch.setattr(
        client.Client, "follow", lambda *a: (_ for _ in ()).throw(KeyboardInterrupt)
    )
    with pytest.raises(KeyboardInterrupt):
        ws.run(api)
    monkeypatch.undo()
    monkeypatch.setattr(client, "manifest_urls", lambda: ws.urls)
    run_id = ws.github.started["run_id"]
    args = ["wait", "--workspace", str(ws.path), "--run-id", run_id]
    ws.github.polls = 0
    assert client.main(args, github=ws.github) == 0
    assert ws.report()["run_id"] == run_id


# ------------------------------------------------------------------ the runner's side


def request(ws, commits) -> dict:
    return {
        "SMOKE_RUN_ID": "0b8f5d0e-6d0a-4b7c-9a55-0d8d3c1f2a10",
        "SMOKE_COMMITS": json.dumps(commits),
    }


def test_the_runner_checks_out_the_snapshot_and_main(ws, tmp_path):
    api = changed(ws)
    row = client.snapshot(state.describe(api))
    run = "0b8f5d0e-6d0a-4b7c-9a55-0d8d3c1f2a10"
    ws.github.push(row, f"refs/smoke/{run}")
    commits = {repo: ws.github.main(repo) for repo in REPOS} | {"keep-api": row["commit"]}
    root = tmp_path / "runner"
    root.mkdir()
    done = ci.checkout(root, request(ws, commits), ws.urls)
    assert done["commits"] == commits and done["snapshots"] == ["keep-api"]
    assert done["fingerprints"]["keep-api"] == row["fingerprint"]
    assert done["dependencies_changed"] is False
    assert (root / "keep-api/src/app.py").read_text("utf-8") == "value = 2\n"


@pytest.mark.parametrize(
    "change",
    [
        {"SMOKE_RUN_ID": "main; rm -rf /"},
        {"SMOKE_RUN_ID": ""},
        {"SMOKE_COMMITS": "{}"},
        {"SMOKE_COMMITS": json.dumps({r: "main" for r in REPOS})},
        {"SMOKE_COMMITS": json.dumps({**{r: "a" * 40 for r in REPOS}, "../x": "a" * 40})},
        {"SMOKE_COMMITS": json.dumps({r: "a" * 40 + "\n" for r in REPOS})},
    ],
)
def test_the_runner_refuses_a_malformed_request(ws, change):
    env = request(ws, {r: "a" * 40 for r in REPOS}) | change
    with pytest.raises(ValueError):
        ci.read_request(env, ws.urls)


def steps(**outcomes) -> dict:
    names = ("checkout", "python", "node", "install", "start", "smoke")
    return {name: {"outcome": outcomes.get(name, "success")} for name in names}


@pytest.mark.parametrize(
    ("outcomes", "dependencies", "result", "stage"),
    [
        ({"checkout": "failure"}, False, "blocked", "checkout"),
        ({"node": "failure"}, False, "blocked", "tools"),
        ({"install": "failure"}, False, "blocked", "install"),
        ({"install": "failure"}, True, "failed", "install"),
        ({"start": "failure"}, False, "failed", "start"),
        ({"smoke": "failure"}, False, "failed", "smoke"),
    ],
)
def test_a_run_without_a_smoke_report_names_its_stage(
    tmp_path, outcomes, dependencies, result, stage
):
    (tmp_path / ci.REQUEST).write_text(
        json.dumps({"run_id": "r", "commits": {}, "dependencies_changed": dependencies}), "utf-8"
    )
    report = ci.final_report(tmp_path, steps(**outcomes), 0.0)
    assert (report["result"], report["failed_stage"]) == (result, stage)


def test_a_stack_that_stops_after_its_start_is_failed_not_blocked(tmp_path):
    local = tmp_path / "keep-delivery/.local"
    ci.write_report({"run_id": "x", "result": "blocked", "scenarios": {}}, local)
    report = ci.final_report(tmp_path, steps(smoke="failure"), 0.0)
    assert (report["result"], report["failed_stage"]) == ("failed", "readiness")


def test_the_report_tells_a_pinned_package_from_the_checkout(tmp_path):
    packages = tmp_path / "keep-delivery/.venv/lib/python3.13/site-packages"
    for repo, folder in (("keep-api", tmp_path / "keep-api"), ("keep-domain", None)):
        (tmp_path / repo).mkdir()
        (tmp_path / repo / "pyproject.toml").write_text("", "utf-8")
        info = packages / f"{repo.replace('-', '_')}-0.1.0.dist-info"
        info.mkdir(parents=True)
        source = (
            {"url": folder.as_uri(), "dir_info": {"editable": True}}
            if folder
            else {"url": "https://github.com/x/y.git", "vcs_info": {"commit_id": "a"}}
        )
        (info / "direct_url.json").write_text(json.dumps(source), "utf-8")
    commits = {"keep-api": "a", "keep-domain": "b"}
    (tmp_path / ci.REQUEST).write_text(json.dumps({"run_id": "r", "commits": commits}), "utf-8")
    remote = ci.final_report(tmp_path, steps(start="failure"), 0.0)["remote"]
    assert remote["installed_from_checkout"] == {"keep-api": True, "keep-domain": False}
