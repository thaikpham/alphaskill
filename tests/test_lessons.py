"""Self-recording in all four modes: lessons, observations, the Stop hook, and that none of it reaches the public side."""
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
POST = "# Sony A7 IV cho người mới\n\n" + "Máy ảnh này hợp với người mới bắt đầu chụp ảnh gia đình. " * 30


@pytest.fixture()
def srv(env, monkeypatch):
    core, memory, store = env
    from sony_alpha_viet import knowledge, lessons, server
    for mod in (lessons, knowledge):
        monkeypatch.setattr(mod, "core", core)
    monkeypatch.setattr(lessons, "memory", memory)
    for name, value in (("memory", memory), ("core", core), ("store", store), ("DATA", core.DATA), ("PUBLIC", False)):
        monkeypatch.setattr(server, name, value)
    return server


def rows(server, name):
    p = server.DATA / name
    return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines()] if p.exists() else []


# ---------------- lessons ----------------
def test_user_lesson_comes_back_and_flags_the_same_wording(srv):
    r = srv.record_lesson("blog", "Câu một giữ nguyên. Chiếc máy sở hữu thiết kế ấn tượng.", "Câu một giữ nguyên. Máy nặng 658 g, cầm gọn tay.",
                          why="nêu số liệu, không khen chung chung", by="user")
    assert r["status"] == "active" and "Câu một" not in r["saved"]["before"]  # only the changed sentence is kept
    assert srv.paa_generator("Sony A7 IV")["lessons"][0]["why"].startswith("nêu số liệu")
    hit, = srv.style_lint("Đoạn đầu.\nMở ra, chiếc máy sở hữu thiết kế ấn tượng!")["repeated_mistakes"]  # the corrected sentence itself
    assert hit["lesson"] == r["saved"]["id"] and hit["line"] == 2


def test_one_edit_does_not_condemn_a_common_word(srv):
    srv.record_lesson("blog", "Máy có khả năng lấy nét rất ấn tượng.", "Máy có tốc độ lấy nét rất nhanh.", "cụ thể", by="user")
    fine = ("Thân máy có khả năng chống bụi và ẩm.", "Khả năng chống rung 5 trục giúp chụp đêm.")
    for _ in range(2):
        for text in fine:
            assert "repeated_mistakes" not in srv.style_lint(text) and "repeated_mistakes" not in srv.blog_audit(text)
            assert srv.style_lint(text)["lessons"]  # still there to read
        srv.record_lesson("blog", "Máy có khả năng lấy nét rất ấn tượng.", "Máy có tốc độ lấy nét rất nhanh.", by="user")  # same sentence again


def test_same_replacement_in_two_sentences_is_flagged(srv):
    srv.record_lesson("tài liệu", "Bấm nút màu đỏ để ghi hình", "Bấm nút màu đỏ để quay phim", by="user")
    text = "Đoạn đầu.\nBạn chọn chế độ rồi ghi hình tiếp."
    assert "repeated_mistakes" not in srv.style_lint(text)
    srv.record_lesson("blog", "Máy ghi hình 4K rất nét", "Máy quay phim 4K rất nét", by="user")
    for out in (srv.style_lint(text), srv.blog_audit(text)):
        hit, = out["repeated_mistakes"]
        assert (hit["line"], hit["found"], hit["corrected_to"], hit["corrected_times"]) == (2, "ghi hình", "quay phim", 2)
    assert "repeated_mistakes" not in srv.style_lint("Bạn chọn chế độ rồi quay phim.")


def test_a_lesson_about_one_topic_stays_there(srv):
    srv.record_lesson("blog", "Máy này hợp với người mới", "Máy này hợp với người đã quen", by="user", topic="A7R V")
    assert "repeated_mistakes" not in srv.style_lint("ZV-E10: Máy này hợp với người mới.")
    assert srv.style_lint("A7R V: Máy này hợp với người mới.")["repeated_mistakes"]


def test_only_the_user_confirms(srv):
    a = srv.record_lesson("training", "", "Giảng khẩu độ bằng ví dụ vòi nước", topic="Khẩu độ")  # by defaults to ai
    b = srv.record_lesson("blog", "", "Viết khung hình đầy đủ thay cho full-frame", by="user")  # goes against a banned term
    assert a["status"] == b["status"] == "pending" and "cấm" in b["waiting_because"]
    assert not any("lessons" in x for x in srv.search_knowledge("khẩu độ là gì"))
    ids = [a["saved"]["id"], b["saved"]["id"]]
    assert {p["id"] for p in srv.review_lessons()["pending"]} == set(ids)
    r = srv.review_lessons(approve=ids[:1], reject=[ids[1], "không-có"])
    assert r["approved"] == ids[:1] and r["rejected"] == ids[1:] and r["unknown_ids"] == ["không-có"] and r["pending"] == []
    assert srv.search_knowledge("khẩu độ là gì")[-1]["lessons"][0]["id"] == ids[0]
    assert srv.record_lesson("blog", "", "Viết khung hình đầy đủ thay cho full-frame")["status"] == "rejected"  # stays decided


