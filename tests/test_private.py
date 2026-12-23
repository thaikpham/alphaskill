"""The login server for the ChatGPT, Gemini and Claude apps: a real server process, and the MCP SDK's own client signing in as those apps do."""
import asyncio
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import httpx
import pytest

from sony_alpha_viet import paths
from sony_alpha_viet.private import LOCAL_ONLY, Login

ROOT = Path(__file__).resolve().parents[1]
KEY = "k" * 30
BACK = "https://chatgpt.com/connector/oauth/abc"


@pytest.fixture(scope="module")
def site(tmp_path_factory):
    data = tmp_path_factory.mktemp("private") / "data"
    shutil.copytree(paths.SAMPLE, data)
    (data / "LEARNING_LOG.md").write_text("# Log\n", encoding="utf-8")
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    url = f"http://127.0.0.1:{port}"
    p = subprocess.Popen([sys.executable, "-m", "sony_alpha_viet.server", "--login", url, "--port", str(port)], cwd=ROOT,
                         env={**os.environ, "SONY_VN_DATA": str(data), "SONY_VN_SYNC": "0", "SONY_VN_LOGIN_KEY": KEY, "PYTHONPATH": str(ROOT / "src")})
    for _ in range(100):
        try:
            httpx.get(url + "/login", trust_env=False)
            break
        except httpx.TransportError:
            time.sleep(0.1)
    yield url, data
    p.terminate()
    p.wait()


def web(url):
    return httpx.Client(base_url=url, trust_env=False)


def register(c, *uris, **more):
    return c.post("/register", json={"redirect_uris": list(uris), "client_name": "<b>ChatGPT</b>", "token_endpoint_auth_method": "none", **more})


def ask(c, client_id, **more):
    r = c.get("/authorize", params={"client_id": client_id, "redirect_uri": BACK, "response_type": "code", "state": "s1", "code_challenge_method": "S256",
                                    "code_challenge": "E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM", **more})
    return parse_qs(urlsplit(r.headers["location"]).query)


def test_an_app_signs_in_learns_and_refreshes(site):
    """Discovery, registration, PKCE, login page, tokens: all through the SDK client, only the browser is played by this test."""
    from mcp import ClientSession
    from mcp.client.auth import OAuthClientProvider
    from mcp.client.streamable_http import streamable_http_client
    from mcp.shared.auth import OAuthClientMetadata
    url, data = site
    came_back, kept = {}, {}

    class Keep:
        async def get_tokens(self): return kept.get("tokens")
        async def set_tokens(self, t): kept["tokens"] = t
        async def get_client_info(self): return kept.get("client")
        async def set_client_info(self, c): kept["client"] = c

    async def browser(address):
        async with httpx.AsyncClient(trust_env=False) as b:
            page = await b.get(address, follow_redirects=True)
            assert "&lt;b&gt;ChatGPT" in page.text and "<b>ChatGPT</b>" not in page.text and "chatgpt.com" in page.text
            token = re.search(r'name=ask value="([^"]+)"', page.text)[1]
            assert (await b.post(url + "/login", data={"ask": token, "key": "sai"})).status_code == 401
            done = await b.post(url + "/login", data={"ask": token, "key": KEY})
            came_back.update({k: v[0] for k, v in parse_qs(urlsplit(done.headers["location"]).query).items()})
            assert done.headers["location"].startswith(BACK + "?")

    async def callback():
        return came_back["code"], came_back["state"]

    async def talk():
        auth = OAuthClientProvider(url + "/mcp", OAuthClientMetadata(redirect_uris=[BACK], client_name="<b>ChatGPT</b>"), Keep(), browser, callback)
        async with httpx.AsyncClient(auth=auth, trust_env=False, timeout=30) as http, streamable_http_client(url + "/mcp", http_client=http) as (r, w, *_):
            async with ClientSession(r, w) as s:
                hello = await s.initialize()
                tools = {t.name: t for t in (await s.list_tools()).tools}
                saved = await s.call_tool("record_lesson", {"mode": "blog", "before": "Ảnh rất đẹp", "after": "Ảnh rõ từng sợi tóc", "by": "user"})
                lessons = await s.call_tool("get_guidelines", {"section": "lessons"})
                stolen = await s.call_tool("colorlab_article", {"source": "/etc/hostname"})
                return hello, tools, saved, lessons, stolen
    hello, tools, saved, lessons, stolen = asyncio.run(talk())
    assert not set(tools) & set(LOCAL_ONLY) and {"record_lesson", "record_feedback", "learn", "commit_memory"} <= set(tools)
    assert "record_lesson" in hello.instructions and "đọc skill" not in hello.instructions
    assert not saved.isError and "Ảnh rõ từng sợi tóc" in (data / "lessons.jsonl").read_text(encoding="utf-8") and "sợi tóc" in lessons.content[0].text
    assert json.loads(stolen.content[0].text)["article"]["title"] == ""  # treated as text, not opened
    t, c = kept["tokens"], kept["client"]
    with web(url) as w:
        who = {"client_id": c.client_id, **({"client_secret": c.client_secret} if c.client_secret else {})}
        again = w.post("/token", data={"grant_type": "authorization_code", "code": came_back["code"], "redirect_uri": BACK, "code_verifier": "x" * 43, **who})
        assert again.status_code == 400 and "access_token" not in again.text
        r = w.post("/token", data={"grant_type": "refresh_token", "refresh_token": t.refresh_token, **who})
        assert r.status_code == 200 and r.json()["access_token"] != t.access_token
        assert w.post("/token", data={"grant_type": "refresh_token", "refresh_token": t.access_token, **who}).status_code == 400


