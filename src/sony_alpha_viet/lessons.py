"""Lessons and observations for the four modes. A lesson is a correction worth keeping (before, after, why, who made it); an observation is
something the server noticed by itself: a question the notes do not answer, checklist items a first draft misses, a built-in rule a user
correction goes against. Both live in the private data folder. Only lessons confirmed by the user are handed back as guidance; nothing here
ever changes a term, a rule or an approved translation."""
from __future__ import annotations

import difflib
import hashlib
import re
from collections import Counter

from . import core, knowledge, memory, paths

LESSONS, SEEN = "lessons.jsonl", "observations.jsonl"
MODES = {"menu": "menu", "a": "menu", "document": "document", "tài liệu": "document", "b": "document",
         "blog": "blog", "c": "blog", "training": "training", "đào tạo": "training", "d": "training"}
PROSE = ("document", "blog")  # one writing style, so a lesson from one helps the other
WEAK = 0.5  # below this share of the question's words and word pairs, no note really answers it


def _id(*parts: str) -> str:
    return hashlib.sha1("|".join(map(knowledge.fold, parts)).encode()).hexdigest()[:10]


def _cut(text: str, size: int) -> str:
    return text if len(text) <= size else text[:size - 1].rstrip() + "…"


def _changed(before: str, after: str) -> tuple[str, str]:
    """Only the sentences that differ, so a lesson from a whole post stays short."""
    a, b = ([s for s in re.split(r"(?<=[.!?:])\s+|\n+", core.nfc(t).strip()) if s.strip()] for t in (before, after))
    keep_a, keep_b = [], []
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op != "equal":
            keep_a += a[i1:i2]
            keep_b += b[j1:j2]
    return _cut(" ".join(keep_a), 800), _cut(" ".join(keep_b), 800)


# ---------------- lessons ----------------
def load() -> list[dict]:
    return core._load(LESSONS, [])


def _doubt(store, mode: str, after: str) -> str:
    """Why this lesson must wait for the user even though they made the correction; empty when it can be used."""
    from . import blog
    banned = [(b["pattern"], b.get("why", "")) for b in store.rules.get("banned", [])] if mode == "menu" else blog.BANNED_PROSE
    for pattern, why in banned:
        if re.search(pattern, after, re.I):
            return f"dùng từ đang bị cấm: {why or pattern}"
    if mode == "blog" and any(f["criterion"] == 39 and not f["pass"] for f in blog.brand_voice_checker(after)["items"]):
        return "trái tiêu chí 39 (không kết luận đối thủ tốt hơn Sony)"
    return ""


def record(store, mode: str, before: str, after: str, why: str = "", by: str = "ai", topic: str = "") -> dict:
    mode = MODES.get(core.nfc(mode).strip().lower(), "")
    if not mode:
        return {"error": "mode phải là menu, document, blog hoặc training"}
    if by not in ("user", "reviewer", "ai"):
        return {"error": "by phải là user, reviewer hoặc ai"}
    if mode == "menu" and before.strip():
        return {"error": "mode menu chỉ nhận quy ước chung (before trống). Sửa một chuỗi menu: record_feedback(en, wrong, right, reason). Sửa câu văn: mode blog, document hoặc training"}
    before, after = _changed(before, after) if before.strip() else ("", _cut(core.nfc(after).strip(), 800))
    if not after and not before:
        return {"error": "bản trước và bản sau giống nhau hoặc trống, không có gì để ghi"}
    why, topic = core.nfc(why).strip(), core.nfc(topic).strip()
    rows, now = load(), memory._now()
    doubt = _doubt(store, mode, after)
    status = "active" if by == "user" and not doubt else "pending"
    key = _id(mode, topic, before, after)
    row = next((r for r in rows if r["id"] == key), None)
    if row:  # the same correction again: it was forgotten once, so it counts more
        row["count"] = row.get("count", 1) + 1
        row["again"] = [*row.get("again", []), now][-20:]
        row["why"] = why or row.get("why", "")
        if by == "user" and row["status"] != "active":
            row.update({"by": by, "status": status})
    else:
        pairs = [p for p in memory._phrase_diffs(before, after)[0] if len(p[0].split()) >= 2 and p[0].lower() not in p[1].lower()] if before else []
        row = {"id": key, "mode": mode, "topic": topic, "before": before, "after": after, "why": why, "by": by, "status": status,
               "phrases": pairs[:8], "count": 1, "added": now}
        rows.append(row)
    if doubt and row["status"] == "pending":
        row["doubt"] = doubt
    row["updated"] = now
    replaced = _retire_older(rows, row) if row["status"] == "active" else []
    core._save(LESSONS, rows)
    memory._log(f"Bài học ({mode}, {'đã xác nhận' if row['status'] == 'active' else 'chờ duyệt'}): `{_cut(before, 80)}` → `{_cut(after, 80)}`" + (f" - {why}" if why else ""))
    return {"saved": view(row), "status": row["status"], "count": row["count"],
            **({"waiting_because": doubt or "không do người dùng sửa; hỏi họ rồi gọi review_lessons(approve=[id])"} if row["status"] == "pending" else {}),
            **({"replaced": replaced} if replaced else {})}


