"""Weekly clean-up of the lessons, and lessons sent by other people. No model call.

`plan` proposes three things: join two lessons that say the same, retire the older of two that contradict each other, retire a lesson nobody
needed for a long time. Nothing is deleted: a retired row stays in lessons.jsonl with its reason, and the user decides on the pull request
that data-workflow/tidy-lessons.yml opens in the private data repo.

Other people's lessons travel only as a file they made themselves with `alphaskill share`; `share --import` puts them in the waiting list."""
from __future__ import annotations

import argparse
import datetime as dt
import difflib
import hashlib
import json
import re
from pathlib import Path

from . import core, lessons, memory

OLD_DAYS, WAITING_DAYS = 180, 90
SAME = 0.85  # share of the words two passages have in common, in order
NEVER_ALIKE = {"không", "chưa", "đừng", "chẳng", "tránh", "hết", "trừ"}  # one of these on one side only: the meaning is another
SHARED = ("document", "blog", "training")  # menu lessons can hold Sony's internal strings, so they never leave
SNUMBER = re.compile(r"\bS\d{5,}\b")


def _words(text: str) -> list[str]:
    """With diacritics: 'nét' and 'nết' are different words."""
    return re.findall(r"\w+", core.nfc(text).lower())


def _alike(a: str, b: str) -> bool:
    x, y = _words(a), _words(b)
    if x == y:
        return True
    marks = lambda ws: sorted(w for w in ws if any(c.isdigit() for c in w) or w in NEVER_ALIKE)
    return marks(x) == marks(y) and difflib.SequenceMatcher(None, x, y, autojunk=False).ratio() >= SAME


def _same_lesson(a: dict, b: dict) -> bool:
    if a["mode"] != b["mode"] or _words(a["topic"]) != _words(b["topic"]) or bool(a["before"]) != bool(b["before"]):
        return False
    if not (_alike(a["before"], b["before"]) and _alike(a["after"], b["after"])):
        return False
    # lessons.repeats() flags a replacement once it was made in two different sentences: these two rows are that evidence
    shared = {tuple(p) for p in a.get("phrases", [])} & {tuple(p) for p in b.get("phrases", [])}
    return not shared or _words(a["before"]) == _words(b["before"])


def _contradict(a: dict, b: dict) -> bool:
    return (bool(a["before"]) and a["mode"] == b["mode"] and _words(a["topic"]) == _words(b["topic"])
            and _words(a["before"]) == _words(b["before"]) and _words(a["after"]) != _words(b["after"]))


def _stamp(r: dict) -> str:
    return r.get("updated") or r.get("added") or ""


def plan(rows: list[dict], now: str = "", old_days: int = OLD_DAYS) -> list[dict]:
    """[{"kind": "merge" | "contradiction" | "old" | "waiting", "drop": row, "keep": row or absent}], each row dropped at most once."""
    end = dt.datetime.fromisoformat(now or memory._now())
    before = lambda days: (end - dt.timedelta(days=days)).isoformat(timespec="seconds")
    kept, out = [], []
    for r in sorted((r for r in rows if r["status"] == "active"), key=_stamp, reverse=True):  # newest first: it is the one that stays
        for k in kept:
            kind = "merge" if _same_lesson(k, r) else "contradiction" if _contradict(k, r) else ""
            if kind:
                out.append({"kind": kind, "drop": r, "keep": k})
                break
        else:
            kept.append(r)
    joined = {p["keep"]["id"] for p in out if p["kind"] == "merge"}  # made more than once: still needed
    out += [{"kind": "old", "drop": r} for r in kept if r.get("count", 1) == 1 and r["id"] not in joined and _stamp(r) < before(old_days)]
    out += [{"kind": "waiting", "drop": r} for r in rows if r["status"] == "pending" and _stamp(r) < before(WAITING_DAYS)]
    return out


def apply(rows: list[dict], steps: list[dict], now: str = "") -> list[dict]:
    """The rows with the plan carried out. Input rows are not changed."""
    now, rows = now or memory._now(), [dict(r) for r in rows]
    by_id = {r["id"]: r for r in rows}
    for s in steps:
        drop, keep = by_id[s["drop"]["id"]], by_id.get(s.get("keep", {}).get("id"))
        if s["kind"] == "merge":
            keep["count"] = keep.get("count", 1) + drop.get("count", 1)
            keep["again"] = sorted([*keep.get("again", []), drop["added"], *drop.get("again", [])])[-20:]
            keep["why"] = keep.get("why") or drop.get("why", "")
        drop.update({"status": "retired", "retired_because": s["kind"], "updated": now, **({"replaced_by": keep["id"]} if keep else {})})
    return rows


def signature(steps: list[dict]) -> str:
    """Names this exact set of proposals, so that a pull request the user closed is not opened again."""
    return hashlib.sha1("|".join(sorted(f"{s['kind']}:{s['drop']['id']}" for s in steps)).encode()).hexdigest()[:12]


def _quote(r: dict) -> str:
    code = lambda t: "`" + lessons._cut(" ".join(t.split()), 200).replace("`", "'") + "`"  # as code: no @mention, link or HTML gets through
    text = f"{code(r['before'])} → {code(r['after'])}" if r["before"] else code(r["after"])
    return f"{text}" + (f" (chủ đề: {code(r['topic'])})" if r["topic"] else "") + (f". Lý do: {code(r['why'])}" if r.get("why") else "")


TITLES = {"merge": "Gộp bài học trùng nhau", "contradiction": "Hai bài trái nhau, giữ bài mới hơn",
          "old": "Bài cũ, chưa phải nhắc lại lần nào", "waiting": "Bài chờ duyệt quá lâu"}


