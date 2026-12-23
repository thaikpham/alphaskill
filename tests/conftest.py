import json
import os
import shutil
import pytest


@pytest.fixture(autouse=True)
def neutral(monkeypatch):
    """The same voice on every machine, whatever its config.json says. Tests of the Sony brand voice use the fixture below."""
    monkeypatch.setenv("SONY_VN_VOICE", "neutral")


@pytest.fixture()
def sony_voice(neutral, monkeypatch):
    monkeypatch.setenv("SONY_VN_VOICE", "sony")


@pytest.fixture(scope="module")
def client():
    """The public API as strangers see it. make_public() changes the one server object of this process, so everything is put back after."""
    from starlette.testclient import TestClient

    from sony_alpha_viet import api, server
    tools = server.mcp._tool_manager._tools
    kept, inside = dict(tools), {n: (t.fn, t.is_async, t.annotations) for n, t in tools.items()}
    flags, how, net = (server.PUBLIC, server.OWN_FILES), server.mcp._mcp_server.instructions, os.environ.get("SONY_VN_NO_NET")
    server.make_public()
    server.mcp._session_manager = None  # it runs only once, and another test module may have used it
    with TestClient(api.build_app(), base_url="https://api.alphacolorlab.com") as c:
        yield c
    server.PUBLIC, server.OWN_FILES = flags
    server.mcp._mcp_server.instructions = how
    tools.clear()
    tools.update(kept)
    for name, (fn, is_async, notes) in inside.items():
        tools[name].fn, tools[name].is_async, tools[name].annotations = fn, is_async, notes
    if net is None:
        os.environ.pop("SONY_VN_NO_NET", None)


@pytest.fixture()
def env(tmp_path, monkeypatch):
    """Setup test environment with data-sample copied to tmp."""
    from pathlib import Path
    src = Path(__file__).resolve().parents[1] / "data-sample"
    d = tmp_path / "data"
    shutil.copytree(src, d)
    monkeypatch.setenv("SONY_VN_DATA", str(d))
    import importlib
    import sony_alpha_viet.paths as paths
    import sony_alpha_viet.core as core
    import sony_alpha_viet.memory as memory
    importlib.reload(paths)
    importlib.reload(core)
    importlib.reload(memory)
    return core, memory, core.Store()


@pytest.fixture()
def data_with_glossary(env, tmp_path):
    """Setup with sample glossary entries for testing."""
    core, memory, s = env
    # Seed some glossary entries
    glossary_file = tmp_path / "data" / "glossary.json"
    glossary = [
        {"en": "Aperture", "vi": "khẩu độ", "short": "", "locked": False, "note": ""},
        {"en": "Exposure Comp.", "vi": "bù sáng", "short": "Bù", "locked": False, "note": ""},
        {"en": "Zoom", "vi": "thu phóng", "short": "", "locked": False, "note": ""},
    ]
    glossary_file.write_text(json.dumps(glossary, ensure_ascii=False, indent=1), encoding="utf-8")
    s.reload()
    return core, memory, s