def test_changed_mind_repeat_and_bad_input(srv):
    old = srv.record_lesson("blog", "Ảnh rất đẹp", "Ảnh sắc nét", by="user")["saved"]["id"]
    assert srv.record_lesson("blog", "Ảnh rất đẹp", "Ảnh sắc nét", by="user")["count"] == 2
    assert srv.record_lesson("blog", "Ảnh sắc nét", "Ảnh rõ từng sợi tóc", by="user")["replaced"] == [old]
    assert [x["status"] for x in rows(srv, "lessons.jsonl")] == ["retired", "active"]
    for bad in (("sách", "a", "b"), ("blog", "", ""), ("blog", "Như nhau.", "Như nhau.")):
        assert "error" in srv.record_lesson(*bad, by="user")
    assert "error" in srv.record_lesson("blog", "a", "b", by="thầy")
    assert "record_feedback" in srv.record_lesson("menu", "Vùng nét", "Vùng lấy nét", by="user")["error"]


def test_a_lesson_never_changes_terms_or_rules(srv):
    before = {n: (srv.DATA / n).read_bytes() for n in ("glossary.json", "rules.json", "tm.jsonl", "feedback.jsonl")}
    srv.record_lesson("menu", "", "Ưu tiên từ 2 âm tiết", by="user")
    assert before == {n: (srv.DATA / n).read_bytes() for n in before}
    assert "Ưu tiên từ 2 âm tiết" in srv.get_guidelines("all")
    assert "Bài học" not in srv.get_guidelines("rules")


def test_menu_batch_brings_the_reason_of_a_past_correction_once(srv):
    srv.record_feedback("Alpha Zone", "Khu alpha", "Vùng alpha", reason="Zone = vùng")
    srv.record_feedback("Beta Zone", "Khu beta", "Vùng beta")  # no reason: nothing to explain
    out = srv.prepare_batch([{"en": "Alpha Zone Limit"}, {"en": "Alpha Zone Size"}, {"en": "Beta Zone Size"}])
    assert out[0]["lessons"][0]["why"] == "Zone = vùng"
    assert "lessons" not in out[1] and "lessons" not in out[2]
    srv.record_term("Alpha Zone", "Khu vực alpha")
    srv.record_feedback("Alpha Zone", "Vùng alpha", "Khu vực alpha")  # superseded: the old reason must not come back
    assert "lessons" not in srv.prepare_batch([{"en": "Alpha Zone Limit"}])[0]


# ---------------- observations ----------------
@pytest.mark.parametrize("q", ["khẩu độ là gì", "chụp chân dung xóa phông thế nào", "S-Log3 là gì", "bu sang khi nguoc sang", "pin NP-FZ100", "OSS là gì"])
def test_answered_questions_are_not_logged(srv, q):
    assert not any("weak_match" in r for r in srv.search_knowledge(q))
    assert rows(srv, "observations.jsonl") == []


def test_unanswered_question_is_logged_once_a_day_and_closes_when_a_note_answers(srv):
    q = "chụp sọc LED sân khấu"
    assert "weak_match" in srv.search_knowledge(q)[-1]
    srv.search_knowledge("Chụp sọc LED sân khấu?")
    assert len(rows(srv, "observations.jsonl")) == 1
    asked, = srv.review_lessons()["unanswered_questions"]
    assert asked["question"] == q and asked["asked"] == 1
    r = srv.add_knowledge("1 Kiến thức/Kỹ thuật sáng tạo/Chụp sọc LED sân khấu", "Chụp sân khấu có màn LED bị sọc: hạ tốc độ màn trập.")
    assert r["answered_questions"] == [q] and srv.review_lessons()["unanswered_total"] == 0


def test_question_judged_by_the_reader(srv):
    q = "khẩu độ của ống kính trong vũ trụ"
    srv.search_knowledge("khẩu độ")
    assert srv.review_lessons()["unanswered_total"] == 0
    srv.search_knowledge(q, unanswered=True)
    item, = srv.review_lessons()["unanswered_questions"]
    assert srv.review_lessons(reject=[item["id"]])["unanswered_total"] == 0


