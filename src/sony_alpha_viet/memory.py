"""Long-term memory and self-improvement: decisions, corrections, rule learning."""
from __future__ import annotations

import datetime as _dt
import difflib
import hashlib
import re
import uuid

from . import learning, sync
from .core import (DATA, DRAFT, ICON_PREFIX_RE, TOKEN_RE, Store, _append, _key, effective_layout, fit, is_approved, is_draft, nfc,
                   rule_in_scope, substitute)

LOG = DATA / "LEARNING_LOG.md"


def _now():
    return _dt.datetime.now().isoformat(timespec="seconds")


def _log(line: str):
    if not LOG.exists():
        LOG.write_text("# Nhật ký tự học\n\n", encoding="utf-8")
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(f"- {_now()} - {line}\n")


def record_term(store: Store, en: str, vi: str, short: str = "", note: str = "", locked: bool = True) -> dict:
    """User-approved glossary decision. Locked terms win over imported ones."""
    en, vi = en.strip(), nfc(vi.strip())
    g = store.gl_by_en.get(en.lower())
    old = dict(g) if g else None
    entry = {"en": en, "vi": vi, "short": nfc(short) or vi, "category": (g or {}).get("category", "user"),
             "note": note, "source": "user", "locked": locked, "updated": _now()}
    if g:
        g.clear(); g.update(entry)
    else:
        store.glossary.append(entry)
    store.save_glossary(); store._index()
    _log(f"Thuật ngữ: **{en}** = {vi}" + (f" (trước: {old['vi']})" if old and old['vi'] != vi else "") + (f" - {note}" if note else ""))
    return {"saved": entry, "previous": old}


def ban_term(store: Store, pattern: str, why: str) -> dict:
    re.compile(pattern)
    store.rules.setdefault("banned", []).append({"pattern": pattern, "why": why, "source": "user", "added": _now()})
    store.save_rules()
    _log(f"Cấm dùng `{pattern}` - {why}")
    return {"banned": pattern}


def remember_translation(store: Store, en: str, vi: str, project: str = "", layout: dict | None = None, status: str = DRAFT,
                         tm_id: str = "") -> dict:
    """Store an EN→VI pair, as an AI draft unless status says the user approved it. Rows with exactly this EN get the new text.
    Rows that differ only by the leading icon follow along (keeping their own icon) only if they were in sync with the target before —
    a row shortened separately for another layout is left alone. Rows whose tokens differ elsewhere are never touched.
    tm_id targets one row only. A draft only ever replaces drafts; approving a draft promotes it even when the text is the same."""
    vi = nfc(vi)
    draft = status == DRAFT
    core_vi = ICON_PREFIX_RE.match(vi).group(2)
    core_en = ICON_PREFIX_RE.match(en).group(2)
    norm = lambda s: re.sub(r"\s+", " ", s).strip()
    mine = lambda e: not project or e.get("project") == project or (not draft and is_draft(e))  # approval settles drafts of any project
    rows = [i for i in store.tm_by_en.get(_key(en), []) if mine(store.tm[i])]
    exact = [i for i in rows if norm(store.tm[i]["en"]) == norm(en) and (not tm_id or store.tm[i].get("id") == tm_id)]
    if tm_id and not exact:
        exact = [i for i in rows if store.tm[i].get("id") == tm_id]
    reviewed = [store.tm[i] for i in exact if not is_draft(store.tm[i])]
    if draft and reviewed:
        return {"stored": False, "status": status, "why": "đã có bản không phải nháp cho chuỗi này; bản nháp không ghi đè",
                "existing": [{"id": e.get("id"), "vi": e["vi"], "status": e.get("status")} for e in reviewed]}
    synced = {norm(ICON_PREFIX_RE.match(store.tm[i]["vi"]).group(2)) for i in exact}
    replaced, promoted, kept, skipped = 0, 0, [], []
    for i in rows:
        e = store.tm[i]
        if draft and not is_draft(e):
            continue
        e_pre, e_core = ICON_PREFIX_RE.match(e["en"]).groups()
        if i in exact:
            new_vi = vi if norm(e["en"]) == norm(en) else e_pre + core_vi
        elif tm_id:
            continue
        elif norm(e_core) == norm(core_en) and not TOKEN_RE.search(e_core):
            if norm(ICON_PREFIX_RE.match(e["vi"]).group(2)) not in synced:
                kept.append({"id": e.get("id"), "vi": e["vi"]})  # separately approved (e.g. shortened for its layout)
                continue
            new_vi = e_pre + core_vi
        else:
            skipped.append(e.get("id"))
            continue
        changed, upgrade = e["vi"] != new_vi, not draft and not is_approved(e)
        if changed or upgrade:
            if is_draft(e) and project:
                e["project"] = project
            e["vi"], e["status"], e["updated"] = new_vi, status, _now()
            replaced += changed
            promoted += upgrade
    if not exact and not tm_id:
        rec = {"id": f"u{uuid.uuid4().hex[:10]}", "en": en, "vi": vi, "project": project, "status": status, "added": _now()}
        rec.update(layout or {})
        store.tm.append(rec)
    store.save_tm(); store._index()
    return {"stored": bool(exact) or not tm_id, "status": status, "replaced": replaced, "promoted": promoted,
            "kept_own_translation": kept, "skipped_token_mismatch": skipped}


