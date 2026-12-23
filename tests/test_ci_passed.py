"""scripts/ci_passed.sh decides whether a version is published: every system passed, or had no machine and passed on the same files in the PR."""
import os
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/ci_passed.sh"
pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="runs on GitHub's Linux machines only")
LINUX, NO_MAC = "linux\tsuccess\t9", "mac\tcancelled\t0"


@pytest.fixture
def ask(tmp_path):
    """ask(jobs of the run, results of the job on the PR, how the PR landed) -> did it count as passed"""
    repo, tools = tmp_path / "repo", tmp_path / "bin"
    repo.mkdir()
    tools.mkdir()

    def git(*args):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *args], cwd=repo, check=True, capture_output=True)

    def commit(name):
        (repo / name).write_text(name, encoding="utf-8")
        git("add", ".")
        git("commit", "-m", name)

    def run(jobs, on_pr="", landed="merge"):
        git("init", "-b", "main")
        commit("first")
        git("checkout", "-b", "pr")
        commit("change")
        git("checkout", "main")
        if landed == "merge with other work":
            commit("other")
        git("merge", *(["--ff-only"] if landed == "no merge" else ["--no-ff", "-m", "merge"]), "pr")
        (tmp_path / "jobs").write_text("".join(j + "\n" for j in jobs), encoding="utf-8")
        (tmp_path / "pr").write_text(on_pr, encoding="utf-8")
        gh = tools / "gh"
        gh.write_text(f'#!/bin/sh\ncase "$2" in */jobs*) cat "{tmp_path}/jobs";; */check-runs*) cat "{tmp_path}/pr";; *) exit 9;; esac\n', encoding="utf-8")
        gh.chmod(0o755)
        env = {**os.environ, "PATH": f"{tools}{os.pathsep}{os.environ['PATH']}"}
        return subprocess.run(["bash", str(SCRIPT), "o/r", "1"], cwd=repo, env=env, capture_output=True).returncode == 0
    return run


def test_every_system_passed(ask):
    assert ask([LINUX, "mac\tsuccess\t9"])


def test_no_machine_but_passed_on_the_pull_request(ask):
    assert ask([NO_MAC, LINUX], "success\n")


@pytest.mark.parametrize("jobs, on_pr, landed", [
    ([LINUX, "mac\tfailure\t9"], "success\n", "merge"),             # it ran and failed
    ([LINUX, "mac\tcancelled\t4"], "success\n", "merge"),           # stopped while running
    ([NO_MAC, "linux\tfailure\t9"], "success\n", "merge"),          # another system failed
    ([LINUX, NO_MAC], "failure\n", "merge"),                        # failed on the PR
    ([LINUX, NO_MAC], "cancelled\n", "merge"),                      # no machine there either
    ([LINUX, NO_MAC], "", "merge"),                                 # never tested on the PR
    ([LINUX, NO_MAC], "success\n", "merge with other work"),        # main holds more than the PR tested
    ([LINUX, NO_MAC], "success\n", "no merge"),                     # pushed straight to main
    ([], "success\n", "merge"),
])
def test_anything_else_is_not_published(ask, jobs, on_pr, landed):
    assert not ask(jobs, on_pr, landed)
