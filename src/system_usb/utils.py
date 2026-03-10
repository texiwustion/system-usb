"""Shared utility helpers."""

from __future__ import annotations

import subprocess
from collections.abc import Sequence


def run_cmd(
    cmd: Sequence[str],
    *,
    check: bool = True,
    capture: bool = True,
    sudo: bool = False,
) -> subprocess.CompletedProcess[str]:
    """Run a system command with text output enabled."""
    full_cmd = list(cmd)
    if sudo:
        full_cmd = ["sudo", *full_cmd]

    return subprocess.run(
        full_cmd,
        check=check,
        capture_output=capture,
        text=True,
    )
