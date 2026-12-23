"""The user's own layer over the plugin's data-sample, and the split of old full copies (paths.py, merge.overlay/own_part)."""
import importlib
import json
import os
import shutil
from pathlib import Path

import pytest

SAMPLE = Path(__file__).resolve().parents[1] / "data-sample"


def load(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def dump(p, obj):
    Path(p).write_text(json.dumps(obj, ensure_ascii=False), encoding="utf-8")


@pytest.fixture()
def layer(tmp_path, monkeypatch):
    """A machine with the plugin just installed: returns (modules, plugin data dir, own data dir)."""
    import sony_alpha_viet.core as core
    import sony_alpha_viet.memory as memory
    import sony_alpha_viet.paths as paths
    monkeypatch.delenv("SONY_VN_DATA", raising=False)
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "xdg"))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "cfg"))
    importlib.reload(paths)
    plugin = tmp_path / "plugin"
    shutil.copytree(SAMPLE, plugin)
    monkeypatch.setattr(paths, "SAMPLE", plugin)
    importlib.reload(core)
    importlib.reload(memory)
    yield paths, core, memory, plugin, paths.DATA
    monkeypatch.undo()
    for m in (paths, core, memory):
        importlib.reload(m)


def test_new_install_holds_only_what_was_learned(layer):
    paths, core, memory, plugin, data = layer
    assert paths.ensure_data_dir() is None
    s = core.Store()
    assert len(s.glossary) == len(load(plugin / "glossary.json"))
    memory.record_term(s, "Test Feature", "tính năng thử")
    memory.disable_rule(s, s.rules["substitutions"][0]["id"], "sai")
    memory.keep_english(s, "Foo", {"phu": "{term}"}, apply=True)
    assert [g["en"] for g in load(data / "glossary.json")] == ["Foo", "Test Feature"]
    assert len(load(data / "rules.json")["substitutions"]) == 1
    assert [k["term"] for k in load(data / "keep_english.json")] == ["Foo"]
    again = core.Store()
    assert again.rules["substitutions"][0]["disabled"] and any(g["en"] == "Test Feature" for g in again.glossary)


def test_plugin_update_reaches_the_machine_and_user_decisions_win(layer):
    paths, core, memory, plugin, data = layer
    paths.ensure_data_dir()
    s = core.Store()
    mine, theirs = s.glossary[0]["en"], s.glossary[1]["en"]
    memory.record_term(s, mine, "của tôi")
    g = load(plugin / "glossary.json")
    for x in g:
        if x["en"] in (mine, theirs):
            x["vi"] = "bản mới"
    dump(plugin / "glossary.json", g + [{"en": "Brand New", "vi": "mới", "short": None}])
    vi = {x["en"]: x["vi"] for x in core.Store().glossary}
    assert (vi[mine], vi[theirs], vi["Brand New"]) == ("của tôi", "bản mới", "mới")


def test_notes_come_from_plugin_and_edits_stay_local(layer):
    paths, core, memory, plugin, data = layer
    from sony_alpha_viet import knowledge
    paths.ensure_data_dir()
    before = len(knowledge.load(data))
    assert before == len(list((plugin / "knowledge").rglob("*.md")))
    r = knowledge.add("Khẩu độ", "Câu hỏi mới.", data=data)
    assert r["created"] is False
    note = knowledge.get("Khẩu độ", data)["text"]
    assert "Câu hỏi mới." in note and "F" in note and len(knowledge.load(data)) == before
    assert "Câu hỏi mới." not in (plugin / "knowledge" / r["path"]).read_text(encoding="utf-8")


def old_copy(paths, plugin, data):
    """What version 1.4.0 made: a full copy, then `git init`; everything has the time of the install."""
    shutil.copytree(plugin, data)
    (data / ".git").mkdir()
    (data / ".git" / "HEAD").write_text("ref: refs/heads/main\n", encoding="utf-8")
    for f in data.rglob("*"):
        os.utime(f, (1_700_000_000, 1_700_000_000))


def test_old_copy_is_split_without_losing_decisions(layer):
    paths, core, memory, plugin, data = layer
    old_copy(paths, plugin, data)
    g = load(data / "glossary.json")
    stale = g[0]["en"]
    g[0]["vi"] = "bản cũ của plugin"
    g[1].update(vi="tôi chốt", source="user", updated="2026-11-20T00:00:00")
    chosen = g[1]["en"]
    dump(data / "glossary.json", g + [{"en": "Only Mine", "vi": "riêng", "source": "user"}])
    r = load(data / "rules.json")
    r["substitutions"][0].update(disabled=True, disabled_by="user")
    off = r["substitutions"][0]["id"]
    r["substitutions"].append({"id": "L900", "pattern": "a b", "replace": "c", "source": "learned", "learned_from": ["a b", "c"]})
    dump(data / "rules.json", r)
    (data / "tm.jsonl").write_text('{"id": "u0", "en": "x", "vi": "y", "status": "user-approved"}\n', encoding="utf-8")
    note = next((data / "knowledge").rglob("*.md"))
    note.write_text("# Của tôi\n", encoding="utf-8")

    rep = paths.ensure_data_dir()
    assert load(Path(rep["backup"]) / "glossary.json")[-1]["en"] == "Only Mine"
    s = core.Store()
    vi = {x["en"]: x["vi"] for x in s.glossary}
    assert vi[stale] == load(plugin / "glossary.json")[0]["vi"] and vi[chosen] == "tôi chốt" and vi["Only Mine"] == "riêng"
    rules = {x["id"]: x for x in s.rules["substitutions"]}
    assert rules[off]["disabled"] and "L900" in rules and len(s.tm) == 1
    assert note.read_text(encoding="utf-8") == "# Của tôi\n"
    assert not (data / "rules.md").exists() and paths.data_file(data, "rules.md") == plugin / "rules.md"
    assert paths.ensure_data_dir() is None  # once


def test_what_the_plugin_dropped_is_not_taken_for_a_decision(layer):
    paths, core, memory, plugin, data = layer
    old_copy(paths, plugin, data)
    r = load(data / "rules.json")
    r["banned"] += [{"pattern": "phát lại", "why": "cũ"}, {"pattern": "xấu", "why": "tôi cấm", "source": "user"}]
    r["substitutions"].append({"id": "R999", "pattern": "x", "replace": "y", "source": "rev3"})
    dump(data / "rules.json", r)
    gone = data / "knowledge" / "Đã xóa.md"
    gone.write_text("# x\n", encoding="utf-8")
    os.utime(gone, (1_700_000_000, 1_700_000_000))
    paths.ensure_data_dir()
    own = load(data / "rules.json")
    assert [b["pattern"] for b in own["banned"]] == ["xấu"] and "substitutions" not in own and not gone.exists()


def test_full_data_sets_are_left_alone(layer, monkeypatch):
    paths, core, memory, plugin, data = layer
    old_copy(paths, plugin, data)
    (data / ".git" / "config").write_text('[remote "origin"]\n\turl = x\n', encoding="utf-8")
    assert paths.ensure_data_dir() is None and paths.base_for(data) is None
    (data / ".git" / "config").unlink()
    monkeypatch.setattr(paths, "DATA_SOURCE", "env SONY_VN_DATA")
    assert paths.ensure_data_dir() is None and paths.base_for(data) is None
