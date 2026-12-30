#!/usr/bin/env python3
"""Resolve the host workspace shared with the Claude sandbox."""

import json
import os
import sys
from pathlib import Path


CONFIG = Path.home() / ".config/claude-sandbox/config.json"


def workspace_root():
    raw = os.environ.get("CLAUDE_SANDBOX_ROOT")
    if raw is None and CONFIG.exists():
        data = json.loads(CONFIG.read_text())
        if not isinstance(data, dict) or set(data) != {"workspace"}:
            raise ValueError(f"{CONFIG} must contain only a workspace path")
        raw = data["workspace"]
    if raw is None:
        raw = Path.home() / "Desktop"

    if not isinstance(raw, (str, Path)) or not str(raw) or any(char in str(raw) for char in "\r\n"):
        raise ValueError("workspace must be a non-empty path on one line")
    workspace = Path(raw).expanduser().resolve(strict=True)
    if not workspace.is_dir():
        raise ValueError(f"workspace is not a directory: {workspace}")
    home = Path.home().resolve()
    if workspace == home or workspace in home.parents:
        raise ValueError("workspace must be narrower than the home directory")
    return workspace


if __name__ == "__main__":
    try:
        print(workspace_root())
    except (OSError, ValueError, json.JSONDecodeError) as error:
        print(f"Invalid Claude sandbox workspace: {error}", file=sys.stderr)
        sys.exit(2)
