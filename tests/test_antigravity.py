"""Antigravity (agy): the package follows https://antigravity.google/docs/build-plugins, the hook payloads https://antigravity.google/docs/hooks."""
import json
import os
import re
import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
NAME = "sony-alpha-viet"
FIX = "Sai rồi, từ nay đừng dùng 'siêu phẩm'"
SERVER = f"{NAME}_{NAME}"  # <plugin>_<server>


def load(name):
    return json.loads((ROOT / name).read_text(encoding="utf-8"))


def test_manifest_has_only_fields_antigravity_knows():
    m = load(".antigravity-plugin/plugin.json")
    assert set(m) <= {"$schema", "name", "displayName", "description", "version", "disabled", "logo", "suggestedPrompts", "skills", "author", "homepage",
                      "repository", "license", "keywords", "extensions"}  # the schema allows no others
    assert m["name"] == NAME and len(m["suggestedPrompts"]) <= 3 and set(m["author"]) <= {"name", "email", "url"}
    head = (ROOT / "skills" / NAME / "SKILL.md").read_text(encoding="utf-8").split("---")[1]
    assert re.search(r"(?m)^name: (.+)$", head)[1] == NAME and len(re.search(r"(?m)^description: (.+)$", head)[1]) <= 1024


def test_server_writes_nothing_into_the_plugin_folder():
    """That folder is read-only and replaced by every update; PLUGIN_DATA stays."""
    s = load("mcp_config.json")["mcpServers"][NAME]
    assert s["args"][:3] == ["run", "--directory", "${PLUGIN_ROOT}"] and "--push" in s["args"]  # no session end hook there: the server pushes
    assert s["env"] == {"UV_PROJECT_ENVIRONMENT": "${PLUGIN_DATA}/venv", "PYTHONDONTWRITEBYTECODE": "1"}


def hook(home, event, conversation="ec33ebf9-0cba", env=(), **payload):
    """Run what hooks.json declares for `event`, as Antigravity does: through sh, in the plugin folder, JSON in and always a JSON object out."""
    declared = load("hooks.json")[NAME][event][0]
    if event == "PostToolUse":
        assert re.fullmatch(declared["matcher"], payload["toolCall"]["name"])
        declared = declared["hooks"][0]
    ev = {"hookEventName": event, "conversationId": conversation, "workspacePaths": ["/w"], "transcriptPath": "~/.gemini/antigravity/x.jsonl",
          "modelName": "m", "cwd": "/w", **payload}
    r = subprocess.run(declared["command"], shell=True, cwd=ROOT, input=json.dumps(ev), capture_output=True, text=True, encoding="utf-8",
                       env={**os.environ, "HOME": str(home), "USERPROFILE": str(home), "UV_PYTHON": sys.executable, **dict(env)})
    assert r.returncode == 0 and not r.stderr
    return json.loads(r.stdout)


def used(home, tool, server=SERVER, error="", **more):
    call = {"id": "t", "name": "call_mcp_tool", "args": {"ServerName": server, "ToolName": tool, "Arguments": {}}}
    assert hook(home, "PostToolUse", toolCall=call, stepIdx=1, result="…", error=error, **more) == {}


def stop(home, text, **more):
    out = hook(home, "Stop", **{"executionNum": 0, "terminationReason": "NO_TOOL_CALL", "error": "", "fullyIdle": True, "continuationActive": False,
                                "lastUserInput": text, **more})
    assert out == {} or out["decision"] == "continue"
    return out.get("reason", "")


def test_a_correction_is_raised_once(tmp_path):
    used(tmp_path, "blog_audit")
    assert stop(tmp_path, "Viết bài về A7 IV") == ""
    assert "record_lesson" in stop(tmp_path, FIX)
    assert stop(tmp_path, FIX, continuationActive=True) == "" and stop(tmp_path, FIX) == ""  # its own continuation, then a turn nobody typed
    assert "record_lesson" in stop(tmp_path, "Vẫn chưa đúng, sửa lại câu đầu")


def test_nothing_to_raise(tmp_path):
    assert stop(tmp_path, FIX) == ""  # our tools were not used
    used(tmp_path, "query", server="other")
    assert stop(tmp_path, FIX) == ""
    used(tmp_path, "record_lesson")
    assert stop(tmp_path, FIX) == ""  # recorded in this turn
    assert stop(tmp_path, "Viết tiếp phần FAQ") == ""
    for more in ({"terminationReason": "USER_CANCELED"}, {"terminationReason": "MAX_INVOCATIONS"}, {"fullyIdle": False}, {"rootConversationId": "main"}):
        assert stop(tmp_path, FIX, **more) == "", more
    assert stop(tmp_path, FIX, env={"SONY_VN_REMIND": "0"}) == "" and stop(tmp_path, FIX, conversation="another") == ""
    assert "record_lesson" in stop(tmp_path, FIX)  # none of the above used it up


