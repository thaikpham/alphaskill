"""Runs the tests of evals.py in Codex (GPT) and Gemini CLI, which have nothing like `claude plugin eval`.

Every run is one question in an empty folder: once with this skill and a read-only server on the copied data, once with neither. The user's own
settings, plugins and extensions are left out, so an installed copy of this plugin cannot leak into the run "without", and nothing is saved in them.
The answers are graded here with the same patterns; lessons need a judge, which is the same AI in an empty folder."""
from __future__ import annotations

import json
import os
import re
import shutil
import signal
import subprocess
import sys
import threading
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
NAME = "sony-alpha-viet"
COMMAND = {"gpt": "codex", "gemini": "gemini"}
TIMEOUT = 300  # seconds per question
MAY = "[[rule]]\ntoolName = [\"activate_skill\", \"read_file\", \"glob\", \"grep_search\", \"list_directory\"]\ndecision = \"allow\"\npriority = 500\n"


class Failed(Exception):
    """The run gave no answer: not signed in, out of quota, the server did not start, or too slow."""


def server(data: Path) -> dict:
    """How to start this code's server on `data`. Through -c: Gemini CLI refuses to pass PYTHONPATH on."""
    code = f"import sys; sys.path.insert(0, {str(ROOT / 'src')!r}); sys.argv = ['{NAME}']; from sony_alpha_viet.server import main; main()"
    return {"command": sys.executable, "args": ["-c", code], "env": {"SONY_VN_DATA": str(data), "SONY_VN_SYNC": "0"}}


def prepare(tmp: Path, data: Path, tools: list[str]) -> dict[str, Path]:
    """One folder per side, laid out so that both CLIs find the skill in it."""
    arms = {"with": tmp / "with", "without": tmp / "without"}
    for d in arms.values():
        d.mkdir(parents=True)
    shutil.copytree(ROOT / "skills", arms["with"] / ".agents/skills")
    shutil.copy(ROOT / "GEMINI.md", arms["with"])
    (arms["with"] / ".gemini").mkdir()
    (arms["with"] / ".gemini/settings.json").write_text(json.dumps(
        {"mcpServers": {NAME: {**server(data), "includeTools": tools, "trust": True}}}, ensure_ascii=False), encoding="utf-8", newline="\n")
    (tmp / "may.toml").write_text(MAY, encoding="utf-8", newline="\n")
    return arms


