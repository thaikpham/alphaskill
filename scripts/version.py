#!/usr/bin/env python3
"""One version number for every manifest. Claude Code keeps the installed copy of a plugin until `version` changes, so anything that ships
(code, skill, data) reaches users only with a new number.

    python3 scripts/version.py check [BASE]   same number everywhere; and, against commit BASE, raised if shipped files changed (CI)
    python3 scripts/version.py show           the number
    python3 scripts/version.py notes          its part of CHANGELOG.md, for the GitHub Release
    python3 scripts/version.py bump [X.Y.Z]   write a new number everywhere (default: next patch), date the changelog, rebuild portable/
"""
from __future__ import annotations

import re
import subprocess
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# file: the pattern around its number
PLACES = {
    "pyproject.toml": r'(?m)^(version = ")([^"]+)(")',
    ".claude-plugin/plugin.json": r'("version": ")([^"]+)(")',
    ".claude-plugin/marketplace.json": r'("version": ")([^"]+)(")',
    ".codex-plugin/plugin.json": r'("version": ")([^"]+)(")',
    ".antigravity-plugin/plugin.json": r'("version": ")([^"]+)(")',
    "gemini-extension.json": r'("version": ")([^"]+)(")',
    "uv.lock": r'(name = "sony-alpha-viet"\nversion = ")([^"]+)(")',
}
SHIPPED = ("src/", "skills/", "data-sample/", "hooks/", "hooks.json", ".claude-plugin/", ".codex-plugin/", ".antigravity-plugin/", ".mcp.json", "mcp_config.json",
           "GEMINI.md", "gemini-extension.json", "pyproject.toml", "uv.lock")


def find(name: str, text: str) -> str:
    m = re.search(PLACES[name], text)
    if not m:
        raise SystemExit(f"{name}: không tìm thấy số phiên bản")
    return m.group(2)


def key(v: str) -> tuple[int, ...]:
    if not re.fullmatch(r"\d+\.\d+\.\d+", v):
        raise SystemExit(f"số phiên bản phải có dạng X.Y.Z: {v}")
    return tuple(map(int, v.split(".")))


def git(*args: str) -> str | None:
    r = subprocess.run(["git", "-c", "core.quotePath=false", *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    return r.stdout if r.returncode == 0 else None


def check(base: str = "") -> list[str]:
    found = {n: find(n, (ROOT / n).read_text(encoding="utf-8")) for n in PLACES}
    now, problems = found["pyproject.toml"], []
    if len(set(found.values())) > 1:
        problems.append("số phiên bản không khớp: " + ", ".join(f"{n} {v}" for n, v in found.items()))
    if f"\n## {now} " not in (ROOT / "CHANGELOG.md").read_text(encoding="utf-8"):
        problems.append(f"CHANGELOG.md chưa có mục {now}")
    if not base or set(base) == {"0"}:  # no base: local run, or the first push of a branch
        return problems
    changed, before = git("diff", "--name-only", f"{base}...HEAD"), git("show", f"{base}:pyproject.toml")
    if changed is None or before is None:
        return problems + [f"không đọc được commit gốc {base}"]
    shipped = [f for f in changed.splitlines() if f.startswith(SHIPPED)]
    was = find("pyproject.toml", before)
    if shipped and key(now) <= key(was):
        problems.append(f"đã đổi {len(shipped)} file đi kèm plugin (vd {shipped[0]}) nhưng phiên bản vẫn {now} (gốc: {was}); "
                        "máy đã cài sẽ không nhận bản mới. Chạy: python3 scripts/version.py bump")
    return problems


def show() -> str:
    return find("pyproject.toml", (ROOT / "pyproject.toml").read_text(encoding="utf-8"))


def notes() -> str:
    m = re.search(rf"(?ms)^## {re.escape(show())} [^\n]*\n(.*?)(?=^## |\Z)", (ROOT / "CHANGELOG.md").read_text(encoding="utf-8"))
    if not m or not m.group(1).strip():
        raise SystemExit(f"CHANGELOG.md chưa có mục {show()}")
    return m.group(1).strip()


def bump(new: str = "") -> str:
    old = show()
    a, b, c = key(old)
    new = new or f"{a}.{b}.{c + 1}"
    if key(new) <= key(old):
        raise SystemExit(f"{new} không lớn hơn {old}")
    for name, pattern in PLACES.items():
        p = ROOT / name
        p.write_text(re.sub(pattern, rf"\g<1>{new}\g<3>", p.read_text(encoding="utf-8"), count=1), encoding="utf-8", newline="\n")
    log = ROOT / "CHANGELOG.md"
    text, head = log.read_text(encoding="utf-8"), f"## {new} — {date.today().isoformat()}"
    if "## Unreleased\n" in text:
        text = text.replace("## Unreleased\n", head + "\n", 1)
    else:
        text = text.replace("\n## ", f"\n{head}\n- Cập nhật dữ liệu đi kèm.\n\n## ", 1)
    log.write_text(text, encoding="utf-8", newline="\n")
    subprocess.run([sys.executable, str(ROOT / "scripts/build_portable.py")], cwd=ROOT, check=True)
    return f"{old} → {new}"


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # Windows consoles and pipes: cp1252 has no Vietnamese
    cmd, arg = (sys.argv[1:] + ["", ""])[:2]
    if cmd == "bump":
        print(bump(arg))
    elif cmd in ("show", "notes"):
        print({"show": show, "notes": notes}[cmd]())
    elif cmd == "check":
        bad = check(arg)
        print("\n".join(f"✗ {p}" for p in bad) or "✓ phiên bản khớp")
        sys.exit(bool(bad))
    else:
        sys.exit(__doc__)
