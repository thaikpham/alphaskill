"""Pull/push of the memory between machines, against a local bare repo (sync.py, merge.merge)."""
import json
import os
import subprocess

import pytest

from sony_alpha_viet import merge, paths, sync


def git(cwd, *a):
    return subprocess.run(["git", *a], cwd=cwd, check=True, capture_output=True, text=True, encoding="utf-8").stdout.strip()


def rows(p):
    return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x]


def add_tm(d, **kw):
    with open(d / "tm.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps({"status": "user-approved", **kw}, ensure_ascii=False) + "\n")


@pytest.fixture()
def two(tmp_path, monkeypatch):
    """Two machines without a git identity, cloned from one remote."""
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    for k in ("SONY_VN_SYNC", "EMAIL", "GIT_AUTHOR_NAME", "GIT_AUTHOR_EMAIL", "GIT_COMMITTER_NAME", "GIT_COMMITTER_EMAIL"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setattr(paths, "CONFIG", tmp_path / "none.json")
    git(tmp_path, "init", "-q", "--bare", "-b", "main", "remote.git")
    git(tmp_path, "clone", "-q", "remote.git", "a")
    a, b = tmp_path / "a", tmp_path / "b"
    git(a, "checkout", "-q", "-B", "main")
    (a / "glossary.json").write_text(json.dumps([{"en": "Zoom", "vi": "Zoom"}, {"en": "Fine", "vi": "nét"}]), encoding="utf-8")
    (a / "rules.json").write_text('{"substitutions": [], "exact": {}, "banned": []}', encoding="utf-8")
    (a / "LEARNING_LOG.md").write_text("# Nhật ký\n", encoding="utf-8")
    add_tm(a, id="u0", en="x", vi="y")
    assert sync.commit(a, "đầu")["committed"]
    assert sync.push(a)["pushed"] == 1
    git(tmp_path, "clone", "-q", "remote.git", "b")
    return a, b


def test_learned_on_one_machine_arrives_on_the_other(two):
    a, b = two
    add_tm(a, id="u1", en="new", vi="mới")
    assert sync.end(a)["pushed"] == 1
    assert sync.pull(b)["pulled"] == 1
    assert rows(b / "tm.jsonl")[-1]["en"] == "new"
    assert sync.end(b)["pushed"] == 0


def test_both_changed_merges_items_and_reports_conflict(two):
    a, b = two
    add_tm(a, id="u1", en="from a", vi="a")
    add_tm(b, id="u1", en="from b", vi="b")  # same number, other string: both stay
    for d, vi, locked, new in ((a, "mịn", True, "A"), (b, "tinh", False, "B")):
        g = json.loads((d / "glossary.json").read_text(encoding="utf-8"))
        g[1].update(vi=vi, locked=locked)
        (d / "glossary.json").write_text(json.dumps([*g, {"en": new, "vi": new}]), encoding="utf-8")
    assert sync.end(a)["pushed"] == 1
    r = sync.end(b)
    assert r["ok"] and r["merged"] and r["conflicts"][0] | {} == {"file": "glossary.json", "item": "Fine", "kept": "mịn", "dropped": "tinh"}
    assert sync.pull(a)["ok"]
    for d in (a, b):
        assert {t["en"] for t in rows(d / "tm.jsonl")} == {"x", "from a", "from b"}
        assert len({t["id"] for t in rows(d / "tm.jsonl")}) == 3
        assert {g["en"]: g["vi"] for g in json.loads((d / "glossary.json").read_text(encoding="utf-8"))} == {"A": "A", "B": "B", "Fine": "mịn", "Zoom": "Zoom"}
        assert "`tinh`" in (d / "LEARNING_LOG.md").read_text(encoding="utf-8")
        assert git(d, "status", "--porcelain") == ""


def test_lessons_and_observations_of_both_machines_are_kept(two):
    a, b = two  # neither file existed when the machines last agreed
    for d, n in ((a, "a"), (b, "b")):
        for name, key in (("lessons.jsonl", "updated"), ("observations.jsonl", "time")):
            (d / name).write_text(json.dumps({"id": n, key: n}) + "\n", encoding="utf-8")
        assert sync.end(d)["ok"]
    assert sync.pull(a)["ok"]
    for d in (a, b):
        assert all({x["id"] for x in rows(d / name)} == {"a", "b"} for name in ("lessons.jsonl", "observations.jsonl"))


def test_note_conflict_stops_and_changes_nothing(two):
    a, b = two
    for d in (a, b):
        (d / "knowledge").mkdir()
        (d / "knowledge" / "n.md").write_text(f"của {d.name}\n", encoding="utf-8")
    assert sync.end(a)["ok"]
    r = sync.end(b)
    assert not r["ok"] and "knowledge/n.md" in r["why"]
    assert (b / "knowledge" / "n.md").read_text(encoding="utf-8") == "của b\n" and not (b / ".git" / "MERGE_HEAD").exists()
    assert sync.status(b)["not_pushed"] == 1


def test_only_memory_files_are_saved_by_themselves(two):
    a, _ = two
    (a / "projects").mkdir()
    (a / "projects" / "draft.txt").write_text("dở", encoding="utf-8")
    add_tm(a, id="u5", en="n", vi="n")
    assert sync.end(a)["pushed"] == 1
    assert "projects" not in git(a, "ls-files") and sync.status(a)["uncommitted"] == 1


def test_offline_keeps_the_commit(two):
    a, _ = two
    add_tm(a, id="u5", en="n", vi="n")
    git(a, "remote", "set-url", "origin", str(a.parent / "gone.git"))
    assert not sync.end(a)["ok"] and not sync.pull(a)["ok"]
    assert git(a, "status", "--porcelain") == "" and sync.status(a)["not_pushed"] == 1


def test_never_touches_an_enclosing_repo_and_can_be_off(two, monkeypatch):
    a, _ = two
    (a / "sub").mkdir()
    assert sync.target(a / "sub")["why"] == "thư mục dữ liệu không phải repo git riêng"
    monkeypatch.setenv("SONY_VN_SYNC", "0")
    add_tm(a, id="u5", en="n", vi="n")
    assert sync.end(a)["enabled"] is False and git(a, "status", "--porcelain") != ""


def test_merge_rules():
    base = {"substitutions": [{"id": "r1", "pattern": "a", "replace": "b"}], "exact": {"k": "1"}, "banned": []}
    ours = {"substitutions": [{"id": "r1", "pattern": "a", "replace": "b", "disabled": True}, {"id": "L1", "pattern": "p", "replace": "q"}],
            "exact": {}, "banned": []}
    theirs = {"substitutions": [{"id": "r1", "pattern": "a", "replace": "c"}, {"id": "L1", "pattern": "z", "replace": "q"}],
              "exact": {"k": "1", "n": "2"}, "banned": []}
    out, bad = merge.merge("rules.json", base, ours, theirs)
    assert {s["id"]: s["pattern"] for s in out["substitutions"]} == {"r1": "a", "L1": "z", "L1-2": "p"}
    assert next(s for s in out["substitutions"] if s["id"] == "r1")["disabled"]  # switched off anywhere = off
    assert out["exact"] == {"n": "2"} and [c["item"] for c in bad] == ["r1"]


def test_draft_never_beats_approved():
    row = {"id": "1", "en": "x"}
    o, t = [{**row, "vi": "nháp", "status": "ai-draft"}], [{**row, "vi": "duyệt", "status": "user-approved"}]
    for x, y in ((o, t), (t, o)):
        assert merge.merge("tm.jsonl", [], x, y)[0][0]["vi"] == "duyệt"