def test_only_the_first_audit_of_a_post_counts(srv):
    first = {f["id"] for f in srv.blog_audit(POST, "Sony A7 IV")["failed"]}
    srv.blog_audit(POST + "\n\nThêm một câu.", "Sony A7 IV")
    seen, = rows(srv, "observations.jsonl")
    assert set(seen["failed"]) == first and 11 in first
    srv.blog_audit("# Ngắn\n\nMột câu.")  # a snippet, not a post
    for n in (2, 3):
        assert "often_failed" not in srv.paa_generator("Sony A7 IV")
        srv.blog_audit(POST.replace("A7 IV", f"A7 {n}"))
    assert {"id": 11, "item": "TL;DR 40–70 từ", "failed": 3, "of": 3} in srv.paa_generator("Sony A7 IV")["often_failed"]


def test_rules_undone_by_the_user_are_listed(srv):
    srv.store.rules["substitutions"] += [
        {"id": "L-x", "pattern": "Khu", "replace": "Vùng", "source": "learned", "learned_from": "Khu→Vùng"},
        {"id": "B-x", "pattern": "Miền", "replace": "Vùng", "source": "builtin"}]
    srv.store.save_rules(); srv.store._index()
    srv.record_feedback("Gamma", "Vùng gamma", "Khu gamma")
    srv.record_feedback("Delta", "Vùng delta", "Miền delta")
    r = srv.review_lessons()
    assert [x["id"] for x in r["rules_undone_by_user"]] == ["L-x"]
    assert {"rule": "B-x", "times": 1} in r["builtin_rules_user_disagrees_with"]


def test_a_read_only_folder_does_not_break_a_lookup(srv, monkeypatch):
    def full(*a):
        raise OSError("read-only")
    monkeypatch.setattr(srv.core, "_append", full)
    assert srv.search_knowledge("chụp sọc LED sân khấu")


# ---------------- private stays private ----------------
def test_public_mode_neither_records_nor_shows_lessons(srv, monkeypatch):
    srv.record_lesson("blog", "", "Mở bài bằng số liệu", by="user")
    srv.record_lesson("training", "", "Trả lời ngắn", by="user")
    monkeypatch.setattr(srv, "PUBLIC", True)
    srv.search_knowledge("chụp sọc LED sân khấu"); srv.blog_audit(POST)
    assert rows(srv, "observations.jsonl") == []
    said = json.dumps([srv.search_knowledge("khẩu độ"), srv.style_lint(POST), srv.paa_generator("A7"), srv.lookup_prose_term("Aperture"),
                       srv.get_guidelines("all"), srv.get_guidelines("lessons"), srv.prepare_batch([{"en": "Aperture"}])], ensure_ascii=False)
    assert "Mở bài bằng số liệu" not in said and "Trả lời ngắn" not in said
    assert {"record_lesson", "review_lessons"} <= set(srv.WRITE_TOOLS)


def test_export_and_code_repo_never_get_them(srv, tmp_path):
    srv.record_lesson("blog", "", "Bí mật nội bộ", by="user")
    srv.search_knowledge("chụp sọc LED sân khấu")
    out = tmp_path / "public"
    subprocess.run([sys.executable, str(ROOT / "scripts/export_public_data.py"), str(srv.DATA), str(out)], check=True, capture_output=True)
    assert not {"lessons.jsonl", "observations.jsonl", "evals.jsonl"} & {f.name for f in out.rglob("*")}
    private = re.compile(re.search(r'PRIVATE = re\.compile\(r"(.+?)", re\.I\)', (ROOT / "scripts/claude_hook.py").read_text(encoding="utf-8")).group(1), re.I)
    assert private.search("data/lessons.jsonl") and private.search("observations.jsonl")


def test_the_plugins_sample_data_is_left_alone(srv, monkeypatch):
    from sony_alpha_viet import paths
    monkeypatch.setattr(paths, "SAMPLE", srv.DATA)
    srv.search_knowledge("chụp sọc LED sân khấu")
    assert rows(srv, "observations.jsonl") == []


def test_two_machines_merge():
    from sony_alpha_viet import merge
    a, b = ({"id": i, "after": i, "status": "active", "updated": "1"} for i in "ab")
    out, conflicts = merge.merge("lessons.jsonl", [a], [{**a, "status": "retired", "updated": "2"}], [a, b])
    assert {x["id"]: x["status"] for x in out} == {"a": "retired", "b": "active"} and not conflicts
    x, y = {"id": "1", "time": "2"}, {"id": "2", "time": "1"}
    assert merge.merge("observations.jsonl", [], [x], [x, y])[0] == [y, x]


# ---------------- Stop hook ----------------
def user(text, **kw):
    return {"type": "user", "message": {"role": "user", "content": text}, **kw}