def keep_english(store: Store, term: str, vi_variants: dict, en_pattern: str = "", why: str = "", apply: bool = False) -> dict:
    """Manage keep_english term: terms that stay in English because Vietnamese doesn't help.
    vi_variants: maps Vietnamese variant → replacement template (use {term} for the term).
    Returns plan; when apply=True executes it and saves all files.
    """
    import re
    from .core import _apply_keep_english

    # Build en_pattern if not provided: case-insensitive word-boundary regex of term
    if not en_pattern:
        escaped = re.escape(term)
        en_pattern = r"(?i)\b" + escaped.replace(r"\ ", r"\s*") + r"\b"

    plan = {
        "term": term,
        "vi_variants": vi_variants,
        "en_pattern": en_pattern,
        "why": why,
        "rules_to_disable": [],
        "exact_changes": [],
        "glossary_changes": [],
        "tm_changes": {"count": 0, "changes": []},
    }

    entry = {"term": term, "en_pattern": en_pattern, "vi_variants": vi_variants}
    conv = lambda vi, en: _apply_keep_english(vi, en, [entry])

    def _plain(pattern):  # "[Zz]oom" -> "zoom" so the term is found inside regex patterns
        return re.sub(r"\[([A-Za-z])([A-Za-z])\]", lambda m: m.group(1) if m.group(1).lower() == m.group(2).lower() else m.group(0), pattern).lower().replace("\\", "")

    # Rules to disable: substitutions whose replace/fallback contains a variant and whose pattern mentions the term
    term_lower, term_nospace = term.lower(), term.lower().replace(" ", "")
    for s in store.rules.get("substitutions", []):
        pat = _plain(s.get("pattern", "")) + " " + (s.get("learned_from") or "").lower()
        out = (s.get("replace") or "").lower() + " " + (s.get("fallback") or "").lower()
        if (term_lower in pat or term_nospace in pat.replace(" ", "")) and any(v.lower() in out for v in vi_variants) and not s.get("disabled"):
            plan["rules_to_disable"].append({"id": s["id"], "pattern": s["pattern"], "replace": s.get("replace")})

    exact = store.rules.get("exact", {})
    for en_key, vi_val in exact.items():
        if re.search(en_pattern, en_key) and conv(vi_val, en_key) != vi_val:
            plan["exact_changes"].append({"en": en_key, "old": vi_val, "new": conv(vi_val, en_key)})

    for g in store.glossary:
        if re.search(en_pattern, g["en"]):
            nv, ns = conv(g["vi"], g["en"]), conv(g.get("short") or g["vi"], g["en"])
            if nv != g["vi"] or ns != (g.get("short") or g["vi"]):
                plan["glossary_changes"].append({"en": g["en"], "old": {"vi": g["vi"], "short": g.get("short")}, "new": {"vi": nv, "short": ns}})
    if not store.gl_by_en.get(term.lower()):
        plan["glossary_changes"].append({"en": term, "old": None, "new": {"vi": term, "short": term, "locked": True}})

    tm_changes = []
    for i, t in enumerate(store.tm):
        if re.search(en_pattern, t.get("en", "")):
            nv = conv(t["vi"], t["en"])
            if nv != t["vi"]:
                tm_changes.append({"idx": i, "id": t.get("id", f"u{i}"), "en": t["en"], "before": t["vi"], "after": nv})

    plan["tm_changes"]["count"] = len(tm_changes)
    plan["tm_changes"]["changes"] = [{k: v for k, v in c.items() if k != "idx"} for c in tm_changes[:30]]

    if not apply:
        return plan

    # Execute the plan
    # 1. Disable rules
    for r in plan["rules_to_disable"]:
        for s in store.rules["substitutions"]:
            if s["id"] == r["id"]:
                s["disabled"] = True
                s["disabled_why"] = f"keep_english({term})"

    # 2. Update exact rules
    for ec in plan["exact_changes"]:
        exact[ec["en"]] = ec["new"]

    # 3. Update glossary
    for gc in plan["glossary_changes"]:
        if gc["old"] is None:
            # Add new entry
            entry = {
                "en": gc["en"],
                "vi": gc["new"]["vi"],
                "short": gc["new"]["short"],
                "category": "user",
                "note": f"keep_english - {why}" if why else "keep_english",
                "source": "user",
                "locked": True,
                "updated": _now()
            }
            store.glossary.append(entry)
        else:
            # Update existing entry
            g = store.gl_by_en.get(gc["en"].lower())
            if g:
                g["vi"] = gc["new"]["vi"]
                g["short"] = gc["new"]["short"]
                g["locked"] = True
                g["source"] = "user"
                g["note"] = f"keep_english - {why}" if why else "keep_english"
                g["updated"] = _now()

    # 4. Update TM
    for tc in tm_changes:
        t = store.tm[tc["idx"]]
        t["vi"], t["migrated"], t["updated"] = tc["after"], f"keep_english:{term}", _now()

    # 5. Add/update keep_english entry
    existing_keep = next((k for k in store.keep if k.get("term") == term), None)
    keep_entry = {
        "term": term,
        "en_pattern": en_pattern,
        "vi_variants": vi_variants,
        "why": why,
        "added": existing_keep.get("added", _now()) if existing_keep else _now(),
        "updated": _now()
    }
    if existing_keep:
        existing_keep.clear()
        existing_keep.update(keep_entry)
    else:
        store.keep.append(keep_entry)

    # Save all files
    store.save_glossary()
    store.save_rules()
    store.save_tm()
    store.save_keep_english()
    store._index()

    _log(f"keep_english: **{term}** ({', '.join(vi_variants.keys())}) - {why}")

    return plan


