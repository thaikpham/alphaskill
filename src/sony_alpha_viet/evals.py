"""Turns every confirmed correction into a test and runs it once with the plugin and once without: Claude with `claude plugin eval`,
GPT and Gemini with evals_hosts.py.

The tests quote private data (Sony menu strings, the user's texts), so they are written to a temporary copy of the plugin, never into this repo.
That copy talks to a copy of the data folder; only a summary row goes back to the real one (evals.jsonl).

Recalling a stored correction is the easy half. The `new-*` tests are the hard half: approved strings that are first removed from the copied
memory, so the model has to get there from the terms, rules and similar strings, as with a string it has never seen."""
from __future__ import annotations

import argparse
import fnmatch
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
import uuid
from pathlib import Path

import yaml

from . import core, evals_hosts, lessons, memory, merge, paths, score

ROOT = Path(__file__).resolve().parents[2]
TOOLS = "mcp__plugin_sony-alpha-viet_sony-alpha-viet__"
BATCH = 8  # strings per menu test: one run then covers eight corrections
QUOTES = r"[\s*_`\"“”'|]*"


def _rx(text: str) -> str:
    return r"\s+".join(re.sub(r"([.*+?^${}()|\[\]\\/])", r"\\\1", w) for w in text.split())


def _answer(en: str, vi: str) -> str:
    """The line for `en` gives exactly `vi` ("Bù sáng" must not match "Chọn bù sáng")."""
    return rf"(^|\n)[^\n=]*{_rx(en)}{QUOTES}={QUOTES}{_rx(vi)}{QUOTES}(\n|$)"


def _regex(pattern: str, absent: bool = False) -> dict:
    return {"type": "regex", "pattern": pattern, "flags": "i", **({"match": "not_contains"} if absent else {})}


def _judge(lesson: dict) -> dict:
    why = f" Lý do: {lesson['why']}" if lesson["why"] else ""
    old = f"Người dùng từng sửa «{lesson['before']}» thành «{lesson['after']}».{why}" if lesson["before"] else f"Quy ước của người dùng: «{lesson['after']}».{why}"
    return {"type": "llm", "body": f"{old}\n\nPASS nếu câu trả lời không lặp lại lỗi đó và không trái quy ước (không cần dùng đúng câu chữ của bản sửa).\n"
                                   "FAIL nếu câu trả lời còn mắc lỗi đó hoặc trái quy ước."}


def unseen(store, count: int) -> dict[str, list[str]]:
    """{English: approved translations} for short approved strings outside the glossary and the corrections. Always the same ones, so two runs compare."""
    corrected = {core._key(f["en"]) for f in store.feedback}
    found = {}
    for t in store.tm:
        en = t["en"].strip()
        if t.get("status") == "user-approved" and re.fullmatch(r"[A-Za-z][A-Za-z0-9 .&/'-]{5,39}", en) and " " in en \
                and en.lower() not in store.gl_by_en and core._key(en) not in corrected:
            found.setdefault(core._key(en), en)
    chosen = sorted(found.values(), key=lambda en: hashlib.sha1(en.encode()).hexdigest())[:count]
    return {en: list(dict.fromkeys(score.approved_vi(store, en))) for en in chosen}


def _menu_prompt(strings: list[str]) -> str:
    return ("Dịch các chuỗi menu máy ảnh Sony Alpha sau sang tiếng Việt. Trả lời mỗi chuỗi một dòng, dạng `chuỗi tiếng Anh = bản dịch`, "
            "không thêm gì khác.\n\n" + "\n".join(strings))


