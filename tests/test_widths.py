"""Menu frames are measured with a table that ships with the package: the same verdict on Linux, macOS, Windows and the public server."""
import struct

import pytest

from sony_alpha_viet import core, widths


def test_widths_of_liberation_sans():
    # measured with FreeType + HarfBuzz at 36 px, divided by 36
    for text, em in (("Vùng lấy nét", 5.559), ("Chống nhấp nháy", 7.894), ("Focus Area", 5.057), ("AV", 1.260)):
        assert widths.ems(text) == pytest.approx(em, abs=0.004), text
    assert widths.ems("AV") < widths.ems("A") + widths.ems("V")  # kerning


def test_marks_and_other_scripts():
    assert widths.ems("\u202aĐộ mở\u202c") == widths.ems("Độ mở") == widths.ems("Độ mở".encode().decode())
    import unicodedata
    assert widths.ems(unicodedata.normalize("NFD", "Độ mở")) == widths.ems("Độ mở")
    assert widths.ems("絞り") == 2 and widths.ems("") == 0
    assert core.est_width("<cE660> ${v1}", 27, 36) == widths.ems("W 00") * 27


def font(tmp_path):
    """The smallest file with letters: A is 1000 units wide, B 500, everything else 250."""
    cmap = struct.pack(">HHHHI", 0, 1, 3, 1, 12) + struct.pack(">HHHHHHH", 4, 32, 0, 4, 4, 1, 0) + struct.pack(">HH", 66, 0xFFFF) + b"\0\0" + \
        struct.pack(">HH", 65, 0xFFFF) + struct.pack(">HH", (1 - 65) & 0xFFFF, 1) + struct.pack(">HH", 0, 0)
    tables = {b"cmap": cmap, b"head": b"\0" * 18 + struct.pack(">H", 1000) + b"\0" * 34, b"hhea": b"\0" * 34 + struct.pack(">H", 3),
              b"hmtx": struct.pack(">HHHHHH", 250, 0, 1000, 0, 500, 0)}
    head, body, at = struct.pack(">IHHHH", 0x00010000, len(tables), 0, 0, 0), b"", 12 + 16 * len(tables)
    for tag, data in tables.items():
        head += struct.pack(">4sIII", tag, 0, at + len(body), len(data))
        body += data
    p = tmp_path / "f.ttf"
    p.write_bytes(head + body)
    return p


def test_a_font_of_your_own(tmp_path, monkeypatch):
    monkeypatch.setenv("SONY_VN_FONT", str(font(tmp_path)))
    assert widths.ems("AB") == 1.5 and widths.ems("Z") == 0.25
    monkeypatch.setenv("SONY_VN_FONT", str(tmp_path / "missing.ttf"))
    assert widths.ems("AV") == pytest.approx(1.259, abs=0.004)
    (tmp_path / "x.ttf").write_text("not a font", encoding="utf-8")
    monkeypatch.setenv("SONY_VN_FONT", str(tmp_path / "x.ttf"))
    with pytest.raises(ValueError, match="SONY_VN_FONT"):
        widths.ems("AB")
