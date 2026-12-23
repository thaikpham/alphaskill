"""Keep the learned memory in its git remote (alphaskill-data): pull when a session starts, push when it ends (or as it goes: keep_in_step).

Only for a data directory that is its own git checkout with a remote; never the repo around it. Off: SONY_VN_SYNC=0 or "sync": false in
config.json. Both sides changed → the data files are merged item by item (merge.py); notes and rules.md are left to git, and a conflict there
stops the merge without changing anything.

    python -m sony_alpha_viet.sync status | pull | push | end"""
from __future__ import annotations

import contextlib
import json
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path

from . import merge, paths

MEMORY = (*merge.MERGED, "rules.md", "knowledge", paths.MARKER)  # what `end` saves by itself; other files wait for commit_memory
LAST: dict = {}  # last background pull of this process, shown by data_info


class GitError(Exception):
    pass


def _git(data: Path, *args: str, timeout: int = 30, ok: tuple = (0,)) -> subprocess.CompletedProcess:
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0", "GIT_EDITOR": "true", "LC_ALL": "C"}
    env.setdefault("GIT_SSH_COMMAND", "ssh -oBatchMode=yes")
    try:
        r = subprocess.run(["git", "-c", "core.quotePath=false", *args], cwd=data, capture_output=True, text=True, encoding="utf-8",
                           timeout=timeout, env=env, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise GitError(f"git {args[0]}: {e}") from e
    if ok and r.returncode not in ok:
        raise GitError((r.stderr or r.stdout).strip()[-400:] or f"git {args[0]} lỗi {r.returncode}")
    return r


def _out(data: Path, *args: str) -> str:
    return _git(data, *args).stdout.strip()


def _who(data: Path) -> list[str]:
    """Commits must work on a machine without a git identity."""
    if _git(data, "config", "user.email", ok=()).stdout.strip():
        return []
    return ["-c", "user.name=sony-alpha-viet", "-c", "user.email=sony-alpha-viet@localhost"]


def target(data: Path) -> dict:
    """{"branch", "remote", "remote_branch"} to sync with, or {"why": reason it is off}."""
    if os.environ.get("SONY_VN_SYNC", "").lower() in ("0", "off", "false", "no") or paths.config().get("sync") is False:
        return {"why": "đã tắt đồng bộ (SONY_VN_SYNC hoặc config.json)"}
    try:
        if not data.is_dir() or Path(_out(data, "rev-parse", "--show-toplevel")).resolve() != data.resolve():
            return {"why": "thư mục dữ liệu không phải repo git riêng"}
        branch = _git(data, "symbolic-ref", "--short", "-q", "HEAD", ok=()).stdout.strip()
        if not branch:
            return {"why": "repo dữ liệu không ở trên nhánh nào (detached HEAD)"}
        remote = _git(data, "config", f"branch.{branch}.remote", ok=()).stdout.strip() or "origin"
        if remote not in _out(data, "remote").split():
            return {"why": "repo dữ liệu chưa có remote"}
        up = _git(data, "config", f"branch.{branch}.merge", ok=()).stdout.strip().removeprefix("refs/heads/") or branch
        return {"branch": branch, "remote": remote, "remote_branch": up}
    except GitError as e:
        return {"why": str(e)}


def _one_at_a_time(data: Path):
    """Two sessions may end together. Held during a push, so it is not the lock around the data files (paths.exclusive); that one is only
    ever taken inside this one."""
    return paths.locked(Path(_out(data, "rev-parse", "--absolute-git-dir")) / "sony-alpha-viet.lock", wait=180)


def commit(data: Path, message: str, names: tuple | None = None) -> dict:
    """Commit everything in the data directory, or only `names`. Nothing to commit is fine."""
    what = ["."] if names is None else [n for n in names if (data / n).exists() or _git(data, "ls-files", "--", n).stdout.strip()]
    if not what:
        return {"committed": False}
    _git(data, "add", "-A", "--", *what)
    if _git(data, "diff", "--cached", "--quiet", "--", *what, ok=(0, 1)).returncode == 0:
        return {"committed": False}
    r = _git(data, *_who(data), "commit", "-m", message, "--", *what)
    return {"committed": True, "output": r.stdout.strip()[-500:]}


def _fetch(data: Path, t: dict) -> str:
    """Remote-tracking ref after fetching, '' when the remote does not have the branch yet."""
    ref = f"refs/remotes/{t['remote']}/{t['remote_branch']}"
    r = _git(data, "fetch", "-q", t["remote"], f"+refs/heads/{t['remote_branch']}:{ref}", ok=())
    if r.returncode:
        if "couldn't find remote ref" in r.stderr:
            return ""
        raise GitError(r.stderr.strip()[-400:])
    return ref


def _count(data: Path, spec: str) -> int:
    return int(_out(data, "rev-list", "--count", spec))


def _integrate(data: Path, t: dict, ref: str) -> dict:
    """Bring `ref` into the current branch. No other session writes between saving our side and putting the merged files in place."""
    if not ref or not _count(data, f"HEAD..{ref}"):
        return {"pulled": 0}
    if _git(data, "merge-base", "HEAD", ref, ok=(0, 1)).returncode and _out(data, "rev-parse", "--is-shallow-repository") == "true":
        _git(data, "fetch", "-q", "--unshallow", t["remote"], timeout=120)
    with paths.exclusive(data):
        return _merge_in(data, ref)


def _merge_in(data: Path, ref: str) -> dict:
    commit(data, "Bộ nhớ dịch: lưu trước khi đồng bộ", MEMORY)
    behind = _count(data, f"HEAD..{ref}")
    if not _count(data, f"{ref}..HEAD"):
        _git(data, "merge", "-q", "--ff-only", ref)
        return {"pulled": behind}
    base = _out(data, "merge-base", "HEAD", ref)
    show = lambda rev, name: (lambda r: r.stdout if r.returncode == 0 else None)(_git(data, "show", f"{rev}:{name}", ok=()))
    ready, conflicts = {}, []
    for name in merge.MERGED:
        b, o, th = show(base, name), show("HEAD", name), show(ref, name)
        if o is None or th is None or o == th or b in (o, th):
            continue  # changed on one side only: git takes that side
        got, bad = merge.merge(name, *(merge.parse(name, x) for x in (b, o, th)))
        ready[name] = got
        conflicts += [{"file": name, **c} for c in bad]
    who = _who(data)
    try:
        _git(data, *who, "merge", "--no-commit", "--no-ff", ref, ok=(0, 1))
        for name, got in ready.items():
            (data / name).write_text(merge.dumps(name, got), encoding="utf-8", newline="\n")
            _git(data, "add", "--", name)
        if conflicts:
            now = datetime.now().isoformat(timespec="seconds")
            with open(data / "LEARNING_LOG.md", "a", encoding="utf-8") as f:
                f.writelines(f"- {now} - Đồng bộ: `{c['item']}` khác nhau giữa hai máy, giữ `{c['kept']}`, bỏ `{c['dropped']}`\n" for c in conflicts)
            _git(data, "add", "--", "LEARNING_LOG.md")
        left = _out(data, "diff", "--name-only", "--diff-filter=U").splitlines()
        if left:
            raise GitError("hai máy cùng sửa " + ", ".join(left) + "; hãy tự gộp bằng git trong thư mục dữ liệu")
        _git(data, *who, "commit", "-q", "-m", "Gộp bộ nhớ dịch từ máy khác")
    except GitError:
        _git(data, "merge", "--abort", ok=())
        raise
    return {"pulled": behind, "merged": True, **({"conflicts": conflicts} if conflicts else {})}


def pull(data: Path, lock=None) -> dict:
    """Fetch, then bring the remote's changes in. `lock` is held only while files change, not during the network call."""
    t = target(data)
    if "why" in t:
        return {"ok": True, "enabled": False, "why": t["why"]}
    try:
        ref = _fetch(data, t)
        with lock or contextlib.nullcontext(), _one_at_a_time(data):
            return {"ok": True, "enabled": True, **_integrate(data, t, ref)}
    except (GitError, ValueError, KeyError, OSError) as e:
        return {"ok": False, "enabled": True, "why": str(e)}


def push(data: Path) -> dict:
    """Send commits to the remote, taking in what other machines pushed first."""
    t = target(data)
    if "why" in t:
        return {"ok": True, "enabled": False, "pushed": 0, "why": t["why"]}
    done: dict = {}
    try:
        with _one_at_a_time(data):
            for attempt in range(3):
                ref = _fetch(data, t)
                got = _integrate(data, t, ref)
                done = {k: v for k, v in {**done, **got}.items() if v}
                n = _count(data, f"{ref}..HEAD" if ref else "HEAD")
                if not n:
                    return {"ok": True, "enabled": True, "pushed": 0, **done}
                r = _git(data, "push", "-q", t["remote"], f"HEAD:refs/heads/{t['remote_branch']}", timeout=60, ok=())
                if r.returncode == 0:
                    return {"ok": True, "enabled": True, "pushed": n, "to": f"{t['remote']}/{t['remote_branch']}", **done}
                if attempt == 2 or not any(x in r.stderr for x in ("fetch first", "non-fast-forward", "cannot lock ref")):
                    raise GitError(r.stderr.strip()[-400:])
    except (GitError, ValueError, KeyError, OSError) as e:
        return {"ok": False, "enabled": True, "pushed": 0, "why": str(e), **done}
    return {"ok": False, "enabled": True, "pushed": 0}


def end(data: Path) -> dict:
    """Session over: save what was learned but not committed, and push. Does not go to the network when there is nothing to send."""
    t = target(data)
    if "why" in t:
        return {"ok": True, "enabled": False, "why": t["why"]}
    try:
        with _one_at_a_time(data):
            commit(data, "Bộ nhớ dịch: tự lưu cuối phiên", MEMORY)
        ref = f"refs/remotes/{t['remote']}/{t['remote_branch']}"
        if _git(data, "rev-parse", "-q", "--verify", ref, ok=()).returncode == 0 and not _count(data, f"{ref}..HEAD"):
            return {"ok": True, "enabled": True, "pushed": 0}
    except (GitError, OSError) as e:
        return {"ok": False, "enabled": True, "why": str(e)}
    return push(data)


def status(data: Path) -> dict:
    """Local view, no network."""
    t = target(data)
    if "why" in t:
        return {"enabled": False, "why": t["why"]}
    try:
        ref = f"refs/remotes/{t['remote']}/{t['remote_branch']}"
        known = _git(data, "rev-parse", "-q", "--verify", ref, ok=()).returncode == 0
        return {"enabled": True, "to": f"{t['remote']}/{t['remote_branch']}", "uncommitted": len(_out(data, "status", "--porcelain").splitlines()),
                "not_pushed": _count(data, f"{ref}..HEAD") if known else None, **({"last_pull": LAST} if LAST else {})}
    except GitError as e:
        return {"enabled": True, "why": str(e)}


def start_background_pull(data: Path, lock) -> None:
    """At server start: don't make the client wait for the network. New files are picked up by Store.refresh()."""
    import threading

    def run():
        LAST.update(pull(data, lock))
        if not LAST["ok"]:
            print(f"sony-alpha-viet: không kéo được bộ nhớ: {LAST['why']}", file=sys.stderr)
    threading.Thread(target=run, daemon=True).start()


def save_and_push(data: Path, lock) -> dict:
    """`end` in the middle of a session. Tools wait for `lock`, so a slow or missing network is found out before taking it."""
    t = target(data)
    if "why" in t:
        return {"ok": True, "enabled": False, "why": t["why"]}
    try:
        with lock, _one_at_a_time(data):
            commit(data, "Bộ nhớ dịch: tự lưu", MEMORY)
        if status(data).get("not_pushed") == 0:
            return {"ok": True, "enabled": True, "pushed": 0}
        _fetch(data, t)
    except (GitError, OSError) as e:
        return {"ok": False, "enabled": True, "why": str(e)}
    with lock:
        return push(data)


def keep_in_step(data: Path, lock, every: float = 60) -> None:
    """For apps that never say that a conversation is over: save and push what was learned every minute, and pull every ten."""
    import threading
    import time

    def run():
        n, told = 0, ""
        while True:
            time.sleep(every)
            n += 1
            done = save_and_push(data, lock)
            if done["ok"] and n % 10 == 0:
                done = pull(data, lock)
            why = "" if done["ok"] else done.get("why", "")
            if why and why != told:
                print(f"sony-alpha-viet: chưa đồng bộ được bộ nhớ: {why}", file=sys.stderr)
            told = why
    threading.Thread(target=run, daemon=True).start()


def end_apart() -> None:
    """`end` in a process of its own: a client that stops the server does not wait for a push."""
    apart = {"creationflags": 0x00000008 | 0x00000200} if os.name == "nt" else {"start_new_session": True}  # DETACHED_PROCESS | NEW_PROCESS_GROUP
    subprocess.Popen([sys.executable, "-m", "sony_alpha_viet.sync", "end"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL, **apart)


def main(argv: list[str] | None = None) -> int:
    paths.utf8_console()
    argv = sys.argv[1:] if argv is None else argv
    todo = {"status": status, "pull": pull, "push": push, "end": end}
    if len(argv) != 1 or argv[0] not in todo:
        print("dùng: python -m sony_alpha_viet.sync status | pull | push | end", file=sys.stderr)
        return 2
    out = todo[argv[0]](paths.DATA)
    print(json.dumps(out, ensure_ascii=False, indent=1))
    return 0 if out.get("ok", True) else 1


if __name__ == "__main__":
    sys.exit(main())
