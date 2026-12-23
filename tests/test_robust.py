"""What many users at once do to it: several sessions on one memory, damaged files, and hostile or careless text on the public API."""
import json
import os
import subprocess
import sys
import time

import pytest

from sony_alpha_viet import merge, server
from sony_alpha_viet.blog import blog_audit, colorlab, style_lint

SAVE = """
import sys
from sony_alpha_viet import server as s
for i in range(int(sys.argv[2])):
    s.remember_translation(f"Item {sys.argv[1]} number {i} text", f"Mục {sys.argv[1]} số {i} chữ")
    s.lookup_term("Focus Area")  # a reading tool must not make us blind to what the others saved meanwhile
"""


def session(data, code, *args, **env):
    return subprocess.Popen([sys.executable, "-c", code, *args], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8",
                            env={**os.environ, "SONY_VN_DATA": str(data), "PYTHONUTF8": "1", **env})


def ask(data, code):
    p = session(data, "from sony_alpha_viet import server as s, core\n" + code)
    out, err = p.communicate(timeout=60)
    assert p.returncode == 0, err
    return out.strip(), err


def rows(path):
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()]


# ---------------- several sessions ----------------
def test_sessions_side_by_side_lose_nothing(tmp_path):
    data = tmp_path / "data"
    ps = [session(data, SAVE, name, "25") for name in "abc"]
    for p in ps:
        _, err = p.communicate(timeout=120)
        assert p.returncode == 0, err
    assert len({r["en"] for r in rows(data / "tm.jsonl")}) == 75
    assert not list(data.glob("*.tmp")) and not list(data.glob("*.lock"))  # the lock sits in .git, so it is never committed


def test_pull_in_one_session_while_another_saves(tmp_path, monkeypatch):
    git = lambda cwd, *a: subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=cwd, check=True, capture_output=True)
    git(tmp_path, "init", "-q", "--bare", "-b", "main", "remote.git")
    git(tmp_path, "clone", "-q", "remote.git", "here")
    here, there = tmp_path / "here", tmp_path / "there"
    git(here, "checkout", "-q", "-B", "main")
    (here / "overlay.json").write_text("{}", encoding="utf-8")
    (here / "tm.jsonl").write_text('{"id": "u0", "en": "x", "vi": "y"}\n', encoding="utf-8")
    git(here, "add", "-A"), git(here, "commit", "-qm", "1"), git(here, "push", "-q", "origin", "main"), git(tmp_path, "clone", "-q", "remote.git", "there")
    sync_it = "import pathlib, sys\nfrom sony_alpha_viet import sync\nfor _ in range(6):\n    r = sync.push(pathlib.Path(sys.argv[1]))\n    assert r['ok'], r"
    env = {"SONY_VN_SYNC": "1", "XDG_CONFIG_HOME": str(tmp_path)}
    ps = [session(here, SAVE, "a", "30", **env), session(there, SAVE, "b", "30", **env), session(here, sync_it, str(here), **env), session(there, sync_it, str(there), **env)]
    for p in ps:
        _, err = p.communicate(timeout=120)
        assert p.returncode == 0, err
    for d in (here, there, here):  # the last word of each side
        p = session(d, "import pathlib, sys\nfrom sony_alpha_viet import sync\nr = sync.end(pathlib.Path(sys.argv[1]))\nassert r['ok'], r\nsync.pull(pathlib.Path(sys.argv[1]))", str(d), **env)
        assert p.wait(60) == 0, p.stderr.read()
    assert len({r["en"] for r in rows(here / "tm.jsonl")}) == 61


# ---------------- damaged data ----------------
GOOD = '{"id": "u1", "en": "Focus Area X", "vi": "Vùng lấy nét X", "status": "user-approved"}\n'


@pytest.mark.parametrize("damage, kept", [
    (GOOD + '{"id": "u2", "en": "Cut of', {"Focus Area X"}),
    ("\x00\x00\x00\n" + GOOD, {"Focus Area X"}),
    (GOOD + '{"id": "u3", "note": "no text"}\n[1]\n', {"Focus Area X"}),
    ("<<<<<<< HEAD\n" + GOOD + "=======\n" + GOOD + GOOD.replace("u1", "u2").replace("Area X", "Area Y") + ">>>>>>> origin/main\n", {"Focus Area X", "Focus Area Y"}),
])
def test_damaged_memory_is_mended_and_kept(tmp_path, damage, kept):
    (tmp_path / "overlay.json").write_text("{}", encoding="utf-8")
    (tmp_path / "tm.jsonl").write_text(damage, encoding="utf-8")
    out, err = ask(tmp_path, "assert s.lookup_term('Focus Area'); s.remember_translation('New', 'Mới'); print(s.get_guidelines('lessons')); print(s.data_info()['repaired'])")
    assert "Báo ngay cho người dùng" in out and "tm.jsonl" in err
    assert {r["en"] for r in rows(tmp_path / "tm.jsonl")} == kept | {"New"} and len(rows(tmp_path / "tm.jsonl")) == len(kept) + 1
    assert [p.read_text(encoding="utf-8") for p in tmp_path.glob("tm.jsonl.broken-*")] == [damage]
    out, _ = ask(tmp_path, "print(s.data_info().get('repaired'))")
    assert out == "None"  # mended for good


