"""Width of a line of text, from a table that ships with the package: the same answer on every computer, with or without the font."""
from __future__ import annotations

import functools
import json
import os
import struct
import unicodedata
from pathlib import Path


@functools.lru_cache(maxsize=1)
def _table() -> tuple[dict, dict, int, int]:
    d = json.loads(Path(__file__).with_name("widths.json").read_text(encoding="utf-8"))
    return ({c: int(w) for w, cs in d["width"].items() for c in cs},
            {a + b: int(k) for a, ks in d["kern"].items() for k, bs in ks.items() for b in bs}, d["unknown"], 2048)


@functools.lru_cache(maxsize=4)
def _file(path: str) -> tuple[dict, dict, int, int]:
    """Letter widths of a TrueType or OpenType file ($SONY_VN_FONT), without kerning. ValueError when it is not one."""
    b = Path(path).read_bytes()
    try:
        u16, tables = lambda at: struct.unpack_from(">H", b, at)[0], {}
        for i in range(u16(4)):
            tag, _, at, _ = struct.unpack_from(">4sIII", b, 12 + 16 * i)
            tables[tag] = at
        em, wide, hmtx, cmap = u16(tables[b"head"] + 18), u16(tables[b"hhea"] + 34), tables[b"hmtx"], tables[b"cmap"]
        advance = lambda g: u16(hmtx + 4 * min(g, wide - 1))
        out: dict = {}
        for i in range(u16(cmap + 2)):
            platform, _, offset = struct.unpack_from(">HHI", b, cmap + 4 + 8 * i)
            t = cmap + offset
            if platform not in (0, 3):
                continue
            if u16(t) == 4:
                n = u16(t + 6) // 2
                for s in range(n):
                    end, start = u16(t + 14 + 2 * s), u16(t + 16 + 2 * n + 2 * s)
                    delta, ro_at = u16(t + 16 + 4 * n + 2 * s), t + 16 + 6 * n + 2 * s
                    for c in range(start, min(end, 0xFFFE) + 1):
                        g = (c + delta) & 0xFFFF if not u16(ro_at) else u16(ro_at + u16(ro_at) + 2 * (c - start))
                        if g and u16(ro_at):
                            g = (g + delta) & 0xFFFF
                        if g:
                            out.setdefault(chr(c), advance(g))
            elif u16(t) == 12:
                for s in range(struct.unpack_from(">I", b, t + 12)[0]):
                    first, last, g = struct.unpack_from(">III", b, t + 16 + 12 * s)
                    for c in range(first, last + 1):
                        out.setdefault(chr(c), advance(g + c - first))
        if not out or not em:
            raise ValueError("no letters")
        return out, {}, advance(0), em
    except (struct.error, KeyError, IndexError, OverflowError, ValueError) as e:
        raise ValueError(f"SONY_VN_FONT không phải file font .ttf/.otf đọc được: {path}") from e


def ems(text: str) -> float:
    """Width of one line in units of the font size."""
    text = "".join(c for c in unicodedata.normalize("NFC", text) if unicodedata.category(c) != "Cf")  # invisible marks have no width
    own = os.environ.get("SONY_VN_FONT")
    width, kern, unknown, em = _file(own) if own and os.path.isfile(own) else _table()
    return (sum(width.get(c, unknown if ord(c) < 0x2E80 else em) for c in text)  # Chinese, Japanese and Korean letters are square
            + sum(kern.get(text[i:i + 2], 0) for i in range(len(text) - 1))) / em
