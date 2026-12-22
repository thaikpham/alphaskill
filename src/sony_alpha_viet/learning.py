"""Turn logged corrections into candidate rules and check them before they are switched on. Pure logic: nothing is written here.

A correction only says "in THIS English string, w should have been r". So a learned rule
- needs the same fix in at least MIN_STRINGS different English strings (or the user saying "always"),
- is limited to the longest English phrase those strings share (no shared phrase = wording rule, valid everywhere),
- is tried alone on every glossary term and approved translation first; if it changes one, it waits for the user,
- can never be switched on, even by approval, when it contradicts a locked term."""
from __future__ import annotations

import hashlib
import re
from collections import defaultdict

from .core import TOKEN_RE, Store, _cap, _forms, _key, is_approved, lost_locked_terms, nfc, rule_in_scope, substitute

MIN_STRINGS = 2
STOPWORDS = set("a an the of to for in on at by with from and or is are be been was were it its this that these those as you your".split())
MAX_PHRASE = 8  # words; longer shared phrases add nothing
MAX_PARTIAL = 5


# ---------------- evidence ----------------
def collect(store: Store) -> tuple[dict, dict]:
    """({(wrong, right): {en_key: correction}}, {(deleted, following): {en_key: correction}}), oldest first.
    On one and the same English string the newest correction wins: it withdraws an earlier different or opposite one."""
    pairs, drops = defaultdict(dict), defaultdict(dict)
    for fb in store.feedback:
        key = _key(fb.get("en", ""))
        item = {"en": fb.get("en", ""), "wrong": fb.get("wrong", ""), "right": fb.get("right", ""), "always": bool(fb.get("always"))}
        for w, r in fb.get("phrases", []):
            for (w2, r2), ev in pairs.items():
                other = w2.lower() == w.lower() and r2.lower() != r.lower()
                opposite = w2.lower() == r.lower() and r2.lower() == w.lower()
                if other or opposite:
                    ev.pop(key, None)
            _add(pairs[(w, r)], key, item)
        for d in fb.get("drops", []):
            if d.get("following"):
                _add(drops[(d["deleted"], d["following"])], key, item)
    return pairs, drops


def _add(ev: dict, key: str, item: dict):
    old = ev.pop(key, None)  # re-insert at the end: newest last
    ev[key] = {**item, "always": item["always"] or bool(old and old["always"])}


# ---------------- English scope ----------------
def _segments(en: str) -> list[list[str]]:
    return [re.findall(r"[^\W_]+(?:['’][^\W_]+)*", s.lower()) for s in TOKEN_RE.split(en)]


def _phrases(en: str) -> list[tuple[str, ...]]:
    """Word sequences of the source that say something: no function word at either end, not only digits. Longest first."""
    out = []
    edge = lambda w: w not in STOPWORDS
    for words in _segments(en):
        for i in range(len(words)):
            for j in range(i + 1, min(len(words), i + MAX_PHRASE) + 1):
                p = tuple(words[i:j])
                if edge(p[0]) and edge(p[-1]) and not all(w.isdigit() for w in p):
                    out.append(p)
    return sorted(dict.fromkeys(out), key=lambda p: -len(p))


def _own_phrase(en: str) -> tuple[str, ...]:
    return tuple(max(_segments(en), key=len, default=()))


def scope_regex(phrase: tuple[str, ...]) -> str:
    return r"(?i)(?<![^\W_])" + r"[\W_]+".join(map(re.escape, phrase)) + r"(?![^\W_])"


def _shared(ev: dict, need: int) -> tuple[tuple | None, list[tuple]]:
    """(longest phrase shared by all strings, phrases shared by only some of them but at least `need`)."""
    where = defaultdict(set)
    for key, e in ev.items():
        for p in _phrases(e["en"]):
            where[p].add(key)
    newest = _phrases(list(ev.values())[-1]["en"])
    full = next((p for p in newest if len(where[p]) == len(ev)), None)
    partial, seen = [], set()
    for p, keys in sorted(where.items(), key=lambda x: (-len(x[1]), -len(x[0]))):
        if need <= len(keys) < len(ev) and frozenset(keys) not in seen:
            seen.add(frozenset(keys))
            partial.append(p)
    return full, partial[:MAX_PARTIAL]