def call(name):
    return {"type": "assistant", "message": {"role": "assistant", "content": [{"type": "tool_use", "name": name, "input": {}}]}}


RESULT = user([{"type": "tool_result", "content": "Sai rồi, sửa lại"}])
USED = [user("Viết bài về A7 IV"), call("mcp__plugin_sony-alpha-viet_sony-alpha-viet__blog_audit"), RESULT]
FIX = user("Câu mở bài nghe gượng, sửa lại thành: Máy nặng 658 g.")
FILE = {"type": "attachment", "attachment": {"type": "edited_text_file", "filename": "/x/bai.md"}}


def stop(tmp_path, lines, host="claude", **event):
    p = tmp_path / "t.jsonl"
    p.write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in lines) + '\n{"type":"user","mess', encoding="utf-8")
    env = {"PATH": "/usr/bin:/bin", **event.pop("env", {})}
    r = subprocess.run([sys.executable, str(ROOT / "hooks/stop.py"), *([host] if host != "claude" else [])], input=json.dumps({"transcript_path": str(p), "stop_hook_active": False, **event}),
                       capture_output=True, text=True, encoding="utf-8", env=env)
    assert r.returncode == 0 and not r.stderr
    out = json.loads(r.stdout) if r.stdout else {}
    assert host == "claude" or not out or out["decision"] == "block"
    return out.get("reason") or out.get("hookSpecificOutput", {}).get("additionalContext", "")


@pytest.mark.parametrize("turn", [
    [FIX], [FIX, call("Edit"), RESULT], [user([{"type": "text", "text": "từ nay đừng dùng 'siêu phẩm'"}])],
    [user("Sai, khẩu độ không phải độ mở của màn trập mà là của ống kính")], [user("mình vừa sửa đoạn 2 rồi, xem lại nhé")],
    [user("ok"), FILE], [user("tiếp đi"), call("Read"), {"type": "attachment", "attachment": {"type": "queued_command", "prompt": "đổi 'ghi hình' thành 'quay phim'"}}],
])
def test_stop_reminds_about_an_unrecorded_correction(tmp_path, turn):
    assert "record_lesson" in stop(tmp_path, USED + turn)


@pytest.mark.parametrize("turn", [
    [FIX, call("mcp__sony-alpha-viet__record_lesson")], [FIX, call("mcp__sony-alpha-viet__record_feedback"), RESULT],
    [user("Viết tiếp phần FAQ")], [user("Cảm ơn, tốt rồi")], [user("A7 IV hay A7C II hợp người mới?")],
    [FIX, call("Edit"), user("Sửa lại xong", origin={"kind": "task-notification"})], [user("sửa lại đi", isMeta=True)],
    [FIX, user("Giờ làm bài khác")], [user("ok"), call("Edit"), FILE], [user("<command-name>/x</command-name> sửa lại")],
])
def test_stop_is_silent_otherwise(tmp_path, turn):
    assert stop(tmp_path, USED + turn) == ""


def test_stop_never_loops_and_ignores_other_sessions(tmp_path):
    assert stop(tmp_path, USED + [FIX], stop_hook_active=True) == ""
    assert stop(tmp_path, USED + [FIX], env={"SONY_VN_REMIND": "0"}) == ""
    assert stop(tmp_path, [user("Sửa code"), call("Bash"), FIX]) == ""
    assert stop(tmp_path, USED + [FIX], transcript_path=str(tmp_path / "missing.jsonl")) == ""


# Codex and Gemini CLI write other transcripts; the lines below are cut from real ones (codex 0.179, gemini 0.74).
def codex(*turns):
    out = []
    for text, *tools in turns:
        out += [{"type": "event_msg", "payload": {"type": "task_started", "turn_id": "t"}},
                {"type": "response_item", "payload": {"type": "message", "role": "user", "content": [{"type": "input_text", "text": "<environment_context> sửa lại"}]}},
                {"type": "response_item", "payload": {"type": "message", "role": "user", "content": [{"type": "input_text", "text": "# AGENTS.md instructions\nkhông được dùng"}]}},
                {"type": "response_item", "payload": {"type": "message", "role": "user", "content": [{"type": "input_text", "text": text}]}}]
        out += [{"type": "response_item", "payload": {"type": "function_call", "name": n, "namespace": "mcp__sony_alpha_viet", "arguments": "{}"}} for n in tools]
    return out


