"""The learning loop: corrections become rules only in the right English context and only after passing every check."""
import importlib
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))
from scripts.export_public_data import export_public_data

LEGACY = {"id": "L900", "pattern": r"(?<!\w)Màn trập(?!\w)", "replace": "Nút chụp", "fallback": None, "source": "learned",
          "learned_from": "Màn trập→Nút chụp", "hits": 0}


@pytest.fixture()
def server(env):
    import sony_alpha_viet.server as server
    return importlib.reload(server)


def _add_rule(store, rule):
    store.rules["substitutions"].append(dict(rule))
    store.save_rules(); store._index()


def _rule(store, rid):
    return next(s for s in store.rules["substitutions"] if s["id"] == rid)


def _approve(memory, s, en, vi):
    memory.remember_translation(s, en, vi, status="user-approved")


# ---------- evidence and scope ----------
def test_same_string_twice_is_one_piece_of_evidence(server):
    for _ in range(2):
        server.record_feedback("Shutter Button", "Màn trập", "Nút chụp")
    r = server.learn()
    assert r["promoted"] == [] and "1 chuỗi" in r["pending"][0]["reasons"][0]
    assert server.learn(min_count=1)["promoted"] == []  # 2 is the floor
    for en, vi in [("Mechanical Shutter", "Màn trập cơ"), ("Shutter", "Màn trập"), ("E-Shutter", "Màn trập điện tử"),
                   ("e-Front Curtain Shut.", "Màn trập trước điện tử")]:
        c = server.check_translation(en, vi)
        assert c["text"] == vi and c["ok"], (en, c)


def test_rule_is_limited_to_the_shared_english_phrase(env):
    core, memory, s = env
    for en in ("Shutter Button", "Shutter Button Lock"):
        memory.record_feedback(s, en, "Màn trập", "Nút chụp")
    rule, = memory.learn(s)["promoted"]
    assert rule["en_scope"] == "shutter button" and rule["count"] == 2
    assert core.apply_rules(s, "Màn trập 2", "Shutter-Button 2")["text"] == "Nút chụp 2"
    assert core.apply_rules(s, "Màn trập 2", "Shutter\nButton 2")["text"] == "Nút chụp 2"
    assert core.apply_rules(s, "Màn trập cơ", "Mechanical Shutter")["text"] == "Màn trập cơ"


def test_no_shared_phrase_is_a_wording_rule_but_never_for_one_syllable(env):
    core, memory, s = env
    memory.record_feedback(s, "Alpha One", "Xin đợi", "Hãy chờ")
    memory.record_feedback(s, "Beta Two", "Xin đợi", "Hãy chờ")
    memory.record_feedback(s, "Gamma Three", "Xấu", "Tệ")
    memory.record_feedback(s, "Delta Four", "Xấu", "Tệ")
    r = memory.learn(s)
    assert [x["learned_from"] for x in r["promoted"]] == ["Xin đợi→Hãy chờ"] and "en_requires" not in r["promoted"][0]
    p, = [x for x in r["pending"] if x["phrase"] == "Xấu→Tệ"]
    assert not p["approvable"]


def test_always_only_promotes_its_own_correction(env):
    core, memory, s = env
    memory.record_feedback(s, "Lens Info", "Dữ kiện kính", "Thông tin kính")
    r = memory.record_feedback(s, "Network Error", "Hỏng mạng", "Lỗi mạng", always=True)
    assert [x["learned_from"] for x in r["promoted_now"]] == ["Hỏng mạng→Lỗi mạng"]


def test_always_falls_back_to_the_string_when_the_wide_rule_breaks_terms(env):
    core, memory, s = env
    rule, = memory.record_feedback(s, "Shutter Button", "Màn trập", "Nút chụp", always=True)["promoted_now"]
    assert rule["en_scope"] == "shutter button"
    assert core.apply_rules(s, "Màn trập cơ", "Mechanical Shutter")["text"] == "Màn trập cơ"


# ---------- checks before switching on ----------
def test_rule_that_changes_an_approved_translation_waits_for_the_user(env):
    core, memory, s = env
    _approve(memory, s, "Card Slot Alpha", "Ngăn thẻ alpha")
    for en in ("Card Slot One", "Card Slot Two"):
        memory.record_feedback(s, en, "Ngăn thẻ", "Khe thẻ")
    r = memory.learn(s)
    p, = r["pending"]
    assert not r["promoted"] and p["approvable"] and p["scope"] == "card slot"
    assert p["examples"][0] == {"kind": "approved", "en": "Card Slot Alpha", "before": "Ngăn thẻ alpha", "after": "Khe thẻ alpha"}
    assert not memory.learn(s, dry_run=True, approve=[p["id"]])["errors"] and core.apply_rules(s, "Ngăn thẻ 3", "Card Slot 3")["text"] == "Ngăn thẻ 3"
    assert memory.learn(s, approve=[p["id"]])["approved"][0]["approved_by_user"]
    assert core.apply_rules(s, "Ngăn thẻ 3", "Card Slot 3")["text"] == "Khe thẻ 3"
    assert core.apply_rules(s, "Ngăn thẻ alpha", "Card Slot Alpha")["text"] == "Ngăn thẻ alpha"  # approved text itself is never rewritten
    assert memory.learn(s)["pending"] == []