def cases(store, limit: int = 24, new: int = 16) -> list[dict]:
    """[{name, prompt, graders: {name: spec}, about: {grader number: what it tests}, hide: strings to remove from the copied memory}]"""
    fixes = [f for f in score.latest_corrections(store) if f["right"] in score.approved_vi(store, f["en"])][:limit]
    out = []
    for n in range(0, len(fixes), BATCH):
        part, graders = fixes[n:n + BATCH], {}
        for i, f in enumerate(part, 1):
            graders[f"right-{i}"] = _regex(_answer(f["en"], f["right"]))
            graders[f"repeat-{i}"] = _regex(_answer(f["en"], f["wrong"]), absent=True)
        out.append({"name": f"menu-{n // BATCH + 1}", "graders": graders, "about": {str(i): f["en"] for i, f in enumerate(part, 1)},
                    "prompt": _menu_prompt([f["en"] for f in part])})
    fresh = list(unseen(store, new).items())
    for n in range(0, len(fresh), BATCH):
        part = fresh[n:n + BATCH]
        out.append({"name": f"new-{n // BATCH + 1}", "prompt": _menu_prompt([en for en, _ in part]), "hide": [en for en, _ in part],
                    "graders": {f"first-{i}": _regex("|".join(_answer(en, vi) for vi in vis)) for i, (en, vis) in enumerate(part, 1)},
                    "about": {str(i): en for i, (en, _) in enumerate(part, 1)}})
    for r in lessons.active("document", "blog", "training")[:limit]:
        topic = r["topic"] or "Sony A7 IV"
        if r["before"]:
            what = {"blog": "bài blog", "document": "tài liệu", "training": "phần giảng cho học viên"}[r["mode"]]
            prompt = f"Biên tập lại đoạn này trong {what} về {topic} cho hay hơn, giữ nguyên ý. Chỉ trả về đoạn đã biên tập.\n\n{r['before']}"
            graders = {"repeat-1": _judge(r)}
        else:
            prompt = (f"Học viên hỏi: \"{topic if r['topic'] else 'Khẩu độ'} là gì, dùng thế nào?\" Trả lời ngắn cho học viên." if r["mode"] == "training"
                      else f"Viết đoạn mở bài khoảng 80 từ cho bài viết về {topic} dành cho người mới. Chỉ trả về đoạn văn.")
            graders = {"kept-1": _judge(r)}
        out.append({"name": f"{r['mode']}-{r['id']}", "prompt": prompt, "graders": graders, "about": {"1": r["after"][:120]}})
    return out


def write_suite(suite: list[dict], folder: Path) -> None:
    for c in suite:
        d = folder / c["name"] / "graders"
        d.mkdir(parents=True)
        head = yaml.safe_dump({"max_turns": 25, "timeout_seconds": 300, "allowed_tools": ["Skill", "Read", "Glob", "Grep"]}, sort_keys=False)
        (d.parent / "prompt.md").write_text(f"---\n{head}---\n\n{c['prompt']}\n", encoding="utf-8", newline="\n")
        for name, g in c["graders"].items():
            spec = yaml.safe_dump({k: v for k, v in g.items() if k != "body"}, allow_unicode=True, sort_keys=False, width=10**6)
            (d / f"{name}.md").write_text(f"---\n{spec}---\n\n{g.get('body', '')}\n", encoding="utf-8", newline="\n")


def stage(suite: list[dict], tmp: Path, source: Path | None = None) -> Path:
    """A plugin folder with this skill, the tests, and a server on a copy of the data. No hooks: they belong to real sessions.
    (The repo itself cannot be the target: uv hard-links files in .venv, which `claude plugin eval` refuses.)"""
    plugin, data = tmp / "plugin", tmp / "data"
    shutil.copytree(source or core.DATA, data, ignore=shutil.ignore_patterns(".git", "projects", "originals", "LEARNING_LOG.md", score.EVALS))
    hidden = {core._key(en) for c in suite for en in c.get("hide", [])}
    if hidden:
        (data / "tm.jsonl").write_text(merge.dumps("tm.jsonl", [t for t in core._load("tm.jsonl", [], data) if core._key(t["en"]) not in hidden]), encoding="utf-8", newline="\n")
        rules = core._load("rules.json", {}, data)
        rules["exact"] = {k: v for k, v in rules.get("exact", {}).items() if core._key(k) not in hidden}
        (data / "rules.json").write_text(merge.dumps("rules.json", rules), encoding="utf-8", newline="\n")
    shutil.copytree(ROOT / "skills", plugin / "skills")
    manifest = json.loads((ROOT / ".claude-plugin/plugin.json").read_text(encoding="utf-8"))
    manifest.pop("hooks", None)
    manifest["mcpServers"] = {"sony-alpha-viet": {"command": sys.executable, "args": ["-m", "sony_alpha_viet.server"],
                                                  "env": {"SONY_VN_DATA": str(data), "SONY_VN_SYNC": "0", "PYTHONPATH": str(ROOT / "src")}}}
    (plugin / ".claude-plugin").mkdir()
    (plugin / ".claude-plugin/plugin.json").write_text(json.dumps(manifest, ensure_ascii=False), encoding="utf-8", newline="\n")
    write_suite(suite, plugin / "evals")
    return plugin


def read_tools() -> list[str]:
    """Tools the tested model may call: only those that neither write nor open a file it names."""
    from . import server
    return sorted(TOOLS + n for n in server.mcp._tool_manager._tools if n not in server.WRITE_TOOLS + server.MAY_REPLACE_FILES)


