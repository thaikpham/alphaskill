"""MCP server: Sony Alpha Vietnamese menu translator + blog audit."""
from __future__ import annotations

import contextlib
import functools
import json
import threading
from pathlib import Path

import anyio
from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations

from . import core, lessons, memory, blog
from . import obsidian, paths, profile, sync
from .paths import DATA, ensure_data_dir
from .core import Store

# Ensure data dir on first run; an old full copy is split into plugin data + own part
MIGRATION = ensure_data_dir()

# Left out of a server open to the Internet: they write, or take a path on this machine.
WRITE_TOOLS = ("record_term", "record_feedback", "record_lesson", "review_lessons", "remember_translation", "ban_term", "keep_english", "learn",
               "disable_rule", "commit_memory", "xls_read", "xls_write", "xls_review", "xls_apply_agreed", "obsidian_export", "obsidian_import", "obsidian_audit_note", "ingest_docs", "ingest_helpguide", "add_knowledge", "colorlab_pack")
# What each host needs to know before it runs a tool. Without this Codex and ChatGPT treat even a lookup as a write and stop to ask, every time.
READS_FILES = ("xls_read",)
MAY_REPLACE_FILES = ("xls_write", "xls_review", "xls_apply_agreed", "obsidian_export", "obsidian_import", "obsidian_audit_note", "colorlab_pack", "colorlab_html")
USES_THE_WEB = ("ingest_helpguide", "citation_checker")


def hints(name: str) -> ToolAnnotations:
    """The other write tools add to the user's own data, which git keeps: nothing is lost, so no question each time."""
    if name not in WRITE_TOOLS + MAY_REPLACE_FILES or name in READS_FILES:
        return ToolAnnotations(readOnlyHint=True, openWorldHint=name in USES_THE_WEB)
    return ToolAnnotations(readOnlyHint=False, destructiveHint=name in MAY_REPLACE_FILES, openWorldHint=name in USES_THE_WEB)


# Codex shows the model only the first 250 characters of this, and of the skill only its name: say here when to use both.
WHEN = "Tiếng Việt cho máy ảnh Sony Alpha: dịch menu, hướng dẫn; viết, audit blog; trả lời học viên, giáo án. Kể cả một câu ngắn: "
FIRST = WHEN + 'đọc skill sony-alpha-viet, gọi get_guidelines(section="lessons") rồi mới trả lời; người dùng sửa thì gọi record_lesson.'

mcp = FastMCP("sony-alpha-viet", instructions=(
    FIRST + "\n\n"
    "**Menu**: prepare_batch (bộ nhớ dịch + thuật ngữ) → dịch → check_translation từng chuỗi, sửa đến khi ok. "
    "Bản tự dịch: remember_translation (nháp). Người dùng duyệt: remember_translation(approved=True) hoặc record_term; họ sửa: record_feedback. "
    "Chỉ approved=True hoặc learn(approve=…) khi chính người dùng đã nói đồng ý. Họ muốn giữ một từ tiếng Anh: keep_english.\n\n"
    "**Blog, tài liệu**: get_guidelines(section=\"voice\") → lookup_prose_term → viết → style_lint → blog_audit (Đạt từ 80 điểm) → faq_schema.\n\n"
    "**Câu hỏi nhiếp ảnh, giáo án**: search_knowledge → trả lời theo note và nêu tên note; đọc mà không thấy câu trả lời → gọi lại với unanswered=True.\n\n"
    "**Tự ghi nhận**: họ sửa bài viết, câu trả lời, giáo án → record_lesson (by=\"user\"). Làm theo `lessons` và `repeated_mistakes` trong kết quả tool; thuật ngữ khóa luôn thắng bài học. "
    "Cuối phiên: learn, review_lessons, đưa `pending` cho người dùng quyết, rồi commit_memory (trên cloud gọi ngay sau mỗi nhóm mục được chốt; "
    "`sync.ok=False` hoặc `sync.conflicts` thì báo người dùng)."))
store = Store()
PUBLIC = False  # set by make_public(): nothing of the user is shown or recorded
LOCK = threading.RLock()  # a tool call and the background pull never touch the data files at the same time


# These read the data files, change them and write them back: no other session may write in between.
LEARNS = ("record_term", "record_feedback", "record_lesson", "review_lessons", "remember_translation", "ban_term", "keep_english", "learn",
          "disable_rule", "obsidian_import", "add_knowledge")


def tool(fn):
    """mcp.tool() that first picks up changes made by other processes, so a stale in-memory copy never overwrites them."""
    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        if PUBLIC:  # nothing is written, so strangers do not wait for each other
            _check_size(fn.__name__, kwargs)
            with LOCK:
                store.refresh()
            return fn(*args, **kwargs)
        with LOCK, paths.exclusive(DATA) if fn.__name__ in LEARNS else contextlib.nullcontext():
            store.refresh()
            try:
                return fn(*args, **kwargs)
            finally:
                if fn.__name__ in LEARNS:  # what a session next door writes during any other tool is still news to us
                    store.mark_current()
    return mcp.tool(annotations=hints(fn.__name__))(wrapper)


# A server open to the Internet: one call must not keep everybody waiting. A long post is about 20,000 characters.
MOST = {"markdown": 60_000, "source": 60_000, "text": 60_000, "items": 100}
MOST_OTHER, MOST_LINES = 2_000, 3_000
ONE_STRING = ("lookup_term", "search_memory", "check_fit")  # their `text` is a menu string, not a post


def _check_size(tool: str, args: dict) -> None:
    def size(v) -> int:
        return len(v) if isinstance(v, str) else sum(map(size, v)) if isinstance(v, (list, tuple)) else sum(map(size, v.values())) if isinstance(v, dict) else 0
    for name, value in args.items():
        if isinstance(value, list) and len(value) > MOST["items"]:
            raise ValueError(f"{name}: tối đa {MOST['items']} mục mỗi lần gọi, hãy chia nhỏ")
        most = MOST_OTHER * 10 if name == "items" else MOST_OTHER if tool in ONE_STRING else MOST.get(name, MOST_OTHER)
        if isinstance(value, str) and value.count("\n") > MOST_LINES:
            raise ValueError(f"{name}: tối đa {MOST_LINES} dòng mỗi lần gọi trên máy chủ công khai")
        if size(value) > most:
            raise ValueError(f"{name}: tối đa {most} ký tự mỗi lần gọi trên máy chủ công khai; bản cài trên máy bạn không có giới hạn này")


def _layout(max_width, font_w, font_h, rows, linefeed):
    if not max_width:
        return None
    return {"max_w": max_width, "font_w": font_w or 27, "font_h": font_h or 36, "rows": rows or 1, "linefeed": linefeed or "Off"}