def test_rule_against_a_locked_term_cannot_be_approved(env):
    core, memory, s = env
    for en in ("Mechanical Shutter A1", "Mechanical Shutter B2"):
        memory.record_feedback(s, en, "Màn trập cơ", "Cửa sập máy")
    p, = memory.learn(s)["pending"]
    assert not p["approvable"] and any(c["kind"] == "locked" for c in p["examples"])
    r = memory.learn(s, approve=[p["id"]])
    assert not r["approved"] and "thuật ngữ khóa" in r["errors"][0]["why"]


def test_two_fixes_for_the_same_words_wait_and_a_rejected_one_stays_away(env):
    core, memory, s = env
    for en, right in (("Card Slot One", "Khe thẻ"), ("Card Slot Two", "Khe thẻ"), ("Card Slot Three", "Ổ thẻ")):
        memory.record_feedback(s, en, "Ngăn thẻ", right)
    r = memory.learn(s)
    assert not r["promoted"] and {p["phrase"] for p in r["pending"]} == {"Ngăn thẻ→Khe thẻ", "Ngăn thẻ→Ổ thẻ"}
    wrong_one = next(p["id"] for p in r["pending"] if p["phrase"].endswith("Ổ thẻ"))
    memory.learn(s, reject=[wrong_one])
    s.reload()
    assert not memory.learn(s)["pending"]
    assert core.apply_rules(s, "Ngăn thẻ 4", "Card Slot Four")["text"] == "Khe thẻ 4"
    assert memory.learn(s, approve=["P0"])["errors"]


# ---------- corrections that undo a rule ----------
def test_undoing_a_correction_switches_the_rule_off(env):
    core, memory, s = env
    _add_rule(s, LEGACY)
    r = memory.record_feedback(s, "Shutter Type", "Loại nút chụp", "Loại màn trập", always=True)
    assert [x["id"] for x in r["auto_disabled"]] == ["L900"]
    assert _rule(s, "L900")["disabled"] and "L900" in memory.LOG.read_text(encoding="utf-8")
    assert core.apply_rules(s, "Nhấn nửa nút chụp", "Press shutter button halfway")["text"] == "Nhấn nửa nút chụp"
    assert core.apply_rules(s, "Loại nút chụp 2", "Shutter Type 2")["text"] == "Loại màn trập 2"


def test_rule_outside_the_corrected_context_and_builtin_rules_stay_on(env):
    core, memory, s = env
    _add_rule(s, {**LEGACY, "en_requires": r"(?i)shutter\W+button"})
    r = memory.record_feedback(s, "Shutter Type", "Loại nút chụp", "Loại màn trập")
    assert not r["auto_disabled"] and not _rule(s, "L900").get("disabled")
    r = memory.record_feedback(s, "Wait", "Chờ", "Xin hãy chờ")
    assert [x["id"] for x in r["builtin_rules_conflict"]] == ["r002"] and not _rule(s, "r002").get("disabled")


def test_rule_switched_off_by_the_user_is_not_learned_again(env):
    core, memory, s = env
    for en in ("Card Slot One", "Card Slot Two"):
        memory.record_feedback(s, en, "Ngăn thẻ", "Khe thẻ")
    rid = memory.learn(s)["promoted"][0]["id"]
    memory.disable_rule(s, rid, "sai")
    memory.record_feedback(s, "Card Slot Three", "Ngăn thẻ", "Khe thẻ", always=True)
    r = memory.learn(s)
    assert not r["promoted"] and not r["pending"]


# ---------- locked terms at translation time ----------
def test_learned_rule_never_removes_a_locked_term(env):
    core, _, s = env
    _add_rule(s, LEGACY)
    r = core.apply_rules(s, "Màn trập cơ", "Mechanical Shutter")
    assert r["text"] == "Màn trập cơ" and r["blocked_by_locked"] == [{"rule": "L900", "terms": ["Mechanical Shutter"]}]
    assert core.apply_rules(s, "Màn trập khóa", "Shutter Button Lock")["text"] == "Nút chụp khóa"  # Shutter is only nested here


def test_locked_terms_nested(env):
    core, _, s = env
    names = lambda en: [g["en"] for g, _ in core.locked_terms_in(s, en)]
    assert names("Shutter Button") == ["Shutter Button"]
    assert sorted(names("Shutter Button / Shutter")) == ["Shutter", "Shutter Button"]
    assert names("Touch Shutter") == [] and names("Shutter Type") == ["Shutter"]


def test_locked_term_violation_is_an_error(server):
    c = server.check_translation("Mechanical Shutter", "Nút chụp cơ")
    assert not c["ok"] and "locked_term" in {i["type"] for i in c["issues"]}


