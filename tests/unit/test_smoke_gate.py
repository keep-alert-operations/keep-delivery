"""The smoke finish gate (scripts/smoke_gate.py).

Requirements: smoke-runner plan (.plans/2026-11-18-smoke-runner.md) A13;
user decisions of 2026-11-18 (a missing run sends the agent back, a failed or
blocked run sends it back once) and 2026-11-19 (Q1: a stop that waits for the
user's answer is allowed once per code state); smoke gate load plan
(.plans/2026-12-09-smoke-gate-worktree-load.md) A1-A6, from the user's 2026-12-09
retro decision P3, which capped missing-run reminders per session; remote smoke plan
(.plans/2026-12-10-remote-smoke.md) A7, A8 and A9 with its decisions of 2026-12-10:
only checkouts this session's edit tools changed count, worktree changes need a run
again (superseding the load plan's A1 and A3, which only noticed them, because a
GitHub run can test them), and a remote run needs no smoke-runner subagent while
local runs keep that rule; smoke gate background work plan
(.plans/2026-12-24-smoke-gate-background-work.md) A1-A3, from the user's 2026-12-24
retro decision P3, which lets a stop through while this session's own smoke command or
subagents are still working. The fixtures copy the shapes of Claude Code's session
transcript, ``subagents/agent-*.meta.json`` files and ``background_tasks``, and of
``smoke_remote.py``'s reports and run records.
"""

from __future__ import annotations

from datetime import datetime, timezone
import importlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from uuid import uuid4

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
gate = importlib.import_module("smoke_gate")
state = importlib.import_module("smoke_state")


def git(root: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True)


def make_repo(root: Path) -> None:
    root.mkdir(parents=True)
    git(root, "init", "-q", "-b", "main")
    git(root, "config", "user.email", "smoke@example.invalid")
    git(root, "config", "user.name", "Smoke test")
    git(root, "config", "core.autocrlf", "false")
    (root / "src").mkdir()
    (root / "src/app.py").write_text("value = 1\n", encoding="utf-8")
    git(root, "add", ".")
    git(root, "commit", "-q", "-m", "start")