def _phrase_diffs(wrong: str, right: str):
    """Extract replacement pairs and deletion patterns for learning."""
    a, b = wrong.split(), right.split()
    out = []
    drops = []
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, [w.lower() for w in a], [w.lower() for w in b]).get_opcodes():
        if op == "replace" and 0 < i2 - i1 <= 4 and 0 < j2 - j1 <= 6:
            # one-syllable changes are too ambiguous in Vietnamese: widen to a 2-syllable phrase
            if i2 - i1 == 1 and j2 - j1 == 1:
                if i2 < len(a) and j2 < len(b) and a[i2] == b[j2]:
                    i2 += 1; j2 += 1
                elif i1 > 0 and j1 > 0 and a[i1 - 1] == b[j1 - 1]:
                    i1 -= 1; j1 -= 1
            w, r = " ".join(a[i1:i2]).strip(".,;:!?\"""()"), " ".join(b[j1:j2]).strip(".,;:!?\"""()")
            if w and r and w.lower() != r.lower():
                out.append((w, r))
        elif op == "delete" and 0 < i2 - i1 <= 3:
            # Capture deletions: words removed under width pressure
            deleted = " ".join(a[i1:i2]).strip(".,;:!?\"""()")
            # Include following word if available for context
            following = a[i2] if i2 < len(a) else ""
            if deleted and following:
                drops.append({"deleted": deleted, "following": following})
    return out, drops


