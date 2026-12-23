#!/usr/bin/env python3
"""End-of-turn hook: the user corrected something this turn and nothing was recorded, so ask the AI once to record it.

    stop.py [claude | codex | gemini | antigravity]     on Stop; Gemini CLI: on AfterAgent; Antigravity: on Stop and after every MCP call

Silent unless this session used the plugin's tools. Looks only at the turn that just ended, so each correction is raised at most once.
The transcript formats are not promised by Codex or Gemini CLI: anything unknown means no reminder, never an error. Antigravity's is not even
described, so there the calls are written down as they happen.
Off: SONY_VN_REMIND=0."""
import hashlib
import json
import os
import re
import sys
import time
from pathlib import Path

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
    return "\n".join(b.get("text", "") for b in content or [] if isinstance(b, dict) and b.get("type") in ("text", "input_text", None))


def rows(path: str, *marks: str):
    """The transcript's JSON objects, skipping lines without any of `marks` before parsing them: transcripts grow to many megabytes."""
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            if any(m in line for m in marks):
                try:
                    d = json.loads(line)
                except ValueError:  # the last line can still be half written
                    continue
                if isinstance(d, dict):
                    yield d


# Each returns (what the user wrote this turn, tools called this turn, tools called in the session, a .md file changed before the AI acted)
def claude_turn(ev: dict) -> tuple:
    words, tools, session, edited = [], [], [], False
    for d in rows(ev["transcript_path"], '"user"', '"tool_use"', '"attachment"'):
        if d.get("isSidechain"):
            continue
        content = (d.get("message") or {}).get("content")
        if d.get("type") == "assistant":
            names = [b.get("name", "") for b in content or [] if isinstance(b, dict) and b.get("type") == "tool_use"]
            tools += names
            session += names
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
    return words, tools, session, edited


def codex_turn(ev: dict) -> tuple:
    words, tools, session = [], [], []
    for d in rows(ev["transcript_path"], '"task_started"', '"user"', '"function_call"', '"McpToolCall"'):
        p = d.get("payload") or {}
        item = p.get("item") or {}
        name = ""
        if p.get("type") == "task_started":
            words, tools = [], []
        elif p.get("type") == "message" and p.get("role") == "user":
            words.append(said(p.get("content")))
        elif p.get("type") == "function_call":
            name = f"{p.get('namespace') or ''}__{p.get('name')}"
        elif item.get("type") == "McpToolCall":  # also the calls a model makes from a script
            name = f"mcp__{item.get('server')}__{item.get('tool')}"
        if name:
            tools.append(name)
            session.append(name)
    return [w for w in words if not w.startswith("# AGENTS.md")], tools, session, False


def gemini_turn(ev: dict) -> tuple:
    tools, session = [], []
    for d in rows(ev["transcript_path"], '"user"', '"toolCalls"'):
        if d.get("type") == "user" and "functionResponse" not in json.dumps(d.get("content")):
            tools = []
        for c in d.get("toolCalls") or []:
            tools.append(c.get("name", ""))
            session.append(c.get("name", ""))
    return [ev.get("prompt") or ""], tools, session, False


def antigravity(ev: dict) -> dict:
    """One small file per conversation: the names of our tools as they are called, "-" where a turn ended, "=" and a hash for what was raised."""
    top = ev.get("rootConversationId") or ev["conversationId"]
    log = Path(os.environ.get("XDG_CACHE_HOME") or "~/.cache").expanduser() / "sony-alpha-viet" / "turns" / re.sub(r"[^\w-]", "", top)
    if ev.get("hookEventName") == "PostToolUse":
        call = ev["toolCall"]
        args = call.get("args") or {}
        name = f"{args.get('ServerName')}/{args.get('ToolName')}" if call["name"] == "call_mcp_tool" else call["name"]
        if OURS in name.replace("_", "-"):
            log.parent.mkdir(parents=True, exist_ok=True)
            with open(log, "a", encoding="utf-8") as f:  # appended: calls can run side by side
                f.write(("failed" if ev.get("error") else re.sub(r"\s", "", name)) + "\n")
        return {}
    if not log.exists() or ev.get("fullyIdle") is False or top != ev["conversationId"]:  # nothing of ours, not over yet, or a subagent
        return {}
    for old in log.parent.iterdir():
        if time.time() - old.stat().st_mtime > 30 * 86400:
            old.unlink()
    lines = log.read_text(encoding="utf-8").split()
    turn = lines[len(lines) - lines[::-1].index("-"):] if "-" in lines else lines
    said_last = ev.get("lastUserInput") or ""
    seen = "=" + hashlib.sha256(said_last.encode()).hexdigest()[:16]  # a turn that nobody typed still carries the last thing the user wrote
    why = ev.get("terminationReason") or ""
    remind = not (ev.get("continuationActive") or why in ("ERROR", "USER_CANCELED") or why.startswith("MAX_") or seen in lines
                  or any(t.endswith(RECORDS) for t in turn) or os.environ.get("SONY_VN_REMIND") == "0") and bool(CORRECTION.search(said_last[:4000]))
    with open(log, "a", encoding="utf-8") as f:
        f.write(f"{seen}\n-\n" if remind else "-\n")
    return {"decision": "continue", "reason": REMINDER} if remind else {}


def answer(ev: dict, host: str) -> dict:
    if host == "antigravity":
        return antigravity(ev)
    if ev.get("stop_hook_active") or os.environ.get("SONY_VN_REMIND") == "0":
        return {}
    ev["transcript_path"] = os.path.expanduser(ev["transcript_path"])
    words, tools, session, edited = {"claude": claude_turn, "codex": codex_turn, "gemini": gemini_turn}[host](ev)
    ours = any(n.startswith("mcp_") and OURS in n.replace("_", "-") for n in session)  # mcp__plugin_X_X__t, mcp__x_y__t, mcp_X_t
    if not ours or any(t.endswith(RECORDS) for t in tools):
        return {}
    words = [w for w in words if not w.lstrip().startswith("<")]  # slash commands and other harness text
    if not edited and not any(CORRECTION.search(w[:4000]) for w in words):
        return {}
    return {"hookSpecificOutput": {"hookEventName": "Stop", "additionalContext": REMINDER}} if host == "claude" else {"decision": "block", "reason": REMINDER}


if __name__ == "__main__":
    host, out = sys.argv[1] if len(sys.argv) > 1 else "claude", {}
    try:
        out = answer(json.load(sys.stdin.buffer), host)  # UTF-8 on Windows too
    except Exception:  # a reminder is never worth an error in the user's session
        pass
    if out or host == "antigravity":  # Antigravity expects an object every time
        sys.stdout.reconfigure(encoding="utf-8")
        print(json.dumps(out, ensure_ascii=False))
    sys.exit(0)
