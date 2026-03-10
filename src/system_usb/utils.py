"""Shared utility helpers."""

from __future__ import annotations

import subprocess
from collections.abc import Sequence


def run_cmd(
    cmd: Sequence[str],
    *,
    check: bool = True,
    capture: bool = True,
) -> subprocess.CompletedProcess[str]:
    """Run a system command with text output enabled."""
    return subprocess.run(
        list(cmd),
        check=check,
        capture_output=capture,
        text=True,
    )