def record_feedback(store: Store, en: str, wrong: str, right: str, reason: str = "", project: str = "",
                    always: bool = False, layout: dict | None = None) -> dict:
    """Log a user correction and store it as the approved translation. A learned rule that would undo the correction is switched off.

    always=True: also try to make a rule out of THIS correction (other logged corrections are left alone); it still has to pass
    the checks in learning.py. Otherwise call learn() to look for repeated corrections."""
    wrong, right = nfc(wrong), nfc(right)
    pairs, drops = _phrase_diffs(wrong, right)

    # Extract keep_english candidates: pairs where right side is English and in EN
    keep_english_candidates = []
    en_lower = en.lower()
    for w_wrong, w_right in pairs:
        # Check if right side consists of English words that appear in EN
        en_words = set(re.findall(r"[a-z]{2,}", en_lower))
        right_words = set(re.findall(r"[a-z]{2,}", w_right.lower()))
        if right_words and right_words.issubset(en_words):
            # This is a candidate for keep_english
            keep_english_candidates.append({"term": w_right, "vi_variant": w_wrong})

    fb = {"time": _now(), "en": en, "wrong": wrong, "right": right, "reason": reason, "project": project,
          "always": always, "phrases": pairs, "drops": drops}
    _append("feedback.jsonl", fb)
    store.feedback.append(fb)
    remember_translation(store, en, right, project, layout, status="user-approved")
    _log(f"Sửa: `{wrong}` → `{right}`" + (f" - {reason}" if reason else ""))
    disabled, builtin = _disable_contradicted(store, en, right, layout)
    promoted, pending = [], []
    if always and (pairs or drops):
        sigs = {f"{w}→{r}" for w, r in pairs} | {f"{d['deleted']} {d['following']}→{d['following']}" for d in drops}
        ready, pending = learning.propose(store, only=sigs)
        promoted = [_activate(store, c) for c in ready]
        if promoted:
            store.save_rules(); store._index()
    return {
        "logged": True,
        "phrase_candidates": pairs,
        "promoted_now": promoted,
        "pending": [learning.public_view(c) for c in pending],
        "auto_disabled": disabled,
        "builtin_rules_conflict": builtin,
        "keep_english_candidates": keep_english_candidates
    }


def _disable_contradicted(store: Store, en: str, right: str, layout: dict | None = None) -> tuple[list[dict], list[dict]]:
    """Rules that would rewrite what the user just corrected. Learned ones are switched off; built-in ones are only reported."""
    disabled, builtin = [], []
    over = bool(layout) and fit(right, **effective_layout(en, layout))["verdict"] == "OVER"
    for s, rx in store._compiled:
        if not rule_in_scope(s, en):
            continue
        if s.get("source") == "learned":  # "Màn trập→…" also contradicts "Loại màn trập": the same words, only not at the start
            rx = re.compile(rx.pattern, re.IGNORECASE)
        out = substitute(rx, s["replace"], right)
        if out == right and over and s.get("fallback"):
            out = substitute(rx, s["fallback"], right)
        if out.lower() == right.lower():
            continue
        hit = {"id": s["id"], "rule": s.get("learned_from") or f"{s['pattern']} → {s['replace']}", "would_give": out}
        if s.get("source") != "learned":
            builtin.append(hit)
            continue
        s.update({"disabled": True, "disabled_by": "revert", "disabled_why": "người dùng sửa ngược", "disabled_at": _now()})
        disabled.append(hit)
        _log(f"Tự tắt quy tắc {s['id']} `{hit['rule']}`: làm hỏng bản người dùng vừa sửa cho `{en}` (`{right}` → `{out}`)")
    if disabled:
        store.save_rules(); store._index()
    return disabled, builtin


def _activate(store: Store, c: dict, by_user: bool = False) -> dict:
    """Append a checked candidate to the rules (caller saves)."""
    subs = store.rules["substitutions"]
    # the id comes from the content: two machines that learn the same rule get one rule after a sync, different rules never collide
    rid = "L" + hashlib.sha1(f"{c['sig']}|{c['rule'].get('en_requires', '')}".encode()).hexdigest()[:8]
    taken, n = {s["id"] for s in subs}, 1
    while (uid := rid if n == 1 else f"{rid}-{n}") in taken:
        n += 1
    rule = {"id": uid, **c["rule"], "hits": 0, "added": _now(), **({"approved_by_user": True} if by_user else {})}
    subs.append(rule)
    _log(f"{'Người dùng duyệt' if by_user else 'Tự học'} quy tắc {rule['id']} `{c['sig']}` (phạm vi: {c['scope']}; {c['strings']} chuỗi)"
         + (f" - {rule['note']}" if rule.get("note") else ""))
    return rule