def _retire_older(rows: list[dict], new: dict) -> list[str]:
    """The user changed their mind: the same passage now becomes something else, or a former result is itself corrected."""
    f, out = knowledge.fold, []
    for r in rows:
        if r is new or r["mode"] != new["mode"] or r["status"] != "active" or not new["before"]:
            continue
        if f(r["topic"]) == f(new["topic"]) and f(r["before"]) == f(new["before"]) or f(r["after"]) == f(new["before"]):
            r.update({"status": "retired", "replaced_by": new["id"], "updated": new["updated"]})
            out.append(r["id"])
    return out


def view(r: dict) -> dict:
    return {k: _cut(r[k], 300) for k in ("id", "topic", "before", "after", "why") if r.get(k)}


def active(*modes: str) -> list[dict]:
    rows = [r for r in load() if r["status"] == "active" and (not modes or r["mode"] in modes)]
    return sorted(rows, key=lambda r: (r.get("count", 1), r.get("updated", "")), reverse=True)


def _match(topic: str, body: str, text: str) -> float:
    """How far the text is about the lesson's topic, or (short text: a term, a question) how much of the text the lesson covers."""
    text_words, topic_words = set(knowledge.content_words(text)), set(knowledge.content_words(topic))
    about = len(topic_words & text_words) / len(topic_words) if topic_words else 0
    covered = len(text_words & set(knowledge.content_words(f"{topic} {body}"))) / len(text_words) if 0 < len(text_words) <= 25 else 0
    return max(about, covered)


def relevant(text: str, *modes: str, limit: int = 3, general: int = 0) -> list[dict]:
    """Confirmed lessons about this text, then up to `general` lessons without a topic, which hold for every piece of that mode."""
    rows = active(*modes)
    scored = [(_match(r["topic"], f"{r['before']} {r['after']}", text), r) for r in rows]
    hits = [r for s, r in sorted(scored, key=lambda x: -x[0]) if s >= 0.6][:limit]
    hits += [r for r in rows if not r["topic"] and r not in hits][:general]
    _see_used(r["id"] for r in hits)
    return [view(r) for r in hits]


def menu(store, en: str, limit: int = 2) -> list[dict]:
    """Reasoned corrections of similar strings (feedback.jsonl), as long as the corrected text is still the approved one."""
    out, seen = [], set()
    for f in reversed(store.feedback):
        if f["en"] in seen or len(out) >= limit:
            continue
        seen.add(f["en"])
        still = any(store.tm[i]["vi"] == f["right"] and core.is_approved(store.tm[i]) for i in store.tm_by_en.get(core._key(f["en"]), []))
        if f.get("reason") and still and set(knowledge.content_words(f["en"])) <= set(knowledge.content_words(en)):
            out.append({"en": f["en"], "before": f["wrong"], "after": f["right"], "why": f["reason"]})
    return out + relevant(en, "menu", limit=limit - len(out))


