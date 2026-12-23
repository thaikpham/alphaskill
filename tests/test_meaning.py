"""Translations that read well and say something else (meaning.py), and good ones that must not be blamed."""
import time
from pathlib import Path

import pytest

CASES = [line.split("\t") for line in (Path(__file__).parent / "fixtures/meaning.tsv").read_text(encoding="utf-8").splitlines() if not line.startswith("#")]


@pytest.fixture(scope="module")
def store():
    from sony_alpha_viet import core
    return core.Store()


@pytest.mark.parametrize("kind, en, vi", CASES, ids=[f"{k}-{e}" for k, e, _ in CASES])
def test_case(store, kind, en, vi):
    from sony_alpha_viet import core
    got = core.audit(store, en, vi)
    errors = [i for i in got["issues"] if i.get("severity", "error") == "error"]
    assert (bool(got["issues"]) if kind == "warn" else got["ok"] == (kind == "good")), errors


def test_every_glossary_translation_passes(store):
    from sony_alpha_viet import core
    kinds = {"number", "negation", "opposite", "missing_accent", "untranslated", "glossary"}
    assert not [(g["en"], g["vi"]) for g in store.glossary for i in core._meaning(store, g["en"], g["vi"], []) if i["type"] in kinds and g is store.gl_by_en[g["en"].lower()]]


def test_what_the_user_approved_is_not_questioned(tmp_path, env):
    core, memory, s = env
    s.tm.append({"id": "u1", "en": "Enable", "vi": "Tắt", "status": "user-approved"})
    s._index()
    assert core.audit(s, "Enable", "Tắt")["ok"]
    assert not core.audit(s, "Enable", "Tắt", strict=True)["ok"]  # a review looks again


def test_icons_and_variables_are_not_numbers(store):
    from sony_alpha_viet import core
    assert core.audit(store, "<cE660>Delete ${v1} images?", "<cE660>Xóa ${v1} ảnh?")["ok"]


def test_a_name_left_in_english_is_only_a_warning(store):
    from sony_alpha_viet import core
    assert core.audit(store, "Los Angeles", "Los Angeles")["ok"] and core.audit(store, "S-Log3", "S-Log3")["ok"]


def test_long_text_is_checked_quickly():
    from sony_alpha_viet import meaning
    t = time.monotonic()
    for bad in ("not ", "turn a ", "1.", "off and ", "không ", "a ", "bật ", ". do not "):
        meaning.check((bad * 2000)[:4000], (bad * 2000)[:4000] + "x")
    assert time.monotonic() - t < 5