def test_suggest_short_respects_the_english_scope(env):
    core, _, s = env
    _add_rule(s, {"id": "L901", "pattern": "Bảng dữ kiện", "replace": r"\g<0>", "fallback": "Bảng", "source": "learned", "en_requires": "(?i)data table"})
    tight = {"max_w": 60, "font_w": 24, "font_h": 38, "rows": 1, "linefeed": "Off"}
    sources = lambda en: {c["source"] for c in core.suggest_short(s, en, "Bảng dữ kiện", tight)}
    assert "fallback L901" in sources("Data Table") and "fallback L901" not in sources("Fact Sheet")


# ---------- AI drafts and approved translations ----------
def test_ai_drafts_are_not_approved(server):
    assert server.remember_translation("Alpha Test", "Thử alpha")["status"] == "ai-draft"
    b, = server.prepare_batch([{"en": "Alpha Test"}])
    assert b["exact_match"] is None and b["draft_match"] == "Thử alpha"
    issues = server.check_translation("Alpha Test", "Kiểm alpha")["issues"]
    assert "inconsistent_with_memory" not in {i["type"] for i in issues}  # a draft binds nobody
    r = server.remember_translation("Alpha Test", "Thử alpha", approved=True)  # same text, now approved
    assert r["promoted"] == 1 and server.prepare_batch([{"en": "Alpha Test"}])[0]["exact_match"] == "Thử alpha"
    assert server.remember_translation("Alpha Test", "Nháp khác")["stored"] is False
    assert [t["vi"] for t in server.store.tm] == ["Thử alpha"]


def test_draft_does_not_touch_an_approved_icon_sibling(env):
    core, memory, s = env
    _approve(memory, s, "<cE662>Alpha Test", "<cE662>Thử alpha")
    memory.remember_translation(s, "Alpha Test", "Thử alpha")
    memory.remember_translation(s, "Alpha Test", "Nháp khác")
    assert {t["en"]: t["vi"] for t in s.tm} == {"<cE662>Alpha Test": "<cE662>Thử alpha", "Alpha Test": "Nháp khác"}


def test_approval_settles_a_draft_of_another_project(env):
    _, memory, s = env
    memory.remember_translation(s, "Alpha Test", "Thử alpha")
    memory.remember_translation(s, "Alpha Test", "Thử alpha", "P1", status="user-approved")
    assert [(t["project"], t["status"]) for t in s.tm] == [("P1", "user-approved")]


def test_reports_skip_drafts(env, tmp_path, monkeypatch):
    core, memory, s = env
    from sony_alpha_viet import obsidian, review
    from sony_alpha_viet.xls import sonyxls
    _approve(memory, s, "Alpha Test", "Thử alpha")
    s.tm.append({"id": "S1", "en": "Alpha Test", "vi": "Nháp khác", "status": "ai-draft"})
    s.save_tm(); s._index()
    assert obsidian.consistency_report(s) == []
    (tmp_path / "x_TranslationCheck_VN.xls").touch()
    row = {"row": 1, "sid": "S1", "en": "Alpha Test", "vi": "Thử alpha", "an": "", "au": "", "av": "", "layout": None}
    monkeypatch.setattr(sonyxls, "read_rows", lambda p: [dict(row)])
    monkeypatch.setattr(review.core, "Store", lambda: s)
    monkeypatch.setattr(review.core, "effective_layout", lambda en, lay: {"max_w": 900})
    assert "tm_diff" not in review.review_folder(str(tmp_path))["counts"]


# ---------- review and export ----------
def test_review_lists_learned_rules_that_contradict_approved_data(env):
    _, memory, s = env
    assert memory.review_rules(s)["learned_rules_contradict_approved"] == []
    _add_rule(s, LEGACY)
    hit, = memory.review_rules(s)["learned_rules_contradict_approved"]
    assert hit["id"] == "L900" and hit["locked"] and not _rule(s, "L900").get("disabled")  # reported, not changed


def test_export_leaks_no_english_source(env, tmp_path):
    _, memory, s = env
    for en in ("Secretword Slot One", "Secretword Slot Two"):
        memory.record_feedback(s, en, "Ngăn thẻ", "Khe thẻ")
    memory.record_feedback(s, "Secretword Wait", "Xin đợi", "Hãy chờ", always=True)
    assert len(memory.learn(s)["promoted"]) == 1
    p = memory.record_feedback(s, "Secretword Other", "Chỗ thẻ", "Ổ cắm")
    memory.learn(s, reject=[x["id"] for x in memory.learn(s, dry_run=True)["pending"]])
    memory.record_feedback(s, "Secretword Wait", "Hãy chờ", "Xin đợi")  # auto-disabled rule
    assert p["logged"]
    export_public_data(tmp_path / "data", tmp_path / "out")
    text = "".join(f.read_text(encoding="utf-8") for f in (tmp_path / "out").glob("*.*"))
    assert "secretword" not in text.lower()
    subs = json.loads((tmp_path / "out" / "rules.json").read_text(encoding="utf-8"))["substitutions"]
    assert any(x["replace"] == "Hãy chờ" for x in subs) and not any(x["replace"] == "Khe thẻ" for x in subs)