def learn(store: Store, min_count: int = 2, dry_run: bool = False, approve: list[str] | None = None, reject: list[str] | None = None) -> dict:
    """Promote corrections seen in >= min_count different English strings (never below 2) that pass every check in learning.py.
    Everything else is returned in `pending` with the reason. approve / reject: ids from `pending` the USER decided on;
    a candidate that contradicts a locked term cannot be approved, a rejected one is not proposed again."""
    ready, pending = learning.propose(store, min_count)
    known = {c["id"]: c for c in ready + pending}
    approved, rejected, errors = [], [], []
    for pid in dict.fromkeys(reject or []):
        if pid in known:
            rejected.append(known[pid])
        else:
            errors.append({"id": pid, "why": "không có mục chờ này (có thể phạm vi đã đổi); gọi learn(dry_run=True) để xem lại"})
    for pid in dict.fromkeys(approve or []):
        c = known.get(pid)
        if c is None:
            errors.append({"id": pid, "why": "không có mục chờ này (có thể phạm vi đã đổi); gọi learn(dry_run=True) để xem lại"})
        elif c in rejected:
            errors.append({"id": pid, "why": "vừa duyệt vừa từ chối"})
        elif not c["approvable"]:
            errors.append({"id": pid, "why": "; ".join(c["reasons"])})
        elif c in pending:
            approved.append(c)
    ready = [c for c in ready if c not in rejected]
    pending = [c for c in pending if c not in rejected and c not in approved]
    if dry_run:
        promoted, by_user = [c["rule"] for c in ready], [c["rule"] for c in approved]
    else:
        promoted, by_user = [_activate(store, c) for c in ready], [_activate(store, c, by_user=True) for c in approved]
        for c in rejected:
            store.rules.setdefault("rejected", []).append({"id": c["id"], "sig": c["sig"], "at": _now()})
            _log(f"Người dùng từ chối quy tắc `{c['sig']}`")
        if promoted or by_user or rejected:
            store.save_rules(); store._index()
    return {"promoted": promoted, "approved": by_user, "rejected": [c["sig"] for c in rejected], "errors": errors,
            "pending": [learning.public_view(c) for c in pending]}


def review_rules(store: Store) -> dict:
    """Self-review: unused learned rules, learned rules that contradict approved data, glossary conflicts. Reports only."""
    unused = [s for s in store.rules["substitutions"] if s.get("source") == "learned" and not s.get("hits")]
    contradict, approved = [], learning.approved_rows(store)
    for s in store.rules["substitutions"]:
        if s.get("source") != "learned" or s.get("disabled"):
            continue
        try:  # width-only rules leave wide layouts alone, and the user already accepted what an approved rule changes
            bad = learning.conflicts(store, s, locked_only=bool(s.get("fallback") or s.get("approved_by_user")), approved=approved)
        except re.error as e:
            bad = [{"kind": "invalid_pattern", "why": str(e)}]
        if bad:
            contradict.append({"id": s["id"], "rule": s.get("learned_from") or s["pattern"], "scope": s.get("en_scope") or s.get("en_requires") or "mọi ngữ cảnh",
                               "breaks": len(bad), "locked": any(c["kind"] == "locked" for c in bad), "examples": bad[:5]})
    gl_conf = []
    seen = {}
    for g in store.glossary:
        k = g["en"].lower()
        if k in seen and seen[k] != g["vi"]:
            gl_conf.append(g["en"])
        seen[k] = g["vi"]
    banned_hits = []
    for b in store.rules.get("banned", []):
        rx = re.compile(b["pattern"])
        for g in store.glossary:
            if g.get("locked") and rx.search(g["vi"]):
                banned_hits.append({"term": g["en"], "vi": g["vi"], "banned": b["pattern"]})
    return {"learned_rules_never_used": [{"id": s["id"], "rule": s.get("learned_from")} for s in unused],
            "learned_rules_contradict_approved": contradict,
            "glossary_duplicates": gl_conf, "locked_terms_hit_banned_pattern": banned_hits,
            "feedback_count": len(store.feedback), "rules": len(store.rules["substitutions"]), "terms": len(store.glossary), "tm": len(store.tm),
            "ai_drafts": sum(map(is_draft, store.tm))}


def disable_rule(store: Store, rule_id: str, why: str = "") -> dict:
    for s in store.rules["substitutions"]:
        if s["id"] == rule_id:
            s["disabled"] = True; s["disabled_why"] = why; s["disabled_by"] = "user"
            store.save_rules(); store._index()
            _log(f"Tắt quy tắc {rule_id} - {why}")
            return {"disabled": rule_id}
    return {"error": f"không có quy tắc {rule_id}"}


def commit_memory(message: str = "Cập nhật bộ nhớ dịch", push: bool = True) -> dict:
    """git-commit the data dir (its own repo, or the enclosing one) so every learned change is reversible, then push it when the data dir
    is its own repo with a remote."""
    try:
        r = sync.commit(DATA, message)
    except sync.GitError as e:  # git missing or not a repo
        return {"ok": False, "output": str(e)}
    return {"ok": True, "output": r.get("output", "không có gì mới để commit"), **({"sync": sync.push(DATA)} if push else {})}