@tool
def get_guidelines(section: str = "all") -> str:
    """Quy tắc dịch, ngoại lệ giữ tiếng Anh và các thuật ngữ đã khóa. section: all | rules | exceptions | locked_terms | keep_english | lessons | voice | learning_log.
    voice = giọng viết đang dùng cho blog, tư vấn, trả lời (không nằm trong all)."""
    parts = []
    if section == "voice":
        return (_get_skill_root() / "references" / profile.VOICES[profile.voice()]).read_text(encoding="utf-8")
    if core.REPAIRED and not PUBLIC:  # the first thing every session reads
        parts.append("## Báo ngay cho người dùng: có file dữ liệu bị hỏng, đã sửa và giữ lại bản hỏng\n" + "\n".join(
            f"- {r['file']}: {r['done']} (bản hỏng: {r['damaged_copy']})" for r in core.REPAIRED))
    if section in ("all", "rules"):
        parts.append(paths.data_file(DATA, "rules.md").read_text(encoding="utf-8"))
    if section in ("all", "exceptions"):
        parts.append("## Ngoại lệ giữ nguyên tiếng Anh\n" + json.dumps(store.exceptions, ensure_ascii=False, indent=1))
    if section in ("all", "locked_terms"):
        locked = [f"- {g['en']} = {g['vi']}" + (f" (ngắn: {g['short']})" if g.get('short') and g['short'] != g['vi'] else "") +
                  (f" — {g['note']}" if g.get("note") else "") for g in store.glossary if g.get("locked")]
        parts.append("## Thuật ngữ đã khóa (ưu tiên cao nhất)\n" + "\n".join(locked))
    if section in ("all", "keep_english"):
        ke_list = [f"- {k['term']}: {', '.join(k.get('vi_variants', {}).keys())}" + (f" — {k['why']}" if k.get('why') else "") for k in store.keep]
        parts.append("## Thuật ngữ giữ tiếng Anh (keep_english)\n" + ("\n".join(ke_list) if ke_list else "Trống"))
    if section in ("all", "lessons") and not PUBLIC:
        rows = [r for r in lessons.active(*(("menu",) if section == "all" else ())) if section == "lessons" or not r["topic"]][:30 if section == "lessons" else 8]
        if rows:
            parts.append("## Bài học người dùng đã xác nhận (thuật ngữ khóa vẫn thắng). Học cách sửa; đừng chép số liệu hay tên máy trong ví dụ sang bài khác\n" + "\n".join(
                f"- [{r['mode']}{', ' + r['topic'] if r['topic'] else ''}] " + (f"`{lessons._cut(r['before'], 200)}` → " if r["before"] else "")
                + f"`{lessons._cut(r['after'], 200)}`" + (f" ({r['why']})" if r["why"] else "") for r in rows))
    if section in ("all", "learning_log") and not PUBLIC and (DATA / "LEARNING_LOG.md").exists():
        parts.append((DATA / "LEARNING_LOG.md").read_text(encoding="utf-8")[-4000:])
    return "\n\n".join(parts)


@tool
def lookup_term(text: str, limit: int = 20) -> list[dict]:
    """Thuật ngữ trong glossary xuất hiện trong chuỗi tiếng Anh (hoặc gần đúng với từ cần tra)."""
    return core.lookup_terms(store, text, limit)


@tool
def search_memory(text: str, limit: int = 5, min_score: float = 0.55) -> list[dict]:
    """Tìm bản dịch gần giống trong bộ nhớ dịch: những bản người dùng đã duyệt (lúc mới cài thì trống).
    status="ai-draft" là bản AI nháp chưa ai duyệt, chỉ để tham khảo."""
    return core.search_tm(store, text, limit, min_score)


@tool
def prepare_batch(items: list[dict]) -> list[dict]:
    """Chuẩn bị dịch hàng loạt. items: [{id?, en, max_width?, font_w?, font_h?, rows?, linefeed?}].
    Trả về cho mỗi chuỗi: exact_match (bản khớp 100%, không tính nháp), draft_match (bản AI nháp, cần kiểm lại), bộ nhớ gần giống, thuật ngữ liên quan, `lessons` (lần sửa trước của chuỗi tương tự kèm lý do)."""
    out, told = [], set()
    for it in items:
        en = it["en"]
        tm = core.search_tm(store, en, 3)
        terms = core.lookup_terms(store, en, 12)
        same = [m for m in tm if m["score"] >= 0.999]
        exact = next((m for m in same if not core.is_draft(m)), None)
        draft = next((m for m in same if core.is_draft(m)), None)
        out.append({"id": it.get("id"), "en": en, "exact_match": exact["vi"] if exact else None,
                    "draft_match": draft["vi"] if draft and not exact else None,
                    "memory": tm, "terms": [{"en": g["en"], "vi": g["vi"], "short": g.get("short"), "locked": g.get("locked"), "note": g.get("note")} for g in terms]})
        if not PUBLIC:
            new = [x for x in lessons.menu(store, en) if json.dumps(x, sort_keys=True) not in told]  # each lesson once per batch
            told.update(json.dumps(x, sort_keys=True) for x in new)
            if new:
                out[-1]["lessons"] = new
    return out


@tool
def check_translation(en: str, vi: str, max_width: int = 0, font_w: int = 0, font_h: int = 0, rows: int = 1,
                      linefeed: str = "Off", autofix: bool = True) -> dict:
    """Kiểm tra bản dịch: sai số, mất phủ định, nghĩa trái ngược, thiếu dấu, chưa dịch, tiếng Anh sót, từ bị cấm, viết tắt rụng chữ, biến/icon,
    thống nhất với bộ nhớ, độ rộng OSD. ok=False: phải sửa. Mục "warn": đọc lại, chỉ giữ khi có lý do. ok=True không bảo đảm đúng nghĩa: tự đọc lại bản gốc.
    autofix=True: áp quy tắc tự động trước rồi kiểm tra lại, trả về bản đã sửa."""
    lay = _layout(max_width, font_w, font_h, rows, linefeed)
    fixed = core.apply_rules(store, vi, en, lay) if autofix else {"text": vi, "changed": False, "applied": []}
    res = core.audit(store, en, fixed["text"], lay)
    res.update({"text": fixed["text"], "autofixed": fixed["changed"], "rules_applied": fixed["applied"]})
    if fixed.get("blocked_by_locked"):
        res["rules_blocked_by_locked"] = fixed["blocked_by_locked"]
    # Add short_candidates when fit is BORDER/OVER
    if lay and res.get("fit", {}).get("verdict") in ("BORDER", "OVER"):
        res["short_candidates"] = core.suggest_short(store, en, fixed["text"], lay, limit=5)
    return res