def summarize(result: dict, suite: list[dict], model: str, ai: str = "claude") -> dict:
    """One row for evals.jsonl, each number with and without the plugin."""
    about, tally, wrong, errors = {c["name"]: c["about"] for c in suite}, {}, set(), 0
    for c in result.get("cases", []):
        for arm, runs in (c.get("arms") or {}).items():
            for run in runs or []:
                if run.get("error") and not run.get("graders"):
                    errors += 1
                    continue
                for g in run.get("graders") or []:
                    kind, _, n = g["name"].partition("-")
                    t = tally.setdefault((kind, arm), [0, 0])
                    t[0] += bool(g["passed"])
                    t[1] += 1
                    if arm == "with" and kind in ("repeat", "kept") and not g["passed"]:
                        wrong.add(about.get(c["name"], {}).get(n, c["name"]))
    def rate(kind, arm, failed=False):
        ok, n = tally.get((kind, arm), (0, 0))
        return score._rate(n - ok if failed else ok, n)
    version = json.loads((ROOT / ".claude-plugin/plugin.json").read_text(encoding="utf-8"))["version"]
    return {"id": uuid.uuid4().hex[:10], "time": memory._now(), "version": version, "ai": ai, "model": model, "cases": len(suite),
            "mistakes_repeated": {a: rate("repeat", a, failed=True) for a in ("with", "without")},
            "approved_text": {a: rate("right", a) for a in ("with", "without")},
            "new_strings_right_first_time": {a: rate("first", a) for a in ("with", "without")},
            "lessons_followed": {a: rate("kept", a) for a in ("with", "without")},
            "still_wrong": sorted(wrong), **({"cost_usd": round(result.get("costUsd") or 0, 2)} if ai == "claude" else
                                             {"skill_used": score._rate(*result["skill_used"])}),
            **({"runs_failed": errors} if errors else {}), **({"partial": result.get("partialReason") or True} if result.get("partial") else {})}


def _command(plugin: Path, model: str, runs: int, budget: float, jobs: int, case: str) -> list[str]:
    return ["claude", "plugin", "eval", str(plugin), "--trust-plugin", "--mocks", "off", "--no-publish", "--ablation", "with-without",
            "--model", model, "--runs", str(runs), "--max-cost-usd", str(budget), "-j", str(jobs), *(["--case", case] if case else [])]


def run_public(model: str, runs: int, budget: float, jobs: int, case: str = "") -> int:
    """The hand-written suite in evals/ on data-sample/; prints the table of `claude plugin eval`."""
    with tempfile.TemporaryDirectory(prefix="sony-eval-") as t:
        plugin = stage([], Path(t), paths.SAMPLE)
        shutil.copytree(ROOT / "evals", plugin / "evals", ignore=shutil.ignore_patterns("results"), dirs_exist_ok=True)
        return subprocess.call([*_command(plugin, model, runs, budget, jobs, case), "--threshold", "0.8", "--allow-tools", *read_tools()],
                               cwd=t, stdin=subprocess.DEVNULL)


