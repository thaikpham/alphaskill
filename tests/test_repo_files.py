"""Pages and workflows people use on GitHub: they parse, and their links lead somewhere."""
import re
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
PAGES = [ROOT / n for n in ("README.md", "PRIVACY.md", "SECURITY.md", "docs/bat-dau.md", "docs/thu-nghiem.md", "portable/README.md")]


@pytest.mark.parametrize("path", sorted((ROOT / ".github").rglob("*.yml")), ids=lambda p: p.name)
def test_workflows_and_forms_parse(path):
    d = yaml.safe_load(path.read_text(encoding="utf-8"))
    if path.parent.name == "workflows":
        assert d["permissions"] and all("timeout-minutes" in j for j in d["jobs"].values())
    elif path.name != "config.yml":
        assert {"name", "description", "body"} <= set(d) and all(b["type"] == "markdown" or b["id"] for b in d["body"])


@pytest.mark.parametrize("page", PAGES, ids=lambda p: p.name)
def test_links_between_pages(page):
    text = page.read_text(encoding="utf-8")
    slug = lambda h: re.sub(r"[^\w\- ]", "", h.strip().lower()).replace(" ", "-")
    for target in re.findall(r"\]\((?!https?:|mailto:)([^)\s]+)\)", text):
        name, _, anchor = target.partition("#")
        there = (page.parent / name).resolve() if name else page
        assert there.exists(), target
        if anchor:
            assert anchor in {slug(h) for h in re.findall(r"(?m)^#+ (.+)$", there.read_text(encoding="utf-8"))}, target


def test_release_notes_exist():
    import subprocess
    import sys
    r = subprocess.run([sys.executable, "scripts/version.py", "notes"], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0 and r.stdout.startswith("- "), r.stderr


def test_no_file_depends_on_the_system_encoding():
    """Windows reads and writes cp1252 unless told otherwise: Vietnamese breaks there and nowhere else."""
    import ast
    bad = []
    for p in (q for d in ("src", "tests", "scripts", "hooks") for q in (ROOT / d).rglob("*.py")):
        for n in ast.walk(ast.parse(p.read_text(encoding="utf-8"))):
            if isinstance(n, ast.Call):
                name, named = getattr(n.func, "attr", getattr(n.func, "id", "")), {k.arg for k in n.keywords}
                if name in ("read_text", "write_text") and "encoding" not in named or name in ("run", "Popen") and "text" in named and "encoding" not in named:
                    bad.append(f"{p.relative_to(ROOT)}:{n.lineno}")
    assert not bad
