"""Scout — a private, evidence-backed personal career agent."""

from __future__ import annotations

import contextlib
import sys

# openjiuwen logs model output and job text to the console. On Windows the
# default cp1252 console can raise UnicodeEncodeError on Hebrew or emoji, so
# switch the standard streams to UTF-8 before the runtime is imported.
if sys.platform == "win32":
    for _stream in (sys.stdout, sys.stderr):
        with contextlib.suppress(Exception):
            _stream.reconfigure(encoding="utf-8")  # type: ignore[union-attr]

__version__ = "0.1.0"
__all__ = ["__version__"]