def repeats(text: str, *modes: str, limit: int = 5) -> list[dict]:
    """Wording the user already corrected that is back in this draft: a corrected sentence that returns whole, or the same replacement made in
    two different sentences. One edit does not condemn the words in it ("khả năng" is fine elsewhere); that lesson is only shown as a lesson."""
    lines, words = core.nfc(text).splitlines(), set(knowledge.content_words(text))
    whole, pairs = [], {}
    for r in active(*modes):
        if not set(knowledge.content_words(r["topic"])) <= words:  # holds for another model, term or note
            continue
        for s in re.split(r"(?<=[.!?:])\s+", r["before"]):
            s = s.strip(" .,;:!?\"“”'")
            if len(s.split()) >= 4 and not s.endswith("…") and knowledge.fold(s) not in knowledge.fold(r["after"]):
                whole.append((s, r["after"], r, 1))
        for wrong, right in r.get("phrases", []):
            pairs.setdefault((wrong.lower(), right.lower()), {})[" ".join(re.findall(r"\w+", knowledge.fold(r["before"])))] = r
    again = [(wrong, right, next(iter(by.values())), len(by)) for (wrong, right), by in pairs.items() if len(by) >= 2]
    out = []
    for wrong, right, r, times in whole + again:
        rx = re.compile(rf"(?<!\w){re.escape(wrong)}(?!\w)", re.I)
        line = next((n for n, x in enumerate(lines, 1) if rx.search(x)), 0)
        if line:
            out.append({"lesson": r["id"], "line": line, "found": _cut(wrong, 200), "corrected_to": _cut(right, 200),
                        **({"corrected_times": times} if times > 1 else {}), **({"why": r["why"]} if r["why"] else {})})
    _see_used({h["lesson"] for h in out[:limit]})
    return out[:limit]


# ---------------- observations ----------------
def observe(kind: str, key: str, once: str = "", **data) -> None:
    """Append one observation; the same one is kept once per `once` (default: per day). Reading tools call this, so it never raises on a full or
    read-only disk, and it leaves the plugin's own sample data alone."""
    if core.DATA.resolve() == paths.SAMPLE.resolve():
        return
    now = memory._now()
    oid = _id(kind, key, once or now[:10])
    try:
        if all(o["id"] != oid for o in core._load(SEEN, [])):
            core._append(SEEN, {"id": oid, "time": now, "kind": kind, "key": key, **data})
    except OSError:
        pass


def _see_used(ids) -> None:
    """These lessons were handed to the assistant. Once a month each is enough to tell a lesson that works from a forgotten one (tidy.py)."""
    for i in ids:
        observe("used", i, once=memory._now()[:7])


def see_translation(en: str, ok: bool) -> None:
    """The user accepted a proposed translation as it was (ok) or corrected it."""
    observe("translation", core._key(en), once=f"{memory._now()[:10]}-{ok}", ok=ok)


def _question_key(text: str) -> str:
    return " ".join(sorted(set(knowledge.content_words(text))))


def see_question(text: str, unanswered: bool = False) -> bool:
    """Log a question the notes do not answer. unanswered=True: the assistant read the results and says so. Returns whether it is a gap."""
    key = _question_key(text)
    gap = bool(key) and (unanswered or knowledge.coverage(text) < WEAK)
    if gap:
        observe("question", key, text=_cut(core.nfc(text).strip(), 200), **({"judged": True} if unanswered else {}))
    return gap


def open_questions() -> list[dict]:
    """Unanswered questions, most asked first. One that the notes cover by now, or that was closed since it was last asked, is left out."""
    rows, closed = {}, {}
    for o in core._load(SEEN, []):
        if o["kind"] == "closed":
            closed[o["key"]] = max(closed.get(o["key"], ""), o["time"])
        elif o["kind"] == "question":
            q = rows.setdefault(o["key"], {"id": _id("question", o["key"]), "key": o["key"], "asked": 0, "judged": False})
            q.update({"question": o["text"], "last": o["time"], "asked": q["asked"] + 1, "judged": q["judged"] or bool(o.get("judged"))})
    left = [q for q in rows.values() if closed.get(q["key"], "") < q["last"]]
    notes = [knowledge.note_text(n) for n in knowledge.load()] if left else []
    left = [q for q in left if q["judged"] or knowledge.coverage(q["question"], notes) < WEAK]
    return sorted(left, key=lambda q: (q["asked"], q["last"]), reverse=True)


