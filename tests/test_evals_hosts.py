"""The tests for GPT and Gemini, run against stand-ins for `codex` and `gemini` that print what the real ones print (codex 0.179, gemini 0.74)."""
import json
import os
import sys
import time

import pytest

from sony_alpha_viet import evals_hosts as eh
from test_lessons import srv  # noqa: F401
from test_score import ev  # noqa: F401

FAKE = '''#!{python}
import json, os, sys, time
args, prompt, here = sys.argv[1:], sys.stdin.read(), {here!r}
with open(here + "/calls", "a") as f:
    f.write(json.dumps({{"args": args, "cwd": os.getcwd(), "home": os.environ.get("HOME"), "codex_home": os.environ.get("CODEX_HOME")}}) + "\\n")
{special}
gpt = os.path.basename(sys.argv[0]) == "codex"
skill = any("mcp_servers" in a for a in args) if gpt else os.path.exists(".gemini/settings.json")
answer = "FAIL" if "Câu cũ" in prompt else "PASS" if "cần chấm" in prompt else "Câu mới." if skill else "Câu cũ."
if "Dịch các chuỗi" in prompt:
    answer = "Zeta Sel. = " + ("Chống zeta" if skill else "Chọn zeta")
if gpt:
    print(json.dumps({{"type": "thread.started"}}))
    if skill:
        print(json.dumps({{"type": "item.completed", "item": {{"type": "mcp_tool_call", "server": "sony-alpha-viet", "tool": "lookup_term", "status": "completed"}}}}))
    print(json.dumps({{"type": "item.completed", "item": {{"type": "agent_message", "text": "Đang tra"}}}}))
    print(json.dumps({{"type": "item.completed", "item": {{"type": "agent_message", "text": answer}}}}))
else:
    tools = {{"mcp_sony-alpha-viet_lookup_term": {{"count": 1, "success": 1}}}} if skill else {{}}
    print(json.dumps({{"response": answer, "stats": {{"models": {{"router": {{"roles": {{"utility_router": 1}}}}, "gemini-x": {{"roles": {{"main": 1}}}}}}, "tools": {{"byName": tools}}}}}}))
'''


@pytest.fixture(params=["gpt", "gemini"])
def ai(request):
    return request.param


@pytest.fixture()
def cli(ai, tmp_path, monkeypatch):
    if os.name == "nt":
        pytest.skip("the stand-ins are scripts")
    monkeypatch.setenv("PATH", f"{tmp_path}{os.pathsep}{os.environ['PATH']}")

    def make(special=""):
        f = tmp_path / eh.COMMAND[ai]
        f.write_text(FAKE.format(python=sys.executable, here=str(tmp_path), special=special), encoding="utf-8")
        f.chmod(0o755)
        return lambda: [json.loads(x) for x in (tmp_path / "calls").read_text(encoding="utf-8").splitlines()]
    return make


@pytest.fixture()
def learned(srv):  # noqa: F811
    srv.record_feedback("Zeta Sel.", "Chọn zeta", "Chống zeta")
    srv.record_lesson("blog", "Máy vô cùng ấn tượng.", "Máy nặng 658 g.", "nêu số liệu", by="user")
    return srv


def test_both_sides_are_graded_and_one_row_is_kept(ai, cli, ev, learned):  # noqa: F811
    calls = cli()
    row = ev.run_other(learned.store, ai, "", 2, 24, 0, 2, 100)
    assert row["mistakes_repeated"]["with"]["percent"] == 0 and row["mistakes_repeated"]["without"] == {"count": 4, "of": 4, "percent": 100}
    assert row["approved_text"]["with"]["percent"] == 100 and row["approved_text"]["without"]["percent"] == 0
    assert row["skill_used"] == {"count": 4, "of": 4, "percent": 100} and row["ai"] == ai and "cost_usd" not in row and "partial" not in row
    assert "gemini-x" == row["model"] if ai == "gemini" else "codex" in row["model"]
    assert json.loads((learned.DATA / "evals.jsonl").read_text(encoding="utf-8"))["id"] == row["id"]
    ran = [c for c in calls() if "--version" not in c["args"]]
    assert len(ran) == 12 and not [c for c in ran if os.path.exists(c["cwd"])]  # 2 tests x 2 sides x 2 runs + 4 for the judge; nothing left behind


