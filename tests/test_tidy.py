"""Weekly clean-up of lessons, and lessons that come from other people."""
import copy
import json
import re
from pathlib import Path

import pytest

from sony_alpha_viet import tidy

NOW = "2026-12-21T08:00:00"
WORKFLOW = Path(__file__).resolve().parents[1] / "data-workflow/tidy-lessons.yml"


def row(id, before, after, day="2026-12-01", **more):
    return {"id": id, "mode": "blog", "topic": "", "before": before, "after": after, "why": "", "by": "user", "status": "active",
            "phrases": [], "count": 1, "added": f"{day}T08:00:00", "updated": f"{day}T08:00:00", **more}


def kinds(*rows):
    return [(s["kind"], s["drop"]["id"]) for s in tidy.plan(list(rows), NOW)]


@pytest.fixture()
def mods(env, monkeypatch):
    core, memory, store = env
    from sony_alpha_viet import knowledge, lessons
    for mod in (lessons, knowledge, tidy):
        monkeypatch.setattr(mod, "core", core)
    for mod in (lessons, tidy):
        monkeypatch.setattr(mod, "memory", memory)
    return core, lessons, store


def test_the_same_lesson_twice_becomes_one():
    a = row("a", "Máy sở hữu thiết kế ấn tượng, rất đẹp!", "Máy nặng 658 g, cầm gọn tay.", "2026-11-01", why="nêu số liệu", again=["2026-11-05T08:00:00"], count=2)
    b = row("b", "máy sở hữu thiết kế ấn tượng rất đẹp", "Máy nặng 658 g, cầm gọn tay")
    rows = [a, b]
    saved = copy.deepcopy(rows)
    steps = tidy.plan(rows, NOW)
    assert [(s["kind"], s["drop"]["id"], s["keep"]["id"]) for s in steps] == [("merge", "a", "b")]
    old, kept = tidy.apply(rows, steps, NOW)
    assert rows == saved  # a preview changes nothing
    assert (old["status"], old["replaced_by"], old["retired_because"]) == ("retired", "b", "merge")
    assert kept["count"] == 3 and kept["why"] == "nêu số liệu" and kept["again"] == ["2026-11-01T08:00:00", "2026-11-05T08:00:00"]
    assert tidy.plan([old, kept], NOW) == []


@pytest.mark.parametrize("x, y", [
    ("Máy nặng 658 g, cầm gọn trong tay", "Máy nặng 514 g, cầm gọn trong tay"),
    ("Nên dùng từ này khi viết bài cho người mới", "Không nên dùng từ này khi viết bài cho người mới"),
    ("Vùng nét nằm ở giữa khung hình", "Màu da ấm hơn khi chỉnh cân bằng trắng"),
])
def test_different_lessons_stay_apart(x, y):
    assert kinds(row("a", "", x), row("b", "", y)) == []


def test_other_topic_or_mode_is_another_lesson():
    a = row("a", "", "Giảng bằng ví dụ vòi nước")
    assert kinds(a, {**a, "id": "b", "topic": "ISO"}) == [] and kinds(a, {**a, "id": "b", "mode": "training"}) == []


def test_two_sentences_with_one_replacement_keep_flagging_it():
    """lessons.repeats needs both rows to know that the replacement is a habit."""
    p = {"phrases": [["ghi hình", "quay phim"]]}
    assert kinds(row("a", "Máy này ghi hình 4K rất nét và mượt", "Máy này quay phim 4K rất nét và mượt", **p),
                 row("b", "Máy này ghi hình 4K khá nét và mượt", "Máy này quay phim 4K khá nét và mượt", **p)) == []


def test_contradiction_keeps_the_newer():
    assert kinds(row("a", "Ảnh rất đẹp", "Ảnh sắc nét", "2026-11-01"), row("b", "Ảnh rất đẹp", "Ảnh rõ từng sợi tóc")) == [("contradiction", "a")]


def test_old_means_unused_for_long_and_never_repeated():
    assert kinds(row("a", "", "Câu ngắn", "2026-01-01"), row("b", "", "Nêu nguồn số liệu", "2026-01-01", count=2),
                 row("c", "", "Mở bài bằng con số"), row("d", "", "Đợi mãi", "2026-08-01", status="pending"),
                 row("e", "", "Mới đợi", status="pending"), row("f", "", "Đã bỏ", "2025-01-01", status="rejected")) == [("old", "a"), ("waiting", "d")]