@tool
def check_fit(text: str, max_width: int, font_w: int = 27, font_h: int = 36, rows: int = 1, linefeed: str = "Off") -> dict:
    """Ước lượng độ rộng hiển thị OSD. OK ≤92%, BORDER 93–100% (cần SonyTool xác nhận), OVER = vượt."""
    return core.fit(text, max_width, font_w, font_h, rows, linefeed)


@tool
def keep_english(term: str, vi_variants: dict, en_pattern: str = "", why: str = "", apply: bool = False) -> dict:
    """Quản lý thuật ngữ giữ tiếng Anh: khi tiếng Việt không giúp người dùng.
    vi_variants: từ điển {biến_việt: mẫu_thay_thế} — dùng {term} cho thuật ngữ.
    apply=False: xem trước kế hoạch; apply=True: thực hiện và lưu tất cả tệp."""
    return memory.keep_english(store, term, vi_variants, en_pattern, why, apply)


@tool
def suggest_short(en: str, vi: str, max_width: int = 0, font_w: int = 0, font_h: int = 0, rows: int = 1, linefeed: str = "Off", limit: int = 5) -> list[dict]:
    """Gợi ý bản dịch ngắn hơn khi OSD tràn khung. Trả về danh sách {text, fit, source} sắp xếp theo fit verdict."""
    lay = _layout(max_width, font_w, font_h, rows, linefeed)
    return core.suggest_short(store, en, vi, lay, limit)


@tool
def record_term(en: str, vi: str, short: str = "", note: str = "", locked: bool = True) -> dict:
    """Ghi nhớ quyết định thuật ngữ của người dùng (ví dụ Shutter Button = nút chụp). Thuật ngữ khóa luôn được ưu tiên."""
    return memory.record_term(store, en, vi, short, note, locked)


@tool
def record_feedback(en: str, wrong: str, right: str, reason: str = "", project: str = "", always: bool = False,
                    max_width: int = 0, font_w: int = 0, font_h: int = 0, rows: int = 1, linefeed: str = "Off") -> dict:
    """Ghi nhớ một lần người dùng sửa bản dịch. Lưu thành bản đã duyệt; quy tắc tự học nào làm hỏng bản này thì tự tắt (auto_disabled).
    always=True (người dùng nói "từ nay / luôn luôn"): lập quy tắc từ chính lần sửa này nếu qua kiểm tra, không thì nằm ở pending."""
    res = memory.record_feedback(store, en, wrong, right, reason, project, always, _layout(max_width, font_w, font_h, rows, linefeed))
    lessons.see_translation(en, ok=False)
    for rule in res["builtin_rules_conflict"]:
        lessons.observe("rule", rule["id"], once=en, en=en, would_give=rule["would_give"])
    return res


@tool
def record_lesson(mode: str, before: str, after: str, why: str = "", by: str = "ai", topic: str = "") -> dict:
    """Ghi một lần sửa ngoài chuỗi menu (bài viết, tài liệu, câu trả lời, giáo án) để lần sau không lặp lại. Chuỗi menu: dùng record_feedback.
    mode: blog (bài viết, caption) | document (tài liệu) | training (câu trả lời, giáo án) | menu (chỉ quy ước chung, before trống). before/after: đoạn bị sửa và bản sau (before trống = quy ước chung). why: lý do.
    by: "user" CHỈ khi chính người dùng sửa hoặc yêu cầu; "reviewer" = người khác góp ý; "ai" = bạn tự rút ra. Hai loại sau nằm chờ người dùng duyệt.
    topic: chủ đề hẹp (model, thuật ngữ, tên note) khi bài học chỉ đúng cho chủ đề đó; trống = áp cho mọi bài của chế độ."""
    return lessons.record(store, mode, before, after, why, by, topic)


@tool
def review_lessons(approve: list[str] = None, reject: list[str] = None) -> dict:
    """Những gì hệ thống tự ghi được và cần người dùng xem: bài học chờ duyệt, câu hỏi kho kiến thức chưa trả lời được, tiêu chí blog hay trượt,
    quy tắc bị sửa ngược, và `score`: tỷ lệ lỗi đã sửa bị lặp lại, bản dịch đạt ngay lần đầu, số câu hỏi còn bỏ ngỏ (30 ngày này và 30 ngày trước). approve / reject: id mà NGƯỜI DÙNG đã quyết; reject id của câu hỏi = đóng câu hỏi đó."""
    return lessons.review(store, approve, reject)


@tool
def remember_translation(en: str, vi: str, project: str = "", tm_id: str = "", approved: bool = False) -> dict:
    """Lưu một cặp EN→VI vào bộ nhớ dịch. Mặc định là bản AI nháp (ai-draft), không ghi đè bản đã duyệt.
    approved=True CHỈ khi chính người dùng đã duyệt bản này; duyệt lại cùng nội dung sẽ nâng nháp thành bản duyệt. Chuỗi chỉ khác icon đầu dòng giữ icon của chính nó;
    chuỗi khác token ở giữa không bị đụng. tm_id (S#) để ghi đúng một dòng."""
    if approved:
        lessons.see_translation(en, ok=True)
    return memory.remember_translation(store, en, vi, project, status="user-approved" if approved else core.DRAFT, tm_id=tm_id)


@tool
def ban_term(pattern: str, why: str) -> dict:
    """Thêm mẫu (regex) bị cấm trong bản dịch, ví dụ 'nút màn trập'."""
    return memory.ban_term(store, pattern, why)


@tool
def learn(min_count: int = 2, dry_run: bool = False, approve: list[str] = None, reject: list[str] = None) -> dict:
    """Tự cải tiến: cách sửa gặp ở ≥min_count chuỗi tiếng Anh khác nhau (tối thiểu 2) thành quy tắc, giới hạn theo cụm tiếng Anh chung.
    Quy tắc làm đổi thuật ngữ hoặc bản đã duyệt thì không bật mà nằm ở `pending` kèm lý do, phạm vi, ví dụ. dry_run=True chỉ xem trước.
    approve / reject: id trong `pending` mà NGƯỜI DÙNG đã quyết; mục trái thuật ngữ khóa không duyệt được."""
    return memory.learn(store, min_count, dry_run, approve, reject)


@tool
def review_memory() -> dict:
    """Tự rà soát bộ nhớ: quy tắc đã học trái bản duyệt hoặc chưa dùng, thuật ngữ mâu thuẫn, thuật ngữ khóa dính mẫu bị cấm. Chỉ báo, không sửa."""
    return memory.review_rules(store)


@tool
def disable_rule(rule_id: str, why: str = "") -> dict:
    """Tắt một quy tắc thay thế sai (giữ lại trong lịch sử)."""
    return memory.disable_rule(store, rule_id, why)