def gemini(*turns):
    out = []
    for text, *tools in turns:
        out += [{"type": "user", "content": [{"text": text}]}, {"$set": {"lastUpdated": "x"}}]
        out += [{"type": "gemini", "content": "", "toolCalls": [{"name": "mcp_sony-alpha-viet_" + n, "args": {}}]} for n in tools]
        out += [{"type": "user", "content": [{"functionResponse": {"name": "x", "response": {"output": "Sai rồi, sửa lại"}}}]}] if tools else []
    return out


@pytest.mark.parametrize("host, write", [("codex", codex), ("gemini", gemini)])
def test_the_other_hosts_get_the_same_reminder(tmp_path, host, write):
    fix = FIX["message"]["content"]
    ask = lambda *turns, **event: stop(tmp_path, write(*turns), host, prompt=turns[-1][0], **event)
    used = ("Viết bài về A7 IV", "blog_audit")
    assert "record_lesson" in ask(used, (fix,)) and "record_lesson" in ask(used, (fix, "lookup_term"))
    assert ask(used, (fix, "record_lesson")) == "" and ask(used, (fix, "record_feedback")) == ""  # recorded already
    assert "record_lesson" in ask(("ghi nhé", "record_lesson"), (fix,))  # an earlier turn's record does not count
    assert ask(used, ("Viết tiếp phần FAQ",)) == "" and ask(used, (fix,), ("Giờ làm bài khác",)) == ""
    assert ask(("Sửa code",), (fix,)) == ""  # the plugin was not used in this session
    assert ask(used, (fix,), stop_hook_active=True) == ""


def test_codex_calls_made_from_a_script_count(tmp_path):
    done = {"type": "event_msg", "payload": {"type": "item_completed", "item": {"type": "McpToolCall", "server": "sony-alpha-viet", "tool": "record_lesson"}}}
    turns = codex(("Viết bài", "blog_audit"), (FIX["message"]["content"],))
    assert stop(tmp_path, turns, "codex") and stop(tmp_path, turns + [done], "codex") == ""


def test_every_host_declares_both_hooks():
    load = lambda f: json.loads((ROOT / f).read_text(encoding="utf-8"))
    command = lambda hooks, event: hooks[event][0]["hooks"][0]["command"]
    claude, codex_hooks = load(".claude-plugin/plugin.json")["hooks"], load(load(".codex-plugin/plugin.json")["hooks"])["hooks"]
    shared = load("hooks/hooks.json")["hooks"]  # read by Gemini CLI and Claude Code alike; Claude Code skips AfterAgent
    assert command(claude, "Stop").endswith('" python hooks/stop.py') and command(codex_hooks, "Stop").endswith('" python hooks/stop.py codex')
    assert command(shared, "AfterAgent").endswith('" python hooks/stop.py gemini')
    assert "session_end.py" in command(codex_hooks, "SessionEnd") and codex_hooks["SessionEnd"][0]["hooks"][0]["timeout"] <= 3
    # each host fills in its own variable and the shell drops the other: one entry, and never two pushes in Claude Code
    assert command(shared, "SessionEnd") == 'uv run --no-project --quiet --directory "${CLAUDE_PLUGIN_ROOT}${extensionPath}" python hooks/session_end.py' and "SessionEnd" not in claude


@pytest.mark.skipif(os.name == "nt", reason="the stand-in for uv is a shell script")
def test_session_end_leaves_a_gemini_extension_untouched(tmp_path):
    """Gemini CLI blocks an extension whose folder got new files, so the push must use the environment outside it."""
    ext, log = tmp_path / ".gemini/extensions/sony-alpha-viet", tmp_path / "log"
    (ext / "hooks").mkdir(parents=True)
    for f in ("hooks/session_end.py", "gemini-extension.json"):
        (ext / f).write_bytes((ROOT / f).read_bytes())
    (tmp_path / "uv").write_text(f'#!/bin/sh\necho "$UV_PROJECT_ENVIRONMENT|$PYTHONDONTWRITEBYTECODE|$*" > {log}.tmp; mv {log}.tmp {log}\n', encoding="utf-8")
    (tmp_path / "uv").chmod(0o755)

    def end():
        log.unlink(missing_ok=True)
        subprocess.run([sys.executable, str(ext / "hooks/session_end.py")], check=True, env={"PATH": f"{tmp_path}:/usr/bin:/bin"})
        for _ in range(100):
            if log.exists():
                return log.read_text(encoding="utf-8").strip().split("|")
            time.sleep(0.05)
    assert end()[:2] == ["", ""]  # any other host: uv's own default
    (ext / ".gemini-extension-install.json").write_text("{}", encoding="utf-8")
    venv, no_cache, args = end()
    assert Path(venv).resolve() == (tmp_path / ".gemini/sony-alpha-viet/venv").resolve() and no_cache == "1" and args.endswith("sony_alpha_viet.sync end")
