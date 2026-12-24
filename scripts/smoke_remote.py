"""Run the smoke baseline S1-S4 on GitHub Actions for work that isn't merged yet.

    python scripts/smoke_remote.py run --workspace W --checkout .wt/task/keep-api [...]
    python scripts/smoke_remote.py run --workspace W --main       GitHub main as it is
    python scripts/smoke_remote.py wait --workspace W --run-id ID  pick up a stopped run

Nothing runs on this computer except git and gh. ``run`` makes a *snapshot* of each named
checkout: one commit of its tracked content, uncommitted edits included, whose only parent
is the merge base with ``origin/main``. It pushes the snapshot to ``refs/smoke/<run_id>`` of
that repository, starts ``.github/workflows/smoke.yml`` with the exact commit of every
repository (GitHub ``main`` for the others), waits, stores the report and deletes the ref.
The checkout's branch, HEAD, index and files stay as they are.

The repositories are public, so a snapshot is public too, and GitHub can still serve the
commit after the ref is gone. ``run`` therefore uploads nothing and exits 2 for:

* an untracked app file, which might not be meant for anyone: ``git add`` or ignore it;
* a checkout outside the workspace, a repository that isn't in ``workspace/manifest.json``,
  or a push address that differs from the manifest;
* checkouts from different task folders, or a task folder with other unmerged work that is
  named by neither ``--checkout`` nor ``--without``;
* a keep-delivery branch from before this command: update it from main first.

Exit status: 0 passed, 1 failed or partial, 2 blocked or refused. Trouble with GitHub is
``blocked``; it never starts a local run. The report is
``<workspace>/keep-delivery/.local/smoke/reports/<run_id>.json`` with ``source: github``, and
the logs are beside it in ``.local/smoke/remote/<run_id>/``.

Standard library only.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parent))
import smoke_state  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = "smoke.yml"
POLL_SECONDS = 15
SCENARIOS = ("S1", "S2", "S3", "S4")
AUTHOR = {
    "GIT_AUTHOR_NAME": "Keep smoke",
    "GIT_AUTHOR_EMAIL": "smoke@keep.invalid",
    "GIT_COMMITTER_NAME": "Keep smoke",
    "GIT_COMMITTER_EMAIL": "smoke@keep.invalid",
}
RUN_ID = re.compile(r"[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}")
# A keep-delivery without these can't start the stack on the runner.
RUNNER_FILES = ("scripts/ci_stack.py", "deploy/local/compose.ci.yaml")

git = smoke_state.git


class Refused(Exception):
    """The request breaks an upload rule; nothing was uploaded."""


class Blocked(Exception):
    """GitHub or the network stopped the run."""


# --------------------------------------------------------------------- what to upload


def manifest_urls(root: Path = ROOT) -> dict[str, str]:
    manifest = json.loads((root / "workspace/manifest.json").read_text(encoding="utf-8"))
    return {name: entry["url"] for name, entry in manifest["repositories"].items()}


def select(
    workspace: Path, paths: list[Path], without: list[Path], urls: dict[str, str]
) -> list[smoke_state.Checkout]:
    """The app checkouts to test, after every check that needs no upload."""
    chosen: dict[str, smoke_state.Checkout] = {}
    for path in paths:
        root = smoke_state.checkout_root(path)
        if root is None or smoke_state.path_key(root) != smoke_state.path_key(path):
            raise Refused(f"{path} is not the top folder of a git checkout")
        if not smoke_state.inside(root, workspace):
            raise Refused(f"{path} is outside the workspace {workspace}")
        checkout = smoke_state.describe(root)
        if checkout is None or checkout.repo not in urls:
            raise Refused(f"{path} is not a checkout of a Keep app repository")
        pushes = git(root, "remote", "get-url", "--push", "--all", "origin").split()
        if pushes != [urls[checkout.repo]]:
            raise Refused(f"{path} pushes to another address than workspace/manifest.json names")
        chosen[checkout.key] = checkout
    repos = [c.repo for c in chosen.values()]
    if len(set(repos)) != len(repos):
        raise Refused("two checkouts of the same repository; one run tests one of them")
    folders = {smoke_state.path_key(c.path.parent) for c in chosen.values()}
    if len(folders) > 1:
        raise Refused("the checkouts belong to different task folders; use one run per folder")
    left_out = {smoke_state.path_key(path) for path in without}
    for checkout in chosen.values():
        for other in smoke_state.workspace_children(checkout.path.parent):
            if other.key in chosen or other.key in left_out:
                continue
            if smoke_state.work_in_progress(other)["active"]:
                raise Refused(
                    f"{other.path} also has unmerged work. Test it in the same run with "
                    f'--checkout "{other.path}", or leave it out with --without "{other.path}"'
                )
        break  # they share one folder
    for checkout in chosen.values():
        untracked = [
            path
            for path in git(
                checkout.path, "ls-files", "--others", "--exclude-standard", "-z"
            ).split("\0")
            if path and smoke_state.is_app_path(checkout.repo, path)
        ]
        if untracked:
            raise Refused(
                f"{checkout.path} has untracked files, which would become public. "
                "Run git add for the ones that belong to the change and ignore or remove the "
                "others:\n  " + "\n  ".join(untracked[:20])
            )
    return list(chosen.values())


def tree_fingerprint(root: Path, repo: str, commit: str) -> str:
    """``smoke_state.fingerprint`` of a commit, from its tree."""
    scratch = tempfile.mkdtemp(prefix="keep-smoke-")
    try:
        env = {"GIT_INDEX_FILE": str(Path(scratch) / "index")}
        git(root, "read-tree", commit, env=env)
        blobs = smoke_state.index_blobs(root, env)
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
    return smoke_state.digest(repo, blobs)


def snapshot(checkout: smoke_state.Checkout) -> dict:
    """Commit the checkout's tracked content without touching its branch, index or files."""
    root = checkout.path
    base = git(root, "merge-base", "origin/main", "HEAD").strip()
    index = git(root, "rev-parse", "--path-format=absolute", "--git-path", "index").strip()
    before = smoke_state.fingerprint(checkout)
    scratch = tempfile.mkdtemp(prefix="keep-smoke-")
    try:
        env = {"GIT_INDEX_FILE": str(Path(scratch) / "index")}
        shutil.copy2(index, env["GIT_INDEX_FILE"])  # with its mtime; see smoke_state
        git(root, "add", "--update", "--", ":/", env=env)
        tree = git(root, "write-tree", env=env).strip()
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
    message = "Smoke snapshot of unmerged work"
    commit = git(root, "commit-tree", tree, "-p", base, "-m", message, env=AUTHOR).strip()
    fingerprint = tree_fingerprint(root, checkout.repo, commit)
    if fingerprint != before or smoke_state.fingerprint(checkout) != before:
        raise Refused(f"{root} changed while it was read; run the command again")
    if checkout.repo == "keep-delivery":
        held = git(root, "ls-tree", "--name-only", commit, "--", *RUNNER_FILES).split()
        if set(held) != set(RUNNER_FILES):
            raise Refused(f"{root} is older than remote smoke; update this branch from main")
    return {
        "key": checkout.key,
        "path": str(root),
        "repo": checkout.repo,
        "stack": False,
        "commit": commit,
        "base": base,
        "fingerprint": fingerprint,
        "branch": smoke_state.head(checkout)["branch"],
    }


