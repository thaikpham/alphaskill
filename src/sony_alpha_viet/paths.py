"""Data directory resolution for sony-alpha-viet: reads SONY_VN_DATA env, falls back to XDG_DATA_HOME.

Two kinds of data directory:
- full: a complete data set (the private alphaskill-data checkout, data-sample itself). Used as is.
- layer (has overlay.json): only what this user decided or learned; terms, rules and notes come from the plugin's data-sample/,
  so a plugin update reaches every machine. Directories this program creates are layers."""
import collections
import contextlib
import errno
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

# Data directory, first match wins:
#   1. $SONY_VN_DATA
#   2. "data" in $XDG_CONFIG_HOME/sony-alpha-viet/config.json (~/.config/…) — works in shells that don't load ~/.bashrc
#   3. $XDG_DATA_HOME/sony-alpha-viet/data (~/.local/share/…), created on first use
CONFIG = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "sony-alpha-viet" / "config.json"
SAMPLE = Path(__file__).resolve().parents[2] / "data-sample"  # ships with the plugin
MARKER = "overlay.json"


def config() -> dict:
    try:
        out = json.loads(CONFIG.read_text(encoding="utf-8"))
        return out if isinstance(out, dict) else {}
    except (OSError, ValueError):
        return {}


def _resolve() -> tuple[Path, str]:
    if os.environ.get("SONY_VN_DATA"):
        return Path(os.environ["SONY_VN_DATA"]).expanduser(), "env SONY_VN_DATA"
    if config().get("data"):
        return Path(config()["data"]).expanduser(), f"config {CONFIG}"
    return Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share") / "sony-alpha-viet" / "data", "mặc định (dữ liệu mẫu)"


DATA, DATA_SOURCE = _resolve()


def base_for(data: Path) -> Path | None:
    """Plugin data underneath a layer directory; None for a full one."""
    return SAMPLE if (data / MARKER).exists() and SAMPLE.is_dir() else None


def data_file(data: Path, name: str) -> Path:
    """The user's copy of a file if there is one, else the plugin's."""
    base = base_for(data)
    return base / name if base and not (data / name).exists() else data / name


def _mark(data: Path):
    (data / MARKER).write_text(json.dumps({"version": 1, "note": "Chỉ chứa phần đã học; dữ liệu gốc nằm trong plugin (data-sample/)."},
                                          ensure_ascii=False), encoding="utf-8", newline="\n")


def utf8_console() -> None:
    """Vietnamese in a terminal or a pipe whose code page has no such letters (cp1252 on Windows): print it, never stop with an error."""
    for s in (sys.stdin, sys.stdout, sys.stderr):
        if (getattr(s, "encoding", None) or "utf-8").lower().replace("-", "") != "utf8" and hasattr(s, "reconfigure"):
            s.reconfigure(encoding="utf-8", errors="replace")


# ---------------- one writer at a time, across processes ----------------
_THREADS: dict = collections.defaultdict(threading.RLock)  # lock file -> the threads of this process queue here first
_HELD: dict = {}  # lock file -> held by this process now


def _lock(f) -> bool:
    """Take the lock without waiting. False: someone else has it. Raises OSError where the file system has no locks."""
    try:
        try:
            import fcntl
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except ImportError:  # Windows
            import msvcrt
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        return True
    except OSError as e:
        if e.errno in (errno.EAGAIN, errno.EACCES, errno.EDEADLK, 36):  # 36: EDEADLOCK on Windows
            return False
        raise


@contextlib.contextmanager
def locked(path: Path, wait: float = 30):
    """Hold `path` as a lock between processes; the system lets go of it when a process dies. The same process may take it again inside.
    Where a lock cannot be made (read-only folder, network drive without locks) the work goes on without one."""
    with _THREADS[path]:
        if _HELD.get(path):
            yield
            return
        try:
            f = open(path, "a")
        except OSError:
            yield
            return
        with f:  # closing the file releases the lock
            end = time.monotonic() + wait
            try:
                while not _lock(f):
                    if time.monotonic() > end:
                        raise TimeoutError("một phiên khác đang giữ dữ liệu quá lâu; thử lại sau")
                    time.sleep(0.02)
            except TimeoutError:
                raise
            except OSError:
                pass
            _HELD[path] = True
            try:
                yield
            finally:
                _HELD[path] = False


def git_dir(data: Path) -> Path | None:
    g = data / ".git"
    if g.is_file():  # submodule or worktree: "gitdir: <path>"
        g = data / g.read_text(encoding="utf-8").removeprefix("gitdir:").strip()
    return g if g.is_dir() else None


def exclusive(data: Path):
    """Around "read the data files, change them, write them back". Two open sessions share these files: without this the second save drops
    what the first one learned. Never held while waiting for the network."""
    return locked((git_dir(data) or data) / "sony-alpha-viet.data.lock")  # inside .git when there is one, so it is never committed


OWN = ("glossary.json", "rules.json", "exceptions.json", "keep_english.json", "tm.jsonl", "feedback.jsonl", "lessons.jsonl", "rules.md", "knowledge")


