"""Shared smoke state: app repo checkouts and their content fingerprints.

``scripts/smoke.py`` records which code a smoke run covered, and
``scripts/smoke_gate.py`` (the finish gate) decides whether a session's changes
are covered. Both use this module, so they always agree on what changed.

* An *app repo checkout* is a git checkout of any workspace repository except
  ``keep-design``: a main child repository or one of its git worktrees.
* An *app change* is a content change outside the excluded paths below. Docs,
  CI files and agent files don't need a smoke run.
* The *fingerprint* is a SHA-256 over ``path -> blob id`` of the working tree
  (tracked and untracked, not ignored), each blob id being the one ``git add``
  would store, line-ending rules included. It depends on content only, so a commit
  of already-tested content keeps the fingerprint. ``ALGORITHM_VERSION`` changes
  whenever the algorithm or the excluded paths change, which invalidates older
  reports.

Standard library only: the gate runs from Claude Code hooks with any Python 3.11+.
"""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

ALGORITHM_VERSION = 1
NON_APP_REPOS = frozenset({"keep-design"})
_EXCLUDED_EVERYWHERE = ("docs/", ".github/", ".claude/")
_EXCLUDED_IN_DELIVERY = ("workspace/", "status/", "qualification/")
_GIT_TIMEOUT = 60
# How long smoke_remote.py waits for GitHub, and the gate for smoke_remote.py. The job
# itself stops after 30 minutes.
REMOTE_WAIT_SECONDS = 40 * 60


@dataclass(frozen=True)
class Checkout:
    """One app repo checkout."""

    path: Path
    repo: str
    main: bool

    @property
    def key(self) -> str:
        return path_key(self.path)


def path_key(path: Path | str) -> str:
    """A stable, case-normalized key for a directory on this machine."""
    return os.path.normcase(os.path.abspath(str(path)))


def is_app_path(repo: str, path: str) -> bool:
    """True when a change to ``path`` (relative, ``/``-separated) needs a smoke run."""
    path = path.replace("\\", "/")
    if path.endswith(".md"):
        return False
    if path.startswith(_EXCLUDED_EVERYWHERE) or "/.claude/" in path:
        return False
    if repo == "keep-delivery" and path.startswith(_EXCLUDED_IN_DELIVERY):
        return False
    return True


def git(root: Path, *args: str, stdin: str | None = None, env: dict[str, str] | None = None) -> str:
    """Run git in ``root``; ``env`` adds variables to this process's environment."""
    result = subprocess.run(
        ["git", "-C", str(root), *args],
        input=stdin,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="surrogateescape",
        timeout=_GIT_TIMEOUT,
        check=False,
        env={**os.environ, **env} if env else None,
    )
    if result.returncode != 0:
        raise RuntimeError(
            f"git {' '.join(args[:2])} failed in {root}: {result.stderr.strip()[:300]}"
        )
    return result.stdout


def checkout_root(path: Path) -> Path | None:
    """The git checkout that contains ``path``, or None."""
    current = Path(os.path.abspath(str(path)))
    if not current.is_dir():
        current = current.parent
    for candidate in (current, *current.parents):
        if (candidate / ".git").exists():
            return candidate
    return None


def describe(root: Path) -> Checkout | None:
    """The app repo checkout at ``root``, or None when it is not one.

    The repository is named by its main checkout (the parent of the git common
    directory), so a worktree such as ``.wt/task/keep-api`` is ``keep-api``.
    """
    try:
        common = git(root, "rev-parse", "--path-format=absolute", "--git-common-dir")
    except (RuntimeError, OSError, subprocess.TimeoutExpired):
        return None
    main = Path(common.strip()).parent
    repo = main.name
    if not repo.startswith("keep-") or repo in NON_APP_REPOS:
        return None
    return Checkout(Path(os.path.abspath(str(root))), repo, path_key(main) == path_key(root))


def workspace_children(workspace: Path) -> list[Checkout]:
    """App checkouts directly under a workspace, main or workspace-worktree alike."""
    found = []
    for child in sorted(Path(workspace).iterdir()):
        if child.is_dir() and child.name.startswith("keep-") and (child / ".git").exists():
            checkout = describe(child)
            if checkout is not None:
                found.append(checkout)
    return found


def inside(path: Path, directory: Path) -> bool:
    child, parent = path_key(path), path_key(directory)
    return child == parent or child.startswith(parent.rstrip("\\/") + os.sep)


def main_checkouts(workspace: Path) -> list[Checkout]:
    """The workspace's main child repositories that are app repos."""
    found = []
    for child in sorted(Path(workspace).iterdir()):
        if (
            child.is_dir()
            and child.name.startswith("keep-")
            and child.name not in NON_APP_REPOS
            and (child / ".git").is_dir()
        ):
            found.append(Checkout(Path(os.path.abspath(str(child))), child.name, True))
    return found