@tool
def commit_memory(message: str = "Cập nhật bộ nhớ dịch", push: bool = True) -> dict:
    """Commit thư mục dữ liệu vào git để mọi thay đổi bộ nhớ có lịch sử và hoàn tác được, rồi đẩy lên remote của repo dữ liệu
    (chỉ khi thư mục dữ liệu là repo riêng có remote; gộp phần máy khác đã đẩy). push=False: chỉ commit. Đọc `sync` để biết đã đẩy chưa."""
    with paths.exclusive(DATA):  # not around the push below, which waits for the network
        store.refresh()
        store.save_rules()  # persist hit counters
        store.mark_current()
    try:
        return memory.commit_memory(message, push)
    finally:
        store.reload()  # the push may have merged another machine's changes into the files



@tool
def xls_read(path: str, only_flagged: bool = False, limit: int = 0) -> dict:
    """Đọc file Sony *_VN.xls (sheet VN): S#, EN, bản dịch hiện tại, AN/AU/AV, layout. only_flagged=True chỉ trả dòng vi phạm quy tắc."""
    from .xls import sonyxls
    rows = sonyxls.read_rows(path)
    out = []
    for r in rows:
        eff = r["an"] or r["vi"]
        if only_flagged:
            a = core.audit(store, r["en"], eff, r["layout"])
            if a["ok"]:
                continue
            r["issues"] = a["issues"]; r["fit"] = a.get("fit")
        out.append(r)
        if limit and len(out) >= limit:
            break
    return {"total": len(rows), "returned": len(out), "rows": out}


@tool
def xls_write(src: str, out: str, proposals: list[dict], overwrite: bool = False) -> dict:
    """Ghi đề xuất vào bản sao file xls (chỉ AN/AU/AV, giữ nguyên byte phần còn lại). proposals: [{row, sid, an, au, av}].
    AU phải thuộc danh sách dropdown của Sony; AV là lý do bằng tiếng Anh. Không bao giờ ghi đè file gốc.
    overwrite=True: sửa lại ô AN/AU/AV đã có giá trị (rà soát lần 2); mặc định chỉ điền ô trống."""
    from .xls import sonyxls
    return sonyxls.write_proposals(src, out, proposals, overwrite)


@tool
def xls_apply_agreed(folder: str, agreed_csv: str, out_folder: str, apply_overflow: bool = False, width_csv: str = "") -> dict:
    """Áp bảng thuật ngữ đã chốt (CSV: English, Vietnamese, AGREED) vào mọi *VN*.xls trong folder, ghi bản sao ra out_folder.
    Chỉ ghi AN/AU/AV: đề xuất mới (AU Suggest, AV lý do 'cũ' → 'mới'), sửa đề xuất cũ (giữ AU, AV '| Review 2: …'),
    xóa đề xuất khi AGREED trùng bản hiện tại. Dòng AGREED ước lượng tràn khung: bỏ qua và liệt kê trong width_csv,
    hoặc apply_overflow=True thì vẫn ghi, AV mở đầu 'Width to be confirmed with SonyTool (estimated overflow).'"""
    from .xls import agreed
    return agreed.apply_folder(folder, agreed_csv, out_folder, apply_overflow, width_csv)


@tool
def xls_review(folder: str, out_csv: str = "") -> dict:
    """Rà soát cả thư mục *TranslationCheck_VN.xls (chấm AN nếu có, không thì VI; kiểm lại cả chuỗi đã duyệt):
    lỗi quy tắc, tràn khung, thuật ngữ khóa, lệch bộ nhớ, cùng chuỗi gốc mà chọn từ khác dù vừa khung.
    Trả về {files, rows, counts, by_file, top}; out_csv → ghi toàn bộ phát hiện ra CSV."""
    from . import review
    return review.review_folder(folder, out_csv)


def _add_lessons(result: dict, text: str) -> dict:
    """What the user corrected before, next to the check of a draft. Keys appear only when there is something to say."""
    if not PUBLIC:
        for key, rows in (("repeated_mistakes", lessons.repeats(text, *lessons.PROSE)), ("lessons", lessons.relevant(text, *lessons.PROSE, general=3))):
            if rows:
                result[key] = rows
    return result


def _with_lessons(rows: list[dict], text: str, *modes: str, general: int = 0, **extra) -> list[dict]:
    """Same for tools that return a list: one last element, only when needed."""
    if not PUBLIC:
        found = lessons.relevant(text, *modes, general=general)
        last = {**({"lessons": found} if found else {}), **extra}
        return rows + [last] if last else rows
    return rows


# === Blog tools ===

@tool
def slugify(text: str, max_words: int = 6) -> str:
    """Chuyển tiếng Việt → ASCII slug (đ→d, loại dấu, dấu gạch nối). max_words tối đa số từ (mặc định 6)."""
    return blog.slugify(text, max_words)


@tool
def count_words(text: str) -> int:
    """Đếm từ trong markdown (loại table, code fence, frontmatter)."""
    return blog.count_words(text)


@tool
def lookup_prose_term(query: str) -> list[dict]:
    """Tra cứu thuật ngữ trong glossary (EN/JP/Menu/Bài viết) — fuzzy match substring, case-insensitive."""
    return _with_lessons(blog.lookup_prose_term(query), query, *lessons.PROSE)


@tool
def style_lint(text: str) -> dict:
    """Kiểm tra văn phong: cụm AI-sounding, bị động, độ dài câu, "của" lặp, từ đôi, thập phân prose.
    `repeated_mistakes`: câu người dùng từng sửa nay xuất hiện lại, hoặc cách thay từ họ đã sửa ở ít nhất 2 câu khác nhau; `lessons`: bài học liên quan."""
    return _add_lessons(blog.style_lint(text), text)


@tool
def seo_audit(markdown: str, primary_keyword: str = "", secondary_keywords: list[str] = None) -> dict:
    """SEO + AIO audit: kiểm tra các mục máy đo được (id 1–26, đánh số cũ, khác số tiêu chí checklist). Trả về score, failed items, chi tiết. Muốn chấm 40 tiêu chí dùng blog_audit."""
    if secondary_keywords is None:
        secondary_keywords = []
    return blog.seo_audit(markdown, primary_keyword, secondary_keywords)


@tool
def faq_schema(markdown: str, url: str = "", site_name: str = "", image: str = "") -> str:
    """Tạo JSON-LD Article + FAQPage từ markdown frontmatter + FAQ section."""
    return blog.faq_schema(markdown, url, site_name, image)


