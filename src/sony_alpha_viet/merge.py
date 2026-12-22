"""Item-level merging of the data files: plugin data + the user's own layer, and two machines' copies of one memory.
Pure functions on parsed content; the JSON files are lists of keyed items, so a line-based merge would corrupt or duplicate them."""
from __future__ import annotations

import json
import re

RULE_LISTS = {"substitutions": lambda s: s["id"], "banned": lambda b: b["pattern"], "rejected": lambda r: r["sig"]}
LISTS = {"glossary.json": lambda g: g["en"].lower(), "keep_english.json": lambda k: k["term"], "tm.jsonl": lambda t: str(t.get("id")),
         "lessons.jsonl": lambda x: x["id"]}
MERGED = (*LISTS, "rules.json", "exceptions.json", "feedback.jsonl", "observations.jsonl", "evals.jsonl", "LEARNING_LOG.md")


def parse(name: str, text: str | None):
    if name == "LEARNING_LOG.md":
        return (text or "").splitlines()
    if not (text or "").strip():
        return {} if name in ("rules.json", "exceptions.json") else []
    return [json.loads(x) for x in text.splitlines() if x.strip()] if name.endswith(".jsonl") else json.loads(text)


def dumps(name: str, obj) -> str:
    if name == "LEARNING_LOG.md":
        return "\n".join(obj) + "\n"
    if name.endswith(".jsonl"):
        return "".join(json.dumps(o, ensure_ascii=False) + "\n" for o in obj)
    return json.dumps(obj, ensure_ascii=False, indent=1)


def _same(a, b) -> bool:
    """Equal apart from the hit counter, which moves on every use and is not a decision."""
    strip = lambda x: {k: v for k, v in x.items() if k != "hits"} if isinstance(x, dict) else x
    return strip(a) == strip(b)


# ---------------- plugin data + the user's layer ----------------
def _over_list(base, own, key):
    mine = {key(x): x for x in own}
    known = {key(x) for x in base}
    return [mine.get(key(x), x) for x in base] + [x for x in own if key(x) not in known]


def _own_list(base, full, key):
    ref = {key(x): x for x in base}
    return [x for x in full if key(x) not in ref or not _same(x, ref[key(x)])]


def overlay(name: str, base, own):
    """What the engine works with: plugin data, with the user's items added or put in place of the plugin's."""
    if name in LISTS:
        return _over_list(base, own, LISTS[name])
    if name == "rules.json":
        out = {**base, **own}
        for k, key in RULE_LISTS.items():
            if k in base or k in own:
                out[k] = _over_list(base.get(k, []), own.get(k, []), key)
        out["exact"] = {**base.get("exact", {}), **own.get("exact", {})}
        return out
    if name == "exceptions.json":
        out = {**base, **own}
        for k in base.keys() & own.keys():
            if isinstance(base[k], list) and isinstance(own[k], list):
                out[k] = base[k] + [x for x in own[k] if x not in base[k]]
        return out
    raise ValueError(name)


def own_part(name: str, base, full):
    """Inverse of overlay: only what differs from the plugin data, i.e. what the user decided or learned."""
    if name in LISTS:
        return _own_list(base, full, LISTS[name])
    out = {}
    for k, v in full.items():
        ref = base.get(k)
        if k in RULE_LISTS:
            v = _own_list(ref or [], v, RULE_LISTS[k])
        elif isinstance(v, dict):
            v = {a: b for a, b in v.items() if (ref or {}).get(a) != b}
        elif isinstance(v, list):
            v = [x for x in v if x not in (ref or [])]
        elif v == ref:
            continue
        if v:
            out[k] = v
    return out


# ---------------- two copies of one memory ----------------
def _newest(x: dict) -> str:
    return max(str(x.get(k) or "") for k in ("updated", "disabled_at", "added", "at"))


def _pick(ours, theirs):
    """Both sides changed the same item. Approved beats draft, locked beats unlocked, a switched-off rule stays off; then the newest wins."""
    rank = lambda x: ((x.get("status") or "") != "ai-draft", bool(x.get("locked")), bool(x.get("disabled")), _newest(x))
    return ours if rank(ours) > rank(theirs) else theirs


def _three_way(base, ours, theirs, key, conflicts, label):
    b, o, t = ({key(x): x for x in part} for part in (base, ours, theirs))
    out = []
    for k in dict.fromkeys([key(x) for x in theirs] + [key(x) for x in ours]):
        x, y, z = b.get(k), o.get(k), t.get(k)
        if y is None or z is None:
            kept = z if y is None else y
            if x is None or not _same(kept, x):  # added on one side, or changed on one side and removed on the other
                out.append(kept)
            continue
        if _same(y, z):
            out.append(max((z, y), key=lambda r: r.get("hits") or 0))
        elif x is not None and _same(y, x):
            out.append(z)
        elif x is not None and _same(z, x):
            out.append(y)
        else:
            win = _pick(y, z)
            out.append(win)
            conflicts.append({"item": label(win), "kept": _brief(win), "dropped": _brief(z if win is y else y)})
    return out