def test_the_user_can_keep_an_old_lesson(mods):
    core, lessons, store = mods
    core._save(lessons.LESSONS, [row("a", "", "Câu ngắn", "2020-01-01")])
    assert len(tidy.plan(lessons.load())) == 1
    lessons.review(store, approve=["a"])
    assert tidy.plan(lessons.load()) == []


def test_command_previews_then_applies(mods, monkeypatch, tmp_path, capsys):
    core, lessons, _ = mods
    core._save(lessons.LESSONS, [row("a", "", "Câu `ngắn` @ai <b>", "2020-01-01")])
    body = tmp_path / "body.md"
    monkeypatch.setattr("sys.argv", ["tidy", "--report", str(body)])
    assert tidy.main() == 0 and lessons.load()[0]["status"] == "active"
    text = body.read_text(encoding="utf-8")
    assert "`Câu 'ngắn' @ai <b>`" in text and re.search(r"<!-- tidy:[0-9a-f]{12} -->", text)
    monkeypatch.setattr("sys.argv", ["tidy", "--apply", "--report", str(body)])
    assert tidy.main() == 0 and lessons.load()[0]["status"] == "retired"
    assert tidy.main() == 0 and body.read_text(encoding="utf-8") == "" and "Không có" in capsys.readouterr().out


# ---------------- other people ----------------
def test_menu_strings_never_leave(mods):
    core, lessons, store = mods
    store.tm.append({"id": "S1", "en": "Hidden Menu Name", "vi": "Tên ẩn", "status": "user-approved"})
    for mode, after in (("blog", "Mở bài bằng con số"), ("document", "Viết Hidden  menu name in đậm"), ("training", "Xem dòng S1234567"),
                        ("menu", "Ưu tiên từ 2 âm tiết")):
        lessons.record(store, mode, "", after, by="user")
    lessons.record(store, "blog", "", "Bài AI tự rút ra", by="ai")
    out, held = tidy.shareable(store)
    assert [r["after"] for r in out] == ["Mở bài bằng con số"] and held == 2
    assert set(out[0]) == {"mode", "topic", "before", "after", "why"}


def test_received_lessons_wait_for_the_user(mods):
    core, lessons, store = mods
    lessons.record(store, "blog", "", "Mở bài bằng con số", by="user")
    got = tidy.receive(store, [{"mode": "blog", "after": "Kết bài bằng câu hỏi", "by": "user", "status": "active"},
                               {"mode": "blog", "after": "Mở bài bằng con số"}, {"mode": "menu", "after": "x"}, {"mode": "blog", "after": 5}, "x",
                               {"mode": "blog", "after": "  "}])
    assert len(got["waiting"]) == 1 and got["skipped"] == 5
    mine, theirs = lessons.load()
    assert mine["count"] == 1 and (theirs["status"], theirs["by"]) == ("pending", "reviewer")
    assert "error" in tidy.receive(store, {"a": 1})


def test_share_does_not_overwrite(mods, monkeypatch, tmp_path):
    f = tmp_path / "bai-hoc.json"
    monkeypatch.setattr("sys.argv", ["share", str(f)])
    assert tidy.share_main() == 0 and json.loads(f.read_text(encoding="utf-8")) == []
    assert tidy.share_main() == 1


def test_workflow_is_valid_and_touches_only_lessons():
    yaml = pytest.importorskip("yaml")
    job = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))["jobs"]["tidy"]
    script = job["steps"][-1]["run"]
    assert re.findall(r"git add (.+?) 2>", script) == ["-- lessons.jsonl"] and "refs/heads/$BRANCH" in script


def test_a_machine_that_syncs_meanwhile_loses_nothing():
    """The pull request was merged while another machine added a lesson and corrected an old one once more."""
    from sony_alpha_viet import merge
    base = [row("a", "", "Câu ngắn", "2020-01-01"), row("b", "", "Nêu nguồn số liệu", "2020-01-01")]
    tidied = tidy.apply(base, tidy.plan(base, NOW), NOW)
    assert {r["status"] for r in tidied} == {"retired"}
    other = [base[0], {**base[1], "count": 2, "updated": "2026-12-21T09:00:00"}, row("new", "", "Mở bài bằng con số", "2026-12-21")]
    got = {r["id"]: r for r in merge.merge("lessons.jsonl", base, other, tidied)[0]}
    assert got["a"]["status"] == "retired" and got["b"]["status"] == "active" and got["b"]["count"] == 2 and "new" in got