# --------------------------------------------------------------------- GitHub


class GitHub:
    """The few GitHub calls a run needs. Tests replace this class."""

    def __init__(self, urls: dict[str, str]):
        self.urls = urls
        self.repository = re.sub(r"^https://github\.com/|\.git$", "", urls["keep-delivery"])

    def gh(self, *args: str, timeout: int = 60) -> str:
        try:
            result = subprocess.run(
                ["gh", *args],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                stdin=subprocess.DEVNULL,
                timeout=timeout,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired) as error:
            raise Blocked(f"gh {args[0]} {args[1]}: {type(error).__name__}") from None
        if result.returncode != 0:
            reason = (result.stderr.strip() or "failed").splitlines()[-1][:200]
            raise Blocked(f"gh {args[0]} {args[1]}: {reason}")
        return result.stdout

    def main(self, repo: str) -> str:
        """The commit GitHub main is at now, without touching any local checkout."""
        try:
            listing = git(ROOT, "ls-remote", self.urls[repo], "refs/heads/main")
        except (RuntimeError, OSError, subprocess.TimeoutExpired) as error:
            raise Blocked(f"cannot read {repo} main: {error}") from None
        commit = listing.split("\t")[0].strip()
        if not re.fullmatch(r"[0-9a-f]{40}", commit):
            raise Blocked(f"cannot read {repo} main")
        return commit

    def push(self, row: dict, ref: str) -> None:
        try:
            git(Path(row["path"]), "push", "--quiet", "--no-follow-tags", "origin",
                f"{row['commit']}:{ref}")  # fmt: skip
        except (RuntimeError, OSError, subprocess.TimeoutExpired) as error:
            raise Blocked(f"cannot upload {row['repo']}: {error}") from None

    def delete(self, row: dict, ref: str) -> None:
        git(Path(row["path"]), "push", "--quiet", "--no-follow-tags", "origin", f":{ref}")

    def start(self, run_id: str, commits: dict[str, str]) -> None:
        self.gh("workflow", "run", WORKFLOW, "-R", self.repository, "--ref", "main",
                "-f", f"run_id={run_id}", "-f", f"commits={json.dumps(commits)}")  # fmt: skip

    def find(self, run_id: str) -> int | None:
        rows = json.loads(
            self.gh(
                "run",
                "list",
                "-R",
                self.repository,
                "--workflow",
                WORKFLOW,
                "--limit",
                "50",
                "--json",
                "databaseId,displayTitle",
            )  # fmt: skip
        )
        return next((r["databaseId"] for r in rows if r["displayTitle"] == f"Smoke {run_id}"), None)

    def state(self, job: int) -> tuple[bool, str]:
        row = json.loads(
            self.gh("run", "view", str(job), "-R", self.repository, "--json", "status,conclusion")
        )
        return row["status"] == "completed", row["conclusion"] or ""

    def url(self, job: int) -> str:
        return f"https://github.com/{self.repository}/actions/runs/{job}"

    def download(self, job: int, target: Path) -> None:
        self.gh("run", "download", str(job), "-R", self.repository, "-n", "smoke",
                "-D", str(target), timeout=180)  # fmt: skip


