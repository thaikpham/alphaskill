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
    return [(s["kind"], s["drop"]["id"]) for s in tidy.plan(list(rows), now=NOW)]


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
    steps = tidy.plan(rows, now=NOW)
    assert [(s["kind"], s["drop"]["id"], s["keep"]["id"]) for s in steps] == [("merge", "a", "b")]
    old, kept = tidy.apply(rows, steps, NOW)
    assert rows == saved  # a preview changes nothing
    assert (old["status"], old["replaced_by"], old["retired_because"]) == ("retired", "b", "merge")
    assert kept["count"] == 3 and kept["why"] == "nêu số liệu" and kept["again"] == ["2026-11-01T08:00:00", "2026-11-05T08:00:00"]
    assert tidy.plan([old, kept], now=NOW) == []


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


def used(id, day):
    return {"id": f"{id}{day}", "time": f"{day}T08:00:00", "kind": "used", "key": id}


def test_old_means_that_no_work_used_it():
    t = {"topic": "Khẩu độ"}
    rows = [row("a", "", "Ví dụ vòi nước", "2026-01-01", **t), row("b", "", "Ví dụ con mắt", "2026-01-01", **t),
            row("c", "", "Nêu số f", "2026-01-01", count=2, **t), row("d", "", "Mở bài bằng con số", "2026-01-01"),
            row("e", "", "Vẽ hình", "2026-12-01", **t), row("f", "", "Đợi mãi", "2026-08-01", status="pending"),
            row("g", "", "Mới đợi", status="pending"), row("h", "", "Đã bỏ", "2025-01-01", status="rejected")]
    drops = lambda *seen: [s["key"] for s in tidy.plan(rows, list(seen), NOW)]
    assert drops() == ["waiting:f"]  # nothing known about use yet
    assert drops(used("x", "2026-12-01")) == ["waiting:f"]  # logged for too short a time
    assert drops(used("x", "2026-02-01"), used("b", "2026-11-01")) == ["old:a", "waiting:f"]


def test_a_lesson_that_works_is_never_dropped(mods):
    """It is followed, so the user never has to repeat it."""
    core, lessons, store = mods
    core._save(lessons.LESSONS, [row("a", "", "Mở bài bằng một tình huống chụp cụ thể", "2020-01-01"),
                                 row("b", "", "Giảng bằng ví dụ vòi nước", "2020-01-01", topic="Khẩu độ")])
    core._append(lessons.SEEN, used("x", "2020-01-02"))
    assert [r["id"] for r in lessons.relevant("khẩu độ là gì", "blog")] == ["b"]
    lessons.relevant("khẩu độ là gì", "blog")
    seen = core._load(lessons.SEEN, [])
    assert [o["key"] for o in seen] == ["x", "b"] and tidy.plan(lessons.load(), seen) == []  # used again: still one line this month
    assert [s["key"] for s in tidy.plan(lessons.load(), seen[:1])] == ["old:b"]


def test_keep_one_or_both(mods):
    core, lessons, store = mods
    a, b = row("a", "", "Mở bài bằng một con số cụ thể nhé", "2026-01-01"), row("b", "", "Mở bài bằng một con số cụ thể")
    core._save(lessons.LESSONS, [a, b])
    assert [s["key"] for s in tidy.plan(lessons.load())] == ["merge:a+b"]
    lessons.review(store, approve=["a"])
    assert tidy.plan(lessons.load()) == []  # and b is not proposed in its place
    core._save(lessons.LESSONS, [row("a", "Ảnh rất đẹp", "Ảnh sắc nét", "2026-01-01"), row("b", "Ảnh rất đẹp", "Ảnh rõ từng sợi tóc")])
    lessons.review(store, approve=["a"])  # of two that contradict each other, the one they keep wins
    assert [r["status"] for r in lessons.load()] == ["active", "retired"]


