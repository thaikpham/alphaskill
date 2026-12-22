#!/usr/bin/env python3
"""SessionEnd hook of the plugin. Claude Code gives plugin hooks 1.5 s here, Codex 3 s and Gemini CLI does not wait: too short for a push, so hand
it to a process of its own."""
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
detached = {"creationflags": 0x00000008 | 0x00000200} if os.name == "nt" else {"start_new_session": True}  # DETACHED_PROCESS | NEW_PROCESS_GROUP
env = dict(os.environ)
if (ROOT / ".gemini-extension-install.json").exists():  # Gemini CLI blocks an extension whose folder got new files: same settings as its server
    server = json.loads((ROOT / "gemini-extension.json").read_text(encoding="utf-8"))["mcpServers"]["sony-alpha-viet"]
    env.update({k: v.replace("${extensionPath}", str(ROOT)) for k, v in server["env"].items()})
try:
    subprocess.Popen(["uv", "run", "--quiet", "--directory", str(ROOT), "python", "-m", "sony_alpha_viet.sync", "end"],
                     env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **detached)
except OSError:  # no uv: the server cannot run either, nothing was learned
    pass
sys.exit(0)