def report(rows: list[dict], steps: list[dict]) -> str:
    """Pull request text."""
    out = [f"Đề xuất dọn {len(steps)} bài học. Merge là đồng ý tất cả. Không có gì bị xóa: bài bị bỏ vẫn nằm trong `lessons.jsonl` kèm lý do.", ""]
    for kind, title in TITLES.items():
        part = [s for s in steps if s["kind"] == kind]
        if part:
            out += [f"## {title} ({len(part)})", ""]
            for s in part:
                out.append(f"- **Bỏ** {s['drop']['id']} ({_stamp(s['drop'])[:10]}): {_quote(s['drop'])}")
                if "keep" in s:
                    out.append(f"  - **Giữ** {s['keep']['id']}: {_quote(s['keep'])}")
            out.append("")
    waiting = [r for r in rows if r["status"] == "pending" and r["id"] not in {s["drop"]["id"] for s in steps}]
    if waiting:
        out += [f"## Đang chờ bạn duyệt ({len(waiting)}), PR này không đổi", "", *(f"- {r['id']}: {_quote(r)}" for r in waiting[:20]), ""]
    return "\n".join([*out, "**Muốn giữ một bài cũ:** nói với Claude \"giữ bài học <mã>\"; lần chạy sau sẽ bỏ nó khỏi đề xuất.",
                      "**Không đồng ý tất cả:** đóng PR; đúng danh sách này sẽ không được mở lại.", "", f"<!-- tidy:{signature(steps)} -->", ""])


# ---------------- lessons from other people ----------------
def _private_strings(store) -> list[str]:
    """English menu strings that only the private memory has. One-word strings are ordinary words."""
    known = {g["en"].lower() for g in store.glossary if not SNUMBER.search(json.dumps(g, ensure_ascii=False))}
    return [s for s in {" ".join(t["en"].lower().split()) for t in store.tm} if len(s.split()) >= 2 and s not in known]


def shareable(store) -> tuple[list[dict], int]:
    """(lessons this user confirmed, without anything about menus; how many were held back for quoting a menu string or an S-number)."""
    secret, out, held = _private_strings(store), [], 0
    for r in lessons.active(*SHARED):
        if r["by"] != "user":
            continue
        row = {k: r[k] for k in ("mode", "topic", "before", "after", "why")}
        text = " ".join(" ".join(row.values()).lower().split())
        if SNUMBER.search(" ".join(row.values())) or any(re.search(rf"(?<!\w){re.escape(s)}(?!\w)", text) for s in secret if s in text):
            held += 1
        else:
            out.append(row)
    return out, held


def receive(store, items) -> dict:
    """Someone else's file. Every lesson waits for the user, whatever the file says; one that is known already is left as it is."""
    if not isinstance(items, list):
        return {"error": "file phải là danh sách bài học do `alphaskill share` tạo"}
    added, skipped = [], 0
    for x in items[:200]:
        ok = isinstance(x, dict) and x.get("mode") in SHARED and all(isinstance(x.get(k, ""), str) for k in ("topic", "before", "after", "why"))
        if ok:
            known = {r["id"] for r in lessons.load()}
            topic, why = lessons._cut(x.get("topic", ""), 100), lessons._cut(x.get("why", ""), 300)
            before, after = x.get("before", ""), x.get("after", "")
            pair = lessons._changed(before, after) if before.strip() else ("", lessons._cut(core.nfc(after).strip(), 800))
            ok = any(pair) and lessons._id(x["mode"], core.nfc(topic).strip(), *pair) not in known
        if not ok:
            skipped += 1
            continue
        added.append(lessons.record(store, x["mode"], before, after, why, by="reviewer", topic=topic)["saved"]["id"])
    return {"waiting": added, "skipped": skipped + max(0, len(items) - 200)}


# ---------------- commands ----------------
def main() -> int:
    ap = argparse.ArgumentParser(description="Gộp bài học trùng, bỏ bài cũ. Mặc định chỉ xem trước, không đổi gì.")
    ap.add_argument("--apply", action="store_true", help="ghi vào lessons.jsonl")
    ap.add_argument("--report", metavar="FILE", help="ghi phần mô tả PR ra file")
    ap.add_argument("--days", type=int, default=OLD_DAYS, help=f"bài không được nhắc lại sau số ngày này là cũ (mặc định {OLD_DAYS})")
    a = ap.parse_args()
    rows = lessons.load()
    steps = plan(rows, old_days=a.days)
    text = report(rows, steps) if steps else "Không có bài học nào cần dọn.\n"
    if a.report:
        Path(a.report).write_text(text if steps else "", encoding="utf-8")
    if a.apply and steps:
        core._save(lessons.LESSONS, apply(rows, steps))
    print(text)
    return 0


def share_main() -> int:
    ap = argparse.ArgumentParser(description="Chia sẻ bài học của bạn bằng một file. Không gửi gì đi: bạn xem file rồi tự gửi.")
    ap.add_argument("file")
    ap.add_argument("--import", dest="receive", action="store_true", help="nhận file người khác gửi, đưa vào hàng chờ duyệt")
    a = ap.parse_args()
    store, path = core.Store(), Path(a.file)
    if a.receive:
        try:
            out = receive(store, json.loads(path.read_text(encoding="utf-8")))
        except (OSError, ValueError) as e:
            out = {"error": f"không đọc được file: {e}"}
        print(json.dumps(out, ensure_ascii=False, indent=1))
        return 1 if "error" in out else 0
    rows, held = shareable(store)
    if path.exists():
        print(f"{path} đã có, không ghi đè. Chọn tên khác.")
        return 1
    path.write_text(json.dumps(rows, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"Đã ghi {len(rows)} bài học vào {path}. Giữ lại {held} bài vì có chuỗi menu nội bộ. Hãy đọc file trước khi gửi cho người khác.")
    return 0