def all_checkouts(workspace: Path) -> list[Checkout]:
    """Main app checkouts plus every git worktree of them."""
    found: dict[str, Checkout] = {}
    for checkout in main_checkouts(workspace):
        found[checkout.key] = checkout
        try:
            listing = git(checkout.path, "worktree", "list", "--porcelain")
        except (RuntimeError, OSError, subprocess.TimeoutExpired):
            continue
        for line in listing.splitlines():
            if not line.startswith("worktree "):
                continue
            path = Path(line[len("worktree ") :])
            if path.is_dir() and path_key(path) not in found:
                found[path_key(path)] = Checkout(
                    Path(os.path.abspath(str(path))), checkout.repo, False
                )
    return list(found.values())


def _changed_paths(root: Path) -> list[str]:
    output = git(
        root,
        "--no-optional-locks",
        "status",
        "--porcelain=v1",
        "-z",
        "--untracked-files=all",
        "--no-renames",
    )
    return [entry[3:] for entry in output.split("\0") if len(entry) > 3]


def _index_blobs(root: Path, env: dict[str, str] | None = None) -> dict[str, str]:
    blobs: dict[str, str] = {}
    for entry in git(root, "ls-files", "-s", "-z", env=env).split("\0"):
        if "\t" not in entry:
            continue
        meta, path = entry.split("\t", 1)
        blobs[path] = meta.split()[1]
    return blobs


def _staged_blobs(root: Path, paths: list[str]) -> dict[str, str]:
    """``path -> blob id`` of the index as it would be after ``git add`` of ``paths``.

    The paths are staged into a throwaway copy of the index with ``--info-only``,
    so git applies its own conversion rules while the real index and the object
    store stay untouched. ``git hash-object`` can't do this: it doesn't read the
    index, so under ``text=auto`` it converts CRLF to LF even for a file whose
    index blob holds CRLF, which ``git add`` keeps.
    """
    if not paths:
        return _index_blobs(root)
    index = git(root, "rev-parse", "--path-format=absolute", "--git-path", "index").strip()
    with tempfile.TemporaryDirectory(prefix="keep-smoke-", ignore_cleanup_errors=True) as scratch:
        env = {"GIT_INDEX_FILE": str(Path(scratch) / "index")}
        if Path(index).is_file():
            # copy2 keeps the index's mtime, which git's racy-entry check needs:
            # a fresh mtime would make a same-size rewrite in the same tick look
            # unchanged, and keep its old blob id.
            shutil.copy2(index, env["GIT_INDEX_FILE"])
        git(
            root,
            "update-index",
            "--add",
            "--info-only",
            "-z",
            "--stdin",
            stdin="\0".join(paths) + "\0",
            env=env,
        )
        return _index_blobs(root, env)


def index_blobs(root: Path, env: dict[str, str] | None = None) -> dict[str, str]:
    """``path -> blob id`` of the checkout's index, or of the one ``env`` names."""
    return _index_blobs(root, env)


def digest(repo: str, blobs: dict[str, str]) -> str:
    """The fingerprint of ``path -> blob id``, app files only."""
    result = hashlib.sha256()
    for path in sorted(blobs):
        if is_app_path(repo, path):
            result.update(f"{path}\0{blobs[path]}\n".encode("utf-8", "surrogateescape"))
    return f"v{ALGORITHM_VERSION}:{result.hexdigest()}"


def fingerprint(checkout: Checkout) -> str:
    """Content fingerprint of the checkout's app files (see the module docstring)."""
    root = checkout.path
    changed = _changed_paths(root)
    present = [path for path in changed if (root / path).is_file()]
    blobs = _staged_blobs(root, present)
    for path in changed:
        if path not in present:
            blobs.pop(path, None)
    return digest(checkout.repo, blobs)


def work_in_progress(checkout: Checkout) -> dict:
    """App changes that are not on origin/main: dirty files and unpushed commits."""
    root = checkout.path
    dirty = [path for path in _changed_paths(root) if is_app_path(checkout.repo, path)]
    newest = 0.0
    for path in dirty:
        try:
            newest = max(newest, (root / path).stat().st_mtime)
        except OSError:
            pass
    try:
        ahead: int | None = int(git(root, "rev-list", "--count", "origin/main..HEAD").strip())
    except (RuntimeError, ValueError):
        ahead = None
    if ahead:
        newest = max(newest, float(git(root, "log", "-1", "--format=%ct").strip() or 0))
    return {
        "dirty": len(dirty),
        "ahead": ahead,
        "newest_change": newest or None,
        "active": bool(dirty) or bool(ahead),
    }