def _brief(x: dict) -> str:
    text = x.get("vi") or x.get("replace") or x.get("after") or x.get("why") or json.dumps(x.get("vi_variants", ""), ensure_ascii=False)
    return text + (" (tắt)" if x.get("disabled") else "")


def _split_shared_ids(base: list, ours: list, theirs: list, content) -> list:
    """Older versions numbered new items by position, so two machines could give one id to different items. Ours get a new id."""
    old, taken = {x["id"] for x in base}, {x["id"] for x in [*ours, *theirs]}
    other = {x["id"]: content(x) for x in theirs}
    out = []
    for x in ours:
        if x["id"] not in old and other.get(x["id"], content(x)) != content(x):
            n = 2
            while f"{x['id']}-{n}" in taken:
                n += 1
            x = {**x, "id": f"{x['id']}-{n}"}
            taken.add(x["id"])
        out.append(x)
    return out


def merge(name: str, base, ours, theirs) -> tuple[object, list[dict]]:
    """(merged content, conflicts settled automatically). base = common ancestor."""
    conflicts: list[dict] = []
    if name in ("feedback.jsonl", "observations.jsonl", "evals.jsonl"):  # logs: keep every line of both
        seen = {json.dumps(x, sort_keys=True): x for x in [*theirs, *ours]}
        return sorted(seen.values(), key=lambda x: str(x.get("time") or "")), conflicts
    if name == "LEARNING_LOG.md":
        known = set(base)
        new = [x for x in dict.fromkeys([*theirs, *ours]) if x.strip() and x not in known]
        stamp = lambda x: (re.match(r"- (\d{4}-\d\d-\d\dT[\d:]+)", x) or [""])[0]
        return [*base, *sorted(new, key=stamp)], conflicts
    if name == "tm.jsonl":
        ours = _split_shared_ids(base, ours, theirs, lambda x: x["en"])
    if name == "rules.json" and ours.get("substitutions"):
        ours = {**ours, "substitutions": _split_shared_ids(base.get("substitutions", []), ours["substitutions"], theirs.get("substitutions", []),
                                                           lambda x: (x["pattern"], x.get("en_requires")))}
    if name in LISTS:
        out = _three_way(base, ours, theirs, LISTS[name], conflicts, lambda x: x.get("en") or x.get("term") or x.get("topic") or x["id"])
        if name == "glossary.json":
            out.sort(key=lambda g: g["en"].lower())
        if name == "tm.jsonl":  # the same new pair saved on both machines
            old, seen, rows = {str(x.get("id")) for x in base}, set(), []
            for x in out:
                sig = (x["en"], x["vi"], x.get("project"), x.get("maxW"), x.get("status"))
                if str(x.get("id")) in old or sig not in seen:
                    rows.append(x)
                seen.add(sig)
            out = rows
        return out, conflicts
    out = {}
    for k in dict.fromkeys([*theirs, *ours]):  # rules.json, exceptions.json
        b, o, t = base.get(k), ours.get(k), theirs.get(k)
        if k in RULE_LISTS:
            out[k] = _three_way(b or [], o or [], t or [], RULE_LISTS[k], conflicts, lambda x: x.get("id") or x.get("pattern") or x.get("sig"))
        elif isinstance(o if o is not None else t, dict):
            b, o, t = b or {}, o or {}, t or {}
            out[k] = {}
            for a in dict.fromkeys([*t, *o]):
                val = o.get(a) if t.get(a) == b.get(a) else t.get(a)
                if a in b and (a not in o and t.get(a) == b[a] or a not in t and o.get(a) == b[a]):
                    continue
                if o.get(a) != t.get(a) and o.get(a) != b.get(a) and t.get(a) != b.get(a):
                    val = t.get(a) if a in t else o[a]
                    conflicts.append({"item": a, "kept": val, "dropped": o.get(a)})
                out[k][a] = val
        elif isinstance(o if o is not None else t, list):
            b, o, t = b or [], o or [], t or []
            out[k] = [x for x in dict.fromkeys([*t, *o]) if not (x in b and (x not in o or x not in t))]
        else:
            out[k] = o if t == b and k in ours else t if k in theirs else o
    return out, conflicts