def ensure_data_dir() -> dict | None:
    """Create DATA if missing (an empty layer over data-sample, under git). A folder that is there but holds no data yet, like the clone of a
    new private repo, becomes a layer too. A default directory made by an older version is a full copy of the sample of that day: split it.
    Returns the migration report, if any."""
    if DATA.exists():
        if not SAMPLE.is_dir() or not DATA.is_dir() or (DATA / MARKER).exists():
            return None
        with exclusive(DATA):
            if (DATA / MARKER).exists():  # another session was faster
                return None
            if DATA_SOURCE.startswith("mặc định") and (DATA / "glossary.json").exists() and not _has_remote(DATA):
                return split_copy(DATA, SAMPLE)
            if not any((DATA / n).exists() for n in OWN):
                with contextlib.suppress(OSError):  # read-only: lookups will find nothing, as data_info shows
                    _mark(DATA)
        return None
    # Built aside, then given its name in one step: a second session must never see it without .git, or the two would use different lock files.
    DATA.parent.mkdir(parents=True, exist_ok=True)
    new = Path(tempfile.mkdtemp(prefix=f"{DATA.name}.new-", dir=DATA.parent))
    if SAMPLE.is_dir():
        _mark(new)
    try:  # ignore failure if git missing
        subprocess.run(["git", "init"], cwd=new, capture_output=True, check=False)
    except OSError:
        pass
    try:
        new.rename(DATA)
    except OSError:
        shutil.rmtree(new, ignore_errors=True)
        if not DATA.is_dir():  # not because another session was faster
            raise
    return None


def _has_remote(data: Path) -> bool:
    """A clone of some data repo is a full data set, wherever it lives."""
    try:
        return "[remote " in (data / ".git" / "config").read_text(encoding="utf-8")
    except OSError:
        return (data / ".git").is_file()  # submodule or worktree


def split_copy(data: Path, sample: Path) -> dict:
    """Turn an old full copy into a layer: keep the user's decisions, drop what was only a stale copy of plugin data.
    The whole old directory is saved next to it first."""
    from . import merge
    backup = data.with_name(f"{data.name}-backup-{time.strftime('%Y%m%d-%H%M%S')}")
    shutil.copytree(data, backup)
    git_head = data / ".git" / "HEAD"
    made = git_head.stat().st_mtime if git_head.exists() else 0  # the copy was made just before `git init`
    edited = lambda f: f.stat().st_mtime > made + 2
    read = lambda root, name: merge.parse(name, (root / name).read_text(encoding="utf-8") if (root / name).exists() else "")

    def write(name, obj):
        tmp = data / f"{name}.tmp"
        tmp.write_text(merge.dumps(name, obj), encoding="utf-8", newline="\n")
        tmp.replace(data / name)

    base, old = read(sample, "glossary.json"), read(data, "glossary.json")
    known = {g["en"].lower() for g in base}
    by_user = lambda g: g.get("source") == "user" or g.get("updated") or g["en"].lower() not in known
    gloss = [g for g in merge.own_part("glossary.json", base, old) if by_user(g)]

    base, old = read(sample, "rules.json"), read(data, "rules.json")
    ref = {s["id"]: s for s in base.get("substitutions", [])}
    subs, taken = [], set(ref) | {s["id"] for s in old.get("substitutions", [])}
    for s in old.get("substitutions", []):
        b = ref.get(s["id"])
        if b and s["pattern"] != b["pattern"] and s.get("learned_from"):  # the same number was given to a newer plugin rule
            n = 1
            while f"{s['id']}-{n}" in taken:
                n += 1
            taken.add(f"{s['id']}-{n}")
            subs.append({**s, "id": f"{s['id']}-{n}"})
        elif not b and s.get("source") in ("learned", "user"):  # any other is a rule the plugin has since dropped
            subs.append(s)
        elif not b:
            continue
        elif s.get("disabled") and not b.get("disabled"):  # switched off here: keep that, on the plugin's current text
            subs.append({**b, **{k: v for k, v in s.items() if k.startswith("disabled")}})
    rules = merge.own_part("rules.json", base, {**old, "substitutions": subs, "banned": [x for x in old.get("banned", []) if x.get("source") == "user"]})
    keep = merge.own_part("keep_english.json", read(sample, "keep_english.json"), read(data, "keep_english.json"))
    keep = [k for k in keep if edited(data / "keep_english.json")]

    dropped = []
    for name in ("exceptions.json", "rules.md"):  # read-only for the engine: only different when edited by hand
        f = data / name
        if f.exists() and (not edited(f) or f.read_bytes() == (sample / name).read_bytes()):
            f.unlink()
            dropped.append(name)
    for f in sorted((data / "knowledge").rglob("*.md")):
        src = sample / f.relative_to(data)
        if not edited(f) or src.exists() and f.read_bytes() == src.read_bytes():
            f.unlink()
            dropped.append(f.relative_to(data).as_posix())
    write("glossary.json", gloss)
    write("rules.json", rules)
    write("keep_english.json", keep)
    _mark(data)
    return {"backup": str(backup), "kept": {"terms": len(gloss), "rules": len(rules.get("substitutions", [])), "keep_english": len(keep)},
            "now_from_plugin": len(dropped)}