@tool
def aio_audit(text: str, primary_keyword: str = "", article_type: str = "review", today: str = "") -> dict:
    """Chấm tự động 13 tiêu chí AIO máy đo được (checklist 11–19, 21–23, 33) cho bài blog Sony Alpha tiếng Việt (AIO > SEO 2026).
    Trả về aio_score (0-100), verdict (khả năng AI Overviews/ChatGPT trích), và bảng chi tiết. today: YYYY-MM-DD, trống = hôm nay."""
    return blog.aio_audit(text, primary_keyword, article_type, today)


@tool
def paa_generator(primary_keyword: str, audience: str = "người chụp ảnh", models: list[str] = None) -> dict:
    """Gợi ý 10 câu People Also Ask (PAA) cho từ khóa Sony Alpha kèm gợi ý trả lời tự đứng 40-70 từ.
    Gọi đầu tiên khi viết bài: trả kèm `lessons` (điều người dùng từng sửa) và `often_failed` (tiêu chí bài trước hay trượt)."""
    out = blog.paa_generator(primary_keyword, audience, models)
    if not PUBLIC:
        for key, rows in (("lessons", lessons.relevant(primary_keyword, *lessons.PROSE, general=5)), ("often_failed", lessons.often_failed())):
            if rows:
                out[key] = rows
    return out


@tool
def citation_checker(text: str, check_links: bool = True) -> dict:
    """Kiểm tra nguồn trích dẫn cho bài blog: link Tier 1 Sony official (gồm sony.com.vn), Tier 2 uy tín, link sống/chết (HEAD, timeout 5s).
    check_links=False chỉ đếm và phân loại link, không gọi mạng."""
    return blog.citation_checker(text, check_links=check_links)


@tool
def freshness_check(text: str, today: str = "") -> dict:
    """Kiểm tra độ mới của bài, phát hiện giá cũ/firmware cũ, gợi ý cập nhật so với tháng hiện tại. today: YYYY-MM-DD, trống = hôm nay."""
    return blog.freshness_check(text, today)


@tool
def brand_voice_checker(text: str) -> dict:
    """Chấm 5 tiêu chí giọng viết (36–40) theo giọng đang dùng: trung lập (điểm cần cân nhắc, hợp với ai, so sánh có căn cứ, không nói quá) hoặc thương hiệu Sony."""
    return blog.brand_voice_checker(text)


@tool
def blog_audit(markdown: str, primary_keyword: str = "", secondary_keywords: list[str] = None,
               check_links: bool = False, today: str = "") -> dict:
    """Chấm bài blog một lượt theo 40 tiêu chí checklist (SEO 1–10, AIO 11–25, Schema 26–35, giọng viết 36–40). Chỉ đọc, không ghi file.
    Trả về overall_score, verdict (Đạt ≥80 / Cần sửa 60–79 / Thấp <60; tiêu chí bắt buộc fail thì không Đạt, kèm verdict_reason),
    groups, aio_group_score, failed (chỉ fail: id, line, quote, fix), manual_review (người duyệt), not_applicable (kèm lý do),
    not_checked (chưa có bộ kiểm), required_failed.
    Chặn mức Đạt khi có: megapixel trái kho kiến thức (17), số liệu hiệu quả hoặc "nhất", "số 1" không nguồn (16), lời kể vô danh (25); giọng thương hiệu Sony thêm câu đặt đối thủ trên Sony (39). check_links=True mới gọi mạng kiểm link sống. today: YYYY-MM-DD, trống = hôm nay."""
    if secondary_keywords is None:
        secondary_keywords = []
    res = blog.blog_audit(markdown, primary_keyword, secondary_keywords, check_links, today)
    if not PUBLIC:
        lessons.see_audit(markdown, res)
    return _add_lessons(res, markdown)


@tool
def data_info() -> dict:
    """Thông tin về thư mục dữ liệu: đường dẫn, tính chất (sample hay thực), số lượng từng loại."""
    glossary_count = len(store.glossary)
    tm_count = len(store.tm)
    rules_count = len(store.rules.get("substitutions", []))
    keep_count = len(store.keep)

    # Count knowledge notes
    from . import knowledge
    knowledge_notes = knowledge.load(DATA)
    knowledge_count = len(knowledge_notes)

    # own_layer: DATA only holds this user's part, terms and notes come with the plugin
    is_sample = not (DATA / "LEARNING_LOG.md").exists() and len(store.tm) == 0

    from .api import _version
    return {
        "version": _version(),
        "data_path": str(DATA),
        "data_source": paths.DATA_SOURCE,
        "is_sample_data": is_sample,
        "glossary_count": glossary_count,
        "tm_count": tm_count,
        "rules_count": rules_count,
        "keep_english_count": keep_count,
        "knowledge_count": knowledge_count,
        "own_layer": paths.base_for(DATA) is not None,
        "voice": profile.voice(),
        **({} if PUBLIC else {"settings_file": str(paths.CONFIG)}),
        **({"hidden_tools": HIDDEN, "show_them": 'thêm "tools": "all" (hoặc tên nhóm, vd "xls,obsidian") vào settings_file rồi mở lại phiên'} if HIDDEN else {}),
        **({"repaired": core.REPAIRED} if core.REPAIRED and not PUBLIC else {}),
        **({"migrated": MIGRATION} if MIGRATION else {}),
        **({} if PUBLIC else {"sync": sync.status(DATA)})
    }


# === Resources ===

def _get_skill_root() -> Path:
    """Locate skill dir relative to package root."""
    return Path(__file__).resolve().parents[2] / "skills" / "sony-alpha-viet"

@mcp.resource("sony-alpha-viet://references/{name}")
def reference_resource(name: str) -> str:
    """Skill reference files (glossary-vi, writing-style-vi, seo-aio-checklist, etc)."""
    ref_file = _get_skill_root() / "references" / name
    if Path(name).name == name and ref_file.is_file():  # a name, never a way out of the folder
        return ref_file.read_text(encoding="utf-8")
    return ""

@mcp.resource("sony-alpha-viet://templates/{name}")
def template_resource(name: str) -> str:
    """Skill templates (blog-post-template, faq-schema)."""
    tpl_file = _get_skill_root() / "templates" / name
    if Path(name).name == name and tpl_file.is_file():  # a name, never a way out of the folder
        return tpl_file.read_text(encoding="utf-8")
    return ""


# === Prompts ===

