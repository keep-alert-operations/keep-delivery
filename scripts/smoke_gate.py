"""Finish gate for Keep sessions: app code this session edited needs a covering smoke run.

Claude Code runs this from the workspace's ``.claude/settings.json`` hooks:

    smoke_gate.py session-start | pre-tool-use | stop      (hook payload JSON on stdin)

* ``session-start`` records a content fingerprint of the workspace's app checkouts.
* ``pre-tool-use`` records one for any other app checkout (such as a ``.wt/<task>/<repo>``
  worktree) the first time a tool call names it, before the call runs. When the call is
  an Edit, Write, MultiEdit or NotebookEdit of an app file (``smoke_state.is_app_path``
  and not ignored by git), it also records that file's content (or absence) before the
  first such call.
* ``stop`` counts a checkout as *edited by this session* when one of those files now
  differs from its recorded content, or the checkout is gone; a call that failed or was
  denied, and an edit later undone, leave no mark. It compares every marked checkout
  with its baseline. Only those count: content changed by a pull, by another session or
  only by shell commands never blocks, and the user gets one notice per session about
  it. Changed checkouts are grouped by *task
  folder* (``.wt/<task>/`` or the workspace root), and each group needs a smoke run that
  covers its current content:

  - covered: a ``smoke_remote.py`` report (``source: github`` in ``.local/smoke/reports/``)
    that passed with ``stack_includes_change: yes``; for the workspace root also a local
    ``smoke.py`` report whose ``run_id`` a finished ``smoke-runner`` subagent of this
    session returned on Haiku. A remote run needs no subagent;
  - in progress, allowed without counting: a ``smoke_remote.py`` client whose record in
    ``.local/smoke/remote/<run_id>.json`` names a live process and is younger than
    ``smoke_state.REMOTE_WAIT_SECONDS``; for the root also a running smoke-runner or a
    live local smoke lock;
  - a covering run that failed, was partial or was blocked: block once with its results,
    then allow;
  - no covering run, but this session's own background work is still running: allow
    without counting. Claude Code wakes the session when that work ends, and the gate
    checks that stop again. Own work is what the payload's ``background_tasks`` lists as a
    running subagent, workflow, teammate or cloud session, or as a shell running
    ``smoke_remote.py run`` or ``wait``. Such a command counts from its start, before it
    has saved the record above, and whatever content it tests: a run for older code only
    delays the block until it ends. Servers, test runs, monitors and other shells don't
    count;
  - no covering run otherwise: block, naming one ``smoke_remote.py run`` command per group.
    The only exception is a stop that waits for the user's answer (its last message says
    so, or the app's wrap_up is blocked on the user), allowed once per code state. After
    five such blocks in the session, across code states, the gate gives up: it lets that
    stop and every later one through, with one notice, so a broken setup can't loop
    forever.

The fingerprint is ``smoke_state.fingerprint``, the same one the smoke reports record, so
a commit of tested content stays covered. Session state lives in
``<workspace>/keep-delivery/.local/smoke/sessions/<session id>.json``; hooks of parallel
subagents change it under a lock file beside it. A state file written before edit marks
existed counts nothing until the session's next edit; checkout marks an older gate wrote
(``edited``) still count. The gate never fails a hook: on any internal error it lets the
call through.

Standard library only.
"""

from __future__ import annotations

import contextlib
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
import smoke_state  # noqa: E402

STATE_VERSION = 1
MAX_MISSING_BLOCKS = 5
RUNNING_FRESH_SECONDS = 15 * 60
RUN_ID = re.compile(r"run_id: ([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})")
WINDOWS_PATH = re.compile(r"[A-Za-z]:[\\/][^\s\"'`|;&<>()]*")
GIT_BASH_PATH = re.compile(r"(?<![\w:])/([a-zA-Z])/[^\s\"'`|;&<>()]*")
# Read only off Windows, where a shell names checkouts by absolute POSIX paths.
POSIX_PATH = re.compile(r"(?<![\w:/.~-])/[^\s\"'`|;&<>()]+")
# Q1: only an explicit statement counts, as the block message asks for. A follow-up
# question at the end of a final report ("Should I push?") is not waiting.
WAITING = re.compile(
    r"waiting (?:for|on) (?:your|their|the user(?:['’]s)?) "
    r"(?:answer|reply|response|decision|input|go-ahead|approval|choice|confirmation)",
    re.IGNORECASE,
)
SYNTHETIC_MODEL = "<synthetic>"  # Claude Code's placeholder for errors and interrupts
STATE_LOCK_WAIT_SECONDS = 10
STATE_LOCK_STALE_SECONDS = 30
PATH_KEYS = ("file_path", "notebook_path", "path")
EDIT_TOOLS = frozenset({"Edit", "Write", "MultiEdit", "NotebookEdit"})
EDIT_KEYS = ("file_path", "notebook_path")
# Types in the Stop payload's ``background_tasks`` whose end wakes the session, so the gate
# can ask then. A shell may be a server, so only one running the remote smoke client counts.
OWN_WORK = frozenset({"subagent", "workflow", "teammate", "cloud session"})
SMOKE_CLIENT = re.compile(r"(?<![\w-])smoke_remote\.py[\"']?\s+(?:run|wait)\b")
# State fields and their empty values; a file from an older gate lacks the newer ones.
FIELDS = {
    "baselines": dict,
    "roots": dict,
    "missing_blocks": dict,
    "waiting_allowed": list,
    "notified": list,
    "edited": list,  # checkout marks of the gate before ``edit_files``; read, never written
    "edit_files": dict,  # checkout key -> {file key: content digest before the first edit}
}
UNREADABLE = "unreadable"
REPORT_SCAN_LIMIT = 300
RUNBOOK = "keep-delivery/docs/runbooks/development.md"