def test_damaged_json_comes_back_from_git(tmp_path):
    def git(*a):
        return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=tmp_path, capture_output=True, text=True, encoding="utf-8")
    term = lambda en, vi: json.dumps([{"en": en, "vi": vi, "locked": True, "source": "user"}], ensure_ascii=False, indent=1)
    (tmp_path / "overlay.json").write_text("{}", encoding="utf-8")
    f = tmp_path / "glossary.json"
    git("init", "-q", "-b", "main")
    f.write_text(term("Qwerty", "bàn phím"), encoding="utf-8")
    git("add", "-A"), git("commit", "-qm", "1")
    f.write_text(term("Qwerty", "bàn phím")[:-9], encoding="utf-8")
    assert "bàn phím" in ask(tmp_path, "print(s.lookup_term('Qwerty'))")[0]
    assert json.loads(f.read_text(encoding="utf-8"))[0]["vi"] == "bàn phím" and list(tmp_path.glob("glossary.json.broken-*"))
    # a merge the user began by hand: both sides, not only ours
    git("checkout", "-qb", "other"), f.write_text(term("Theirs", "của họ"), encoding="utf-8"), git("commit", "-qam", "2")
    git("checkout", "-q", "main"), f.write_text(term("Ours", "của mình"), encoding="utf-8"), git("commit", "-qam", "3")
    assert git("merge", "other").returncode and "<<<<<<<" in f.read_text(encoding="utf-8")
    ask(tmp_path, "pass")
    assert {g["en"] for g in json.loads(f.read_text(encoding="utf-8"))} == {"Ours", "Theirs"}


def test_damaged_json_without_a_saved_version_starts_empty(tmp_path):
    (tmp_path / "overlay.json").write_text("{}", encoding="utf-8")
    (tmp_path / "rules.json").write_text('{"substitutions": [', encoding="utf-8")
    assert "Vùng" in ask(tmp_path, "print(s.check_translation('Focus Area', 'Vùng lấy nét')['text'])")[0]


def test_byte_order_mark_is_not_damage(tmp_path):
    (tmp_path / "overlay.json").write_text("{}", encoding="utf-8")
    (tmp_path / "tm.jsonl").write_text(GOOD, encoding="utf-8-sig")
    assert ask(tmp_path, "print(len(s.store.tm), core.REPAIRED)")[0] == "1 []"


def test_an_empty_folder_gets_the_plugin_terms(tmp_path):
    """The clone of a new private repo: there, but with nothing of ours in it."""
    (tmp_path / "README.md").write_text("# data\n", encoding="utf-8")
    assert "vùng lấy nét" in ask(tmp_path, "print(s.lookup_term('Focus Area'))")[0]
    assert (tmp_path / "overlay.json").exists()


def test_a_full_data_set_stays_one(tmp_path):
    (tmp_path / "glossary.json").write_text('[{"en": "Zoom", "vi": "Zoom"}]', encoding="utf-8")
    assert ask(tmp_path, "print(len(s.store.glossary))")[0] == "1" and not (tmp_path / "overlay.json").exists()


# ---------------- text that used to hang ----------------
@pytest.mark.parametrize("line", ["#SonyAlpha #A7IV", "- ", "1. ", "![ảnh thiếu ngoặc", "#"])
def test_colorlab_goes_on_after_a_line_that_only_looks_like_a_block(line):
    got = colorlab.md_to_article(f"# Tiêu đề\n\nĐoạn một.\n{line}\nĐoạn hai.\n{line}")["article"]["blocks"]
    assert "Đoạn một." in str(got) and "Đoạn hai." in str(got)


def test_links_images_and_tables_read_as_before():
    from sony_alpha_viet.blog._doc import as_article, links
    md = ('Xem [bài A7 IV](https://www.sony.com.vn/a "Trang Sony"), [đường dẫn](/blog/x), ![ảnh](https://x.vn/a.jpg) và https://dpreview.com/r.\n'
          '[Wiki](https://vi.wikipedia.org/wiki/A_(b)) [ghi chú [1]](https://a.vn/b) <!-- [ẩn](https://an.vn) -->\n')
    assert {"https://www.sony.com.vn/a", "/blog/x", "https://vi.wikipedia.org/wiki/A_(b", "https://dpreview.com/r"} <= {x["url"] for x in links(md)}
    assert not any(x["url"] in ("https://an.vn", "https://x.vn/a.jpg") for x in links(md))
    two = "| a | b |\n|---|---|\n| 1 | 2 |\n| 3 | 4 |\n\n| c | d |\n|---|---|\n| 5 | 6 |\n"
    assert [(t["line"], t["rows"]) for t in as_article(two).tables()] == [(1, 2), (6, 1)]