class Session:
    """A workspace with keep-api and a Claude Code session directory."""

    def __init__(self, tmp_path: Path):
        self.ws = tmp_path / "ws"
        (self.ws / "keep-delivery").mkdir(parents=True)
        self.api = self.ws / "keep-api"
        make_repo(self.api)
        self.id = str(uuid4())
        projects = tmp_path / "projects"
        projects.mkdir()
        self.transcript = projects / f"{self.id}.jsonl"
        self.transcript.write_text("", encoding="utf-8")
        self.subagents = projects / self.id / "subagents"
        self.reports = self.ws / "keep-delivery/.local/smoke/reports"

    def payload(self, **extra) -> dict:
        return {
            "session_id": self.id,
            "transcript_path": str(self.transcript),
            "cwd": str(self.ws),
            **extra,
        }

    def start(self) -> None:
        assert gate.on_session_start(self.payload(), self.ws) is None

    def stop(self, **extra):
        return gate.on_stop(self.payload(**extra), self.ws)

    def edit(
        self, text: str = "value = 2\n", path: Path | None = None, tool: str | None = "Edit"
    ) -> None:
        """Changes a file, by default as this session's edit tool does: the hook runs first.

        ``tool=None`` is a change the edit tools didn't make: a shell command, a pull or
        another session.
        """
        target = path or self.api / "src/app.py"
        if tool:
            pre = self.payload(tool_name=tool, tool_input={"file_path": str(target)})
            assert gate.on_pre_tool_use(pre, self.ws) is None
        target.write_text(text, encoding="utf-8")

    def shell(self, command: str) -> None:
        """A shell tool call that names paths, as the hook sees it before it runs."""
        pre = self.payload(tool_name="Bash", tool_input={"command": command})
        assert gate.on_pre_tool_use(pre, self.ws) is None

    def checkout(self, path: Path | None = None):
        return state.describe(path or self.api)

    def worktree(self, name: str = "task") -> Path:
        """A new ``.wt/<name>/keep-api`` worktree; no tool call has named it yet."""
        tree = self.ws / ".wt" / name / "keep-api"
        git(self.api, "worktree", "add", "-q", str(tree), "-b", name)
        return tree

    def rows(self, paths: tuple[Path, ...]) -> list[dict]:
        rows = []
        for path in paths or (self.api,):
            checkout = self.checkout(path)
            rows.append(
                {
                    "key": checkout.key,
                    "path": str(checkout.path),
                    "repo": checkout.repo,
                    "fingerprint": state.fingerprint(checkout),
                }
            )
        return rows

    def remote_report(self, *paths: Path, result="passed", included="yes", reason="") -> str:
        """A report as ``smoke_remote.py`` stores it, covering these checkouts as they are now."""
        run_id = str(uuid4())
        self.reports.mkdir(parents=True, exist_ok=True)
        scenario = {"result": result, "reason": reason or ("" if result == "passed" else "x")}
        body = {
            "run_id": run_id,
            "source": "github",
            "result": result,
            "algorithm_version": state.ALGORITHM_VERSION,
            "scenarios": {name: dict(scenario) for name in ("S1", "S2", "S3", "S4")},
            "stack_includes_change": {"value": included, "reason": "test"},
            "checkouts": self.rows(paths),
            "received_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        }
        (self.reports / f"{run_id}.json").write_text(json.dumps(body), encoding="utf-8")
        return run_id

    def remote_run(self, *paths: Path, pid: int | None = None, age: float = 0.0) -> str:
        """A ``smoke_remote.py`` client's record for a run that is still waiting for GitHub."""
        run_id = str(uuid4())
        folder = self.ws / "keep-delivery/.local/smoke/remote"
        folder.mkdir(parents=True, exist_ok=True)
        body = {
            "run_id": run_id,
            "pid": os.getpid() if pid is None else pid,
            "started_at": time.time() - age,
            "state": "running",
            "ref": f"refs/smoke/{run_id}",
            "job": 1,
            "commits": {},
            "checkouts": self.rows(paths),
            "uploaded": [],
        }
        (folder / f"{run_id}.json").write_text(json.dumps(body), encoding="utf-8")
        return run_id

    def report(self, result="passed", version=None, checkouts=None) -> str:
        run_id = str(uuid4())
        self.reports.mkdir(parents=True, exist_ok=True)
        checkouts = checkouts or [self.checkout()]
        body = {
            "run_id": run_id,
            "result": result,
            "algorithm_version": version or state.ALGORITHM_VERSION,
            "finished_at": "2026-11-19T09:00:00+00:00",
            "scenarios": {"S1": {"result": result, "reason": "" if result == "passed" else "x"}},
            "stack_includes_change": {"value": "yes", "reason": "test"},
            "checkouts": [{"key": c.key, "fingerprint": state.fingerprint(c)} for c in checkouts],
        }
        (self.reports / f"{run_id}.json").write_text(json.dumps(body), encoding="utf-8")
        return run_id

    def subagent(
        self,
        run_id: str | None,
        *,
        model="claude-haiku-5-5",
        finished=True,
        agent_type="smoke-runner",
        in_tool_result=True,
        transcript=True,
        meta_flag=True,
    ) -> str:
        """A smoke-runner's files; returns its agent ID (the CLI's background task ID).

        ``meta_flag=False`` is the CLI's shape: no finished flag in the meta file.
        """
        self.subagents.mkdir(parents=True, exist_ok=True)
        name = f"agent-a{uuid4().hex[:16]}"
        meta = {"agentType": agent_type, "isBuiltIn": False, "requestShape": "background"}
        if finished and meta_flag:
            meta["finished"] = True
        (self.subagents / f"{name}.meta.json").write_text(json.dumps(meta), encoding="utf-8")
        if not transcript:
            return name.removeprefix("agent-")
        output = f"run_id: {run_id}\nresult: passed" if run_id else ""
        lines = [
            {"type": "user", "message": {"role": "user", "content": "Run: smoke"}},
            {
                "type": "assistant",
                "message": {
                    "role": "assistant",
                    "model": model,
                    "stop_reason": "tool_use",
                    "content": [{"type": "tool_use", "name": "PowerShell", "input": {}}],
                },
            },
            {
                "type": "user",
                "message": {
                    "role": "user",
                    "content": [
                        {
                            "type": "tool_result",
                            "content": output if in_tool_result else "result: passed",
                        }
                    ],
                },
            },
            {
                "type": "assistant",
                "message": {
                    "role": "assistant",
                    "model": model,
                    "stop_reason": "end_turn",
                    "content": [{"type": "text", "text": f"run_id: {run_id}"}],
                },
            },
        ]
        if not finished:
            lines = lines[:2]  # still waiting for its command
        (self.subagents / f"{name}.jsonl").write_text(
            "\n".join(json.dumps(line) for line in lines), encoding="utf-8"
        )
        return name.removeprefix("agent-")

    def turn(self, *entries: dict) -> None:
        """Appends one user turn followed by these transcript entries."""
        lines = [{"type": "user", "message": {"role": "user", "content": "please do it"}}]
        with open(self.transcript, "a", encoding="utf-8") as out:
            out.write("".join(json.dumps(line) + "\n" for line in [*lines, *entries]))

    def say(self, text: str = "", tool: dict | None = None) -> None:
        """Appends one user turn and the assistant's last message to the main transcript."""
        content = [{"type": "text", "text": text}] if text else []
        if tool:
            content.append({"type": "tool_use", **tool})
        lines = [
            {"type": "user", "message": {"role": "user", "content": "please do it"}},
            {"type": "assistant", "message": {"role": "assistant", "content": content}},
        ]
        with open(self.transcript, "a", encoding="utf-8") as out:
            out.write("".join(json.dumps(line) + "\n" for line in lines))


@pytest.fixture
def session(tmp_path, monkeypatch):
    monkeypatch.delenv("CLAUDE_PROJECT_DIR", raising=False)
    value = Session(tmp_path)
    value.start()
    return value


def is_block(result) -> bool:
    return isinstance(result, dict) and result.get("decision") == "block"


# ------------------------------------------------------------- no change


def test_no_app_change_allows(session):
    assert session.stop() is None


def test_a_docs_only_change_allows(session):
    (session.api / "README.md").write_text("notes\n", encoding="utf-8")
    (session.api / "docs").mkdir()
    (session.api / "docs/x.py").write_text("x = 1\n", encoding="utf-8")
    assert session.stop() is None


def test_a_missing_state_file_baselines_and_allows(session):
    gate.state_path(session.ws, session.id).unlink()
    session.edit(tool=None)  # made before the hooks were installed
    result = session.stop()
    assert not is_block(result) and "started late" in result["systemMessage"]
    assert session.stop() is None  # the edit predates the new baseline


def test_reverting_the_change_allows(session):
    session.edit()
    session.edit("value = 1\n")
    assert session.stop() is None


# ------------------------------------------------------------- missing run


def test_an_app_change_without_a_run_blocks_with_the_remote_command(session):
    """A7: the block names the remote command; the local subagent is the asked-for alternative.

    Requirements: remote smoke plan A7 and its decision that remote runs need no
    subagent while local runs keep the smoke-runner rule.
    """
    session.edit()
    result = session.stop()
    assert is_block(result)
    reason = result["reason"]
    remote = f'scripts{os.sep}smoke_remote.py run --workspace "{session.ws}"'
    assert f'{remote} --checkout "{session.api}"' in reason
    assert "run_in_background" in reason
    assert reason.index("smoke_remote.py") < reason.index("smoke-runner")
    assert 'subagent_type "smoke-runner"' in reason
    assert f'scripts{os.sep}smoke.py" run --workspace "{session.ws}"' in reason


def test_the_block_says_to_pass_the_remote_command_to_powershell_as_written(session):
    """A11: agents told only the command ran it with Bash or added & and quotes.

    Both forms were denied in headless trials on 2026-12-11, because the allow rule
    matches only the bare PowerShell form; with this sentence they used it as written.

    Requirements: remote smoke plan A11 and step 11.
    """
    session.edit()
    reason = session.stop()["reason"]
    sentence = "Pass this command to the PowerShell tool exactly as written, without adding & or quotes"
    assert sentence in reason
    assert reason.index(sentence) < reason.index("smoke_remote.py run")


def test_a_workspace_path_that_needs_quotes_says_the_command_asks(tmp_path):
    """No allow rule can match the quoted form, so the gate says it will ask.

    Requirements: remote smoke plan step 11.
    """
    workspace = tmp_path / "my workspace"
    (workspace / "keep-delivery").mkdir(parents=True)
    advice = gate.as_written(workspace)
    assert "PowerShell tool" in advice and "asks for permission" in advice
    assert "exactly as written" not in advice


def test_a_missing_run_blocks_every_stop_up_to_the_safety_limit(session):
    session.edit()
    for _ in range(gate.MAX_MISSING_BLOCKS):
        assert is_block(session.stop(stop_hook_active=True))
    result = session.stop(stop_hook_active=True)
    assert not is_block(result) and "reminders" in result["systemMessage"]


def test_reminders_are_capped_per_session_across_code_states(session):
    """A4, A5: five reminders per session, not per code state; one notice, then silence.

    Requirements: smoke gate load plan A4 and A5; retro P3 (2026-12-09).
    """
    for value in range(2, 2 + gate.MAX_MISSING_BLOCKS):
        session.edit(f"value = {value}\n")
        assert is_block(session.stop())
    session.edit("value = 100\n")
    result = session.stop()
    assert not is_block(result) and "reminders" in result["systemMessage"]
    session.edit("value = 101\n")
    assert session.stop() is None
    assert session.stop() is None


def test_counts_from_an_older_state_file_add_up(session):
    """A6: a session file the earlier gate wrote (counts per code state) keeps working.

    Requirements: smoke gate load plan A6.
    """
    path = gate.state_path(session.ws, session.id)
    saved = json.loads(path.read_text(encoding="utf-8"))
    saved["missing_blocks"] = {"0123456789abcdef": gate.MAX_MISSING_BLOCKS - 1}
    path.write_text(json.dumps(saved), encoding="utf-8")
    session.edit()
    assert is_block(session.stop())
    result = session.stop()
    assert not is_block(result) and "reminders" in result["systemMessage"]


# ------------------------------------------------------------- worktrees and task folders


def remote_line(session, *paths: Path) -> str:
    named = "".join(f' --checkout "{path}"' for path in paths)
    return f'smoke_remote.py run --workspace "{session.ws}"{named}'


def test_a_worktree_edited_without_a_run_blocks_with_its_remote_command(session):
    """A7: worktree changes need a run again, and only the remote command can test them.

    Requirements: remote smoke plan A7 and its decision that worktree changes need a
    run again, superseding the load plan's A1 (one notice) for this session's edits.
    """
    worktree = session.worktree()
    session.edit(path=worktree / "src/app.py")
    result = session.stop()
    assert is_block(result)
    assert remote_line(session, worktree) in result["reason"]
    assert "smoke-runner" not in result["reason"]  # the local stack can't load a worktree
    assert f'--checkout "{session.api}"' not in result["reason"]


def test_a_covering_remote_report_allows_without_a_subagent(session):
    """A7: a passed GitHub run with ``stack_includes_change: yes`` covers its task folder."""
    worktree = session.worktree()
    session.edit(path=worktree / "src/app.py")
    session.remote_report(worktree)
    assert session.stop() is None


def test_a_covering_remote_report_allows_a_main_checkout_change(session):
    """A7: the workspace root's checkouts are covered by a remote run as well."""
    session.edit()
    session.remote_report(session.api)
    assert session.stop() is None


def test_a_remote_run_that_did_not_prove_its_content_does_not_count(session):
    """Plan step 8: ``stack_includes_change: no`` means the runner didn't test this content."""
    session.edit()
    run_id = session.remote_report(session.api, included="no")
    result = session.stop()
    assert is_block(result)
    assert f"Smoke run {run_id} passed but didn't show" in result["reason"]


def test_a_remote_run_in_progress_allows_without_counting(session):
    """A7: a live client younger than the wait limit holds the gate open."""
    session.edit()
    session.remote_run(session.api)
    assert session.stop() is None
    saved = json.loads(gate.state_path(session.ws, session.id).read_text())
    assert saved["missing_blocks"] == {}


def finished_pid() -> int:
    """The ID of a process that has ended."""
    child = subprocess.Popen([sys.executable, "-c", "pass"])
    child.wait(timeout=60)
    return child.pid


def test_a_remote_run_whose_client_died_blocks_and_names_the_wait_command(session):
    """A7: a record whose client process is gone is no run in progress."""
    session.edit()
    run_id = session.remote_run(session.api, pid=finished_pid())
    result = session.stop()
    assert is_block(result)
    assert f'smoke_remote.py wait --workspace "{session.ws}" --run-id {run_id}' in result["reason"]


def test_a_remote_run_past_the_wait_limit_blocks(session):
    """A7: a live client older than the wait limit no longer counts as in progress."""
    session.edit()
    session.remote_run(session.api, age=state.REMOTE_WAIT_SECONDS + 1)
    assert is_block(session.stop())


def test_a_remote_run_for_older_content_does_not_count(session):
    """A7: a run for other content that this session didn't start doesn't hold the gate open."""
    session.edit()
    session.remote_run(session.api)
    session.edit("value = 3\n")
    assert is_block(session.stop())


@pytest.mark.parametrize("result", ["failed", "partial", "blocked"])
def test_a_remote_run_that_did_not_pass_blocks_once(session, result):
    """A7, A9: a failed run or GitHub trouble sends the agent back once, then lets it stop."""
    worktree = session.worktree()
    session.edit(path=worktree / "src/app.py")
    included = "no" if result == "blocked" else "yes"
    run_id = session.remote_report(worktree, result=result, included=included)
    first = session.stop()
    assert is_block(first)
    assert f"Smoke run {run_id} {result}" in first["reason"]
    assert "don't start the local stack" in first["reason"]
    assert session.stop() is None


def test_content_changed_after_a_remote_run_needs_another_run(session):
    worktree = session.worktree()
    session.edit(path=worktree / "src/app.py")
    session.remote_report(worktree)
    session.edit("value = 3\n", path=worktree / "src/app.py")
    result = session.stop()
    assert is_block(result) and "covered older code" in result["reason"]


def test_two_task_folders_of_one_repository_need_one_run_each(session):
    """A7: one command per task folder, and each folder's own report covers it."""
    one, two = session.worktree("one"), session.worktree("two")
    session.edit(path=one / "src/app.py")
    session.edit("value = 3\n", path=two / "src/app.py")
    result = session.stop()
    assert is_block(result)
    assert remote_line(session, one) in result["reason"]
    assert remote_line(session, two) in result["reason"]
    session.remote_report(one)
    result = session.stop()
    assert is_block(result)
    assert remote_line(session, two) in result["reason"]
    assert remote_line(session, one) not in result["reason"]
    session.remote_report(two)
    assert session.stop() is None


def test_a_mixed_change_needs_a_run_for_the_root_and_for_the_worktree(session):
    """A7: a local smoke-runner run covers the main checkouts but can't test a worktree."""
    worktree = session.worktree()
    session.edit(path=worktree / "src/app.py")
    session.edit()
    result = session.stop()
    assert is_block(result)
    assert remote_line(session, session.api) in result["reason"]
    assert remote_line(session, worktree) in result["reason"]
    session.subagent(session.report())  # a local run: covers the main keep-api only
    result = session.stop()
    assert is_block(result)
    assert remote_line(session, worktree) in result["reason"]
    assert remote_line(session, session.api) not in result["reason"]
    session.remote_report(worktree)
    assert session.stop() is None


def test_one_command_names_every_checkout_this_session_changed_in_its_folder(session):
    """A7: one command names every checkout of its folder that this session changed."""
    domain = session.ws / "keep-domain"
    make_repo(domain)
    gate.state_path(session.ws, session.id).unlink()
    session.start()
    one = session.ws / ".wt/one"
    git(session.api, "worktree", "add", "-q", str(one / "keep-api"), "-b", "one")
    git(domain, "worktree", "add", "-q", str(one / "keep-domain"), "-b", "one")
    session.edit(path=one / "keep-api/src/app.py")
    session.edit(path=one / "keep-domain/src/app.py")
    reason = session.stop()["reason"]
    assert reason.count("smoke_remote.py run") == 1
    assert remote_line(session, one / "keep-api", one / "keep-domain") in reason or remote_line(
        session, one / "keep-domain", one / "keep-api"
    ) in reason


@pytest.mark.parametrize("where", ["main", "worktree"])
def test_a_checkout_named_in_a_shell_command_and_then_edited_blocks(session, where):
    """A7: the mark is set on every edit, also in a checkout a shell command named first.

    Requirements: remote smoke plan A7 and step 10 (``on_pre_tool_use`` used to return
    early for a checkout it had already recorded).
    """
    target = session.api if where == "main" else session.worktree()
    session.shell(f'git -C "{target.as_posix()}" status')
    session.edit("value = 4\n", path=target / "src/app.py", tool=None)  # a shell command's change
    assert not is_block(session.stop())
    session.edit("value = 5\n", path=target / "src/app.py")
    result = session.stop()
    assert is_block(result) and remote_line(session, target) in result["reason"]


def test_an_edit_of_an_ignored_file_does_not_mark_the_checkout(session):
    """A8: ignored files aren't content, so editing them doesn't make this session answer."""
    (session.api / ".gitignore").write_text(".local/\n", encoding="utf-8")
    git(session.api, "add", ".gitignore")
    git(session.api, "commit", "-q", "-m", "ignore .local")
    gate.state_path(session.ws, session.id).unlink()
    session.start()
    (session.api / ".local").mkdir()
    session.edit("{}", path=session.api / ".local/state.json")
    session.edit(tool=None)  # then another session changes app code there
    result = session.stop()
    assert not is_block(result)
    saved = json.loads(gate.state_path(session.ws, session.id).read_text())
    assert saved["edited"] == [] and saved["edit_files"] == {}


def test_a_main_checkout_reached_through_a_link_still_blocks(session, tmp_path):
    """D1: how the workspace path is spelled doesn't change what the gate watches.

    Git reports real paths, so a workspace opened through a junction or symlink must
    still mark and check its main checkouts. Requirements: smoke gate load plan D1
    (review round 1); remote smoke plan step 10.
    """
    link = tmp_path / "linked-ws"
    try:
        if os.name == "nt":
            import _winapi

            _winapi.CreateJunction(str(session.ws), str(link))
        else:
            link.symlink_to(session.ws, target_is_directory=True)
    except (ImportError, AttributeError, OSError) as error:
        pytest.skip(f"this host can't link a directory: {error}")
    payload = {**session.payload(), "session_id": str(uuid4()), "cwd": str(link)}
    assert gate.on_session_start(payload, link) is None
    target = link / "keep-api/src/app.py"
    pre = {**payload, "tool_name": "Edit", "tool_input": {"file_path": str(target)}}
    assert gate.on_pre_tool_use(pre, link) is None
    target.write_text("value = 2\n", encoding="utf-8")
    result = gate.on_stop(payload, link)
    assert is_block(result) and str(link / "keep-api") in result["reason"]


# ------------------------------------------------------------- A8: work this session didn't do


def test_a_worktree_named_in_a_shell_command_and_changed_by_another_session_allows(session):
    """A8: naming a worktree isn't editing it; no upload of someone else's work is suggested."""
    worktree = session.worktree("other")
    session.shell(f'git -C "{worktree.as_posix()}" log -1')
    session.edit(tool=None, path=worktree / "src/app.py")
    result = session.stop()
    assert not is_block(result)
    assert "smoke_remote" not in json.dumps(result)
    assert str(worktree) in result["systemMessage"]  # the user's one notice
    assert session.stop() is None


@pytest.mark.parametrize("docs_edit", [False, True])
def test_main_checkouts_pulled_after_the_session_started_allow(session, docs_edit):
    """A8: replay of 2026-12-10: another session pulled main; this one edited only docs there.

    The gate of that day blocked this stop: the main checkout's content had changed
    since the session started. Requirements: remote smoke plan A8.
    """
    upstream = session.ws.parent / "upstream"
    git(session.ws, "clone", "-q", str(session.api), str(upstream))
    git(upstream, "config", "user.email", "smoke@example.invalid")
    git(upstream, "config", "user.name", "Smoke test")
    (upstream / "src/app.py").write_text("value = 42\n", encoding="utf-8")
    git(upstream, "commit", "-q", "-am", "merged elsewhere")
    git(session.api, "pull", "-q", "--ff-only", str(upstream), "main")  # not this session
    if docs_edit:
        session.edit("notes\n", path=session.api / "README.md")
    result = session.stop()
    assert not is_block(result)
    assert "smoke_remote" not in json.dumps(result)


def pull_other_work(session) -> None:
    """Another session commits ``src/other.py`` elsewhere and keep-api pulls it."""
    upstream = session.ws.parent / "upstream"
    git(session.ws, "clone", "-q", str(session.api), str(upstream))
    git(upstream, "config", "user.email", "smoke@example.invalid")
    git(upstream, "config", "user.name", "Smoke test")
    (upstream / "src/other.py").write_text("other = 1\n", encoding="utf-8")
    git(upstream, "add", "src/other.py")
    git(upstream, "commit", "-q", "-m", "merged elsewhere")
    git(session.api, "pull", "-q", "--ff-only", str(upstream), "main")  # not this session


@pytest.mark.parametrize(("tool", "file"), [("Edit", "src/app.py"), ("Write", "src/new.py")])
def test_an_edit_tool_call_that_wrote_nothing_does_not_mark_the_checkout(session, tool, file):
    """A8: a failed or denied edit (``old_string`` not found, permission refused) is no edit.

    Its PreToolUse hook runs, but the file stays as it was, so a later pull of other
    work into that checkout must not ask this session for a smoke run. Verifier repro
    of 2026-12-11. Requirements: remote smoke plan A8.
    """
    target = session.api / file
    pre = session.payload(tool_name=tool, tool_input={"file_path": str(target)})
    assert gate.on_pre_tool_use(pre, session.ws) is None  # the tool then writes nothing
    pull_other_work(session)
    result = session.stop()
    assert not is_block(result)
    assert "smoke_remote" not in json.dumps(result)
    assert str(session.api) in result["systemMessage"]  # the user's one notice


def test_an_edit_reverted_to_its_earlier_content_does_not_mark_the_checkout(session):
    """A8: an edit undone by a later edit leaves no change of this session behind.

    Verifier repro of 2026-12-11: the stop was allowed, but a pull of other work into
    the checkout afterwards made it block. Requirements: remote smoke plan A8.
    """
    session.edit()
    session.edit("value = 1\n")  # back to the content before the first edit
    assert session.stop() is None
    pull_other_work(session)
    result = session.stop()
    assert not is_block(result)
    assert "smoke_remote" not in json.dumps(result)


def test_a_file_created_by_the_edit_tools_marks_the_checkout(session):
    """A7: a Write of a new app file is a change; only an unchanged file is no edit.

    Requirements: remote smoke plan A7 and A8.
    """
    session.edit("created = 1\n", path=session.api / "src/new.py", tool="Write")
    pull_other_work(session)
    result = session.stop()
    assert is_block(result) and remote_line(session, session.api) in result["reason"]


def test_the_notice_about_unmarked_changes_is_shown_once(session):
    session.edit(tool=None)
    first = session.stop()
    assert not is_block(first) and "not through this session's edit tools" in first["systemMessage"]
    session.edit("value = 3\n", tool=None)
    assert session.stop() is None


def test_a_state_file_from_the_older_gate_counts_from_the_next_edit(session):
    """A7: a session file without edit marks raises nothing; the next edit is marked."""
    path = gate.state_path(session.ws, session.id)
    saved = json.loads(path.read_text(encoding="utf-8"))
    del saved["edited"], saved["edit_files"]
    path.write_text(json.dumps(saved), encoding="utf-8")
    session.edit(tool=None)  # before the new gate: not counted
    assert not is_block(session.stop())
    saved = json.loads(path.read_text(encoding="utf-8"))
    assert saved["edited"] == [] and saved["edit_files"] == {}
    session.edit("value = 3\n")
    assert is_block(session.stop())


def test_checkout_marks_from_the_gate_before_file_records_still_count(session):
    """A7: a session that edited before the gate update is still asked for its run.

    That gate marked the checkout (``edited``) and recorded no files.
    Requirements: remote smoke plan A7.
    """
    path = gate.state_path(session.ws, session.id)
    saved = json.loads(path.read_text(encoding="utf-8"))
    saved["edited"] = [state.path_key(session.api)]
    del saved["edit_files"]
    path.write_text(json.dumps(saved), encoding="utf-8")
    session.edit(tool=None)  # the edit that older gate marked
    result = session.stop()
    assert is_block(result) and remote_line(session, session.api) in result["reason"]


def test_the_hooks_read_an_older_state_file_through_main(session, monkeypatch, capsys):
    """A7: the entry point never fails on an older state file, from start to stop."""
    path = gate.state_path(session.ws, session.id)
    saved = json.loads(path.read_text(encoding="utf-8"))
    del saved["edited"], saved["edit_files"]
    path.write_text(json.dumps(saved), encoding="utf-8")
    edit = session.payload(
        tool_name="Edit", tool_input={"file_path": str(session.api / "src/app.py")}
    )
    for event, payload in (("pre-tool-use", edit), ("stop", session.payload())):
        if event == "stop":
            session.edit(tool=None)
        monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(payload)))
        assert gate.main(["smoke_gate.py", event]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    assert json.loads(captured.out)["decision"] == "block"


def test_a_shell_command_naming_a_worktree_baselines_it(session):
    worktree = session.ws / ".wt/task/keep-api"
    git(session.api, "worktree", "add", "-q", str(worktree), "-b", "task")
    # The path as the shell spells it: Git Bash's /c/... on Windows, the native path elsewhere.
    posix = worktree.as_posix()
    shell_path = "/" + posix[0].lower() + posix[2:] if os.name == "nt" else posix
    for command in (f'cd "{shell_path}" && sed -i s/1/2/ src/app.py', f"git -C {worktree} status"):
        gate.state_path(session.ws, session.id).unlink()
        session.start()
        pre = session.payload(tool_name="Bash", tool_input={"command": command})
        gate.on_pre_tool_use(pre, session.ws)
        saved = json.loads(gate.state_path(session.ws, session.id).read_text())
        assert state.path_key(worktree) in saved["baselines"]


def test_an_untouched_worktree_of_another_session_is_ignored(session):
    """A10: only checkouts this session named are watched besides the main ones."""
    worktree = session.ws / ".wt/other/keep-api"
    git(session.api, "worktree", "add", "-q", str(worktree), "-b", "other")
    session.edit(path=worktree / "src/app.py", tool=None)
    assert session.stop() is None


def test_paths_outside_the_workspace_are_never_watched(session, tmp_path):
    outside = tmp_path / "elsewhere/keep-api"
    make_repo(outside)
    pre = session.payload(tool_name="Write", tool_input={"file_path": str(outside / "src/a.py")})
    gate.on_pre_tool_use(pre, session.ws)
    saved = json.loads(gate.state_path(session.ws, session.id).read_text())
    assert state.path_key(outside) not in saved["baselines"]


# ------------------------------------------------------------- running


def test_a_running_smoke_runner_allows_without_counting(session):
    session.edit()
    session.subagent(None, finished=False)
    assert session.stop() is None
    saved = json.loads(gate.state_path(session.ws, session.id).read_text())
    assert saved["missing_blocks"] == {}


def test_a_live_smoke_lock_allows(session):
    session.edit()
    lock = session.ws / "keep-delivery/.local/smoke/lock"
    lock.parent.mkdir(parents=True, exist_ok=True)
    lock.write_text(json.dumps({"pid": os.getpid(), "started_at": __import__("time").time()}))
    assert session.stop() is None


def background(kind: str, status: str = "running", **fields) -> dict:
    """An entry of the stop payload's ``background_tasks``, as Claude Code 2.1.355 sends it."""
    return {"id": "b1", "type": kind, "status": status, "description": "smoke", **fields}


WS, SPACED_WS = Path("C:/ws"), Path("C:/my ws")  # paths with a space need the & "..." form


@pytest.mark.parametrize(
    "task",
    [
        background("subagent", agent_type="general-purpose"),
        background(
            "shell", command=state.remote_command(WS, WS / "keep-delivery", [WS / "keep-api"])
        ),
        background(
            "shell", command=state.remote_wait_command(SPACED_WS, SPACED_WS / "keep-delivery", "1")
        ),
    ],
    ids=["subagent", "smoke run", "smoke wait with quoted paths"],
)
def test_this_sessions_own_background_work_holds_the_reminder_until_it_ends(session, task):
    """A1: Claude Code wakes the session when this work ends, and that stop is checked again.

    The commands are the ones the gate hands out. Before, a stop seconds after the smoke
    run started was refused, because the client saves its record only after measuring.
    Requirements: smoke gate background work plan A1; retro P3 (2026-12-24).
    """
    session.edit()
    assert session.stop(background_tasks=[task]) is None
    saved = json.loads(gate.state_path(session.ws, session.id).read_text())
    assert saved["missing_blocks"] == {}
    assert is_block(session.stop(background_tasks=[]))


@pytest.mark.parametrize(
    "task",
    [
        background("shell", command="npm run dev -- --port 3100"),
        background("shell", command="python -m pytest tests/unit/test_smoke_remote.py -k run"),
        background("monitor", command="tail -f smoke.log"),
        background("subagent", status="completed", agent_type="general-purpose"),
    ],
    ids=["server", "tests of the smoke client", "monitor", "finished subagent"],
)
def test_other_background_work_does_not_hold_the_reminder(session, task):
    """A2: a server may never end, so waiting for it would switch the gate off.

    Requirements: smoke gate background work plan A2; retro P3 (2026-12-24).
    """
    session.edit()
    assert is_block(session.stop(background_tasks=[task]))


def test_a_failed_run_is_shown_while_background_work_goes_on(session):
    """A3: only the reminder waits for a subagent; a failed run's results never do.

    That holds while another task folder has no run yet, too.
    Requirements: smoke gate background work plan A3.
    """
    session.edit()
    run_id = session.remote_report(session.api, result="failed")
    session.edit(path=session.worktree() / "src/app.py")
    result = session.stop(background_tasks=[background("subagent")])
    assert is_block(result) and f"Smoke run {run_id} failed" in result["reason"]


# ------------------------------------------------------------- covering run


def test_a_passed_run_by_a_haiku_smoke_runner_allows(session):
    session.edit()
    session.subagent(session.report())
    assert session.stop() is None


def test_a_run_by_another_model_does_not_count(session):
    session.edit()
    session.subagent(session.report(), model="claude-opus-5-5")
    result = session.stop()
    assert is_block(result) and "other than Haiku" in result["reason"]


def test_a_run_id_the_subagent_never_saw_from_the_command_does_not_count(session):
    session.edit()
    session.subagent(session.report(), in_tool_result=False)
    assert is_block(session.stop())


def test_a_report_from_another_agent_type_does_not_count(session):
    session.edit()
    session.subagent(session.report(), agent_type="general-purpose")
    assert is_block(session.stop())


def test_an_edit_after_the_run_needs_another_run(session):
    session.edit()
    session.subagent(session.report())
    session.edit("value = 3\n")
    result = session.stop()
    assert is_block(result) and "covered older code" in result["reason"]


def test_a_commit_after_the_run_stays_covered(session):
    session.edit()
    session.subagent(session.report())
    git(session.api, "commit", "-q", "-am", "tested change")
    assert session.stop() is None


def test_a_report_from_older_smoke_tooling_needs_another_run(session):
    session.edit()
    session.subagent(session.report(version=state.ALGORITHM_VERSION + 1))
    result = session.stop()
    assert is_block(result) and "smoke tooling changed" in result["reason"]


@pytest.mark.parametrize("result", ["failed", "partial", "blocked"])
def test_a_covering_run_that_did_not_pass_blocks_once(session, result):
    session.edit()
    run_id = session.report(result=result)
    session.subagent(run_id)
    first = session.stop()
    assert is_block(first)
    assert f"Smoke run {run_id} {result}" in first["reason"]
    assert session.stop() is None


def test_a_cli_runner_without_a_finished_flag_counts_once_its_answer_is_written(session):
    """The Claude Code CLI writes no finished flag; the transcript's final answer shows it."""
    session.edit()
    session.subagent(session.report(), meta_flag=False)
    assert session.stop() is None
    session.edit("value = 3\n")
    failed = session.report(result="failed")
    for path in session.subagents.glob("*"):
        path.unlink()
    session.subagent(None, finished=False, meta_flag=False)
    assert session.stop() is None  # still running
    for path in session.subagents.glob("*"):
        path.unlink()
    session.subagent(failed, meta_flag=False)
    result = session.stop()
    assert is_block(result) and f"Smoke run {failed} failed" in result["reason"]


def test_unreadable_subagent_files_are_named_but_a_github_run_is_still_asked_for(session):
    """Only local evidence depends on subagent files; they no longer excuse the remote run.

    Requirements: remote smoke plan step 10 (remote runs need no subagent); review of
    PR #81: the old "block once, then allow" let a main-checkout change through untested.
    """
    session.edit()
    session.subagent(session.report(), transcript=False)
    first = session.stop()
    assert is_block(first) and "can't read" in first["reason"]
    assert remote_line(session, session.api) in first["reason"]
    assert is_block(session.stop())
    session.remote_report(session.api)
    assert session.stop() is None


def test_an_edited_worktree_removed_without_a_run_blocks_once(session):
    """Review of PR #81: removing the worktree must not skip the gate."""
    worktree = session.worktree()
    session.edit(path=worktree / "src/app.py")
    git(session.api, "worktree", "remove", "--force", str(worktree))
    first = session.stop()
    assert is_block(first) and "no longer exists" in first["reason"]
    assert str(worktree) in first["reason"]
    assert session.stop() is None


def test_an_edited_worktree_removed_after_a_passing_run_allows(session):
    """Also when the report arrives in the second the session started.

    ``received_at`` has whole seconds and the session's ``created_at`` fractions, so a
    report from that same second must still count (it failed on the fast CI runner).
    """
    worktree = session.worktree()
    session.edit(path=worktree / "src/app.py")
    run_id = session.remote_report(worktree)
    report = json.loads((session.reports / f"{run_id}.json").read_text(encoding="utf-8"))
    received = datetime.fromisoformat(report["received_at"]).timestamp()
    path = gate.state_path(session.ws, session.id)
    saved = json.loads(path.read_text(encoding="utf-8"))
    saved["created_at"] = received + 0.9
    path.write_text(json.dumps(saved), encoding="utf-8")
    git(session.api, "worktree", "remove", "--force", str(worktree))
    assert session.stop() is None


def test_a_passing_run_from_before_the_session_does_not_cover_a_removed_worktree(session):
    worktree = session.worktree()
    session.edit(path=worktree / "src/app.py")
    session.remote_report(worktree)
    path = gate.state_path(session.ws, session.id)
    saved = json.loads(path.read_text(encoding="utf-8"))
    saved["created_at"] = time.time() + 60  # the run came a minute before the session
    path.write_text(json.dumps(saved), encoding="utf-8")
    git(session.api, "worktree", "remove", "--force", str(worktree))
    assert is_block(session.stop())


def test_an_edited_worktree_removed_while_its_run_is_live_allows(session):
    worktree = session.worktree()
    session.edit(path=worktree / "src/app.py")
    session.remote_run(worktree)
    git(session.api, "worktree", "remove", "--force", str(worktree))
    assert session.stop() is None


# ------------------------------------------------------------- Q1: waiting for the user


def test_a_question_to_the_user_is_allowed_once_per_code_state(session):
    session.edit()
    session.say("Should I also update the guide? I'm waiting for your answer before I go on.")
    # A stop that passes for the session's own work leaves the allowance for the next one.
    assert session.stop(background_tasks=[background("subagent")]) is None
    assert session.stop() is None
    assert is_block(session.stop())
    session.edit("value = 4\n")
    assert session.stop() is None


def test_a_blocked_wrap_up_counts_as_waiting(session):
    session.edit()
    session.say("Recap.", tool={"name": "mcp__ccd_turn__wrap_up", "input": {"blocked": True}})
    assert session.stop() is None


def test_a_plain_finish_is_not_waiting(session):
    session.edit()
    session.say("Done. All tests pass.")
    assert is_block(session.stop())


@pytest.mark.parametrize(
    "text",
    [
        "Done. Follow-ups: should I push the branch and open PRs?",
        "Changed the handler; let me know if you want the docs updated too.",
        "All checks pass. Would you like me to commit?",
    ],
)
def test_a_final_report_with_a_follow_up_question_is_not_waiting(session, text):
    """Q1 allows only a stop whose last message says it waits for the user's answer."""
    session.edit()
    session.say(text)
    assert is_block(session.stop())


def test_a_wrap_up_question_that_does_not_block_is_not_waiting(session):
    session.edit()
    session.say("Recap.", tool={"name": "mcp__ccd_turn__wrap_up", "input": {"ask": "Commit?"}})
    assert is_block(session.stop())


def test_a_question_answered_earlier_in_the_turn_is_not_waiting(session):
    session.edit()
    ask = {"type": "tool_use", "id": "t1", "name": "AskUserQuestion", "input": {}}
    answer = {"type": "tool_result", "tool_use_id": "t1", "content": "Option A"}
    session.turn(
        {"type": "assistant", "message": {"role": "assistant", "content": [ask]}},
        {"type": "user", "message": {"role": "user", "content": [answer]}},
        {
            "type": "assistant",
            "message": {"role": "assistant", "content": [{"type": "text", "text": "Done."}]},
        },
    )
    assert is_block(session.stop())


# ------------------------------------------------------------- review round 1


def test_a_synthetic_entry_in_a_haiku_runner_still_counts(session):
    """Claude Code writes "<synthetic>" model entries for errors and interrupts."""
    session.edit()
    runner = session.subagent(session.report())
    synthetic = {"type": "assistant", "message": {"model": "<synthetic>", "content": []}}
    with open(session.subagents / f"agent-{runner}.jsonl", "r+", encoding="utf-8") as handle:
        lines = handle.read().splitlines()
        lines.insert(2, json.dumps(synthetic))
        handle.seek(0)
        handle.write("\n".join(lines))
    assert session.stop() is None


def test_parallel_first_touches_of_two_worktrees_are_both_watched(session, monkeypatch):
    """Two subagents' first edits in different worktrees at once: neither baseline is lost."""
    import threading

    trees = [session.ws / ".wt/one/keep-api", session.ws / ".wt/two/keep-api"]
    for tree in trees:
        git(session.api, "worktree", "add", "-q", "--detach", str(tree))
    real = state.fingerprint
    both_loaded = threading.Barrier(2)

    def slow(checkout):
        value = real(checkout)
        both_loaded.wait(timeout=20)
        return value

    monkeypatch.setattr(state, "fingerprint", slow)
    hooks = [
        threading.Thread(
            target=gate.on_pre_tool_use,
            args=(
                session.payload(tool_name="Write", tool_input={"file_path": str(t / "src/app.py")}),
                session.ws,
            ),
        )
        for t in trees
    ]
    for hook in hooks:
        hook.start()
    for hook in hooks:
        hook.join(timeout=60)
    saved = json.loads(gate.state_path(session.ws, session.id).read_text())
    for tree in trees:
        assert state.path_key(tree) in saved["baselines"]


# ------------------------------------------------------------- entry point and A13


def test_bad_input_never_fails_a_hook(monkeypatch, capsys):
    monkeypatch.setattr(sys, "stdin", io.StringIO("not json"))
    assert gate.main(["smoke_gate.py", "stop"]) == 0
    assert capsys.readouterr().out == ""


def test_a_workspace_without_keep_delivery_is_ignored(tmp_path, monkeypatch):
    monkeypatch.delenv("CLAUDE_PROJECT_DIR", raising=False)
    payload = {"session_id": "s", "cwd": str(tmp_path)}
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(payload)))
    assert gate.main(["smoke_gate.py", "stop"]) == 0
