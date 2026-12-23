"""Whose installation is this? Two settings let one package serve everybody and its owner:
- voice: "neutral" (a fair adviser, the default) or "sony" (the brand voice of references/sony-core-principles.md)
- tools: which special tool groups are shown besides the common ones. Every tool costs the assistant attention in every conversation.
First match wins: environment ($SONY_VN_VOICE, $SONY_VN_TOOLS), config.json ("voice", "tools"), then: a complete private data set of one's own
(the alphaskill-data checkout) means its owner is working, with the Sony voice and every tool; anybody else gets the neutral, short version."""
from __future__ import annotations

import json
import os

from . import paths

VOICES = {"neutral": "voice-neutral.md", "sony": "sony-core-principles.md"}
GROUPS = {
    "xls": ("xls_read", "xls_write", "xls_review", "xls_apply_agreed"),
    "colorlab": ("colorlab_article", "colorlab_html", "colorlab_pack"),
    "obsidian": ("obsidian_export", "obsidian_import", "obsidian_audit_note"),
    "docs": ("ingest_docs", "ingest_helpguide", "search_docs", "docs_term_report"),
}


def owner() -> bool:
    """A full data set in a folder the user named. The plugin's own sample and a layer over it do not count."""
    if not paths.DATA_SOURCE.startswith(("env ", "config ")) or (paths.DATA / paths.MARKER).exists():
        return False
    return (paths.DATA / "glossary.json").exists() and paths.DATA.resolve() != paths.SAMPLE.resolve()


def _setting(name: str):
    return os.environ.get(f"SONY_VN_{name.upper()}") or paths.config().get(name) or ""


def voice() -> str:
    v = str(_setting("voice")).strip().lower()
    return v if v in VOICES else "sony" if owner() else "neutral"


def groups() -> set[str]:
    """The special groups that are shown."""
    want = _setting("tools")
    names = {x.strip().lower() for x in (want.split(",") if isinstance(want, str) else map(str, want)) if x.strip()}
    if "all" in names or not names and owner():
        return set(GROUPS)
    if names:
        return names & set(GROUPS)
    return {"obsidian"} if paths.config().get("vault") else set()


def hidden() -> dict[str, tuple]:
    return {g: names for g, names in GROUPS.items() if g not in groups()}


def save(name: str, value: str) -> dict:
    """Write one setting to config.json; "" or "auto" removes it. Returns the whole configuration."""
    value = value.strip().lower()
    if name == "voice" and value not in (*VOICES, "", "auto"):
        raise ValueError("voice: " + " | ".join(VOICES) + " | auto")
    if name == "tools" and (wrong := {x.strip() for x in value.split(",")} - {*GROUPS, "all", "common", "auto", ""}):
        raise ValueError(f"tools: all | common | auto | {','.join(GROUPS)} (không có: {', '.join(sorted(wrong))})")
    if name not in ("voice", "tools"):
        raise ValueError("chỉ có hai thiết lập: voice, tools")
    if paths.CONFIG.exists() and not paths.config() and paths.CONFIG.read_text(encoding="utf-8").strip() not in ("", "{}"):
        raise ValueError(f"{paths.CONFIG} không đọc được; sửa file đó trước")
    out = {k: v for k, v in paths.config().items() if k != name}
    if value not in ("", "auto"):
        out[name] = value
    paths.CONFIG.parent.mkdir(parents=True, exist_ok=True)
    tmp = paths.CONFIG.with_suffix(".tmp")
    tmp.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    tmp.replace(paths.CONFIG)
    return out