# --------------------------------------------------------------------- the run


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def write_json(path: Path, value: dict) -> None:
    """Replace the file in one step: the finish gate may read it at any moment."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    temporary.write_text(json.dumps(value, indent=2), encoding="utf-8")
    os.replace(temporary, path)


def included(report: dict, commits: dict[str, str], rows: list[dict]) -> dict:
    """Whether the runner's stack held exactly this work. Anything unproven is a ``no``."""
    remote = report.get("remote")
    remote = remote if isinstance(remote, dict) else {}
    ran, prints = remote.get("commits") or {}, remote.get("fingerprints") or {}
    installed = remote.get("installed_from_checkout") or {}
    stages = {s.get("stage") for s in remote.get("stages") or [] if isinstance(s, dict)}
    wrong = [f"{repo} ran at another commit" for repo, c in commits.items() if ran.get(repo) != c]
    wrong += [
        f"{row['repo']} had other content on the runner"
        for row in rows
        if prints.get(row["repo"]) != row["fingerprint"]
    ]
    wrong += [
        f"{repo} was not installed from its checkout" for repo, ok in installed.items() if not ok
    ]
    if not installed:
        wrong.append("the installed packages are unknown")
    if "migrations" not in stages:
        wrong.append("the migrations were not applied")
    if wrong:
        return {"value": "no", "reason": "; ".join(wrong)}
    tested = ", ".join(row["repo"] for row in rows) or "GitHub main"
    return {"value": "yes", "reason": f"the runner ran exactly this content: {tested}"}