def test_a_closed_pull_request_is_remembered_item_by_item():
    a, b = row("a", "Ảnh rất đẹp", "Ảnh sắc nét", "2026-01-01"), row("b", "Ảnh rất đẹp", "Ảnh rõ từng sợi tóc")
    f, g = (row(i, "", f"Đợi {i}", "2026-01-01", status="pending") for i in "fg")
    first = tidy.plan([a, b, f], now=NOW)
    said_no = tidy.declined_in("Đề xuất khác\n" + tidy.report([a, b, f], first))
    assert said_no == {"contradiction:a+b", "waiting:f"}
    assert [s["key"] for s in tidy.plan([a, b, f, g], now=NOW, declined=said_no)] == ["waiting:g"]
    assert tidy.plan([{**a, "updated": NOW}, b], now=NOW, declined=said_no) == []  # nor the same pair the other way round


def test_command_previews_then_applies(mods, monkeypatch, tmp_path, capsys):
    core, lessons, _ = mods
    core._save(lessons.LESSONS, [row("a", "", "Câu `ngắn` @ai <b>", "2020-01-01", status="pending")])
    body, no = tmp_path / "body.md", tmp_path / "declined.md"
    monkeypatch.setattr("sys.argv", ["tidy", "--report", str(body)])
    assert tidy.main() == 0 and lessons.load()[0]["status"] == "pending"
    text = body.read_text(encoding="utf-8")
    assert "`Câu 'ngắn' @ai <b>`" in text and "<!-- tidy waiting:a -->" in text
    no.write_text(text, encoding="utf-8")
    monkeypatch.setattr("sys.argv", ["tidy", "--apply", "--declined", str(no), "--report", str(body)])
    assert tidy.main() == 0 and lessons.load()[0]["status"] == "pending" and body.read_text(encoding="utf-8") == ""
    monkeypatch.setattr("sys.argv", ["tidy", "--apply", "--report", str(body)])
    assert tidy.main() == 0 and lessons.load()[0]["status"] == "retired"
    assert tidy.main() == 0 and body.read_text(encoding="utf-8") == "" and "Không có" in capsys.readouterr().out


# ---------------- other people ----------------
def test_menu_strings_never_leave(mods):
    core, lessons, store = mods
    store.tm.append({"id": "S1", "en": "Hidden Menu Name", "vi": "Tên ẩn", "status": "user-approved"})
    for mode, after in (("blog", "Mở bài bằng con số"), ("document", "Viết Hidden  menu name in đậm"), ("training", "Xem dòng S1234567"), ("document", "Viết in đậm cụm Tên ẩn"),
                        ("menu", "Ưu tiên từ 2 âm tiết")):
        lessons.record(store, mode, "", after, by="user")
    lessons.record(store, "blog", "", "Bài AI tự rút ra", by="ai")
    out, held = tidy.shareable(store)
    assert [r["after"] for r in out] == ["Mở bài bằng con số"] and held == 3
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
    for s in job["steps"]:  # the token is only where GitHub is called, and no checkout leaves one on disk
        assert ("GH_TOKEN" in s.get("env", {})) == ("gh pr" in s.get("run", "")) and s.get("with", {}).get("persist-credentials", False) is False
    assert "GH_TOKEN" not in job["env"]
    assert re.findall(r"git add (.+?) 2>", script) == ["-- lessons.jsonl"] and "refs/heads/$BRANCH" in script


def test_a_machine_that_syncs_meanwhile_loses_nothing():
    """The pull request was merged while another machine added a lesson and corrected an old one once more."""
    from sony_alpha_viet import merge
    base = [row(i, "", f"Ví dụ {i}", "2020-01-01", topic=t) for i, t in (("a", "ISO"), ("b", "Khẩu độ"))]
    tidied = tidy.apply(base, tidy.plan(base, [used("x", "2020-01-02")], NOW), NOW)
    assert {r["status"] for r in tidied} == {"retired"}
    other = [base[0], {**base[1], "count": 2, "updated": "2026-12-21T09:00:00"}, row("new", "", "Mở bài bằng con số", "2026-12-21")]
    got = {r["id"]: r for r in merge.merge("lessons.jsonl", base, other, tidied)[0]}
    assert got["a"]["status"] == "retired" and got["b"]["status"] == "active" and got["b"]["count"] == 2 and "new" in got