@mcp.prompt("translate_menu")
def prompt_translate_menu(model: str = "Claude", source_lang: str = "English", strings: str = "") -> str:
    """Hướng dẫn dịch menu Sony: get_guidelines → prepare_batch → dịch."""
    return f"""Dịch menu máy ảnh Sony từ {source_lang} sang tiếng Việt thuần Việt.

**Danh sách chuỗi cần dịch:**
{strings}

**Quy trình:**
1. Gọi `mcp__sony-alpha-viet__get_guidelines()` để đọc quy tắc dịch
2. Gọi `mcp__sony-alpha-viet__prepare_batch([{{"en": "Aperture", ...}}, ...])` để tra bộ nhớ và thuật ngữ
3. Dịch từng chuỗi, sử dụng đề xuất từ `prepare_batch`
4. Gọi `mcp__sony-alpha-viet__check_translation(en, vi)` để kiểm tra từng bản dịch
5. Nếu sai, sửa và kiểm tra lại
6. Khi máy kiểm ok, gọi `mcp__sony-alpha-viet__remember_translation(en, vi)` để lưu **bản nháp** (chưa phải bản duyệt)
7. Trình bảng cho người dùng. Họ duyệt chuỗi nào → `remember_translation(en, vi, approved=True)`; họ sửa → `record_feedback(en, wrong, right)`. Không tự đặt approved=True
8. Cuối phiên: `mcp__sony-alpha-viet__learn()`; đưa các mục `pending` cho người dùng quyết (`learn(approve=[id])` / `learn(reject=[id])`), rồi `mcp__sony-alpha-viet__commit_memory()`"""

@mcp.prompt("write_blog")
def prompt_write_blog(topic: str = "", primary_keyword: str = "", audience: str = "",
                      models: str = "", length: str = "") -> str:
    """Hướng dẫn viết blog Sony: template → style_lint → blog_audit → faq_schema."""
    return f"""Viết bài blog tiếng Việt về máy ảnh Sony.

**Chủ đề:** {topic}
**Từ khóa chính:** {primary_keyword}
**Độc giả:** {audience}
**Mô hình gợi ý:** {models}
**Độ dài:** {length}

**Quy trình:**
1. Gọi `mcp__sony-alpha-viet__get_guidelines(section="voice")` để lấy giọng viết đang dùng, và `get_guidelines(section="lessons")` để lấy những điều người dùng từng sửa
2. Dùng khung bài `templates/blog-post-template.md` của skill (tài nguyên `sony-alpha-viet://templates/blog-post-template.md`)
3. Viết bài, sử dụng `mcp__sony-alpha-viet__lookup_prose_term(word)` để xác minh thuật ngữ
4. Gọi `mcp__sony-alpha-viet__style_lint(bài)` để kiểm tra văn phong (tránh AI-sounding, bị động, v.v.)
5. Gọi `mcp__sony-alpha-viet__blog_audit(bài, primary_keyword)` để chấm 40 tiêu chí (Đạt ≥80)
6. Sửa cho đến khi overall_score ≥80 và required_failed rỗng
7. Gọi `mcp__sony-alpha-viet__faq_schema(bài)` để tạo JSON-LD schema

**Cấu trúc bài:**
- Frontmatter: meta_title (50–60 ký tự), meta_description (140–160), slug, primary_keyword, author, updated (DD/MM/YYYY), schema
- H1: tiêu đề chính (có chứa primary_keyword)
- TL;DR: 40–70 từ
- H2/H3: cấu trúc câu hỏi
- Bảng/checklist/danh sách
- FAQ: 3–6 câu, mỗi trả lời 40–70 từ
- JSON-LD script: Article + FAQPage"""

@mcp.prompt("audit_post")
def prompt_audit_post(path_or_text: str = "") -> str:
    """Hướng dẫn audit bài blog hiện có: blog_audit trước (40 tiêu chí) → style_lint → sửa theo failed."""
    return f"""Audit bài blog/tài liệu Sony hiện có.

**Đường dẫn hoặc nội dung:**
{path_or_text}

**Quy trình:**
1. Đọc bài (nếu là đường dẫn, mở file)
2. Gọi `mcp__sony-alpha-viet__blog_audit(bài, primary_keyword)` trước để chấm 40 tiêu chí một lượt
   - overall_score ≥80: Đạt · 60–79: Cần sửa · <60: Thấp. Có `verdict_reason` khi tiêu chí bắt buộc chưa đạt (khi đó không thể Đạt)
   - Đọc `failed` (id, item, line, quote, fix), chỉ mục fail. `manual_review`: người duyệt, không tính điểm. `not_applicable`: bỏ qua, có lý do. `not_checked`: chưa có bộ kiểm; chạy lại với check_links=True để kiểm link sống
3. Gọi `mcp__sony-alpha-viet__style_lint(bài)` → xem issue văn phong
4. Sửa theo `failed`, ưu tiên `required_failed`. Sửa đúng đoạn được trích dẫn, không viết lại cả bài:
   - Văn phong: loại AI-sounding, thay bị động, tách câu dài
   - Nội dung: thêm từ khóa, nguồn, bối cảnh; bỏ [cần xác minh] khi đã kiểm chứng
5. Lặp lại blog_audit cho đến khi overall_score ≥80, required_failed rỗng, style_lint sạch
6. Gọi `mcp__sony-alpha-viet__faq_schema(bài)` để sinh schema JSON-LD nếu chưa có

**Mục bắt buộc (required):**
- #1: Từ khóa chính ở H1, slug, meta, H2
- #11: TL;DR 40–70 từ dưới H1
- #14: FAQ 3–6 câu tự đứng
- #15: Bảng so sánh hoặc checklist
- #17: Không còn placeholder hay [cần xác minh]"""


@tool
def consistency_report(limit: int = 50) -> list[dict]:
    """Các chuỗi tiếng Anh đang có nhiều bản dịch khác nhau trong bộ nhớ (bỏ qua khác biệt icon), nhóm lớn trước."""
    from . import obsidian
    return obsidian.consistency_report(store, limit)


@tool
def obsidian_export() -> dict:
    """Ghi/cập nhật vault Obsidian (cấu hình trong ~/.config/sony-alpha-viet/config.json) theo cây đánh số: 1 Kiến thức,
    2 Giáo án (bản sao kho kiến thức), 3 Thuật ngữ, 4 Dịch menu, 5 Tài liệu Sony, 6 Blog, 9 Skill; tự chuyển note từ bố cục cũ.
    Note người dùng đang sửa dở (thuật ngữ, kiến thức) không bị ghi đè: xem skipped_pending_edits, knowledge.pending_edits."""
    from . import obsidian
    return obsidian.export(store)


@tool
def obsidian_import(apply: bool = False) -> dict:
    """Đưa thay đổi trong Obsidian về kho dữ liệu: note thuật ngữ (3 Thuật ngữ/, ghi bằng record_term) và note kiến thức/giáo án
    sửa hoặc tạo mới (1 Kiến thức/, 2 Giáo án/). apply=False chỉ xem trước."""
    from . import obsidian
    return obsidian.import_all(store, apply)