class Client:
    def __init__(self, workspace: Path, github, *, clock=time.time, sleep=time.sleep):
        self.workspace, self.github = workspace, github
        self.clock, self.sleep = clock, sleep
        self.state = workspace / "keep-delivery/.local/smoke"

    def record_path(self, run_id: str) -> Path:
        return self.state / "remote" / f"{run_id}.json"

    def save(self, record: dict) -> None:
        write_json(self.record_path(record["run_id"]), record)

    def retry(self, action, tries: int = 4):
        """GitHub calls that only read, or that can be repeated, survive a short outage."""
        for attempt in range(1, tries + 1):
            try:
                return action()
            except Blocked:
                if attempt == tries:
                    raise
                self.sleep(POLL_SECONDS)

    # ---- start

    def run(self, checkouts: list[smoke_state.Checkout]) -> dict:
        rows = [snapshot(checkout) for checkout in checkouts]  # may refuse; nothing is public yet
        run_id = str(uuid4())
        record = {
            "run_id": run_id,
            "pid": os.getpid(),
            "started_at": self.clock(),
            "state": "starting",
            "ref": f"refs/smoke/{run_id}",
            "job": None,
            "commits": {},
            "checkouts": rows,
            "uploaded": [],
        }
        self.save(record)
        print(f"run_id: {run_id}", flush=True)
        try:
            for repo in self.github.urls:
                own = next((row["commit"] for row in rows if row["repo"] == repo), None)
                record["commits"][repo] = own or self.retry(
                    lambda repo=repo: self.github.main(repo)
                )
            for row in rows:
                # Recorded first: a stopped client must still know what to delete.
                record["uploaded"].append(row["repo"])
                self.save(record)
                self.retry(lambda row=row: self.github.push(row, record["ref"]))
            self.launch(record)
        except Blocked as error:
            return self.finish(record, blocked=str(error))
        record["state"] = "running"
        self.save(record)
        return self.follow(record)

    def launch(self, record: dict) -> None:
        """Start the job once, also when GitHub starts it but answers with an error."""

        def once() -> None:
            if record.get("asked"):
                record["job"] = self.github.find(record["run_id"])
                if record["job"] is not None:
                    return
            record["asked"] = True
            self.github.start(record["run_id"], record["commits"])

        self.retry(once)

    # ---- wait

    def resume(self, record: dict) -> dict:
        """Continue a run whose command was stopped."""
        record["pid"] = os.getpid()
        self.save(record)
        if record["state"] == "starting":
            try:
                record["job"] = self.retry(lambda: self.github.find(record["run_id"]))
            except Blocked as error:
                return self.finish(record, blocked=str(error))
            if record["job"] is None:
                return self.finish(record, blocked="the command stopped before the job started")
        return self.follow(record)

    def follow(self, record: dict) -> dict:
        deadline = record["started_at"] + smoke_state.REMOTE_WAIT_SECONDS
        trouble = ""
        while True:  # at least once: a late wait can find a job that ended long ago
            try:
                if record["job"] is None:
                    record["job"] = self.github.find(record["run_id"])
                    if record["job"] is not None:
                        self.save(record)
                        print(self.github.url(record["job"]), flush=True)
                if record["job"] is not None:
                    done, conclusion = self.github.state(record["job"])
                    if done:
                        return self.fetch(record, conclusion)
                trouble = ""
            except Blocked as error:
                trouble = f" ({error})"
            if self.clock() >= deadline:
                break
            self.sleep(POLL_SECONDS)
        minutes = smoke_state.REMOTE_WAIT_SECONDS // 60
        return self.finish(record, blocked=f"no result within {minutes} minutes{trouble}")

    def fetch(self, record: dict, conclusion: str) -> dict:
        target = self.state / "remote" / record["run_id"]

        def download() -> None:
            shutil.rmtree(target, ignore_errors=True)
            self.github.download(record["job"], target)

        try:
            self.retry(download)
        except Blocked as error:
            return self.finish(record, blocked=f"the job ended as {conclusion}; {error}")
        report = smoke_state.read_object(target / "report.json")
        if report is None or report.get("run_id") != record["run_id"]:
            return self.finish(record, blocked=f"the job ended as {conclusion} without its report")
        return self.finish(record, report=report)

    # ---- end

    def finish(self, record: dict, *, report: dict | None = None, blocked: str = "") -> dict:
        if report is None:
            scenario = {"result": "blocked", "reason": blocked, "passed": 0, "failed": 0,
                        "skipped": 0, "seconds": 0}  # fmt: skip
            report = {
                "result": "blocked",
                "algorithm_version": smoke_state.ALGORITHM_VERSION,
                "scenarios": {name: dict(scenario) for name in SCENARIOS},
                "stack_includes_change": {"value": "no", "reason": blocked},
            }
        else:
            report = {
                **report,
                "stack_includes_change": included(report, record["commits"], record["checkouts"]),
            }
        report = {
            **report,
            "run_id": record["run_id"],
            "source": "github",
            "workspace": str(self.workspace),
            "url": self.github.url(record["job"]) if record["job"] else None,
            "commits": record["commits"],
            "checkouts": record["checkouts"],
            "checkout_errors": [],
            "requested_at": datetime.fromtimestamp(record["started_at"], timezone.utc).isoformat(
                timespec="seconds"
            ),
            "received_at": now_iso(),
        }
        write_json(self.state / "reports" / f"{record['run_id']}.json", report)
        record["state"] = "finished"
        self.save(record)
        # After a wait that ran out, the job may still need its snapshots.
        if report["result"] != "blocked" or record["job"] is None or self.ended(record):
            self.clean(record)
        return report

    def ended(self, record: dict) -> bool:
        try:
            return self.github.state(record["job"])[0]
        except Blocked:
            return False

    def clean(self, record: dict) -> None:
        """Delete this run's own refs. What fails is tried again by a later run."""
        for repo in list(record["uploaded"]):
            row = next(row for row in record["checkouts"] if row["repo"] == repo)
            if not Path(row["path"]).is_dir():
                row = {**row, "path": str(self.workspace / repo)}  # the worktree was removed
            try:
                self.github.delete(row, record["ref"])
            except (Blocked, RuntimeError, OSError, subprocess.TimeoutExpired) as error:
                if "remote ref does not exist" not in str(error):
                    continue
            record["uploaded"].remove(repo)
            self.save(record)

    def clean_leftovers(self) -> None:
        """Refs of this workspace's earlier runs whose job is over. Never a live run's."""
        for path in sorted((self.state / "remote").glob("*.json")):
            record = smoke_state.read_object(path)
            if not record or not record.get("uploaded"):
                continue
            expired = self.clock() - record["started_at"] > smoke_state.REMOTE_WAIT_SECONDS
            if expired or (record["state"] == "finished" and record["job"] and self.ended(record)):
                self.clean(record)


