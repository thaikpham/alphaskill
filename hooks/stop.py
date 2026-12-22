#!/usr/bin/env python3
"""Stop hook of the plugin: the user corrected something this turn and nothing was recorded, so ask Claude once to record it.

Silent unless this session used the plugin's tools. Looks only at the turn that just ended, so each correction is raised at most once.
Off: SONY_VN_REMIND=0."""
import json
import os
import re
import sys

OURS = "sony-alpha-viet"
RECORDS = ("record_lesson", "record_feedback", "record_term", "ban_term", "keep_english", "remember_translation", "disable_rule")
# "sửa lại", "không phải X mà là Y", "đổi/thay X thành/bằng Y", "từ nay…": wording of a correction, with or without diacritics for the clearest ones
CORRECTION = re.compile(
    r"(?<!\w)(?:(?:mình|tôi|em|anh|chị|tui)\s+(?:đã\s+|vừa\s+|mới\s+)?(?:sửa|đổi|viết lại|chỉnh)|(?:sửa|viết|dịch|chỉnh)\s+lại|sửa\s+(?:thành|câu|đoạn|chỗ|từ|chữ|tiêu đề)|"
    r"(?:đổi|thay|sửa)\b.{1,120}?\s(?:thành|bằng|sang)\s|(?:chưa|không)\s+(?:đúng|ổn|chuẩn|tự nhiên|chính xác)|(?:bị\s+)?sai\s+(?:rồi|chỗ|ở|từ|nghĩa)|sai\s*[,.!:;]|"
    r"không phải\b.{1,120}?\smà\s|phải là|nên (?:là|dùng|viết|dịch)|từ (?:nay|giờ|sau)|(?:luôn|đừng|không được|không nên)\s+(?:dùng|viết|dịch|ghi|gọi|mở|kết)|"
    r"nghe\s+(?:gượng|kỳ|lạ|như dịch)|sua lai|viet lai|dich lai|tu nay|khong dung)(?!\w)", re.I | re.S)
REMINDER = (
    "Người dùng có vẻ vừa sửa nội dung trong lượt này mà chưa có lần ghi nào. Nếu đúng là họ sửa cách dịch, cách viết hoặc kiến thức: "
    "chuỗi menu → record_feedback(en, wrong, right, reason); bài viết, tài liệu, câu trả lời, giáo án → "
    "record_lesson(mode, before, after, why, by=\"user\"). Ghi đúng điều họ nói, không tự suy thêm; xong báo một dòng. "
    "Nếu không phải (chỉ đổi yêu cầu, hỏi thêm, sửa code): kết thúc lượt, không cần giải thích.")


def said(content) -> str:
    if isinstance(content, str):
        return content
    return "\n".join(b.get("text", "") for b in content or [] if isinstance(b, dict) and b.get("type") == "text")


def last_turn(path: str) -> tuple:
    """(what the user wrote this turn, tools called this turn, the plugin's tools were used in the session, a .md file changed before Claude acted)"""
    words, tools, ours, edited = [], [], False, False
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            if '"user"' not in line and '"tool_use"' not in line and '"attachment"' not in line:
                continue
            try:
                d = json.loads(line)
            except ValueError:  # the last line can still be half written
                continue
            if not isinstance(d, dict) or d.get("isSidechain"):
                continue
            content = (d.get("message") or {}).get("content")
            if d.get("type") == "assistant":
                names = [b.get("name", "") for b in content or [] if isinstance(b, dict) and b.get("type") == "tool_use"]
                tools += names
                ours = ours or any(n.startswith("mcp__") and OURS in n for n in names)
            elif d.get("type") == "user" and not d.get("isMeta") and not d.get("isCompactSummary"):
                if isinstance(content, list) and any(isinstance(b, dict) and b.get("type") == "tool_result" for b in content):
                    continue
                human = (d.get("origin") or {}).get("kind", "human") == "human"
                words, tools, edited = [said(content)] if human else [], [], False  # a new turn; one started by a notification has no user words
            elif d.get("type") == "attachment":
                a = d.get("attachment") or {}
                if a.get("type") == "queued_command" and a.get("commandMode", "prompt") == "prompt":
                    words.append(said(a.get("prompt")))
                elif a.get("type") == "edited_text_file" and not tools and words and str(a.get("filename", "")).endswith(".md"):
                    edited = True
    return words, tools, ours, edited


def main() -> None:
    ev = json.load(sys.stdin)
    if ev.get("stop_hook_active") or os.environ.get("SONY_VN_REMIND") == "0":
        return
    words, tools, ours, edited = last_turn(os.path.expanduser(ev["transcript_path"]))
    if not ours or any(t.rsplit("__", 1)[-1] in RECORDS for t in tools):
        return
    words = [w for w in words if not w.lstrip().startswith("<")]  # slash commands and other harness text
    if edited or any(CORRECTION.search(w[:4000]) for w in words):
        sys.stdout.reconfigure(encoding="utf-8")
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "Stop", "additionalContext": REMINDER}}, ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
    except Exception:  # a reminder is never worth an error in the user's session
        pass
    sys.exit(0)
