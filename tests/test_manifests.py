"""Each host starts the same server from its own manifest, and each has a rule that broke it before."""
import json
import re
import posixpath
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NAME = "sony-alpha-viet"


def load(name):
    return json.loads((ROOT / name).read_text(encoding="utf-8"))


def test_codex_starts_the_server_from_the_plugin_folder():
    """Codex does not fill in ${...} in a server's arguments; "cwd": "." is the installed plugin."""
    plugin = load(".codex-plugin/plugin.json")
    server = load(plugin["mcpServers"])["mcpServers"][NAME]
    assert "${" not in json.dumps(server) and server["cwd"] == "." and server["args"] == ["run", "sony-alpha-viet-mcp"]
    assert (ROOT / plugin["skills"] / NAME / "SKILL.md").exists()
    assert "SONY_VN_DATA" in server["env_vars"]  # Codex hands a server no other variables of the user


def test_gemini_extension_folder_is_never_written():
    """Gemini CLI signs every file of an installed extension and skips the extension once one is added: no .venv, no __pycache__ in there."""
    server = load("gemini-extension.json")["mcpServers"][NAME]
    home = "/home/u/.gemini"
    venv = posixpath.normpath(server["env"]["UV_PROJECT_ENVIRONMENT"].replace("${extensionPath}", f"{home}/extensions/{NAME}"))
    assert venv.startswith(home + "/") and not venv.startswith(f"{home}/extensions")
    assert server["env"]["PYTHONDONTWRITEBYTECODE"] == "1"


def test_every_host_has_the_same_plugin():
    assert {load(f)["name"] for f in (".claude-plugin/plugin.json", ".codex-plugin/plugin.json", ".antigravity-plugin/plugin.json", "gemini-extension.json")} == {NAME}


def test_every_tool_says_whether_it_writes():
    """Without the hints Codex refuses even a lookup in `codex exec`, and ChatGPT asks before every call."""
    from sony_alpha_viet import server as srv
    told = {n: srv.hints(n) for n in [*srv.mcp._tool_manager._tools, *srv.WRITE_TOOLS]}
    named = {*srv.READS_FILES, *srv.MAY_REPLACE_FILES, *srv.USES_THE_WEB, *srv.WRITE_TOOLS}
    assert named <= set(re.findall(r"@tool\ndef (\w+)", (ROOT / "src/sony_alpha_viet/server.py").read_text(encoding="utf-8")))  # no stale names
    assert told["lookup_term"].readOnlyHint and told["blog_audit"].readOnlyHint
    assert not told["record_lesson"].readOnlyHint and not told["record_lesson"].destructiveHint and not told["record_lesson"].openWorldHint
    assert told["xls_write"].destructiveHint and told["colorlab_html"].destructiveHint and told["ingest_helpguide"].openWorldHint


def test_first_instruction_line_works_alone():
    """Codex shows GPT only the first 250 characters of these, and only the name of the skill."""
    from sony_alpha_viet import server as srv
    assert "\n" not in srv.FIRST and len(srv.FIRST) <= 247
    assert all(w in srv.FIRST for w in ("Sony Alpha", "blog", "học viên", "skill sony-alpha-viet", 'get_guidelines(section="lessons")', "record_lesson"))


def test_the_image_gets_every_folder_it_copies():
    """.dockerignore leaves everything out except what it names: a COPY it does not name breaks the deploy on push to main."""
    allowed = {l[1:].strip("/") for l in (ROOT / ".dockerignore").read_text(encoding="utf-8").splitlines() if l.startswith("!")}
    copied = {w.strip("./") for l in (ROOT / "Dockerfile").read_text(encoding="utf-8").splitlines()
              if l.startswith("COPY ") and "--from" not in l for w in l.split()[1:-1]}
    assert copied and copied <= allowed
    assert all((ROOT / c).exists() for c in copied)