def _call(cmd: list[str], prompt: str, cwd: Path, env: dict) -> subprocess.CompletedProcess:
    try:
        p = subprocess.Popen([shutil.which(cmd[0]) or cmd[0], *cmd[1:]], cwd=cwd, env={**os.environ, **env}, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                             stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace", start_new_session=os.name != "nt")
    except OSError as e:
        raise Failed(str(e)) from None
    try:
        out, err = p.communicate(prompt, timeout=TIMEOUT)
    except subprocess.TimeoutExpired:
        raise Failed(f"quá {TIMEOUT} giây không trả lời") from None
    finally:
        if p.poll() is None:  # too slow, or Ctrl+C: both CLIs start children that would go on using the quota
            if os.name == "nt":
                subprocess.run(["taskkill", "/T", "/F", "/PID", str(p.pid)], capture_output=True)
            else:
                os.killpg(p.pid, signal.SIGKILL)
            p.wait()
    return subprocess.CompletedProcess(cmd, p.returncode, out, err)


def _toml(v) -> str:
    if isinstance(v, dict):
        return "{" + ", ".join(f"{json.dumps(k, ensure_ascii=False)} = {_toml(x)}" for k, x in v.items()) + "}"
    return "[" + ", ".join(map(_toml, v)) + "]" if isinstance(v, list) else json.dumps(v, ensure_ascii=False)


def ask_gpt(prompt: str, cwd: Path, model: str, data: Path | None, tools: list[str]) -> dict:
    cmd = ["codex", "exec", "--ignore-user-config", "--ignore-rules", "--skip-git-repo-check", "--ephemeral", "-s", "read-only", "--json"]
    if model:
        cmd += ["-m", model]
    if data:
        cmd += ["-c", f"mcp_servers.{NAME}=" + _toml({**server(data), "enabled_tools": tools, "default_tools_approval_mode": "approve",
                                                     "required": True, "startup_timeout_sec": 60})]
    home = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
    # Codex runs shell commands: keep it away from the real data folder that ~/.config points to, which holds the answers.
    env = {"CODEX_HOME": str(home), "HOME": str(cwd), "USERPROFILE": str(cwd)} if (home / "auth.json").exists() else {}
    r = _call([*cmd, "-"], prompt, cwd, env)
    text, used, problem = "", False, ""
    for line in r.stdout.splitlines():
        try:
            d = json.loads(line)
        except ValueError:
            continue
        item = d.get("item") or {}
        if d.get("type") == "item.completed" and item.get("type") == "agent_message":
            text = item.get("text") or ""  # the last one is the answer
        elif item.get("type") == "mcp_tool_call" and item.get("server") == NAME and item.get("status") == "completed":
            used = True
        elif d.get("type") in ("turn.failed", "error"):
            problem = (d.get("error") or {}).get("message") or d.get("message") or line
    if r.returncode or not text:
        raise Failed(problem or r.stderr.strip()[-600:] or "không có câu trả lời")
    return {"text": text, "used": used, "model": model}


def ask_gemini(prompt: str, cwd: Path, model: str, data: Path | None, tools: list[str]) -> dict:
    cmd = ["gemini", "-e", "none", "-o", "json", "--policy", str(cwd.parent / "may.toml"), "--allowed-mcp-server-names", NAME if data else "none"]
    r = _call([*cmd, *(["-m", model] if model else [])], prompt, cwd, {"GEMINI_CLI_TRUST_WORKSPACE": "true"})
    out = r.stdout if "{" in r.stdout else r.stderr  # errors are printed as JSON on stderr
    try:
        d = json.JSONDecoder().raw_decode(out[out.index("{"):])[0]
    except ValueError:
        d = {}
    if r.returncode or d.get("error") or not d.get("response"):
        raise Failed((d.get("error") or {}).get("message") or r.stderr.strip()[-600:] or "không có câu trả lời")
    if data and "MCP issues detected" in r.stderr:
        raise Failed(f"máy chủ {NAME} không khởi động được trong Gemini CLI")
    stats = d.get("stats") or {}
    named = [m for m, x in (stats.get("models") or {}).items() if "main" in (x.get("roles") or {})]
    calls = (stats.get("tools") or {}).get("byName") or {}
    return {"text": d["response"], "used": any(n.startswith(f"mcp_{NAME}_") and c.get("success") for n, c in calls.items()), "model": model or ", ".join(named)}


ASK = {"gpt": ask_gpt, "gemini": ask_gemini}


def passed(spec: dict, text: str, judge) -> bool:
    if spec["type"] == "llm":
        said = re.findall(r"\b(PASS|FAIL)\b", judge(f"{spec['body']}\n\n--- Câu trả lời cần chấm ---\n{text}\n--- Hết ---\n\nChỉ trả lời một từ: PASS hoặc FAIL."))
        if not said:
            raise Failed("người chấm không trả lời PASS hay FAIL")
        return said[-1] == "PASS"
    nfc = lambda s: unicodedata.normalize("NFC", s)
    found = re.search(nfc(spec["pattern"]), nfc(text), re.I if "i" in spec.get("flags", "") else 0)
    return bool(found) != (spec.get("match") == "not_contains")


def calls_needed(suite: list[dict], runs: int) -> int:
    return sum(2 * runs * (1 + sum(g["type"] == "llm" for g in c["graders"].values())) for c in suite)


def run(ai: str, suite: list[dict], data: Path, tmp: Path, tools: list[str], model: str, runs: int, jobs: int, most: int) -> dict:
    """The same shape as the JSON of `claude plugin eval`, plus {skill_used, model}. Stops before `most` calls, or when most runs fail."""
    arms, ask = prepare(tmp, data, tools), ASK[ai]
    nothing = tmp / "judge"
    nothing.mkdir()
    todo, spent = [], 0
    for n in range(runs):  # one full round of all tests first, so a cut-off run still covers every test
        for c in suite:
            cost = calls_needed([c], 1)
            if spent + cost <= most:
                spent += cost
                todo += [(c, arm) for arm in arms]
    cut = len(todo) < 2 * runs * len(suite)
    results = {c["name"]: {"name": c["name"], "arms": {a: [] for a in arms}} for c in suite}
    lock, ok, bad, used, models, stop = threading.Lock(), 0, [], [0, 0], set(), False

    def one(job) -> None:
        nonlocal ok, stop
        c, arm = job
        if stop:
            return
        try:
            r = ask(c["prompt"], arms[arm], model, data if arm == "with" else None, tools)
            graded = [{"name": n, "passed": passed(g, r["text"], lambda p: ask(p, nothing, model, None, [])["text"])} for n, g in c["graders"].items()]
        except Failed as e:
            with lock:
                bad.append(str(e))
                results[c["name"]]["arms"][arm].append({"error": str(e), "graders": []})
                stop = stop or len(bad) >= 3 and len(bad) > ok
            return
        with lock:
            ok += 1
            models.add(r["model"])
            used[0] += arm == "with" and r["used"]
            used[1] += arm == "with"
            results[c["name"]]["arms"][arm].append({"graders": graded, "text": r["text"]})

    if todo:
        one(todo[0])  # alone first: not being signed in shows here, not in every run at once
        if bad:
            return {"error": bad[0]}
        with ThreadPoolExecutor(max(1, min(jobs, 8))) as pool:
            list(pool.map(one, todo[1:]))
    why = "nhiều lượt hỏng liên tiếp: " + bad[-1] if stop else f"dừng ở {most} lượt gọi" if cut else ""
    return {"cases": list(results.values()), "skill_used": used, "model": ", ".join(sorted(m for m in models if m)), "errors": bad,
            **({"partial": True, "partialReason": why} if why else {})}


def version(ai: str) -> str:
    try:
        r = subprocess.run([shutil.which(COMMAND[ai]) or COMMAND[ai], "--version"], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30)
        return " ".join(re.findall(r"\d+\.\d+\.\d+\S*", r.stdout)[:1])
    except (OSError, subprocess.TimeoutExpired):
        return ""


def read_suite(folder: Path) -> list[dict]:
    """The hand-written tests in evals/. "Which tool was called" is left out: those names are Claude Code's; `skill_used` answers it here."""
    out = []
    for f in sorted(folder.glob("*/prompt.md")):
        graders = {}
        for g in sorted(f.parent.glob("graders/*.md")):
            _, head, body = g.read_text(encoding="utf-8").split("---\n", 2)
            spec = {**yaml.safe_load(head), "body": body.strip()}
            if spec["type"] in ("regex", "llm"):
                graders[g.stem] = spec
        out.append({"name": f.parent.name, "prompt": f.read_text(encoding="utf-8").split("---\n", 2)[2].strip(), "graders": graders, "about": {}})
    return out
