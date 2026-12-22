"""Is the skill getting better? Three numbers from what really happened, computed from the logs in the private data folder (no model call):
corrected mistakes that came back, translations accepted as first proposed, questions the notes still cannot answer.
evals.py adds the controlled comparison, with and without the plugin."""
from __future__ import annotations

import datetime as dt

from . import core, knowledge, lessons

EVALS = "evals.jsonl"


def latest_corrections(store) -> list[dict]:
    """The user's last word on each corrected menu string, newest first."""
    last = {f["en"]: f for f in store.feedback}
    return sorted(last.values(), key=lambda f: f.get("time", ""), reverse=True)


def approved_vi(store, en: str) -> list[str]:
    return [store.tm[i]["vi"] for i in store.tm_by_en.get(core._key(en), []) if core.is_approved(store.tm[i])]


def broken(store) -> list[dict]:
    """Corrections the engine itself would undo today: the text the user threw out is approved, forced by an exact rule, or a locked term.
    (Other rules cannot do it: apply_rules never rewrites an approved translation.)"""
    out = []
    for f in latest_corrections(store):
        wrong, term = f["wrong"].lower(), store.gl_by_en.get(f["en"].lower()) or {}
        if wrong == f["right"].lower():  # only the case was corrected
            continue
        for bad, where in ((wrong in map(str.lower, approved_vi(store, f["en"])), "bản duyệt trong bộ nhớ"),
                           (store.rules["exact"].get(f["en"], "").lower() == wrong, "quy tắc thay nguyên chuỗi"),
                           (term.get("locked") and term["vi"].lower() == wrong, "thuật ngữ khóa")):
            if bad:
                out.append({"en": f["en"], "why": f"{where} lại là bản đã sửa bỏ: {f['wrong']}"})
                break
    return out


def _corrections(store) -> list[tuple[str, bool]]:
    """(time, the same correction had already been made on an earlier day) for everything the user corrected."""
    events = [(f.get("time", ""), {(core._key(f["en"]), knowledge.fold(f["wrong"]))} | {(w.lower(), r.lower()) for w, r in f.get("phrases", [])})
              for f in store.feedback]
    for r in lessons.load():
        if r["by"] == "user":
            marks = {r["id"]} | {(w.lower(), x.lower()) for w, x in r.get("phrases", [])}
            events += [(t, marks) for t in (r["added"], *r.get("again", []))]
    out, first_day = [], {}
    for time, marks in sorted(events, key=lambda e: e[0]):
        out.append((time, any(first_day.get(m, "9") < time[:10] for m in marks)))
        for m in marks:
            first_day.setdefault(m, time[:10])
    return out


def _rate(part: int, whole: int) -> dict:
    return {"count": part, "of": whole, "percent": round(part * 100 / whole) if whole else None}


def _first_pass(rows: list[dict]) -> dict:
    """A string counts once a day, as corrected if it was corrected at all that day."""
    days = {}
    for o in rows:
        k = (o["key"], o["time"][:10])
        days[k] = days.get(k, True) and o["ok"]
    return _rate(sum(days.values()), len(days))


def report(store, days: int = 30, now: str = "") -> dict:
    """The three numbers for the last `days` days and for the same span before it, so the direction is visible."""
    end = dt.datetime.fromisoformat(now) if now else dt.datetime.now()
    edges = [(end - dt.timedelta(days=days * n)).isoformat(timespec="seconds") for n in (0, 1, 2)]
    fixes, seen, asked = _corrections(store), core._load(lessons.SEEN, []), lessons.open_questions()

    def span(hi, lo):
        inside = lambda t: lo < t <= hi
        done = [again for t, again in fixes if inside(t)]
        audits = [o["score"] for o in seen if o["kind"] == "audit" and "score" in o and inside(o["time"])]
        return {"corrected_mistakes_repeated": _rate(sum(done), len(done)),
                "translations_right_first_time": _first_pass([o for o in seen if o["kind"] == "translation" and inside(o["time"])]),
                "blog_first_draft_score": round(sum(audits) / len(audits)) if audits else None}

    evals = core._load(EVALS, [])
    undone = broken(store)
    return {"days": days, "now": {**span(edges[0], edges[1]), "unanswered_questions": len(asked)}, "before": span(edges[1], edges[2]),
            "corrections_kept_by_engine": _rate(len(latest_corrections(store)) - len(undone), len(latest_corrections(store))),
            **({"corrections_undone": undone} if undone else {}), **({"last_eval": {e.get("ai", "claude"): e for e in evals}} if evals else {})}