def test_nothing_is_open_without_a_token(site):
    url, _ = site
    call = {"jsonrpc": "2.0", "id": 1, "method": "tools/list"}
    head = {"accept": "application/json, text/event-stream"}
    with web(url) as c:
        r = c.post("/mcp", json=call, headers=head)
        assert r.status_code == 401 and "resource_metadata" in r.headers["www-authenticate"]
        for bad in ("x", "a.b", KEY, Login(url, "another key").sign("access", client="x"), Login(url, KEY).sign("refresh", client="x"),
                    Login(url, KEY).sign("access", client="x", exp=int(time.time()) - 5)):
            assert c.post("/mcp", json=call, headers={**head, "authorization": f"Bearer {bad}"}).status_code == 401, bad
        for path in ("/v1", "/v1/data_info", "/v1/get_guidelines", "/"):
            assert c.get(path).status_code == 404, path
        assert c.post("/v1/record_lesson", json={}).status_code == 404
        good = Login(url, KEY).sign("access", client="x")
        assert c.post("/mcp", json=call, headers={**head, "authorization": f"Bearer {good}"}).status_code == 200
        assert c.post("/mcp", json=call, headers={**head, "authorization": f"Bearer {good}", "host": "evil.example"}).status_code == 421


def test_only_known_apps_can_be_signed_in(site):
    """Someone else's page must not be able to send the user here and get the code."""
    url, _ = site
    with web(url) as c:
        for uri in ("https://evil.example/cb", "https://chatgpt.com.evil.example/cb", "http://chatgpt.com/cb", "https://chatgpt.com@evil.example/cb"):
            assert register(c, uri).status_code == 400, uri
        assert register(c, BACK, "https://evil.example/cb").status_code == 400
        assert register(c, "http://127.0.0.1:7777/cb").status_code == 201 and register(c, "https://oauth-redirect.googleusercontent.com/r/x").status_code == 201
        me = register(c, BACK).json()["client_id"]
        assert "ask" in ask(c, me)
        assert ask(c, me, resource="https://other.example/mcp")["error"] == ["invalid_request"]
        other = c.get("/authorize", params={"client_id": me, "redirect_uri": "https://chatgpt.com/other", "response_type": "code", "code_challenge": "x" * 43})
        assert other.status_code == 400 and "location" not in other.headers
        assert c.get("/authorize", params={"client_id": me[:-2] + "xx", "redirect_uri": BACK, "response_type": "code"}).status_code == 400


