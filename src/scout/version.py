"""Version and environment helpers."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path


def version_string() -> str:
    try:
        result = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=Path(__file__).resolve().parents[3],
            capture_output=True,
            text=True,
            timeout=2,
        )
        commit = result.stdout.strip() if result.returncode == 0 else "unknown"
    except (OSError, subprocess.SubprocessError):
        commit = "unknown"
    return f"scout {__import__('scout').__version__} ({commit}, py{sys.version_info.major}.{sys.version_info.minor})"