# --------------------------------------------------------------------- CLI


def summary(report: dict) -> str:
    lines = [
        f"run_id: {report['run_id']}",
        f"result: {report['result']}",
        "",
        "| Scenario | Result | Passed | Failed | Skipped | Seconds | Note |",
        "|---|---|---|---|---|---|---|",
    ]
    for name, row in report["scenarios"].items():
        note = str(row.get("reason", "")).replace("|", "/").replace("\n", " ")[:300]
        counts = " | ".join(str(row.get(k, 0)) for k in ("passed", "failed", "skipped", "seconds"))
        lines.append(f"| {name} | {row['result']} | {counts} | {note} |")
    change = report["stack_includes_change"]
    state = Path(report["workspace"]) / "keep-delivery/.local/smoke"
    lines += ["", f"stack_includes_change: {change['value']} ({change['reason']})"]
    if report.get("failed_stage"):
        log = state / "remote" / report["run_id"] / "ci" / f"{report['failed_stage']}.log"
        lines.append(
            f"failed stage: {report['failed_stage']}" + (f", log: {log}" if log.exists() else "")
        )
    lines += [
        f"report: {state / 'reports' / (report['run_id'] + '.json')}",
        f"logs: {state / 'remote' / report['run_id']}",
        f"job: {report['url']}",
    ]
    return "\n".join(lines)


def main(argv: list[str] | None = None, github=None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    sub = parser.add_subparsers(dest="action", required=True)
    run = sub.add_parser("run", help="upload unmerged work, test it on GitHub and wait")
    what = run.add_mutually_exclusive_group(required=True)
    what.add_argument(
        "--checkout", type=Path, action="append", help="a checkout to test; repeat it"
    )
    what.add_argument("--main", action="store_true", help="test GitHub main as it is")
    run.add_argument("--without", type=Path, action="append", default=[],
                     help="a checkout of the same task folder to leave out")  # fmt: skip
    wait = sub.add_parser("wait", help="wait for a run whose command was stopped")
    wait.add_argument("--run-id", required=True)
    for command in (run, wait):
        command.add_argument("--workspace", type=Path, default=ROOT.parent)
    args = parser.parse_args(argv)
    workspace = Path(os.path.abspath(args.workspace))
    urls = manifest_urls()
    client = Client(workspace, github or GitHub(urls))
    try:
        if not (workspace / "keep-delivery").is_dir():
            raise Refused(f"{workspace} is not a Keep workspace")
        if args.action == "run":
            paths = [Path(os.path.abspath(path)) for path in args.checkout or []]
            without = [Path(os.path.abspath(path)) for path in args.without]
            checkouts = select(workspace, paths, without, urls)
            client.clean_leftovers()
            report = client.run(checkouts)
        else:
            if not RUN_ID.fullmatch(args.run_id):
                raise Refused("the run ID is not a UUID")
            record = smoke_state.read_object(client.record_path(args.run_id))
            if record is None:
                raise Refused(f"no run {args.run_id} was started from this workspace")
            report = client.resume(record)
    except (Refused, RuntimeError, OSError, subprocess.TimeoutExpired) as error:
        print(f"Not run, nothing was tested: {error}", file=sys.stderr)
        return 2
    print(summary(report))
    return {"passed": 0, "failed": 1, "partial": 1}.get(report["result"], 2)


if __name__ == "__main__":
    sys.exit(main())