def head(checkout: Checkout) -> dict:
    root = checkout.path
    try:
        branch = git(root, "rev-parse", "--abbrev-ref", "HEAD").strip()
        commit = git(root, "rev-parse", "HEAD").strip()
    except RuntimeError:
        return {"branch": None, "commit": None}
    return {"branch": branch, "commit": commit}


def _delivery_python(stack_delivery: Path) -> Path:
    if os.name != "nt":
        return Path(stack_delivery) / ".venv/bin/python"
    return Path(stack_delivery) / ".venv/Scripts/python.exe"


def smoke_command(workspace: Path, stack_delivery: Path) -> str:
    """The exact PowerShell command the smoke-runner runs.

    The finish gate's message and the bootstrap permission rule both use this
    string, so a rule that allows it matches the command character for character.
    """
    python = _delivery_python(stack_delivery)
    script = Path(stack_delivery) / "scripts/smoke.py"
    return f'& "{python}" "{script}" run --workspace "{Path(workspace)}"'


_BARE_PATH = re.compile(r"[A-Za-z0-9_.:\\/-]+")


def remote_prefix(stack_delivery: Path) -> str:
    """The start of every ``smoke_remote.py`` command the finish gate names.

    Claude Code matches a wildcard PowerShell allow rule only against a command that
    doesn't start with the call operator: ``& "python.exe" "script.py" run *`` never
    matched, ``python.exe script.py run *`` did (CLI 2.1.220, headless ``claude -p``
    runs on 2026-12-11). So the interpreter and script are named bare when their paths
    need no quotes; otherwise the command needs ``& "..."`` and asks for permission.
    """
    python = _delivery_python(stack_delivery)
    script = Path(stack_delivery) / "scripts/smoke_remote.py"
    if _BARE_PATH.fullmatch(str(python)) and _BARE_PATH.fullmatch(str(script)):
        return f"{python} {script}"
    return f'& "{python}" "{script}"'


def remote_command(workspace: Path, stack_delivery: Path, checkouts: list[Path]) -> str:
    """The PowerShell command that runs S1-S4 on GitHub for one task folder's checkouts."""
    named = "".join(f' --checkout "{Path(path)}"' for path in checkouts)
    return f'{remote_prefix(stack_delivery)} run --workspace "{Path(workspace)}"{named}'


def remote_wait_command(workspace: Path, stack_delivery: Path, run_id: str) -> str:
    """The PowerShell command that collects a remote run whose client stopped."""
    return f'{remote_prefix(stack_delivery)} wait --workspace "{Path(workspace)}" --run-id {run_id}'


def remote_rules(stack_delivery: Path) -> list[str]:
    """Permission rules for ``smoke_remote.py run`` and ``wait`` with any arguments.

    The checkout paths vary, so the rules can't be exact; ``smoke_remote.py`` itself
    refuses checkouts outside the workspace and repositories outside the manifest.
    None when the command needs the call operator, which no wildcard rule allows.
    """
    prefix = remote_prefix(stack_delivery)
    if prefix.startswith("&"):
        return []
    return [f"PowerShell({prefix} run *)", f"PowerShell({prefix} wait *)"]


def read_json(path: Path) -> dict | list | None:
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def read_object(path: Path) -> dict | None:
    """A JSON file holding an object, or None."""
    data = read_json(path)
    return data if isinstance(data, dict) else None


def pid_alive(pid) -> bool:
    """True when a process with this ID is running."""
    if not isinstance(pid, int) or pid <= 0:
        return False
    if os.name == "nt":
        import ctypes

        kernel = ctypes.windll.kernel32
        handle = kernel.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
        if not handle:
            return False
        try:
            code = ctypes.c_ulong()
            if not kernel.GetExitCodeProcess(handle, ctypes.byref(code)):
                return False
            return code.value == 259  # STILL_ACTIVE
        finally:
            kernel.CloseHandle(handle)
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


# A holder older than the longest possible run is stale even if its PID was reused.
LOCK_STALE_SECONDS = 660
# A run creates the lock file first and writes its holder right after; until then
# the file is empty, and it is held unless it stays empty this long.
LOCK_WRITE_GRACE_SECONDS = 10


def lock_holder(path: Path, now: float, alive=None) -> dict | None:
    """The live holder recorded in a smoke lock file, or None when free or stale."""
    holder = read_json(path)
    if not isinstance(holder, dict):
        try:
            created = Path(path).stat().st_mtime
        except OSError:
            return None
        if now - created < LOCK_WRITE_GRACE_SECONDS:
            return {"run_id": "starting", "pid": None, "started_at": created}
        return None
    started = holder.get("started_at")
    if not isinstance(started, (int, float)) or now - started > LOCK_STALE_SECONDS:
        return None
    return holder if (alive or pid_alive)(holder.get("pid")) else None