def _kept_english(r: str, ev: dict) -> str:
    """Regex for a fix that keeps an English term (thu phóng → Zoom): the term itself is the scope. '' when r is Vietnamese."""
    eng = re.findall(r"[A-Za-z]{2,}", r)
    if not eng or re.search(r"[^\x00-\x7f]", r):
        return ""
    rx = r"(?i)\b" + r"\s*".join(map(re.escape, eng)) + r"\b"
    return rx if all(re.search(rx, e["en"]) for e in ev.values()) else ""


# ---------------- the check ----------------
def approved_rows(store: Store) -> list[tuple[str, str, str]]:
    """(key, en, vi) of the approved translations; computed once per run, a private memory has thousands."""
    return [(_key(t["en"]), t["en"], nfc(t["vi"])) for t in store.tm if is_approved(t)]


def conflicts(store: Store, rule: dict, ev: dict | None = None, rivals: dict | None = None, locked_only: bool = False,
              approved: list[tuple[str, str, str]] | None = None) -> list[dict]:
    """What the rule alone would break, as [{kind, en, before, after}]. kind: locked (glossary term the user locked),
    glossary, approved (translation memory), correction (another fix for the same words)."""
    ev = ev or {}
    rx = re.compile(rule["pattern"])
    rep = rule.get("fallback") or rule["replace"]  # a width-only rule does its work through the fallback
    result = rep.lower()

    def change(en, vi):
        if not rx.search(vi) or not rule_in_scope(rule, en):
            return None
        new = substitute(rx, rep, vi)
        return new if new != vi else None

    out = []
    for g in store.glossary:
        if not g.get("locked") and (locked_only or _key(g["en"]) in ev):
            continue
        for form in dict.fromkeys(x for v in (g["vi"], g.get("short")) if v for x in (nfc(v), _cap(nfc(v)))):
            new = change(g["en"], form)
            if new and new.lower() not in _forms(g):
                out.append({"kind": "locked" if g.get("locked") else "glossary", "en": g["en"], "before": form, "after": new})
                break
    for e in ev.values():
        new = change(e["en"], nfc(e["wrong"]))
        for g in lost_locked_terms(store, e["en"], e["wrong"], new) if new else []:
            out.append({"kind": "locked", "en": f"{e['en']} (chứa {g['en']} = {g['vi']})", "before": e["wrong"], "after": new})
        new = change(e["en"], nfc(e["right"]))
        if new:
            out.append({"kind": "correction", "en": e["en"], "before": e["right"], "after": new})
    if locked_only:
        return out
    fixed = set()  # corrected strings whose approved translation already has the fix: older variants of them don't count
    hits = []
    for key, en, vi in approved_rows(store) if approved is None else approved:
        new = change(en, vi)
        if new:
            hits.append((key, {"kind": "approved", "en": en, "before": vi, "after": new}))
        elif key in ev and result in vi.lower():
            fixed.add(key)
    out += [c for key, c in hits if key not in fixed]
    for r, rev in (rivals or {}).items():
        out += [{"kind": "correction", "en": e["en"], "before": e["wrong"], "after": e["right"]} for e in rev.values() if rule_in_scope(rule, e["en"])]
    return out


REASONS = {"locked": "trái thuật ngữ khóa, không duyệt được; muốn đổi thì dùng record_term",
           "approved": "làm đổi bản dịch đã duyệt", "glossary": "làm đổi mục glossary",
           "correction": "mâu thuẫn với lần sửa khác"}


