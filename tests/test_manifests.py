"""Each host starts the same server from its own manifest, and each has a rule that broke it before."""
import json
import os.path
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
    venv = os.path.normpath(server["env"]["UV_PROJECT_ENVIRONMENT"].replace("${extensionPath}", f"{home}/extensions/{NAME}"))
    assert venv.startswith(home + "/") and not venv.startswith(f"{home}/extensions")
    assert server["env"]["PYTHONDONTWRITEBYTECODE"] == "1"


def test_every_host_has_the_same_plugin():
    assert {load(f)["name"] for f in (".claude-plugin/plugin.json", ".codex-plugin/plugin.json", "gemini-extension.json")} == {NAME}