def test_the_run_without_gets_nothing_of_ours(ai, cli, ev, learned, tmp_path, monkeypatch):  # noqa: F811
    monkeypatch.setenv("CODEX_HOME", str(tmp_path / "signed-in"))
    (tmp_path / "signed-in").mkdir()
    (tmp_path / "signed-in/auth.json").write_text("{}", encoding="utf-8")
    calls = cli()
    ev.run_other(learned.store, ai, "", 1, 24, 0, 1, 100, case="menu-*")
    a, b = [c for c in calls() if "--version" not in c["args"]]
    sides = {os.path.basename(c["cwd"]): " ".join(c["args"]) for c in (a, b)}
    assert "sony" not in sides["without"].replace("sony-hoi-", "")  # only the name of the temporary folder
    if ai == "gpt":
        assert "required" in sides["with"] and "record_lesson" not in sides["with"] and "lookup_term" in sides["with"]
        assert all("--ignore-user-config" in s and "read-only" in s for s in sides.values())
        assert os.path.realpath(a["home"]) == os.path.realpath(a["cwd"]) and a["codex_home"] == str(tmp_path / "signed-in")  # signed in, yet ~/.config with the real data is out of sight
    else:
        assert all("-e none" in s for s in sides.values())
    assert not (learned.DATA / "evals.jsonl").exists()  # a part of the suite is not a result


def test_not_signed_in_stops_after_one_call(ai, cli, ev, learned):  # noqa: F811
    calls = cli('print(json.dumps({"error": {"message": "Not logged in"}, "type": "turn.failed"})); sys.exit(1)')
    assert ev.run_other(learned.store, ai, "", 2, 24, 0, 4, 100) == {"error": "Not logged in"}
    assert len(calls()) == 1 and not (learned.DATA / "evals.jsonl").exists()


def test_out_of_quota_midway_stops_early_and_says_so(ai, cli, ev, learned):  # noqa: F811
    calls = cli(f'if sum(1 for _ in open(here + "/calls")) > 1: print({json.dumps(json.dumps({"error": {"message": "quota"}, "type": "turn.failed"}))}); sys.exit(1)')
    row = ev.run_other(learned.store, ai, "", 5, 24, 0, 1, 100)
    assert "quota" in row["partial"] and row["runs_failed"] == 3 and len(calls()) <= 5


def test_the_call_limit_holds(ai, cli, ev, learned):  # noqa: F811
    calls = cli()
    row = ev.run_other(learned.store, ai, "", 9, 24, 0, 2, 8)
    assert len([c for c in calls() if "--version" not in c["args"]]) <= 8 and "8 lượt gọi" in row["partial"]
    assert row["mistakes_repeated"]["with"]["of"] == 3  # every test was still asked


def test_a_run_that_is_too_slow_is_killed_with_its_children(ai, cli, tmp_path, monkeypatch):
    cli('import subprocess; subprocess.Popen(["sh", "-c", "sleep 2; echo late > " + here + "/late"]); time.sleep(60)')
    monkeypatch.setattr(eh, "TIMEOUT", 1)
    (tmp_path / "x").mkdir()
    with pytest.raises(eh.Failed, match="quá 1 giây"):
        eh.ASK[ai]("chào", tmp_path / "x", "", None, [])
    time.sleep(2)
    assert not (tmp_path / "late").exists()


def test_a_server_that_did_not_start_is_not_a_result(cli, ai, tmp_path):
    if ai == "gpt":
        pytest.skip("codex itself refuses: required = true")
    cli('print("MCP issues detected. Run /mcp list for status.", file=sys.stderr)')
    (tmp_path / "x").mkdir()
    with pytest.raises(eh.Failed, match="không khởi động"):
        eh.ask_gemini("chào", tmp_path / "x", "", tmp_path, [])


def test_public_suite_reads_without_claude_only_graders():
    suite = {c["name"]: c for c in eh.read_suite(eh.ROOT / "evals")}
    assert "Focus Area" in suite["menu-locked-terms"]["prompt"] and suite["trainer-question"]["graders"]
    assert all(g["type"] in ("regex", "llm") for c in suite.values() for g in c["graders"].values())
    g = suite["menu-locked-terms"]["graders"]
    assert eh.passed(g["shutter-button"], "Shutter Button = Nút chụp", None) and not eh.passed(g["no-shutter-curtain-button"], "nút màn trập", None)