# ---------------- candidates ----------------
def propose(store: Store, min_count: int = MIN_STRINGS, only: set[str] | None = None) -> tuple[list[dict], list[dict]]:
    """(ready, pending) candidates from the feedback log. Each: {id, sig, rule, scope, strings, reasons, conflicts, approvable}.
    only: limit to these signatures ("w→r")."""
    need = max(MIN_STRINGS, min_count)
    active, blocked = defaultdict(list), {x["sig"] for x in store.rules.get("rejected", [])}
    for s in store.rules["substitutions"]:
        sig = s.get("learned_from") or ""
        if not s.get("disabled"):
            active[sig].append(s)
        elif s.get("disabled_by") != "revert":  # switched off by the user (or keep_english): never learned again
            blocked.add(sig)
    pairs, drops = collect(store)
    todo = []
    for (w, r), ev in pairs.items():
        rivals = {r2: e2 for (w2, r2), e2 in pairs.items()
                  if w2.lower() == w.lower() and r2.lower() != r.lower() and f"{w2}→{r2}" not in blocked}
        todo.append((f"{w}→{r}", ev, rivals, len(w.split()) > 1, _kept_english(r, ev),
                     {"pattern": r"(?<!\w)" + re.escape(w) + r"(?!\w)", "replace": r.replace("\\", r"\\"), "fallback": None}))
    for (deleted, following), ev in drops.items():  # shortened under width pressure: identity unless the string overflows
        todo.append((f"{deleted} {following}→{following}", ev, {}, True, "",
                     {"pattern": r"(?i)(?<!\w)" + re.escape(f"{deleted} {following}") + r"(?!\w)", "replace": r"\g<0>",
                      "fallback": following.lower().replace("\\", r"\\"), "note": "chỉ áp khi tràn khung"}))
    ready, pending, approved = [], [], approved_rows(store)
    for sig, ev, rivals, broad_ok, kept, base in todo:
        if sig in blocked or (only is not None and sig not in only):
            continue
        ev = {k: e for k, e in ev.items() if k and not any(rule_in_scope(s, e["en"]) for s in active[sig])}
        if not ev:
            continue
        c = _candidate(store, sig, ev, rivals, broad_ok, kept, base, need, approved)
        (pending if c["reasons"] else ready).append(c)
    pending.sort(key=lambda c: (not c["conflicts"], -c["strings"]))
    return ready, pending


def _candidate(store, sig, ev, rivals, broad_ok, kept, base, need, approved) -> dict:
    always = [e for e in ev.values() if e["always"]]
    enough = bool(always) or len(ev) >= need
    scopes = [("", kept)] if kept else []  # (English phrase, en_requires); ("", "") = everywhere
    if not kept and always and broad_ok:
        scopes.append(("", ""))
    if len(ev) >= MIN_STRINGS:
        full, partial = _shared(ev, need)
        if full:
            scopes.append((" ".join(full), scope_regex(full)))
        elif broad_ok and not kept:
            scopes.append(("", ""))
        scopes += [(" ".join(p), scope_regex(p)) for p in partial]
    if always or len(ev) < MIN_STRINGS:
        own = _own_phrase((always or list(ev.values()))[-1]["en"])
        if own:
            scopes.append((" ".join(own), scope_regex(own)))
    tried = []
    for phrase, requires in dict.fromkeys(scopes):
        rule = {**base, "source": "learned", "learned_from": sig}
        if requires:
            rule["en_requires"] = requires
        if phrase:
            rule["en_scope"] = phrase
        inside = [e["en"] for e in ev.values() if rule_in_scope(rule, e["en"])]
        rule.update({"count": len(inside), "evidence": inside[-5:]})
        bad = conflicts(store, rule, ev, rivals, approved=approved)
        tried.append((rule, bad))
        if not bad:
            break
    # nothing passed: show the version that breaks least, one the user is allowed to approve if there is any
    locked = lambda bad: any(c["kind"] == "locked" for c in bad)
    rule, bad = min(tried, key=lambda t: (locked(t[1]), len(t[1])), default=({**base, "learned_from": sig, "count": len(ev)}, []))
    reasons = [REASONS[k] for k in REASONS if any(c["kind"] == k for c in bad)]
    if not enough:
        reasons.append(f"mới gặp ở {len(ev)} chuỗi tiếng Anh khác nhau (cần {need})")
    if not tried:
        reasons.append("cụm một âm tiết và các chuỗi không có cụm tiếng Anh chung để giới hạn")
    uid = hashlib.sha1(f"{sig}|{rule.get('en_requires', '')}".encode()).hexdigest()[:8]
    return {"id": f"P{uid}", "sig": sig, "rule": rule, "strings": len(ev), "reasons": reasons, "conflicts": bad,
            "scope": rule.get("en_scope") or rule.get("en_requires") or "mọi ngữ cảnh", "approvable": bool(tried) and not locked(bad)}


def public_view(c: dict) -> dict:
    """What the user needs to decide on a waiting candidate."""
    return {"id": c["id"], "phrase": c["sig"], "scope": c["scope"], "count": c["strings"], "reasons": c["reasons"],
            "approvable": c["approvable"], "evidence": c["rule"].get("evidence", []), "breaks": len(c["conflicts"]), "examples": c["conflicts"][:5]}
