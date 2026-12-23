#!/usr/bin/env python3
"""Write src/sony_alpha_viet/widths.json: letter widths and kerning of Liberation Sans, so every computer measures menu frames alike.

    uv run --with pillow python scripts/build_widths.py [LiberationSans-Regular.ttf]

Only needed again when letters are added to LETTERS."""
import json
import sys
from pathlib import Path

LETTERS = "".join(map(chr, [*range(0x20, 0x7F), *range(0xA0, 0x180), 0x1A0, 0x1A1, 0x1AF, 0x1B0, *range(0x1EA0, 0x1EFA)])) + "–—‘’“”„†‡•…‰‹›€™−≈≠≤≥←↑→↓↔▲►▼◄■□●○₫"
OUT = Path(__file__).resolve().parents[1] / "src" / "sony_alpha_viet" / "widths.json"


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # Windows consoles and pipes: cp1252 has no Vietnamese
    from PIL import ImageFont
    path = sys.argv[1] if len(sys.argv) > 1 else "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"
    font = ImageFont.truetype(path, 2048)  # 2048 units per em: one pixel is one unit
    width = {c: round(font.getlength(c)) for c in LETTERS}
    kern: dict = {}
    for a in LETTERS:
        for b in LETTERS:
            if k := round(font.getlength(a + b)) - width[a] - width[b]:
                kern.setdefault(a, {}).setdefault(str(k), []).append(b)
    by_width: dict = {}
    for c, w in width.items():
        by_width.setdefault(str(w), []).append(c)
    data = {"note": "Liberation Sans Regular (SIL Open Font License 1.1), 2048 units per em. Made by scripts/build_widths.py.",
            "unknown": round(font.getlength("\uffff")), "width": {w: "".join(cs) for w, cs in by_width.items()},
            "kern": {a: {k: "".join(bs) for k, bs in ks.items()} for a, ks in kern.items()}}
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=0) + "\n", encoding="utf-8", newline="\n")
    print(f"{OUT.name}: {len(width)} chữ, {sum(len(b) for ks in kern.values() for b in ks.values())} cặp, {OUT.stat().st_size} byte")


if __name__ == "__main__":
    main()
