"""Data directory resolution for sony-alpha-viet: reads SONY_VN_DATA env, falls back to XDG_DATA_HOME.

Two kinds of data directory:
- full: a complete data set (the private alphaskill-data checkout, data-sample itself). Used as is.
- layer (has overlay.json): only what this user decided or learned; terms, rules and notes come from the plugin's data-sample/,
  so a plugin update reaches every machine. Directories this program creates are layers."""
import json
import os
import shutil
import subprocess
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
                                          ensure_ascii=False), encoding="utf-8")


def ensure_data_dir() -> dict | None:
    """Create DATA if missing (an empty layer over data-sample, under git). A default directory made by an older version is a full copy
    of the sample of that day: split it. Returns the migration report, if any."""
    if DATA.exists():
        if DATA_SOURCE.startswith("mặc định") and SAMPLE.is_dir() and not (DATA / MARKER).exists() and (DATA / "glossary.json").exists() \
                and not _has_remote(DATA):
            return split_copy(DATA, SAMPLE)
        return None
    DATA.mkdir(parents=True, exist_ok=True)
    if SAMPLE.is_dir():
        _mark(DATA)
    try:  # ignore failure if git missing
        subprocess.run(["git", "init"], cwd=DATA, capture_output=True, check=False)
    except OSError:
        pass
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
        tmp.write_text(merge.dumps(name, obj), encoding="utf-8")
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