@tool
def obsidian_audit_note(path: str, primary_keyword: str = "") -> dict:
    """Chấm SEO/AIO một bản nháp trong vault (đường dẫn tương đối với thư mục skill trong vault, ví dụ Blog/ten-bai.md,
    hoặc tuyệt đối). Ghi note '<tên> — SEO audit' bên cạnh và thuộc tính seo_score/seo_complete/seo_audited vào bản nháp."""
    from . import obsidian
    return obsidian.audit_note(path, primary_keyword)


@tool
def ingest_docs(folder: str) -> dict:
    """Nạp tài liệu Sony (PDF Hướng dẫn khởi động/Help Guide, DOCX chứa link) từ một thư mục vào dữ liệu riêng (DATA/docs).
    Tự chuyển font VNI cũ sang Unicode, bỏ file trùng. Không đưa tài liệu lên repo công khai."""
    from . import docs
    return docs.ingest(folder)


@tool
def ingest_helpguide(url: str) -> dict:
    """Nạp Help Guide tiếng Anh từ Sony (HTML) vào dữ liệu riêng (DATA/docs). Lấy tất cả trang từ index,
    chuyển sang markdown với định dạng "## Trang N" để search() dùng được. Hữu ích để tra nghĩa tiếng Anh
    khi dịch tài liệu. Tài liệu không bao giờ đưa lên repo công khai."""
    from . import docs
    return docs.ingest_helpguide(url)


@tool
def search_docs(query: str, limit: int = 10) -> list[dict]:
    """Tìm cụm từ trong tài liệu tiếng Việt chính thức của Sony (theo model, trang). Dùng để xem Sony Việt Nam diễn đạt thế nào
    trước khi đề xuất thuật ngữ mới hoặc khi dịch tài liệu."""
    from . import docs
    return docs.search(query, limit)


@tool
def docs_term_report() -> dict:
    """Đối chiếu glossary/quy tắc với tài liệu Sony: thuật ngữ khóa Sony có dùng, từ bị cấm mà Sony vẫn dùng (theo model),
    từ tiếng Anh Sony giữ nguyên. Chỉ là bằng chứng; mọi thay đổi do người dùng quyết định."""
    from . import docs
    return docs.term_report(store)


@tool
def search_knowledge(query: str, limit: int = 6, unanswered: bool = False) -> list[dict]:
    """Tìm trong kho kiến thức nhiếp ảnh/giáo án của trainer; trả về đoạn liên quan nhất kèm note.
    Phần tử cuối có thể là `lessons` (điều trainer từng sửa) hoặc `weak_match` (kho có vẻ chưa có câu trả lời; đã tự ghi lại câu hỏi).
    unanswered=True: gọi lại sau khi đã đọc kết quả mà không có câu trả lời, để ghi câu hỏi vào danh sách cần bổ sung."""
    from . import knowledge
    rows = knowledge.search(query, limit)
    weak = "Kho có vẻ chưa trả lời được câu này{}. Đọc các đoạn trên: nếu không có câu trả lời, nói rõ \"chưa có trong kho\", không suy từ đoạn gần giống."
    if PUBLIC:  # the question is not stored
        return rows + ([{"weak_match": weak.format("")}] if query.strip() and knowledge.coverage(query) < lessons.WEAK else [])
    gap = lessons.see_question(query, unanswered)
    return _with_lessons(rows, query, "training", general=2, **({"weak_match": weak.format("; đã ghi vào danh sách cần bổ sung")} if gap else {}))


@tool
def get_knowledge(note: str = "") -> dict:
    """Lấy kho kiến thức. Trống = tree(); nếu không rỗng = get(note)."""
    from . import knowledge
    if not note:
        return knowledge.tree()
    return knowledge.get(note)


@tool
def add_knowledge(note: str, text: str, section: str = "Câu hỏi học viên hay hỏi") -> dict:
    """Thêm nội dung vào một note trong kho kiến thức."""
    from . import knowledge
    asked = lessons.open_questions()  # before the note exists: afterwards it already covers them
    res = knowledge.add(note, text, section)
    answered = [] if "error" in res else lessons.close_questions(asked, f"{note} {text}")
    return {**res, **({"answered_questions": answered} if answered else {})}


OWN_FILES = True  # off when the caller may be elsewhere (make_public, private.make_private): file paths in arguments are never read or written


def _md_source(source: str) -> tuple[str, Path | None]:
    """Markdown text, or a path to a .md file (relative paths resolve against the Obsidian vault folder)."""
    if OWN_FILES and "\n" not in source and len(source) < 500:
        for cand in (Path(source).expanduser(), *([obsidian.vault_dir() / source] if obsidian._cfg().get("vault") else [])):
            if cand.is_file():
                return cand.read_text(encoding="utf-8"), cand
    return source, None


@tool
def colorlab_article(source: str, kind: str = "", topic: str = "", level: str = "", archetype: str = "") -> dict:
    """Bài blog Markdown (text hoặc đường dẫn .md) → `Article` của Alpha ColorLab (10 loại khối) + problems.
    problems dùng đúng mã của cổng kiểm site (`validateForPublish`, `packProblems`) + `unverified` ([cần xác minh]).
    kind: article|knowledge · topic: setup|color|af|exposure|composition|lens|body|video|audio|post|gear|firmware
    · level: newbie|mid|pro · archetype: setup-guide|versus|technique|explainer|fix|gear|recipe (ghi đè frontmatter)."""
    from .blog import colorlab
    text, _ = _md_source(source)
    return colorlab.md_to_article(text, kind=kind, topic=topic, level=level, archetype=archetype)


@tool
def colorlab_html(source: str, out: str = "", fragment: bool = False) -> dict:
    """Bài blog → HTML giống trang /blog của Alpha ColorLab (nền giấy, Noto Sans nhúng sẵn, JSON-LD).
    fragment=True: chỉ khối <article class="clab"> + CSS phạm vi .clab để dán vào CMS.
    out: đường dẫn file; trống thì ghi cạnh file .md (<slug>.html) hoặc trả HTML nếu nguồn là text."""
    from .blog import colorlab
    from .blog.colorlab_html import render_article
    text, path = _md_source(source)
    r = colorlab.md_to_article(text)
    html = render_article(r["article"], standalone=not fragment)
    target = None if not OWN_FILES else Path(out).expanduser() if out else (path.with_name(r["article"]["id"] + (".fragment" if fragment else "") + ".html") if path else None)
    if target is None:
        return {"html": html, "problems": r["problems"], "notes": r["notes"]}
    target.write_text(html, encoding="utf-8", newline="\n")
    return {"path": str(target), "bytes": len(html.encode()), "problems": r["problems"], "notes": r["notes"]}


