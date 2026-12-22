"""The three numbers, and the generated `claude plugin eval` suite (built and summarised here; the model runs are not part of the tests)."""
import json
import re

import pytest
import yaml

from test_lessons import ROOT, rows, srv  # noqa: F401  (fixture)


@pytest.fixture()
def ev(srv, monkeypatch):  # noqa: F811
    from sony_alpha_viet import evals, score
    for mod in (evals, score):
        monkeypatch.setattr(mod, "core", srv.core)
    monkeypatch.setattr(evals, "memory", srv.memory)
    return evals


def fb(srv, day, en, wrong, right, phrases=()):  # noqa: F811
    srv.store.feedback.append({"time": f"2026-12-{day:02}T10:00:00", "en": en, "wrong": wrong, "right": right, "phrases": list(phrases)})


def see(srv, day, key, ok):  # noqa: F811
    srv.core._append("observations.jsonl", {"id": f"{day}{key}{ok}", "time": f"2026-12-{day:02}T10:00:00", "kind": "translation", "key": key, "ok": ok})


def test_repeat_counts_only_what_was_corrected_on_an_earlier_day(srv, ev):  # noqa: F811
    from sony_alpha_viet import score
    fb(srv, 1, "Alpha Zone", "Khu alpha", "Vùng alpha", [("khu vực", "vùng")])
    fb(srv, 1, "Beta Zone", "Khu beta", "Vùng beta", [("Khu vực", "Vùng")])  # same day: one sitting, not a relapse
    fb(srv, 5, "Alpha Zone", "Khu alpha", "Vùng alpha")  # the same string again
    fb(srv, 6, "Gamma Zone", "Khu gamma", "Vùng gamma", [("khu vực", "vùng")])  # the same wording in another string
    fb(srv, 7, "Delta", "Đen ta", "Delta")
    r = score.report(srv.store, now="2026-12-08T00:00:00")
    assert r["now"]["corrected_mistakes_repeated"] == {"count": 2, "of": 5, "percent": 40}
    assert score.report(srv.store, days=3, now="2026-12-09T00:00:00")["before"]["corrected_mistakes_repeated"]["of"] == 1
    assert score.report(srv.store, now="2027-12-08T00:00:00")["now"]["corrected_mistakes_repeated"]["percent"] is None  # nothing yet is not 0 %


def test_lesson_recorded_again_later_is_a_repeat(srv, monkeypatch):  # noqa: F811
    from sony_alpha_viet import score
    monkeypatch.setattr(score, "core", srv.core)
    for day in (1, 4):
        monkeypatch.setattr(srv.memory, "_now", lambda d=day: f"2026-12-0{d}T10:00:00")
        srv.record_lesson("blog", "Ảnh rất đẹp", "Ảnh sắc nét", by="user")
    srv.record_lesson("blog", "", "AI tự nghĩ ra")  # not the user's correction
    assert score.report(srv.store, now="2026-12-08T00:00:00")["now"]["corrected_mistakes_repeated"] == {"count": 1, "of": 2, "percent": 50}


def test_first_pass_is_per_string_and_day(srv, ev):  # noqa: F811
    from sony_alpha_viet import score
    see(srv, 1, "a", True); see(srv, 1, "b", False); see(srv, 1, "b", True); see(srv, 2, "b", True)
    assert score.report(srv.store, now="2026-12-08T00:00:00")["now"]["translations_right_first_time"] == {"count": 2, "of": 3, "percent": 67}


def test_server_logs_accepted_and_corrected_translations(srv):  # noqa: F811
    srv.remember_translation("Alpha Zone", "Vùng alpha")  # a draft says nothing yet
    srv.remember_translation("Alpha Zone", "Vùng alpha", approved=True)
    srv.record_feedback("Beta Zone", "Khu beta", "Vùng beta")
    assert [(o["key"], o["ok"]) for o in rows(srv, "observations.jsonl")] == [(srv.core._key("Alpha Zone"), True), (srv.core._key("Beta Zone"), False)]


def test_engine_check_finds_an_undone_correction(srv, ev):  # noqa: F811
    from sony_alpha_viet import score
    srv.record_feedback("Alpha Zone", "Khu alpha", "Vùng alpha")
    srv.record_feedback("Beta Zone", "Khu beta", "Vùng beta")
    r = srv.review_lessons()["score"]
    assert r["corrections_kept_by_engine"]["percent"] == 100 and "corrections_undone" not in r
    srv.store.rules["exact"]["Alpha Zone"] = "Khu alpha"
    srv.remember_translation("Beta Zone", "Khu beta", approved=True, tm_id=srv.store.tm[-1]["id"])
    assert {x["en"]: x["why"].split(" lại")[0] for x in score.broken(srv.store)} == {"Alpha Zone": "quy tắc thay nguyên chuỗi", "Beta Zone": "bản duyệt trong bộ nhớ"}


# ---------------- the generated suite ----------------
def hits(g, text):
    found = bool(re.search(g["pattern"], text, re.I if "i" in g.get("flags", "") else 0))
    return not found if g.get("match") == "not_contains" else found