def test_a_record_that_failed_or_belongs_to_an_earlier_turn_does_not_count(tmp_path):
    used(tmp_path, "record_lesson")
    stop(tmp_path, "ghi nhé")
    used(tmp_path, "record_lesson", error="thiếu mode")
    assert "record_lesson" in stop(tmp_path, FIX)


def test_tools_loaded_up_front_count_too(tmp_path):
    hook(tmp_path, "PostToolUse", toolCall={"id": "t", "name": f"mcp_{SERVER}_lookup_term", "args": {"text": "Focus Area"}}, stepIdx=1, result="", error="")
    assert "record_lesson" in stop(tmp_path, FIX)


@pytest.mark.parametrize("ev", ["", "[]", '{"hookEventName": "Stop"}', '{"hookEventName": "PostToolUse", "conversationId": "../../x", "toolCall": {}}'])
def test_unknown_input_is_answered_with_an_empty_object(tmp_path, ev):
    r = subprocess.run([sys.executable, "hooks/stop.py", "antigravity"], cwd=ROOT, input=ev, capture_output=True, text=True, encoding="utf-8",
                       env={**os.environ, "HOME": str(tmp_path), "USERPROFILE": str(tmp_path)})
    assert (r.returncode, r.stdout.strip(), r.stderr) == (0, "{}", "") and not list(tmp_path.iterdir())


@pytest.fixture
def data(tmp_path):
    git = lambda *a: subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *a], cwd=tmp_path, check=True, capture_output=True)
    git("init", "-q", "--bare", "-b", "main", "far.git"), git("clone", "-q", "far.git", "data"), (tmp_path / "data/rules.md").write_text("x\n", encoding="utf-8")
    git("-C", "data", "add", "-A"), git("-C", "data", "commit", "-qm", "x"), git("-C", "data", "push", "-qu", "origin", "HEAD:main")
    return tmp_path / "data"


@pytest.mark.parametrize("how", ["closed", pytest.param("SIGTERM", marks=pytest.mark.skipif(os.name == "nt", reason="no SIGTERM handler there"))])
def test_the_last_lesson_is_pushed_when_the_server_is_stopped(data, how):
    p = subprocess.Popen([sys.executable, "-m", "sony_alpha_viet.server", "--push"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                         text=True, encoding="utf-8", env={**os.environ, "SONY_VN_DATA": str(data), "SONY_VN_SYNC": "1"})

    def ask(i, method, **params):
        p.stdin.write(json.dumps({"jsonrpc": "2.0", "id": i, "method": method, "params": params}) + "\n"), p.stdin.flush()
        while (got := json.loads(p.stdout.readline())).get("id") != i:
            pass
        return got["result"]
    ask(1, "initialize", protocolVersion="2025-06-18", capabilities={}, clientInfo={"name": "t", "version": "0"})
    p.stdin.write('{"jsonrpc": "2.0", "method": "notifications/initialized"}\n')
    lesson = {"mode": "blog", "before": "siêu phẩm A7 IV", "after": "A7 IV", "why": "không dùng từ quảng cáo", "by": "user"}
    assert not ask(2, "tools/call", name="record_lesson", arguments=lesson).get("isError")
    p.stdin.close() if how == "closed" else p.send_signal(signal.SIGTERM)
    p.wait(10)
    for _ in range(100):
        r = subprocess.run(["git", "show", "main:lessons.jsonl"], cwd=data.parent / "far.git", capture_output=True, text=True, encoding="utf-8")
        if "siêu phẩm A7 IV" in r.stdout:
            return
        time.sleep(0.1)
    pytest.fail("not pushed")


def test_tools_do_not_wait_for_a_network_that_is_down(data):
    import threading

    from sony_alpha_viet import sync
    subprocess.run(["git", "remote", "set-url", "origin", str(data.parent / "gone.git")], cwd=data, check=True)
    (data / "rules.md").write_text("y\n", encoding="utf-8")
    held = []

    class Lock:
        real = threading.RLock()
        def __enter__(self): self.real.acquire(), held.append(1)
        def __exit__(self, *_): self.real.release()
    done = sync.save_and_push(data, Lock())
    assert not done["ok"] and len(held) == 1  # for the commit only
    assert sync.status(data)["not_pushed"] == 1  # kept, sent on a later round