@tool
def colorlab_pack(sources: list[str], name: str, repo: str = "", overwrite: bool = False) -> dict:
    """Ghi các bài (Markdown/đường dẫn) thành content pack `src/lib/lab/packs/<name>.ts` trong repo site, đăng ký
    vào PACKS rồi chạy cổng kiểm của site (`npx vitest run src/lib/lab/packs`). Từ chối nếu bài còn problems;
    cổng trượt thì hoàn tác. Không bao giờ chạy push:lab — trả lệnh để chủ site tự chạy (bài vào dạng nháp).
    repo trống: dùng "colorlab_repo" trong config.json."""
    from .blog import colorlab
    repo = repo or obsidian._cfg().get("colorlab_repo", "")
    if not repo:
        return {"ok": False, "problems": [f'thêm "colorlab_repo" vào {paths.CONFIG} hoặc truyền repo']}
    results = [colorlab.md_to_article(_md_source(s)[0]) for s in sources]
    blocked = {r["article"]["id"]: r["problems"] for r in results if r["problems"]}
    if blocked:
        return {"ok": False, "problems": blocked, "hint": "sửa bài rồi chạy lại; colorlab_article để xem chi tiết"}
    packs = Path(repo).expanduser() / "src/lib/lab/packs"
    index_before = (packs / "index.ts").read_text(encoding="utf-8") if (packs / "index.ts").exists() else None
    existed = (packs / f"{name}.ts").exists()
    out = colorlab.write_pack(results, repo, name, overwrite=overwrite)
    if out.get("gate") == "failed":
        if index_before is not None:
            (packs / "index.ts").write_text(index_before, encoding="utf-8", newline="\n")
        if not existed:
            (packs / f"{name}.ts").unlink(missing_ok=True)
        out["rolled_back"] = True
    return out


def _slim(schema) -> None:
    """Drop the "title" that repeats every parameter's name; a parameter that is itself called title stays."""
    if isinstance(schema, dict):
        if isinstance(schema.get("title"), str):
            del schema["title"]
        for v in schema.values():
            _slim(v)
    elif isinstance(schema, list):
        for v in schema:
            _slim(v)


for _t in mcp._tool_manager._tools.values():
    _slim(_t.parameters)

HIDDEN: dict = {}  # special tool groups this installation does not show: {group: [tools]}


def apply_profile() -> None:
    """Show only the tools this installation needs (profile.py). A client pays for every description in every conversation."""
    HIDDEN.clear()
    for group, names in profile.hidden().items():
        gone = [n for n in names if mcp._tool_manager._tools.pop(n, None)]
        if gone:
            HIDDEN[group] = gone


def _in_thread(fn):
    """A long audit runs next to the event loop, so short lookups are answered meanwhile."""
    @functools.wraps(fn)
    async def run(**kwargs):
        return await anyio.to_thread.run_sync(functools.partial(fn, **kwargs), limiter=LONG if len(str(kwargs)) > 5_000 else SHORT)
    return run


SHORT, LONG = anyio.CapacityLimiter(8), anyio.CapacityLimiter(2)  # whole posts queue among themselves: Python runs one thread at a time


def make_public() -> None:
    """Mode for a server open to the Internet: drop write tools, never touch callers' file paths,
    never fetch URLs taken from callers' text (citation_checker then reports tiers only)."""
    import os
    global PUBLIC, OWN_FILES
    PUBLIC, OWN_FILES = True, False
    os.environ["SONY_VN_NO_NET"] = "1"
    os.environ.setdefault("SONY_VN_VOICE", "neutral")  # whatever data it serves, it speaks to everybody
    for name in WRITE_TOOLS:
        mcp._tool_manager._tools.pop(name, None)
    for name, t in mcp._tool_manager._tools.items():  # what is left ignores file paths here
        t.annotations = ToolAnnotations(readOnlyHint=True, openWorldHint=False)
        if not t.is_async:
            t.fn, t.is_async = _in_thread(t.fn), True
    mcp._mcp_server.instructions = (
        WHEN + "tra bằng các tool ở đây trước khi trả lời, đừng trả lời theo trí nhớ.\n\n"
        "**Menu**: get_guidelines(section=\"locked_terms\") → prepare_batch → dịch → check_translation cho từng chuỗi, sửa đến khi ok.\n\n"
        "**Bài viết, tài liệu**: get_guidelines(section=\"voice\") cho giọng viết → lookup_prose_term cho thuật ngữ → viết → blog_audit, sửa theo kết quả (Đạt từ 80 điểm) → faq_schema nếu cần JSON-LD.\n\n"
        "**Câu hỏi nhiếp ảnh, giáo án**: search_knowledge → get_knowledge, trả lời theo note và nêu tên note.\n\n"
        "Máy chủ này chỉ đọc và không lưu gì: người dùng sửa bản dịch hay câu văn thì làm theo trong cuộc trò chuyện này, đừng hứa sẽ nhớ cho lần sau.")


def main():
    """stdio (Claude Code, Codex, Gemini CLI, Antigravity) by default; --http for remote clients (ChatGPT developer mode, other MCP hosts)."""
    import argparse
    import sys
    paths.utf8_console()
    ap = argparse.ArgumentParser()  # prog from argv: sony-alpha-viet-mcp or "alphaskill serve"
    ap.add_argument("--http", action="store_true", help="chạy HTTP thay vì stdio: MCP ở /mcp, REST JSON ở /v1/<tool>")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--read-only", action="store_true", help="tắt các tool ghi dữ liệu và đọc/ghi file (nên bật khi mở ra Internet)")
    ap.add_argument("--push", action="store_true", help="tự lưu và đẩy bộ nhớ mỗi phút và khi dừng, cho nơi không báo lúc phiên kết thúc")
    ap.add_argument("--login", default="", metavar="https://TÊN-MIỀN", help="mở cho ứng dụng ChatGPT, Gemini, Claude với dữ liệu của bạn, có đăng nhập")
    ap.add_argument("--app", action="append", default=[], metavar="TÊN-MIỀN", help="với --login: cho thêm một ứng dụng được đăng nhập")
    a = ap.parse_args()
    if a.login:
        from . import private
        return private.serve(a.login, a.host, a.port, tuple(a.app))
    if a.read_only:
        make_public()
    elif a.host not in ("127.0.0.1", "localhost", "::1"):
        print("Cảnh báo: write tools bị vô hiệu hóa trên non-loopback host", file=sys.stderr)
        make_public()
    if not PUBLIC:
        apply_profile()
        sync.start_background_pull(DATA, LOCK)
        if a.push:
            import atexit
            import os
            import signal
            sync.keep_in_step(DATA, LOCK)
            atexit.register(sync.end_apart)
            signal.signal(signal.SIGTERM, lambda *_: (sync.end_apart(), os._exit(0)))
    if a.http:
        from . import api
        api.run(api.build_app(), a.host, a.port, watch=a.read_only)
    else:
        mcp.run()


if __name__ == "__main__":
    main()