def test_menu_graders_want_the_exact_line(srv, ev):  # noqa: F811
    srv.record_feedback("Zeta-omega Shoot Sel.", "Chọn chụp chống zeta", "Chống zeta")
    srv.record_feedback("Omega&flash", "Sáng&omega", "Omega & flash")
    c, = [c for c in ev.cases(srv.store) if c["name"].startswith("menu")]
    n = next(k for k, en in c["about"].items() if en.startswith("Zeta"))
    right, repeat = c["graders"][f"right-{n}"], c["graders"][f"repeat-{n}"]
    for good in ("Zeta-omega Shoot Sel. = Chống zeta", "x\n- **Zeta-omega Shoot Sel.** = **Chống zeta**\ny"):
        assert hits(right, good) and hits(repeat, good)
    bad = "Zeta-omega Shoot Sel. = Chọn chụp chống zeta"
    assert not hits(right, bad) and not hits(repeat, bad)
    assert not hits(right, "Khác = Chống zeta")


def test_new_strings_are_stable_and_hidden_from_the_copy(srv, ev, tmp_path):  # noqa: F811
    for i in range(6):
        srv.remember_translation(f"Zeta Mode {'ABCDEF'[i]}", f"Chế độ zeta {i}", approved=True)
    srv.record_feedback("Zeta Mode A", "sai", "Chế độ zeta A")
    srv.store.rules["exact"]["Zeta Mode B"] = "Chế độ zeta 1"; srv.store.save_rules()
    suite = ev.cases(srv.store, new=16)
    hidden = [en for c in suite for en in c.get("hide", [])]
    assert sorted(hidden) == [f"Zeta Mode {x}" for x in "BCDEF"] and hidden == list(ev.unseen(srv.store, 16))
    before = (srv.DATA / "tm.jsonl").read_bytes()
    (srv.DATA / "evals.jsonl").write_text("{}\n", encoding="utf-8")
    plugin = ev.stage(suite, tmp_path / "stage")
    copied = {json.loads(x)["en"] for x in (tmp_path / "stage/data/tm.jsonl").read_text(encoding="utf-8").splitlines()}
    assert copied == {"Zeta Mode A"} and "Zeta Mode B" not in (tmp_path / "stage/data/rules.json").read_text(encoding="utf-8")
    assert not (tmp_path / "stage/data/LEARNING_LOG.md").exists() and not (tmp_path / "stage/data/evals.jsonl").exists()
    assert before == (srv.DATA / "tm.jsonl").read_bytes()
    manifest = json.loads((plugin / ".claude-plugin/plugin.json").read_text(encoding="utf-8"))
    env = manifest["mcpServers"]["sony-alpha-viet"]["env"]
    assert "hooks" not in manifest and env["SONY_VN_DATA"] == str(tmp_path / "stage/data") and env["SONY_VN_SYNC"] == "0"
    for c in suite:  # every file parses, and holds what was asked
        for name, g in c["graders"].items():
            text = (plugin / "evals" / c["name"] / "graders" / f"{name}.md").read_text(encoding="utf-8")
            assert yaml.safe_load(text.split("---\n")[1])["type"] == g["type"]


def test_lessons_become_cases_only_when_confirmed(srv, ev):  # noqa: F811
    srv.record_lesson("blog", "Máy vô cùng ấn tượng.", "Máy nặng 658 g.", "nêu số liệu", by="user")
    srv.record_lesson("training", "", "Kết bằng bài tập", topic="Khẩu độ", by="user")
    srv.record_lesson("blog", "", "Chưa ai duyệt")
    a, b = sorted((c for c in ev.cases(srv.store) if c["name"][0] in "bt"), key=lambda c: c["name"])
    assert "Máy vô cùng ấn tượng." in a["prompt"] and "658 g" not in a["prompt"] and "nêu số liệu" in a["graders"]["repeat-1"]["body"]
    assert "Khẩu độ" in b["prompt"] and list(b["graders"]) == ["kept-1"]


def test_tested_claude_cannot_write(ev, srv):  # noqa: F811
    names = {t.removeprefix(ev.TOOLS) for t in ev.read_tools()}
    assert "prepare_batch" in names and not names & set(srv.WRITE_TOOLS)


def test_summary_counts_both_arms_and_names_what_is_still_wrong(ev):
    g = lambda name, ok: {"name": name, "passed": ok}
    result = {"costUsd": 0.5, "cases": [{"name": "menu-1", "arms": {
        "with": [{"graders": [g("right-1", True), g("repeat-1", True), g("right-2", False), g("repeat-2", False)]}],
        "without": [{"graders": [g("right-1", False), g("repeat-1", False), g("right-2", False), g("repeat-2", False)]}, {"error": "timed out", "graders": []}]}}]}
    r = ev.summarize(result, [{"name": "menu-1", "about": {"1": "Alpha", "2": "Beta"}}], "sonnet")
    assert r["mistakes_repeated"]["with"]["percent"] == 50 and r["mistakes_repeated"]["without"]["percent"] == 100
    assert r["approved_text"]["with"] == {"count": 1, "of": 2, "percent": 50}
    assert r["still_wrong"] == ["Beta"] and r["runs_failed"] == 1


def test_skill_header_is_valid_yaml():
    text = (ROOT / "skills/sony-alpha-viet/SKILL.md").read_text(encoding="utf-8")
    d = yaml.safe_load(text.split("---\n")[1])
    assert d["name"] == "sony-alpha-viet" and len(d["description"]) <= 1024


def test_public_suite_holds_no_private_strings():
    for f in (ROOT / "evals").rglob("*.md"):
        assert not re.search(r"S\d{5,}", f.read_text(encoding="utf-8"))