# ------------------------------------------------------------------ state


def workspace_of(payload: dict) -> Path | None:
    root = os.environ.get("CLAUDE_PROJECT_DIR") or payload.get("cwd")
    if not root:
        return None
    root = Path(root)
    return root if (root / "keep-delivery").is_dir() else None


def state_path(workspace: Path, session: str) -> Path:
    safe = re.sub(r"[^A-Za-z0-9_.-]", "_", session)
    return workspace / "keep-delivery/.local/smoke/sessions" / f"{safe}.json"


def load(workspace: Path, session: str) -> dict | None:
    data = smoke_state.read_object(state_path(workspace, session))
    if not data or data.get("version") != STATE_VERSION:
        return None
    for field, kind in FIELDS.items():
        if not isinstance(data.get(field), kind):
            data[field] = kind()  # an older gate's file: no edit marks yet
    return data


def save(workspace: Path, session: str, state: dict) -> None:
    path = state_path(workspace, session)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(f".{os.getpid()}.tmp")
    temporary.write_text(json.dumps(state, indent=2), encoding="utf-8")
    for attempt in range(20):
        try:
            os.replace(temporary, path)
            return
        except PermissionError:  # Windows: another hook is reading the file
            if attempt == 19:
                raise
            time.sleep(0.05)


@contextlib.contextmanager
def state_lock(workspace: Path, session: str):
    """Serializes read-modify-write of one session's state across parallel hooks.

    A hook never hangs on it: after the wait it carries on without the lock, and a
    lock left by a killed hook is taken over once stale.
    """
    path = state_path(workspace, session).with_suffix(".lock")
    path.parent.mkdir(parents=True, exist_ok=True)
    deadline = time.monotonic() + STATE_LOCK_WAIT_SECONDS
    held = False
    while not held and time.monotonic() < deadline:
        try:
            os.close(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
            held = True
        except FileExistsError:
            try:
                if time.time() - path.stat().st_mtime > STATE_LOCK_STALE_SECONDS:
                    path.unlink()
                    continue
            except OSError:
                pass
            time.sleep(0.02)
        except OSError:
            break
    try:
        yield
    finally:
        if held:
            with contextlib.suppress(OSError):
                path.unlink()


def update(workspace: Path, session: str, change, fresh=None):
    """Applies ``change`` to the latest saved state under the lock, saves, returns its result.

    ``fresh`` builds the state when none is saved yet (default: an empty one).
    """
    with state_lock(workspace, session):
        current = load(workspace, session)
        if current is None:
            current = fresh() if fresh else new_state(workspace)
        result = change(current)
        save(workspace, session, current)
    return result


def add_once(field: str, value: str):
    """A state change that records ``value`` once; True when it was new."""

    def change(state: dict) -> bool:
        if value in state[field]:
            return False
        state[field].append(value)
        return True

    return change


def new_state(workspace: Path) -> dict:
    return {
        "version": STATE_VERSION,
        "workspace": str(workspace),
        "created_at": time.time(),
        **{field: kind() for field, kind in FIELDS.items()},
    }


def measure(checkout: smoke_state.Checkout | None) -> str | None:
    if checkout is None:
        return None
    try:
        return smoke_state.fingerprint(checkout)
    except Exception:  # noqa: BLE001 - a checkout git can't read isn't watched
        return None


def record(state: dict, checkout: smoke_state.Checkout, fingerprint: str | None) -> None:
    if fingerprint is None or checkout.key in state["baselines"]:
        return
    state["baselines"][checkout.key] = {
        "path": str(checkout.path),
        "repo": checkout.repo,
        "fingerprint": fingerprint,
    }


def baseline(state: dict, checkout: smoke_state.Checkout) -> None:
    if checkout.key not in state["baselines"]:
        record(state, checkout, measure(checkout))


def baseline_workspace(workspace: Path) -> dict:
    state = new_state(workspace)
    for checkout in smoke_state.workspace_children(workspace):
        baseline(state, checkout)
        state["roots"][checkout.key] = True
    return state


# ------------------------------------------------------------------ session-start, pre-tool-use


def on_session_start(payload: dict, workspace: Path) -> dict | None:
    session = payload.get("session_id")
    if session and load(workspace, session) is None:
        first = baseline_workspace(workspace)
        update(workspace, session, lambda state: None, fresh=lambda: first)
    return None


def named_paths(payload: dict) -> list[str]:
    tool_input = payload.get("tool_input") or {}
    found = [str(tool_input[key]) for key in PATH_KEYS if isinstance(tool_input.get(key), str)]
    if payload.get("tool_name") in ("Bash", "PowerShell"):
        command = str(tool_input.get("command") or "")
        found += WINDOWS_PATH.findall(command)
        found += [
            f"{match.group(1).upper()}:/{match.group(0)[3:]}"
            for match in GIT_BASH_PATH.finditer(command)
        ]
        if os.name != "nt":
            found += POSIX_PATH.findall(command)
        if payload.get("cwd"):
            found.append(str(payload["cwd"]))
    return found


def edited_files(payload: dict) -> set[str]:
    """Path keys of the files this call's edit tool writes; empty for any other tool."""
    if payload.get("tool_name") not in EDIT_TOOLS:
        return set()
    tool_input = payload.get("tool_input") or {}
    return {
        smoke_state.path_key(tool_input[key])
        for key in EDIT_KEYS
        if isinstance(tool_input.get(key), str)
    }


def app_edit(root: Path, repo: str, path: Path) -> bool:
    """True when writing ``path`` changes app content of the checkout at ``root``.

    A file git ignores is not content (``smoke_state.fingerprint`` leaves it out), so
    editing ``.local/`` doesn't make this session answer for the checkout.
    """
    try:
        relative = os.path.relpath(os.path.abspath(str(path)), str(root)).replace("\\", "/")
    except ValueError:  # another drive
        return False
    if relative in (".", "..") or relative.startswith("../"):
        return False
    if not smoke_state.is_app_path(repo, relative):
        return False
    try:
        ignored = subprocess.run(
            ["git", "-C", str(root), "check-ignore", "-q", "--", relative],
            capture_output=True,
            timeout=30,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return True
    return ignored.returncode != 0


def content(path: Path) -> str | None:
    """A digest of the file's bytes; None when there is no file."""
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()
    except (FileNotFoundError, NotADirectoryError):
        return None
    except OSError:
        return UNREADABLE


def differs(file: str, before: str | None) -> bool:
    now = content(Path(file))
    return UNREADABLE in (before, now) or before != now


def edited_checkouts(state: dict) -> set[str]:
    """Checkouts this session's edit tools changed (remote smoke plan A8).

    A checkout counts when a file the tools were called on differs from its content
    before the first such call. A call that failed or was denied, or an edit undone
    later, leaves the file as it was. A file that can't be read, and a checkout that
    no longer exists, count as changed: the gate can't tell.
    """
    marked = set(state["edited"])
    for key, files in state["edit_files"].items():
        base = state["baselines"].get(key)
        if base is None or not isinstance(files, dict):
            continue
        if not Path(base["path"]).is_dir() or any(
            differs(file, before) for file, before in files.items()
        ):
            marked.add(key)
    return marked


def on_pre_tool_use(payload: dict, workspace: Path) -> dict | None:
    session = payload.get("session_id")
    if not session:
        return None
    candidates = [Path(path) for path in named_paths(payload)]
    candidates = [path for path in candidates if smoke_state.inside(path, workspace)]
    if not candidates:
        return None
    edits = edited_files(payload)
    known = load(workspace, session)
    # Fingerprint new checkouts outside the lock (git can take seconds), then merge.
    found: dict[str, tuple[smoke_state.Checkout | None, str | None]] = {}
    # checkout key -> {file key: content before this call}, for files not recorded yet
    files: dict[str, dict[str, str | None]] = {}
    for path in candidates:
        root = smoke_state.checkout_root(path)
        if root is None or not smoke_state.inside(root, workspace):
            continue
        key = smoke_state.path_key(root)
        if key not in found and (known is None or key not in known["roots"]):
            checkout = smoke_state.describe(root)
            found[key] = (checkout, measure(checkout))
        # Every edited file is recorded, also in a checkout recorded earlier (plan step 10);
        # the stop compares it with this content (plan A8).
        file = smoke_state.path_key(path)
        if file not in edits or file in files.get(key, {}):
            continue
        if known is not None and file in (known["edit_files"].get(key) or {}):
            continue
        if key in found:
            repo = found[key][0].repo if found[key][0] is not None else None
        else:
            repo = (known["baselines"].get(key) or {}).get("repo") if known else None
        if repo and app_edit(root, repo, path):
            files.setdefault(key, {})[file] = content(path)
    if known is not None and not found and not files:
        return None

    def merge(state: dict) -> None:
        for key, (checkout, fingerprint) in found.items():
            if key in state["roots"]:
                continue
            state["roots"][key] = checkout is not None
            if checkout is not None:
                record(state, checkout, fingerprint)
        for key, recorded in sorted(files.items()):
            # Only a checkout with a baseline from before this edit can be compared.
            if key not in state["baselines"]:
                continue
            earlier = state["edit_files"].setdefault(key, {})
            for file, before in recorded.items():
                earlier.setdefault(file, before)  # the first call's content stays

    # A missing state (the session began before the hooks) gets its baseline now,
    # before this tool call changes anything.
    update(workspace, session, merge, fresh=lambda: baseline_workspace(workspace))
    return None


# ------------------------------------------------------------------ transcripts


def read_lines(path: Path) -> list[dict]:
    entries = []
    with open(path, encoding="utf-8", errors="replace") as handle:
        for line in handle:
            line = line.strip()
            if line:
                try:
                    entries.append(json.loads(line))
                except ValueError:
                    continue
    return entries


def tool_result_text(entry: dict) -> str:
    message = entry.get("message")
    content = message.get("content") if isinstance(message, dict) else None
    if not isinstance(content, list):
        return ""
    parts = []
    for block in content:
        if isinstance(block, dict) and block.get("type") == "tool_result":
            inner = block.get("content")
            if isinstance(inner, str):
                parts.append(inner)
            elif isinstance(inner, list):
                parts += [str(b.get("text", "")) for b in inner if isinstance(b, dict)]
    return "\n".join(parts)


def subagent_dir(payload: dict) -> Path | None:
    transcript = payload.get("transcript_path")
    if not transcript:
        return None
    transcript = Path(transcript)
    return transcript.parent / transcript.stem / "subagents"


def ended(entries: list[dict]) -> bool:
    """True when a subagent transcript ends with the subagent's final answer."""
    for entry in reversed(entries):
        if entry.get("type") not in ("assistant", "user"):
            continue
        message = entry.get("message")
        return (
            entry.get("type") == "assistant"
            and isinstance(message, dict)
            and message.get("stop_reason") in ("end_turn", "stop_sequence")
        )
    return False


def smoke_runners(payload: dict) -> tuple[list[dict], list[str]]:
    """This session's smoke-runner subagents: id, finished, haiku, run_ids, fresh."""
    directory = subagent_dir(payload)
    runners: list[dict] = []
    problems: list[str] = []
    if directory is None or not directory.is_dir():
        return runners, problems
    now = time.time()
    for meta_path in sorted(directory.glob("agent-*.meta.json")):
        meta = smoke_state.read_object(meta_path)
        if meta is None:
            problems.append(f"{meta_path.name} is unreadable")
            continue
        if meta.get("agentType") != "smoke-runner":
            continue
        transcript = meta_path.with_name(meta_path.name.removesuffix(".meta.json") + ".jsonl")
        runner = {"id": meta_path.name, "finished": meta.get("finished") is True}
        try:
            entries = read_lines(transcript)
            mtime = max(meta_path.stat().st_mtime, transcript.stat().st_mtime)
        except OSError as error:
            if runner["finished"]:
                problems.append(f"{transcript.name}: {error.strerror or error}")
            runners.append(
                {**runner, "fresh": now - meta_path.stat().st_mtime < RUNNING_FRESH_SECONDS}
            )
            continue
        models = {
            str(entry["message"].get("model"))
            for entry in entries
            if entry.get("type") == "assistant" and isinstance(entry.get("message"), dict)
        }
        runner["models"] = sorted(models)
        models.discard(SYNTHETIC_MODEL)
        runner["haiku"] = bool(models) and all("haiku" in model for model in models)
        runner["run_ids"] = sorted(
            {m for e in entries for m in RUN_ID.findall(tool_result_text(e))}
        )
        runner["fresh"] = now - mtime < RUNNING_FRESH_SECONDS
        # The desktop app marks finished subagents in the meta file; the CLI doesn't.
        runner["finished"] = runner["finished"] or ended(entries)
        if runner["finished"] and not models:
            problems.append(f"{transcript.name} has no assistant messages with a model")
        runners.append(runner)
    return runners, problems


def waiting_for_user(payload: dict) -> bool:
    """True when the turn ends waiting for the user's answer (plan Q1).

    That is: the turn's last tool call is the app's wrap_up with ``blocked: true``,
    or its last text says it is waiting for the user's answer. A question asked and
    answered earlier in the turn, a non-blocking wrap_up question and a follow-up
    question in a final report don't count.
    """
    transcript = payload.get("transcript_path")
    if not transcript:
        return False
    try:
        entries = read_lines(Path(transcript))[-400:]
    except OSError:
        return False
    final_text: str | None = None
    last_tool: dict | None = None
    for entry in reversed(entries):
        message = entry.get("message")
        content = message.get("content") if isinstance(message, dict) else None
        if entry.get("type") == "user":
            if isinstance(content, str) or (
                isinstance(content, list)
                and any(isinstance(b, dict) and b.get("type") == "text" for b in content)
            ):
                break  # the user's own message starts this turn
            continue
        if entry.get("type") != "assistant" or not isinstance(content, list):
            continue
        for block in reversed(content):
            if not isinstance(block, dict):
                continue
            if block.get("type") == "tool_use" and last_tool is None:
                last_tool = block
            elif block.get("type") == "text" and final_text is None:
                final_text = str(block.get("text") or "")
        if final_text is not None and last_tool is not None:
            break
    if (
        last_tool is not None
        and str(last_tool.get("name") or "").endswith("wrap_up")
        and (last_tool.get("input") or {}).get("blocked") is True
    ):
        return True
    return bool(WAITING.search((final_text or "")[-600:]))


def own_work_running(payload: dict) -> bool:
    """True while ``background_tasks`` lists work whose end wakes this session again."""
    for task in payload.get("background_tasks") or []:
        if not isinstance(task, dict) or task.get("status") != "running":
            continue
        if task.get("type") in OWN_WORK:
            return True
        if task.get("type") == "shell" and SMOKE_CLIENT.search(str(task.get("command") or "")):
            return True
    return False


# ------------------------------------------------------------------ evidence


def stack_delivery(workspace: Path) -> Path:
    """The main keep-delivery checkout whose .local holds the running stack."""
    delivery = workspace / "keep-delivery"
    checkout = smoke_state.describe(delivery)
    if checkout is None or checkout.main:
        return delivery
    common = smoke_state.git(delivery, "rev-parse", "--path-format=absolute", "--git-common-dir")
    return Path(common.strip()).parent


def smoke_command(workspace: Path) -> str:
    return smoke_state.smoke_command(workspace, stack_delivery(workspace))


def remote_command(workspace: Path, paths: list[str]) -> str:
    return smoke_state.remote_command(
        workspace, stack_delivery(workspace), [Path(path) for path in paths]
    )


def as_written(workspace: Path, what: str = "this command") -> str:
    """How to pass a remote command so the bootstrap allow rule matches it.

    Without this, agents in headless trials on 2026-12-11 ran the command with Bash or
    added ``&`` and quotes, and the permission check denied both forms.
    """
    if smoke_state.remote_rules(stack_delivery(workspace)):
        return (
            f"Pass {what} to the PowerShell tool exactly as written, without adding & or "
            "quotes: the allow rule matches only this form, so any other form waits for "
            "permission"
        )
    return f"Pass {what} to the PowerShell tool; its paths need quotes, so it asks for permission"


def smoke_dir(workspace: Path) -> Path:
    return workspace / "keep-delivery/.local/smoke"


def load_report(workspace: Path, run_id: str) -> dict | None:
    report = smoke_state.read_object(smoke_dir(workspace) / "reports" / f"{run_id}.json")
    return report if report and report.get("run_id") == run_id else None


def modified(path: Path) -> float:
    try:
        return path.stat().st_mtime
    except OSError:
        return 0.0


def remote_reports(workspace: Path) -> list[dict]:
    """Reports ``smoke_remote.py`` stored in this workspace, newest files first."""
    files = sorted(
        (smoke_dir(workspace) / "reports").glob("*.json"), key=modified, reverse=True
    )
    found = []
    for path in files[:REPORT_SCAN_LIMIT]:
        report = smoke_state.read_object(path)
        if report and report.get("source") == "github" and report.get("run_id") == path.stem:
            found.append(report)
    return found


def remote_runs(workspace: Path, now: float) -> list[dict]:
    """Records of ``smoke_remote.py`` runs without a result yet; ``live`` while one may come."""
    runs = []
    for path in (smoke_dir(workspace) / "remote").glob("*.json"):
        run = smoke_state.read_object(path)
        started = run.get("started_at") if run else None
        if not run or run.get("state") == "finished" or not isinstance(started, (int, float)):
            continue
        run["live"] = now - started < smoke_state.REMOTE_WAIT_SECONDS and smoke_state.pid_alive(
            run.get("pid")
        )
        runs.append(run)
    return runs


def local_evidence(payload: dict, workspace: Path, now: float) -> dict:
    """The local smoke-runner rule, for the main checkouts the local stack runs from."""
    runners, problems = smoke_runners(payload)
    lock = stack_delivery(workspace) / ".local/smoke/lock"
    running = any(not r["finished"] and r.get("fresh") for r in runners) or bool(
        smoke_state.lock_holder(lock, now)
    )
    reports = []
    for runner in runners:
        if runner["finished"] and runner.get("haiku"):
            for run_id in runner.get("run_ids") or []:
                report = load_report(workspace, run_id)
                if report:
                    reports.append(report)
    return {
        "running": running,
        "problems": problems,
        "reports": reports,
        "other_model": any(r["finished"] and not r.get("haiku") for r in runners),
    }


def rows_cover(rows, changed: dict[str, str]) -> bool:
    recorded = {
        row.get("key"): row.get("fingerprint") for row in rows or [] if isinstance(row, dict)
    }
    return all(recorded.get(key) == fingerprint for key, fingerprint in changed.items())


def rows_touch(rows, changed: dict[str, str]) -> bool:
    return any(isinstance(row, dict) and row.get("key") in changed for row in rows or [])


def covers(report: dict, changed: dict[str, str]) -> bool:
    if report.get("algorithm_version") != smoke_state.ALGORITHM_VERSION:
        return False
    return rows_cover(report.get("checkouts"), changed)


def proven(report: dict) -> bool:
    """A remote report counts as a pass only when the runner proved it ran this content."""
    return (report.get("stack_includes_change") or {}).get("value") == "yes"


def results_line(report: dict) -> str:
    parts = []
    for name, scenario in (report.get("scenarios") or {}).items():
        reason = f" ({scenario.get('reason')})" if scenario.get("reason") else ""
        parts.append(f"{name} {scenario.get('result')}{reason}")
    return "; ".join(parts)


def received(report: dict) -> str:
    return str(report.get("received_at") or report.get("finished_at") or "")


# ------------------------------------------------------------------ stop


def missing_message(workspace: Path, groups: list[dict], notes: list[str], local: bool) -> str:
    changed = ", ".join(path for group in groups for path in group["paths"])
    lines = [f"Smoke run required before you finish: this session changed app code in {changed}."]
    lines += notes
    if len(groups) == 1:
        lines.append(
            "Run S1-S4 on GitHub with the PowerShell tool, in the background (run_in_background), "
            f"and finish after it ends. {as_written(workspace)}:"
        )
    else:
        lines.append(
            "Run S1-S4 on GitHub with the PowerShell tool, one command per task folder, in the "
            "background (run_in_background), and finish after they end; each folder needs its own "
            f"passing run. {as_written(workspace, 'these commands')}:"
        )
    lines += [remote_command(workspace, group["paths"]) for group in groups]
    lines.append(
        "It uploads a snapshot of the named checkouts, uncommitted edits included, to "
        "refs/smoke/<run_id> of the public repositories, runs S1-S4 on a GitHub runner in about "
        "5 minutes, deletes the ref and prints a results table with run_id. It starts nothing on "
        "this computer. If it refuses (untracked files, other unmerged work in the task folder), "
        f'do what its message says. See {RUNBOOK}, "Run smoke on GitHub (the default)".'
    )
    if local:
        lines.append(
            "Only when the user asks for a local run, the main checkouts can instead be tested "
            'on the running local stack: run the smoke-runner subagent (Agent tool, subagent_type '
            f'"smoke-runner") with this prompt: Run: {smoke_command(workspace)}'
        )
    lines.append(
        "Then handle the result: fix what your change broke and run it again, or say in your reply "
        "why a failure can't be fixed now. If you are stopping only to ask the user something, say "
        "in your last message that you are waiting for their answer."
    )
    return "\n".join(lines)


def failure_message(workspace: Path, failures: list[dict], missing: list[dict]) -> str:
    lines = []
    for report in failures:
        change = report.get("stack_includes_change") or {}
        lines.append(f"Smoke run {report['run_id']} {report.get('result')}: {results_line(report)}.")
        if report.get("failed_stage"):
            lines.append(f"failed stage: {report['failed_stage']}")
        lines.append(f"stack_includes_change: {change.get('value')} ({change.get('reason')}).")
        if report.get("source") == "github":
            lines.append(f"logs: {smoke_dir(workspace) / 'remote' / report['run_id']}")
    lines.append(
        "Fix what your change broke and run it again, or say in your reply why it can't be fixed "
        "now (for example a pre-existing failure, a stack problem or GitHub trouble; don't start "
        "the local stack instead). This message is shown once."
    )
    if missing:
        lines.append(f"Not tested yet. {as_written(workspace, 'these commands')}:")
        lines += [remote_command(workspace, group["paths"]) for group in missing]
    else:
        lines.append("The next stop is allowed.")
    return "\n".join(lines)


def unmarked_message(paths: list[str]) -> str:
    return (
        "Smoke gate: app code changed in "
        + ", ".join(paths)
        + " during this session, but not through this session's edit tools (a pull, another "
        "session, or shell commands such as a formatter or git apply), so the gate asks for no "
        "smoke run. If this session made those changes, ask it to run the remote smoke "
        f'({RUNBOOK}, "Run smoke on GitHub (the default)"). This notice is shown once per session.'
    )


def with_notice(result: dict | None, notice: str | None) -> dict | None:
    if not notice:
        return result
    if result is None:
        return {"systemMessage": notice}
    merged = dict(result)
    earlier = merged.get("systemMessage")
    merged["systemMessage"] = f"{earlier}\n{notice}" if earlier else notice
    return merged


def on_stop(payload: dict, workspace: Path) -> dict | None:
    session = payload.get("session_id")
    if not session:
        return None
    with state_lock(workspace, session):
        state = load(workspace, session)
        if state is None:
            save(workspace, session, baseline_workspace(workspace))
            return {
                "systemMessage": "Smoke gate started late in this session; earlier changes are not checked."
            }
    edited = edited_checkouts(state)
    noticed = "unmarked" in state["notified"]
    changed: dict[str, str] = {}
    paths: dict[str, str] = {}
    unmarked: list[str] = []
    vanished: dict[str, dict] = {}
    for key, base in state["baselines"].items():
        if key not in edited and noticed:
            continue
        checkout = smoke_state.Checkout(Path(base["path"]), base["repo"], False)
        if not checkout.path.is_dir():
            if key in edited:
                vanished[key] = base  # such as a worktree removed after the edit
            continue
        try:
            current = smoke_state.fingerprint(checkout)
        except Exception:  # noqa: BLE001
            continue
        if current == base["fingerprint"]:
            continue
        if key in edited:
            changed[key] = current
            paths[key] = base["path"]
        else:
            unmarked.append(base["path"])
    notice = None
    if unmarked and update(workspace, session, add_once("notified", "unmarked")):
        notice = unmarked_message(unmarked)
    result = judge(payload, workspace, session, changed, paths) if changed else None
    if result is None and vanished:
        result = judge_vanished(workspace, session, state, vanished)
    return with_notice(result, notice)


def changed_row(rows, key: str, baseline_fingerprint: str) -> bool:
    """True when a row tested this checkout with content other than its baseline."""
    return any(
        isinstance(row, dict)
        and row.get("key") == key
        and row.get("fingerprint") != baseline_fingerprint
        for row in rows or []
    )


def epoch(text) -> float:
    try:
        return datetime.fromisoformat(str(text)).timestamp()
    except ValueError:
        return 0.0


def judge_vanished(workspace: Path, session: str, state: dict, vanished: dict[str, dict]):
    """An edited checkout that no longer exists can't be fingerprinted.

    It counts as tested when, during this session, a passing GitHub run proved it ran
    content of it other than the baseline, or such a run is still live. Otherwise the
    agent is sent back once.
    """
    # received_at has whole seconds; created_at has fractions.
    since = float(state.get("created_at") or 0) - 1
    reports = [
        r
        for r in remote_reports(workspace)
        if r.get("result") == "passed" and proven(r) and epoch(r.get("received_at")) >= since
    ]
    runs = [run for run in remote_runs(workspace, time.time()) if run["live"]]
    untested = [
        base["path"]
        for key, base in sorted(vanished.items())
        if not any(
            changed_row(item.get("checkouts"), key, base["fingerprint"]) for item in reports + runs
        )
    ]
    if not untested:
        return None
    marker = "vanished:" + hashlib.sha256("\0".join(untested).encode()).hexdigest()[:16]
    if not update(workspace, session, add_once("notified", marker)):
        return None
    return {
        "decision": "block",
        "reason": (
            "This session edited app code in " + ", ".join(untested) + ", which no longer "
            "exists, and no passing smoke run on GitHub tested that change. Recreate the "
            "checkout from its branch and run the smoke command on it, or run "
            "smoke_remote.py with --main once the work is on main "
            f'({RUNBOOK}, "Run smoke on GitHub (the default)"). Otherwise say in your reply '
            "why it wasn't tested. This message is shown once."
        ),
    }


def judge(
    payload: dict, workspace: Path, session: str, changed: dict[str, str], paths: dict[str, str]
) -> dict | None:
    """The stop decision for the checkouts this session edited and that changed."""
    digest = hashlib.sha256(json.dumps(sorted(changed.items())).encode()).hexdigest()[:16]
    root = smoke_state.path_key(workspace)
    groups: dict[str, dict] = {}
    for key, fingerprint in changed.items():
        folder = Path(paths[key]).parent
        group = groups.setdefault(
            smoke_state.path_key(folder), {"changed": {}, "paths": [], "root": False}
        )
        group["root"] = smoke_state.path_key(folder) == root
        group["changed"][key] = fingerprint
        group["paths"].append(paths[key])
    now = time.time()
    reports = remote_reports(workspace)
    runs = remote_runs(workspace, now)
    local = {"running": False, "problems": [], "reports": [], "other_model": False}
    if any(group["root"] for group in groups.values()):
        local = local_evidence(payload, workspace, now)

    failures: list[dict] = []
    missing: list[dict] = []
    notes: list[str] = []
    for group in groups.values():
        mine = group["changed"]
        if any(run["live"] and rows_cover(run.get("checkouts"), mine) for run in runs):
            continue
        if group["root"] and local["running"]:
            continue
        covering = [
            r for r in reports if covers(r, mine) and (r.get("result") != "passed" or proven(r))
        ]
        if group["root"]:
            covering += [r for r in local["reports"] if covers(r, mine)]
        if covering:
            latest = max(covering, key=received)
            if latest.get("result") != "passed":
                failures.append(latest)
            continue
        missing.append(group)
        for run in runs:
            if not run["live"] and rows_cover(run.get("checkouts"), mine):
                wait = smoke_state.remote_wait_command(
                    workspace, stack_delivery(workspace), str(run.get("run_id"))
                )
                notes.append(
                    f"Smoke run {run.get('run_id')} for this content stopped without a result. "
                    f"Collect it in the background with this command. {as_written(workspace)}: "
                    f"{wait}"
                )
        for report in reports:
            if covers(report, mine) and not proven(report):
                change = report.get("stack_includes_change") or {}
                notes.append(
                    f"Smoke run {report['run_id']} passed but didn't show that it tested this "
                    f"content: {change.get('reason')}."
                )
        older = any(rows_touch(r.get("checkouts"), mine) and not covers(r, mine) for r in reports)
        if group["root"]:
            older = older or bool(local["reports"])
            if local["other_model"]:
                notes.append("A smoke-runner ran on a model other than Haiku; its run doesn't count.")
        if older:
            notes.append(
                "Your last smoke run covered older code: the code changed after it, or the smoke "
                "tooling changed."
            )

    shown = [
        report
        for report in failures
        if update(workspace, session, add_once("notified", f"result:{digest}:{report['run_id']}"))
    ]
    if shown:
        return {"decision": "block", "reason": failure_message(workspace, shown, missing)}
    root_group = next((g for g in missing if g["root"]), None)
    if root_group is not None and local["problems"]:
        # Only local evidence depends on these files; a GitHub run still covers the folder.
        notes.append(
            "Smoke gate can't read this session's subagent files ("
            + "; ".join(local["problems"][:3])
            + "), so it can't confirm a local smoke-runner run. Tell the user."
        )
    if not missing or own_work_running(payload):
        return None

    if waiting_for_user(payload) and update(
        workspace, session, add_once("waiting_allowed", digest)
    ):
        return None

    def count_block(current: dict) -> int:
        """Counts this block; returns the session's total across all code states."""
        current["missing_blocks"][digest] = current["missing_blocks"].get(digest, 0) + 1
        return sum(current["missing_blocks"].values())

    count = update(workspace, session, count_block)
    if count > MAX_MISSING_BLOCKS:
        if update(workspace, session, add_once("notified", "reminder-limit")):
            return {
                "systemMessage": f"Smoke gate: no smoke run after {MAX_MISSING_BLOCKS} reminders "
                "in this session; this stop and later ones are let through. Ask the agent for "
                "the smoke results."
            }
        return None
    unique = list(dict.fromkeys(notes))
    return {
        "decision": "block",
        "reason": missing_message(workspace, missing, unique, root_group is not None),
    }


# ------------------------------------------------------------------ entry point

HANDLERS = {
    "session-start": on_session_start,
    "pre-tool-use": on_pre_tool_use,
    "stop": on_stop,
}


def main(argv: list[str]) -> int:
    try:
        handler = HANDLERS[argv[1]]
        payload = json.loads(sys.stdin.read() or "{}")
        workspace = workspace_of(payload)
        if workspace is None:
            return 0
        result = handler(payload, workspace)
    except Exception as error:  # noqa: BLE001 - never fail a hook
        print(f"smoke gate: {type(error).__name__}: {error}", file=sys.stderr)
        return 0
    if result:
        print(json.dumps(result))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