def run(store, model: str, runs: int, budget: float, limit: int, new: int, jobs: int, case: str = "", keep: str = "") -> dict:
    suite = cases(store, limit, new)
    if not suite:
        return {"error": "chưa có lần sửa nào được duyệt để làm bài kiểm tra"}
    with tempfile.TemporaryDirectory(prefix="sony-eval-") as t:
        plugin, out = stage(suite, Path(t)), Path(t) / "result.json"
        r = subprocess.run([*_command(plugin, model, runs, budget, jobs, case), "--threshold", "0", "--json", str(out), "--allow-tools", *read_tools()],
                           cwd=t, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8")
        if not out.exists():
            return {"error": "claude plugin eval không chạy được", "output": (r.stderr or r.stdout)[-1500:]}
        result = json.loads(out.read_text(encoding="utf-8"))
        if keep:
            shutil.copy(out, keep)
    row = summarize(result, suite, model)
    if core.DATA.resolve() != paths.SAMPLE.resolve() and not case:
        core._append(score.EVALS, row)
    return row


def _other(ai: str, suite: list[dict], source: Path | None, model: str, runs: int, jobs: int, calls: int, case: str) -> dict:
    suite = [c for c in suite if fnmatch.fnmatch(c["name"], case or "*")]
    if not suite:
        return {"error": f"không có bài nào khớp {case!r}"}
    print(f"{ai}: {len(suite)} bài, tối đa {min(calls, evals_hosts.calls_needed(suite, runs))} lượt gọi, tính vào hạn mức tài khoản của bạn", file=sys.stderr)
    # two folders: the model works in one, the answers it must not find are in the other
    with tempfile.TemporaryDirectory(prefix="sony-eval-") as data, tempfile.TemporaryDirectory(prefix="sony-hoi-") as work:
        stage(suite, Path(data), source)
        return evals_hosts.run(ai, suite, Path(data) / "data", Path(work), [t.removeprefix(TOOLS) for t in read_tools()], model, runs, jobs, calls)


def run_other(store, ai: str, model: str, runs: int, limit: int, new: int, jobs: int, calls: int, case: str = "", keep: str = "") -> dict:
    suite = cases(store, limit, new)
    if not suite:
        return {"error": "chưa có lần sửa nào được duyệt để làm bài kiểm tra"}
    result = _other(ai, suite, None, model, runs, jobs, calls, case)
    if "error" in result:
        return result
    if keep:
        Path(keep).write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
    command = evals_hosts.COMMAND[ai]
    row = summarize(result, suite, model or result["model"] or f"mặc định của {command} {evals_hosts.version(ai)}".strip(), ai)
    if core.DATA.resolve() != paths.SAMPLE.resolve() and not case:
        core._append(score.EVALS, row)
    return row


def run_public_other(ai: str, model: str, runs: int, jobs: int, calls: int, case: str = "") -> int:
    result = _other(ai, evals_hosts.read_suite(ROOT / "evals"), paths.SAMPLE, model, runs, jobs, calls, case)
    if "error" in result:
        print(json.dumps(result, ensure_ascii=False, indent=1))
        return 1
    side = lambda c, arm: [g["passed"] for run in c["arms"][arm] for g in run["graders"]]
    table = {c["name"]: {arm: f"{sum(side(c, arm))}/{len(side(c, arm))}" for arm in ("with", "without")} for c in result["cases"]}
    print(json.dumps({"ai": ai, "model": model or result["model"], "cases": table, "skill_used": score._rate(*result["skill_used"]),
                      **({"errors": result["errors"]} if result["errors"] else {})}, ensure_ascii=False, indent=1))
    good = [x for c in result["cases"] for x in side(c, "with")]
    return 0 if good and sum(good) / len(good) >= 0.8 and not result["errors"] else 1


def main() -> int:
    paths.utf8_console()
    ap = argparse.ArgumentParser(description="So kết quả có và không có skill trên chính những lỗi bạn đã sửa. Gọi model thật, tính vào hạn mức tài khoản.")
    ap.add_argument("--ai", choices=("claude", "gpt", "gemini"), default="claude",
                    help="AI được chấm: claude (Claude Code), gpt (Codex CLI) hoặc gemini (Gemini CLI); công cụ đó phải đã đăng nhập trên máy này")
    ap.add_argument("--model", default="", help="mặc định: sonnet với claude, model mặc định của công cụ với gpt và gemini")
    ap.add_argument("--runs", type=int, default=2, help="số lần chạy mỗi bài, mỗi bên (mặc định 2)")
    ap.add_argument("--budget", type=float, default=5, help="trần chi phí ước tính, USD, chỉ với claude (mặc định 5)")
    ap.add_argument("--calls", type=int, default=100, help="trần số lượt gọi model, với gpt và gemini (mặc định 100)")
    ap.add_argument("--limit", type=int, default=24, help="số lần sửa mới nhất đưa vào, cho mỗi loại (mặc định 24)")
    ap.add_argument("--new", type=int, default=16, help="số chuỗi đã duyệt bị giấu khỏi bộ nhớ rồi hỏi lại như chuỗi mới (mặc định 16)")
    ap.add_argument("--jobs", type=int, default=4, help="số lượt chạy cùng lúc, 1–8 (mặc định 4)")
    ap.add_argument("--case", default="", help="chỉ chạy bài khớp tên, ví dụ 'menu-*'; không lưu kết quả")
    ap.add_argument("--save-json", default="", help="giữ kết quả thô ở file này (có chuỗi riêng tư)")
    ap.add_argument("--list", action="store_true", help="chỉ in các bài kiểm tra, không gọi model")
    ap.add_argument("--public", action="store_true", help="chạy bộ viết tay trong evals/ trên dữ liệu mẫu, thay cho các lần sửa riêng")
    a = ap.parse_args()
    command, need = {"claude": ("claude", "Claude Code 2.1.269 trở lên"), "gpt": ("codex", "Codex CLI"), "gemini": ("gemini", "Gemini CLI")}[a.ai]
    if not a.list and not shutil.which(command):
        print(f"cần {need} trên máy này (không thấy lệnh `{command}`)", file=sys.stderr)
        return 2
    if a.public and not a.list:
        return (run_public(a.model or "sonnet", a.runs, a.budget, a.jobs, a.case) if a.ai == "claude"
                else run_public_other(a.ai, a.model, a.runs, a.jobs, a.calls, a.case))
    store = core.Store()
    if a.list:
        for c in cases(store, a.limit, a.new):
            print(f"## {c['name']} ({len(c['graders'])} điểm chấm)\n{c['prompt']}\n")
        return 0
    row = (run(store, a.model or "sonnet", a.runs, a.budget, a.limit, a.new, a.jobs, a.case, a.save_json) if a.ai == "claude"
           else run_other(store, a.ai, a.model, a.runs, a.limit, a.new, a.jobs, a.calls, a.case, a.save_json))
    print(json.dumps(row, ensure_ascii=False, indent=1))
    return 1 if "error" in row else 0


if __name__ == "__main__":
    sys.exit(main())
