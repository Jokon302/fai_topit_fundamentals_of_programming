"""Точка входа при запуске `python -m course_tracker`."""

from __future__ import annotations

import sys

from course_tracker.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