def close_questions(asked: list[dict], added: str) -> list[str]:
    """Which of the open questions are answered by text that was just added to the notes."""
    done = [q for q in asked if knowledge.coverage(q["question"], [added]) >= WEAK]
    for q in done:
        _close(q["key"])
    return [q["question"] for q in done]


def _close(key: str) -> None:
    observe("closed", key, once=memory._now())


def see_audit(markdown: str, result: dict) -> None:
    """Checklist items the first audited version of a post misses. Later audits of the same post are the fixes, not the habit."""
    from . import blog
    from .blog._doc import as_article
    if blog.count_words(markdown) < 200:
        return
    fm, h1 = as_article(markdown).fm, re.search(r"^# +(.+)$", markdown, re.M)
    post = str(fm.get("slug") or (h1.group(1) if h1 else markdown[:120])).strip()
    observe("audit", post, once="first", failed=[f["id"] for f in result["failed"]], score=result["overall_score"])


def often_failed(posts: int = 10, least: int = 3) -> list[dict]:
    """Items missed in at least half of the latest posts (and in three of them)."""
    from .blog.audit import NAMES
    audits = [o for o in core._load(SEEN, []) if o["kind"] == "audit"][-posts:]
    n = Counter(i for o in audits for i in o["failed"])
    return [{"id": i, "item": NAMES.get(i, ""), "failed": c, "of": len(audits)} for i, c in n.most_common() if c >= max(least, len(audits) / 2)]


# ---------------- review ----------------
def review(store, approve: list[str] | None = None, reject: list[str] | None = None) -> dict:
    """What waits for the user. approve/reject: lesson ids they decided on; rejecting a question's id closes it."""
    from . import score
    rows, done, unknown = load(), {"approved": [], "rejected": [], "closed": []}, []
    questions = {q["id"]: q for q in open_questions()}
    for wanted, status in [(i, "active") for i in approve or []] + [(i, "rejected") for i in reject or []]:
        row = next((r for r in rows if r["id"] == wanted), None)
        if row:
            if status == "active" and row["status"] == "active":  # "keep it", said about a clean-up proposal: tidy.py leaves it alone from now on
                row["kept"] = True
            row.update({"status": status, "updated": memory._now()})
            row.pop("doubt", None)
            if status == "active":
                _retire_older(rows, row)
            done["approved" if status == "active" else "rejected"].append(wanted)
            memory._log(f"Bài học {wanted}: {'đã duyệt' if status == 'active' else 'bỏ'}")
        elif wanted in questions and status == "rejected":
            _close(questions[wanted]["key"])
            done["closed"].append(wanted)
        else:
            unknown.append(wanted)
    if done["approved"] or done["rejected"]:
        core._save(LESSONS, rows)
    asked = [q for i, q in questions.items() if i not in done["closed"]]
    return {
        **{k: v for k, v in done.items() if v}, **({"unknown_ids": unknown} if unknown else {}),
        "pending": [{**view(r), "mode": r["mode"], "by": r["by"], **({"waiting_because": r["doubt"]} if r.get("doubt") else {})} for r in rows if r["status"] == "pending"],
        "active": dict(Counter(r["mode"] for r in rows if r["status"] == "active")),
        "unanswered_questions": [{k: q[k] for k in ("id", "question", "asked", "last")} for q in asked[:10]],
        "unanswered_total": len(asked),
        "often_failed_blog_items": often_failed(),
        "score": score.report(store),
        "rules_undone_by_user": [{"id": s["id"], "rule": s.get("learned_from") or s["pattern"], "at": s.get("disabled_at", "")}
                                 for s in store.rules["substitutions"] if s.get("disabled_by") == "revert"],
        "builtin_rules_user_disagrees_with": [{"rule": k, "times": n} for k, n in
                                              Counter(o["key"] for o in core._load(SEEN, []) if o["kind"] == "rule").most_common()
                                              if any(s["id"] == k and not s.get("disabled") for s in store.rules["substitutions"])],
    }
