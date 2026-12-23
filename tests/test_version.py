"""scripts/version.py: CI fails when shipped files change without a new version."""
import importlib.util
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture()
def v(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location("version_tool", ROOT / "scripts/version.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    for n in [*m.PLACES, "CHANGELOG.md"]:
        (tmp_path / n).parent.mkdir(exist_ok=True)
        shutil.copy(ROOT / n, tmp_path / n)
    (tmp_path / "scripts").mkdir()
    (tmp_path / "scripts/build_portable.py").write_text("", encoding="utf-8")
    monkeypatch.setattr(m, "ROOT", tmp_path)
    git(tmp_path, "init", "-q")
    save(tmp_path)
    return m


def git(d, *a):
    return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=d, check=True, capture_output=True, text=True, encoding="utf-8").stdout.strip()


def save(d):
    git(d, "add", "-A")
    git(d, "commit", "-qm", "x")


def test_repo_versions_agree():
    r = subprocess.run([sys.executable, "scripts/version.py", "check"], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, r.stdout


def test_shipped_change_needs_a_bump(v):
    base = git(v.ROOT, "rev-parse", "HEAD")
    (v.ROOT / "docs.md").write_text("x", encoding="utf-8")
    save(v.ROOT)
    assert v.check(base) == []
    (v.ROOT / "src").mkdir()
    (v.ROOT / "src/a.py").write_text("x", encoding="utf-8")
    save(v.ROOT)
    assert "version.py bump" in v.check(base)[0]
    v.bump()
    save(v.ROOT)
    assert v.check(base) == []


def test_one_manifest_out_of_step(v):
    p = v.ROOT / "gemini-extension.json"
    p.write_text(p.read_text(encoding="utf-8").replace('"version": "', '"version": "9'), encoding="utf-8")
    assert "không khớp" in v.check()[0]
    with pytest.raises(SystemExit):
        v.bump("0.0.1")