def test_login_page_cannot_be_framed_or_replayed(site):
    url, _ = site
    with web(url) as c:
        t = ask(c, register(c, BACK).json()["client_id"])["ask"][0]
        page = c.get("/login", params={"ask": t})
        policy = page.headers["content-security-policy"]
        assert "frame-ancestors 'none'" in policy and "form-action 'self' https://chatgpt.com" in policy and page.headers["x-frame-options"] == "DENY"
        assert KEY not in page.text and page.headers["cache-control"] == "no-store"
        assert c.get("/login").status_code == 400 and c.post("/login", data={"ask": "x.y", "key": KEY}).status_code == 400
        old = Login(url, KEY).sign("login", client="x", uri=BACK, given=True, challenge="x", state="s", exp=int(time.time()) - 1)
        assert c.post("/login", data={"ask": old, "key": KEY}).status_code == 400


def test_key_is_made_once_and_only_the_user_can_read_it(tmp_path, monkeypatch):
    from sony_alpha_viet import private
    monkeypatch.setattr(private, "KEY_FILE", tmp_path / "a/login.key")
    monkeypatch.delenv("SONY_VN_LOGIN_KEY", raising=False)
    key, new = private.load_key()
    assert new and len(key) == 24 and private.load_key() == (key, False)
    assert os.name == "nt" or (tmp_path / "a/login.key").stat().st_mode & 0o777 == 0o600
    monkeypatch.setenv("SONY_VN_LOGIN_KEY", "ngắn")
    with pytest.raises(SystemExit):
        private.load_key()


@pytest.mark.parametrize("url", ["http://kho.example.com", "https://kho.example.com/x", "kho.example.com", "https://kho.example.com?x=1"])
def test_the_address_must_be_https_and_bare(url):
    from sony_alpha_viet import private
    with pytest.raises(SystemExit):
        private.build_app(url, KEY)


def test_what_was_learned_is_pushed_without_being_asked(tmp_path):
    """The apps have no end-of-session signal."""
    import threading
    from sony_alpha_viet import sync
    git = lambda *a, cwd=None: subprocess.run(["git", *a], cwd=cwd, check=True, capture_output=True, text=True, encoding="utf-8").stdout
    git("init", "-q", "--bare", "-b", "main", str(tmp_path / "far.git"))
    git("clone", "-q", str(tmp_path / "far.git"), str(tmp_path / "data"))
    data = tmp_path / "data"
    (data / "lessons.jsonl").write_text('{"id": "1", "after": "a"}\n', encoding="utf-8")
    who = ("-c", "user.name=t", "-c", "user.email=t@example.com")
    git("add", "-A", cwd=data), git(*who, "commit", "-qm", "x", cwd=data), git("push", "-q", "origin", "HEAD:main", cwd=data)
    git("branch", "-u", "origin/main", cwd=data)
    (data / "lessons.jsonl").write_text('{"id": "1", "after": "a"}\n{"id": "2", "after": "b"}\n', encoding="utf-8")
    assert sync.target(data).get("why") is None
    sync.keep_in_step(data, threading.RLock(), every=0.1)
    for _ in range(100):
        if '"2"' in git("show", "main:lessons.jsonl", cwd=tmp_path / "far.git"):
            return
        time.sleep(0.1)
    pytest.fail("not pushed")


@pytest.mark.parametrize("name", ["../SKILL.md", "../../../pyproject.toml", "/etc/hostname", "..", "."])
def test_resources_stay_in_their_folder(name):
    from sony_alpha_viet import server
    assert server.reference_resource(name) == "" == server.template_resource(name) and server.reference_resource("glossary-vi.md")
