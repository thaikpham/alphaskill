#!/usr/bin/env python3
"""Ask the public API a few questions whose answers are known (.github/workflows/api.yml). Standard library only.

    python3 scripts/check_api.py [--url https://api.alphacolorlab.com] [--wait SECONDS]

Every check is repeated until it passes or SECONDS (default 60) are over: a container that slept needs a moment, a deploy some minutes."""
from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AGENT = {"user-agent": "alphaskill-check", "content-type": "application/json", "accept": "application/json, text/event-stream"}


def ask(url: str, body: dict | None = None):
    req = urllib.request.Request(url, headers=AGENT, data=None if body is None else json.dumps(body).encode())
    with urllib.request.urlopen(req, timeout=30) as r:
        text = r.read().decode("utf-8")
    if text.startswith(("event:", "data:")):  # MCP answers as an event stream
        text = next(line[5:] for line in text.splitlines() if line.startswith("data:"))
    return json.loads(text)


def questions(url: str, version: str, notes: int) -> dict:
    mcp = {"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}}
    kinds = lambda r: {i.get("type") for i in r["issues"]}
    return {
        f"phiên bản {version}": lambda: ask(f"{url}/v1")["version"] == version,
        f"{notes} ghi chú": lambda: ask(f"{url}/v1")["data"]["knowledge_count"] == notes,
        "tra thuật ngữ": lambda: "vùng lấy nét" in json.dumps(ask(f"{url}/v1/lookup_term?text=Focus%20Area"), ensure_ascii=False),
        "bản dịch đúng": lambda: ask(f"{url}/v1/check_translation", {"en": "Focus Area", "vi": "Vùng lấy nét"})["ok"] is True,
        "bản dịch ngược nghĩa": lambda: "opposite" in kinds(ask(f"{url}/v1/check_translation", {"en": "Enable", "vi": "Tắt"})),
        "đo độ rộng": lambda: ask(f"{url}/v1/check_fit", {"text": "Vùng lấy nét", "max_width": 150, "font_w": 27, "font_h": 36})["ratio"] == 1.0,
        "chấm bài": lambda: ask(f"{url}/v1/blog_audit", {"markdown": "# Thử\n\nMột bài ngắn."})["verdict"] == "Thấp",
        "kho kiến thức": lambda: bool(ask(f"{url}/v1/search_knowledge?query=kh%E1%BA%A9u%20%C4%91%E1%BB%99")),
        "MCP": lambda: any(t["name"] == "lookup_term" for t in ask(f"{url}/mcp", mcp)["result"]["tools"]),
    }


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--url", default="https://api.alphacolorlab.com")
    ap.add_argument("--wait", type=float, default=60)
    a = ap.parse_args()
    version = json.loads((ROOT / ".claude-plugin/plugin.json").read_text(encoding="utf-8"))["version"]
    notes = len(list((ROOT / "data-sample/knowledge").rglob("*.md")))
    end, bad = time.monotonic() + a.wait, 0
    for name, check in questions(a.url.rstrip("/"), version, notes).items():
        while True:
            began = time.monotonic()
            try:
                ok, why = check(), "câu trả lời khác mong đợi"
            except (OSError, ValueError, LookupError, TypeError, StopIteration, urllib.error.URLError) as e:
                ok, why = False, f"{type(e).__name__}: {e}"
            took = time.monotonic() - began
            if ok or time.monotonic() > end:
                break
            time.sleep(min(15, max(1, end - time.monotonic())))
        bad += not ok
        print(f"✓ {name} ({took:.1f} s)" if ok else f"✗ {name}: {why}", flush=True)
    return int(bad > 0)


if __name__ == "__main__":
    sys.exit(main())