def test_style_lint_still_leaves_code_links_and_tables_alone():
    rx = lambda t: [i["line"] for i in style_lint(t)["issues"] if i["type"] == "long_dash" or "—" in str(i.get("match"))]
    assert rx("Một câu — hai.\n\n| a — b | c |\n`x — y`\n\nBa — bốn.") == [1, 6]


# ---------------- the public API ----------------
NASTY = ["[", "[](", "![", "<!--", "<script>", "\n", "1", "canon hơn sony, ", "không phải ", "|--|--|\n", "```\n", "${"]


@pytest.mark.parametrize("bad", NASTY)
def test_nasty_text_is_answered_soon(client, bad):
    """Each of these took minutes, or never came back. The limit is loose for slow CI machines."""
    text = (bad * 60_000)[:59_990]
    text = "\n".join(text.split("\n")[:server.MOST_LINES]) + " x"
    t = time.monotonic()
    for tool, arg in (("blog_audit", "markdown"), ("colorlab_article", "source"), ("count_words", "text")):
        assert client.post(f"/v1/{tool}", json={arg: text}).status_code == 200
    assert time.monotonic() - t < 25


def test_sizes_are_limited_only_in_public(client):
    post = lambda tool, **a: client.post(f"/v1/{tool}", json=a)
    assert post("prepare_batch", items=[{"en": f"Focus Area {i}"} for i in range(100)]).status_code == 200
    for r in (post("prepare_batch", items=[{"en": "x"}] * 101), post("lookup_term", text="a " * 2000), post("check_translation", en="a" * 2001, vi="b"),
              post("blog_audit", markdown="a" * 60_001), post("blog_audit", markdown="a\n" * 3001)):
        assert r.status_code == 400 and "tối đa" in r.json()["error"]
    assert client.post("/v1/count_words", content=b"x" * 400_001).status_code == 413
    assert client.post("/v1/count_words", content=(b"x" * 100_000 for _ in range(5))).status_code in (400, 413)  # no Content-Length
    blog_audit("a " * 40_000)  # the engine itself has no limit


SERVE = """
import re, sys, threading, time, urllib.request
from sony_alpha_viet import api
async def app(scope, receive, send):
    if scope["type"] == "lifespan":
        await receive(); await send({"type": "lifespan.startup.complete"}); await receive(); await send({"type": "lifespan.shutdown.complete"}); return
    re.match(r"(a+)+$", "a" * 60 + "b")
port = int(sys.argv[1])
def ask():
    time.sleep(2.5)  # longer than the limit: an idle server stays up
    print("alive", flush=True)
    try: urllib.request.urlopen(f"http://127.0.0.1:{port}/")
    except Exception: pass
threading.Thread(target=ask, daemon=True).start()
api.run(app, "127.0.0.1", port, watch=True, limit=1.5)
"""


def test_a_call_that_never_ends_ends_the_process(tmp_path):
    import socket
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    p = session(tmp_path, SERVE, str(port), NO_PROXY="*", no_proxy="*")
    out, err = p.communicate(timeout=30)
    assert "alive" in out and p.returncode == 1 and "Timeout" in err


def test_merge_module_knows_every_data_file():
    from sony_alpha_viet import core
    assert set(core.FIELDS) <= set(merge.MERGED)


def test_ctrl_c_ends_the_server_quietly(tmp_path):
    if os.name == "nt":
        pytest.skip("no SIGINT between processes")
    code = "import signal, os, threading\nfrom sony_alpha_viet import api\n" \
        "signal.signal(signal.SIGINT, signal.default_int_handler)\nthreading.Timer(1, os.kill, (os.getpid(), signal.SIGINT)).start()\n" \
        "async def app(scope, receive, send):\n    await receive(); await send({'type': 'lifespan.startup.complete'}); await receive(); await send({'type': 'lifespan.shutdown.complete'})\n" \
        "api.run(app, '127.0.0.1', 0, watch=True)\nprint('done')"
    p = session(tmp_path, code)
    out, err = p.communicate(timeout=30)
    assert out.strip() == "done" and p.returncode == 0 and "Traceback" not in err


def test_an_edited_note_is_read_again(tmp_path):
    from sony_alpha_viet import knowledge
    f = tmp_path / "knowledge" / "A.md"
    f.parent.mkdir()
    f.write_text("---\ntitle: A\naliases: [x]\n---\n\nMột.\n", encoding="utf-8")
    first = knowledge.load(tmp_path)
    first[0]["props"]["aliases"].append("y")  # a caller's change stays with the caller
    assert knowledge.load(tmp_path)[0]["props"]["aliases"] == ["x"]
    f.write_text("---\ntitle: A\n---\n\nHai ba.\n", encoding="utf-8")
    assert "Hai ba." in knowledge.load(tmp_path)[0]["body"]
