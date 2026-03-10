# Write & Erase Commands Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Add `system-usb write` and `system-usb erase` commands that write a Linux ISO to USB and restore the USB to a cross-platform format.

**Architecture:** Shared safety layer validates target disk and prompts user confirmation before any destructive operation. `writer.py` wraps `dd` for raw image writing. `eraser.py` wraps `diskutil eraseDisk` for reformatting. CLI delegates to these modules and converts exceptions to friendly errors.

**Tech Stack:** Python 3.10+, click, pytest, subprocess, pathlib, dataclasses

---

### Task 1: Extend `run_cmd` with sudo support

**Files:**
- Modify: `src/system_usb/utils.py`
- Test: `tests/test_utils.py`

**Step 1: Write the failing test**

Create `tests/test_utils.py`:

```python
from __future__ import annotations

from unittest.mock import patch, MagicMock

from system_usb.utils import run_cmd


def test_run_cmd_without_sudo(monkeypatch) -> None:
    mock_run = MagicMock(return_value=MagicMock(returncode=0, stdout="ok", stderr=""))
    monkeypatch.setattr("system_usb.utils.subprocess.run", mock_run)

    run_cmd(["echo", "hello"])

    mock_run.assert_called_once_with(
        ["echo", "hello"],
        check=True,
        capture_output=True,
        text=True,
    )


def test_run_cmd_with_sudo_prepends_sudo(monkeypatch) -> None:
    mock_run = MagicMock(return_value=MagicMock(returncode=0, stdout="ok", stderr=""))
    monkeypatch.setattr("system_usb.utils.subprocess.run", mock_run)

    run_cmd(["dd", "if=a", "of=b"], sudo=True)

    mock_run.assert_called_once_with(
        ["sudo", "dd", "if=a", "of=b"],
        check=True,
        capture_output=True,
        text=True,
    )
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/test_utils.py -v`
Expected: FAIL because `run_cmd` does not accept `sudo` keyword argument.

**Step 3: Write minimal implementation**

Update `src/system_usb/utils.py`:

```python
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
        full_cmd = ["sudo"] + full_cmd
    return subprocess.run(
        full_cmd,
        check=check,
        capture_output=capture,
        text=True,
    )
```

**Step 4: Run test to verify it passes**

Run: `pytest tests/test_utils.py tests/test_disk.py tests/test_cli.py -v`
Expected: ALL PASS (existing tests unaffected).

**Step 5: Commit**

```bash
git add src/system_usb/utils.py tests/test_utils.py
git commit -m "feat: add sudo support to run_cmd"
```

---

### Task 2: Disk safety validation (`safety.py`)

**Files:**
- Create: `src/system_usb/safety.py`
- Create: `tests/test_safety.py`

**Step 1: Write the failing test**

Create `tests/test_safety.py`:

```python
from __future__ import annotations

import pytest

from system_usb.disk import DiskInfo, VolumeInfo
from system_usb.safety import validate_target, build_confirmation_summary


def _external_removable_disk(identifier: str = "disk4") -> DiskInfo:
    return DiskInfo(
        identifier=identifier,
        name="USB Flash Disk",
        device_node=f"/dev/{identifier}",
        size_bytes=16_000_000_000,
        is_external=True,
        is_removable=True,
        content_type="GUID_partition_scheme",
        content_hint="generic-data",
        volumes=(),
    )


def test_validate_target_rejects_disk0() -> None:
    disk = _external_removable_disk("disk0")
    with pytest.raises(ValueError, match="system disk"):
        validate_target(disk)


def test_validate_target_rejects_disk1() -> None:
    disk = _external_removable_disk("disk1")
    with pytest.raises(ValueError, match="system disk"):
        validate_target(disk)


def test_validate_target_rejects_non_removable() -> None:
    disk = DiskInfo(
        identifier="disk3",
        name="Fixed Drive",
        device_node="/dev/disk3",
        size_bytes=500_000_000_000,
        is_external=True,
        is_removable=False,
        content_type=None,
        content_hint="unknown",
        volumes=(),
    )
    with pytest.raises(ValueError, match="not removable"):
        validate_target(disk)


def test_validate_target_rejects_non_external() -> None:
    disk = DiskInfo(
        identifier="disk3",
        name="Internal SSD",
        device_node="/dev/disk3",
        size_bytes=500_000_000_000,
        is_external=False,
        is_removable=True,
        content_type=None,
        content_hint="unknown",
        volumes=(),
    )
    with pytest.raises(ValueError, match="not external"):
        validate_target(disk)


def test_validate_target_accepts_valid_disk() -> None:
    disk = _external_removable_disk("disk4")
    validate_target(disk)  # should not raise


def test_build_confirmation_summary_includes_disk_details() -> None:
    disk = _external_removable_disk("disk4")
    summary = build_confirmation_summary(disk, operation="Write ubuntu.iso (4.7 GB)")
    assert "disk4" in summary
    assert "USB Flash Disk" in summary
    assert "Write ubuntu.iso" in summary
    assert "DESTROY ALL DATA" in summary
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/test_safety.py -v`
Expected: FAIL because `safety.py` does not exist.

**Step 3: Write minimal implementation**

Create `src/system_usb/safety.py`:

```python
"""Disk safety validation and user confirmation."""

from __future__ import annotations

from system_usb.disk import DiskInfo

_SYSTEM_DISKS = frozenset({"disk0", "disk1"})


def validate_target(disk: DiskInfo) -> None:
    """Raise ValueError if disk is not safe for destructive operations."""
    if disk.identifier in _SYSTEM_DISKS:
        raise ValueError(
            f"Refusing to write to system disk: {disk.identifier}"
        )
    if not disk.is_removable:
        raise ValueError(f"{disk.identifier} is not removable")
    if not disk.is_external:
        raise ValueError(f"{disk.identifier} is not external")


def build_confirmation_summary(disk: DiskInfo, *, operation: str) -> str:
    """Build a human-readable confirmation summary for a destructive operation."""
    size_gb = disk.size_bytes / 1_000_000_000
    lines = [
        f"Target: {disk.identifier} — {disk.name} ({size_gb:.1f} GB, "
        f"{'external' if disk.is_external else 'internal'}, "
        f"{'removable' if disk.is_removable else 'fixed'})",
        f"Operation: {operation}",
        "",
        f"THIS WILL DESTROY ALL DATA ON {disk.identifier}.",
    ]
    return "\n".join(lines)
```

**Step 4: Run test to verify it passes**

Run: `pytest tests/test_safety.py -v`
Expected: ALL PASS.

**Step 5: Commit**

```bash
git add src/system_usb/safety.py tests/test_safety.py
git commit -m "feat: disk safety validation and confirmation"
```

---

### Task 3: Image writer (`writer.py`)

**Files:**
- Create: `src/system_usb/writer.py`
- Create: `tests/test_writer.py`

**Step 1: Write the failing test**

Create `tests/test_writer.py`:

```python
from __future__ import annotations

import subprocess
from pathlib import Path
from unittest.mock import MagicMock, call

import pytest

from system_usb.disk import DiskInfo
from system_usb.writer import validate_image, write_image


def _target_disk(size_bytes: int = 16_000_000_000) -> DiskInfo:
    return DiskInfo(
        identifier="disk4",
        name="USB Flash Disk",
        device_node="/dev/disk4",
        size_bytes=size_bytes,
        is_external=True,
        is_removable=True,
        content_type="GUID_partition_scheme",
        content_hint="generic-data",
        volumes=(),
    )


def test_validate_image_rejects_missing_file(tmp_path) -> None:
    missing = tmp_path / "nonexistent.iso"
    with pytest.raises(FileNotFoundError):
        validate_image(missing, _target_disk())


def test_validate_image_rejects_empty_file(tmp_path) -> None:
    empty = tmp_path / "empty.iso"
    empty.write_bytes(b"")
    with pytest.raises(ValueError, match="empty"):
        validate_image(empty, _target_disk())


def test_validate_image_rejects_oversized_file(tmp_path) -> None:
    big = tmp_path / "big.iso"
    big.write_bytes(b"x")  # actual size check uses stat, we mock
    disk = _target_disk(size_bytes=100)
    # Create a file that reports size > disk
    with pytest.raises(ValueError, match="exceeds disk capacity"):
        validate_image(big, disk)


def test_validate_image_accepts_valid_file(tmp_path) -> None:
    iso = tmp_path / "ubuntu.iso"
    iso.write_bytes(b"x" * 1024)
    validate_image(iso, _target_disk())  # should not raise


def test_write_image_calls_unmount_then_dd(tmp_path, monkeypatch) -> None:
    iso = tmp_path / "ubuntu.iso"
    iso.write_bytes(b"x" * 1024)
    disk = _target_disk()

    mock_run = MagicMock(return_value=MagicMock(returncode=0, stdout="", stderr=""))
    monkeypatch.setattr("system_usb.writer.run_cmd", mock_run)

    write_image(iso, disk)

    assert mock_run.call_count == 2
    # First call: unmount
    assert mock_run.call_args_list[0] == call(
        ["diskutil", "unmountDisk", "/dev/disk4"],
    )
    # Second call: dd with sudo
    assert mock_run.call_args_list[1] == call(
        ["dd", f"if={iso}", "of=/dev/rdisk4", "bs=1m"],
        sudo=True,
        capture=False,
    )


def test_write_image_raises_on_unmount_failure(tmp_path, monkeypatch) -> None:
    iso = tmp_path / "ubuntu.iso"
    iso.write_bytes(b"x" * 1024)
    disk = _target_disk()

    def _fail_unmount(cmd, **kwargs):
        raise subprocess.CalledProcessError(1, cmd, stderr="Resource busy")

    monkeypatch.setattr("system_usb.writer.run_cmd", _fail_unmount)

    with pytest.raises(subprocess.CalledProcessError):
        write_image(iso, disk)


def test_write_image_raises_on_dd_failure(tmp_path, monkeypatch) -> None:
    iso = tmp_path / "ubuntu.iso"
    iso.write_bytes(b"x" * 1024)
    disk = _target_disk()

    call_count = 0

    def _fail_dd(cmd, **kwargs):
        nonlocal call_count
        call_count += 1
        if call_count == 1:
            return MagicMock(returncode=0)  # unmount OK
        raise subprocess.CalledProcessError(1, cmd, stderr="Permission denied")

    monkeypatch.setattr("system_usb.writer.run_cmd", _fail_dd)

    with pytest.raises(subprocess.CalledProcessError):
        write_image(iso, disk)
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/test_writer.py -v`
Expected: FAIL because `writer.py` does not exist.

**Step 3: Write minimal implementation**

Create `src/system_usb/writer.py`:

```python
"""Image writing via dd."""

from __future__ import annotations

from pathlib import Path

from system_usb.disk import DiskInfo
from system_usb.utils import run_cmd


def validate_image(image_path: Path, disk: DiskInfo) -> None:
    """Validate image file before writing."""
    if not image_path.exists():
        raise FileNotFoundError(f"Image not found: {image_path}")
    size = image_path.stat().st_size
    if size == 0:
        raise ValueError(f"Image file is empty: {image_path}")
    if size > disk.size_bytes:
        img_gb = size / 1_000_000_000
        disk_gb = disk.size_bytes / 1_000_000_000
        raise ValueError(
            f"Image ({img_gb:.1f} GB) exceeds disk capacity ({disk_gb:.1f} GB)"
        )


def write_image(image_path: Path, disk: DiskInfo) -> None:
    """Write image to disk via dd. Caller must validate and confirm first."""
    device = disk.device_node  # e.g. /dev/disk4
    raw_device = device.replace("/dev/disk", "/dev/rdisk")  # /dev/rdisk4

    # Unmount all volumes on the disk
    run_cmd(["diskutil", "unmountDisk", device])

    # Write with dd
    run_cmd(
        ["dd", f"if={image_path}", f"of={raw_device}", "bs=1m"],
        sudo=True,
        capture=False,
    )
```

**Step 4: Run test to verify it passes**

Run: `pytest tests/test_writer.py -v`
Expected: ALL PASS.

**Step 5: Commit**

```bash
git add src/system_usb/writer.py tests/test_writer.py
git commit -m "feat: image writer with dd"
```

---

### Task 4: Disk eraser (`eraser.py`)

**Files:**
- Create: `src/system_usb/eraser.py`
- Create: `tests/test_eraser.py`

**Step 1: Write the failing test**

Create `tests/test_eraser.py`:

```python
from __future__ import annotations

import subprocess
from unittest.mock import MagicMock, call

import pytest

from system_usb.disk import DiskInfo
from system_usb.eraser import erase_disk, SUPPORTED_FORMATS


def _target_disk() -> DiskInfo:
    return DiskInfo(
        identifier="disk4",
        name="USB Flash Disk",
        device_node="/dev/disk4",
        size_bytes=16_000_000_000,
        is_external=True,
        is_removable=True,
        content_type="GUID_partition_scheme",
        content_hint="generic-data",
        volumes=(),
    )


def test_erase_disk_exfat_default(monkeypatch) -> None:
    mock_run = MagicMock(return_value=MagicMock(returncode=0, stdout="", stderr=""))
    monkeypatch.setattr("system_usb.eraser.run_cmd", mock_run)

    erase_disk(_target_disk())

    mock_run.assert_called_once_with(
        ["diskutil", "eraseDisk", "ExFAT", "USB", "disk4"],
    )


def test_erase_disk_fat32(monkeypatch) -> None:
    mock_run = MagicMock(return_value=MagicMock(returncode=0, stdout="", stderr=""))
    monkeypatch.setattr("system_usb.eraser.run_cmd", mock_run)

    erase_disk(_target_disk(), fmt="fat32", name="MYUSB")

    mock_run.assert_called_once_with(
        ["diskutil", "eraseDisk", "FAT32", "MYUSB", "disk4"],
    )


def test_erase_disk_apfs(monkeypatch) -> None:
    mock_run = MagicMock(return_value=MagicMock(returncode=0, stdout="", stderr=""))
    monkeypatch.setattr("system_usb.eraser.run_cmd", mock_run)

    erase_disk(_target_disk(), fmt="apfs", name="Portable")

    mock_run.assert_called_once_with(
        ["diskutil", "eraseDisk", "APFS", "Portable", "disk4"],
    )


def test_erase_disk_rejects_unsupported_format() -> None:
    with pytest.raises(ValueError, match="Unsupported format: ntfs"):
        erase_disk(_target_disk(), fmt="ntfs")


def test_erase_disk_raises_on_failure(monkeypatch) -> None:
    def _fail(cmd, **kwargs):
        raise subprocess.CalledProcessError(1, cmd, stderr="Erase failed")

    monkeypatch.setattr("system_usb.eraser.run_cmd", _fail)

    with pytest.raises(subprocess.CalledProcessError):
        erase_disk(_target_disk())


def test_supported_formats_is_frozen() -> None:
    assert isinstance(SUPPORTED_FORMATS, frozenset)
    assert "exfat" in SUPPORTED_FORMATS
    assert "fat32" in SUPPORTED_FORMATS
    assert "apfs" in SUPPORTED_FORMATS
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/test_eraser.py -v`
Expected: FAIL because `eraser.py` does not exist.

**Step 3: Write minimal implementation**

Create `src/system_usb/eraser.py`:

```python
"""Disk erase and reformat via diskutil."""

from __future__ import annotations

from system_usb.disk import DiskInfo
from system_usb.utils import run_cmd

SUPPORTED_FORMATS: frozenset[str] = frozenset({"exfat", "fat32", "apfs"})

_FORMAT_NAMES: dict[str, str] = {
    "exfat": "ExFAT",
    "fat32": "FAT32",
    "apfs": "APFS",
}


def erase_disk(
    disk: DiskInfo,
    *,
    fmt: str = "exfat",
    name: str = "USB",
) -> None:
    """Erase and reformat a disk. Caller must validate and confirm first."""
    fmt_lower = fmt.lower()
    if fmt_lower not in SUPPORTED_FORMATS:
        choices = ", ".join(sorted(SUPPORTED_FORMATS))
        raise ValueError(f"Unsupported format: {fmt}. Choices: {choices}")

    fs_name = _FORMAT_NAMES[fmt_lower]
    run_cmd(["diskutil", "eraseDisk", fs_name, name, disk.identifier])
```

**Step 4: Run test to verify it passes**

Run: `pytest tests/test_eraser.py -v`
Expected: ALL PASS.

**Step 5: Commit**

```bash
git add src/system_usb/eraser.py tests/test_eraser.py
git commit -m "feat: disk eraser with format options"
```

---

### Task 5: Wire `write` command into CLI

**Files:**
- Modify: `src/system_usb/cli.py`
- Modify: `tests/test_cli.py`

**Step 1: Write the failing test**

Append to `tests/test_cli.py`:

```python
def test_write_command_is_registered() -> None:
    runner = CliRunner()
    result = runner.invoke(main, ["--help"])
    assert "write" in result.output


def test_write_happy_path(monkeypatch, tmp_path) -> None:
    runner = CliRunner()
    iso = tmp_path / "ubuntu.iso"
    iso.write_bytes(b"x" * 1024)

    disk = _sample_disks()[0]
    monkeypatch.setattr(
        "system_usb.cli.load_disks",
        lambda **_: (disk,),
    )
    monkeypatch.setattr("system_usb.cli.validate_target", lambda d: None)
    monkeypatch.setattr("system_usb.cli.validate_image", lambda p, d: None)
    monkeypatch.setattr("system_usb.cli.write_image", lambda p, d: None)

    result = runner.invoke(main, ["write", str(iso), "--disk", "disk2"], input="y\n")

    assert result.exit_code == 0
    assert "DESTROY ALL DATA" in result.output


def test_write_aborts_on_no_confirmation(monkeypatch, tmp_path) -> None:
    runner = CliRunner()
    iso = tmp_path / "ubuntu.iso"
    iso.write_bytes(b"x" * 1024)

    disk = _sample_disks()[0]
    monkeypatch.setattr(
        "system_usb.cli.load_disks",
        lambda **_: (disk,),
    )
    monkeypatch.setattr("system_usb.cli.validate_target", lambda d: None)
    monkeypatch.setattr("system_usb.cli.validate_image", lambda p, d: None)

    result = runner.invoke(main, ["write", str(iso), "--disk", "disk2"], input="n\n")

    assert result.exit_code == 0
    assert "Aborted" in result.output


def test_write_surfaces_safety_error(monkeypatch, tmp_path) -> None:
    runner = CliRunner()
    iso = tmp_path / "ubuntu.iso"
    iso.write_bytes(b"x" * 1024)

    disk = _sample_disks()[0]
    monkeypatch.setattr(
        "system_usb.cli.load_disks",
        lambda **_: (disk,),
    )

    def _reject(d):
        raise ValueError("Refusing to write to system disk: disk0")

    monkeypatch.setattr("system_usb.cli.validate_target", _reject)

    result = runner.invoke(main, ["write", str(iso), "--disk", "disk2"])

    assert result.exit_code != 0
    assert "system disk" in result.output


def test_write_surfaces_image_error(monkeypatch, tmp_path) -> None:
    runner = CliRunner()
    missing = tmp_path / "nope.iso"

    disk = _sample_disks()[0]
    monkeypatch.setattr(
        "system_usb.cli.load_disks",
        lambda **_: (disk,),
    )
    monkeypatch.setattr("system_usb.cli.validate_target", lambda d: None)

    def _reject(p, d):
        raise FileNotFoundError(f"Image not found: {p}")

    monkeypatch.setattr("system_usb.cli.validate_image", _reject)

    result = runner.invoke(main, ["write", str(missing), "--disk", "disk2"])

    assert result.exit_code != 0
    assert "Image not found" in result.output
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/test_cli.py -v`
Expected: FAIL because `write` command is not registered and imports are missing.

**Step 3: Write minimal implementation**

Update `src/system_usb/cli.py` to add the `write` command:

```python
"""CLI entry point for system-usb."""

from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path

import click

from system_usb.disk import DiskInfo, load_disks
from system_usb.eraser import erase_disk
from system_usb.safety import build_confirmation_summary, validate_target
from system_usb.writer import validate_image, write_image


@click.group()
def main() -> None:
    """system-usb command group."""


@main.command("inspect")
@click.option("--all", "include_all", is_flag=True, help="Include internal disks.")
@click.option("--disk", "disk_identifier", type=str, help="Inspect one disk identifier.")
@click.option("--json", "as_json", is_flag=True, help="Emit JSON output.")
def inspect_command(include_all: bool, disk_identifier: str | None, as_json: bool) -> None:
    """Inspect disks in read-only mode."""
    try:
        disks = load_disks(include_all=include_all, disk_identifier=disk_identifier)
    except (ValueError, Exception) as exc:
        raise click.ClickException(str(exc)) from exc

    if as_json:
        click.echo(json.dumps([asdict(disk) for disk in disks], indent=2))
        return

    if not disks:
        click.echo("No matching disks found.")
        return

    click.echo(_render_text(disks))


@main.command("write")
@click.argument("image_path", type=click.Path(exists=False))
@click.option("--disk", "disk_identifier", required=True, help="Target disk identifier.")
def write_command(image_path: str, disk_identifier: str) -> None:
    """Write an ISO/IMG image to a USB disk."""
    try:
        disks = load_disks(include_all=True, disk_identifier=disk_identifier)
        disk = disks[0]
        validate_target(disk)
        validate_image(Path(image_path), disk)
    except (ValueError, FileNotFoundError) as exc:
        raise click.ClickException(str(exc)) from exc
    except Exception as exc:
        raise click.ClickException(str(exc)) from exc

    summary = build_confirmation_summary(
        disk, operation=f"Write {Path(image_path).name}"
    )
    click.echo(summary)
    if not click.confirm("Continue?", default=False):
        click.echo("Aborted.")
        return

    try:
        write_image(Path(image_path), disk)
    except Exception as exc:
        raise click.ClickException(str(exc)) from exc

    click.echo(f"Done. {Path(image_path).name} written to {disk.identifier}.")


def _render_text(disks: tuple[DiskInfo, ...]) -> str:
    # ... existing inspect renderer unchanged ...
```

**Step 4: Run test to verify it passes**

Run: `pytest tests/test_cli.py -v`
Expected: ALL PASS.

**Step 5: Commit**

```bash
git add src/system_usb/cli.py tests/test_cli.py
git commit -m "feat: wire write command into CLI"
```

---

### Task 6: Wire `erase` command into CLI

**Files:**
- Modify: `src/system_usb/cli.py`
- Modify: `tests/test_cli.py`

**Step 1: Write the failing test**

Append to `tests/test_cli.py`:

```python
def test_erase_command_is_registered() -> None:
    runner = CliRunner()
    result = runner.invoke(main, ["--help"])
    assert "erase" in result.output


def test_erase_happy_path(monkeypatch) -> None:
    runner = CliRunner()
    disk = _sample_disks()[0]
    monkeypatch.setattr("system_usb.cli.load_disks", lambda **_: (disk,))
    monkeypatch.setattr("system_usb.cli.validate_target", lambda d: None)
    monkeypatch.setattr("system_usb.cli.erase_disk", lambda d, fmt, name: None)

    result = runner.invoke(main, ["erase", "--disk", "disk2"], input="y\n")

    assert result.exit_code == 0
    assert "DESTROY ALL DATA" in result.output


def test_erase_aborts_on_no_confirmation(monkeypatch) -> None:
    runner = CliRunner()
    disk = _sample_disks()[0]
    monkeypatch.setattr("system_usb.cli.load_disks", lambda **_: (disk,))
    monkeypatch.setattr("system_usb.cli.validate_target", lambda d: None)

    result = runner.invoke(main, ["erase", "--disk", "disk2"], input="n\n")

    assert result.exit_code == 0
    assert "Aborted" in result.output


def test_erase_unsupported_format(monkeypatch) -> None:
    runner = CliRunner()
    disk = _sample_disks()[0]
    monkeypatch.setattr("system_usb.cli.load_disks", lambda **_: (disk,))
    monkeypatch.setattr("system_usb.cli.validate_target", lambda d: None)

    def _reject(d, fmt, name):
        raise ValueError(f"Unsupported format: {fmt}")

    monkeypatch.setattr("system_usb.cli.erase_disk", _reject)

    result = runner.invoke(main, ["erase", "--disk", "disk2", "--format", "ntfs"], input="y\n")

    assert result.exit_code != 0
    assert "Unsupported format" in result.output
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/test_cli.py -v`
Expected: FAIL because `erase` command is not registered.

**Step 3: Write minimal implementation**

Add to `src/system_usb/cli.py`:

```python
@main.command("erase")
@click.option("--disk", "disk_identifier", required=True, help="Target disk identifier.")
@click.option("--format", "fmt", default="exfat", help="File system: exfat, fat32, apfs.")
@click.option("--name", default="USB", help="Volume label.")
def erase_command(disk_identifier: str, fmt: str, name: str) -> None:
    """Erase and reformat a USB disk."""
    try:
        disks = load_disks(include_all=True, disk_identifier=disk_identifier)
        disk = disks[0]
        validate_target(disk)
    except ValueError as exc:
        raise click.ClickException(str(exc)) from exc
    except Exception as exc:
        raise click.ClickException(str(exc)) from exc

    summary = build_confirmation_summary(
        disk, operation=f"Erase and format as {fmt.upper()}, label '{name}'"
    )
    click.echo(summary)
    if not click.confirm("Continue?", default=False):
        click.echo("Aborted.")
        return

    try:
        erase_disk(disk, fmt=fmt, name=name)
    except Exception as exc:
        raise click.ClickException(str(exc)) from exc

    click.echo(f"Done. {disk.identifier} formatted as {fmt.upper()}, label '{name}'.")
```

**Step 4: Run test to verify it passes**

Run: `pytest tests/test_cli.py -v`
Expected: ALL PASS.

**Step 5: Commit**

```bash
git add src/system_usb/cli.py tests/test_cli.py
git commit -m "feat: wire erase command into CLI"
```

---

### Task 7: Full validation and polish

**Files:**
- All `src/system_usb/*.py`
- All `tests/*.py`

**Step 1: Run full test suite with coverage**

Run: `pytest --cov=src/system_usb --cov-report=term-missing`
Expected: ALL PASS, coverage >= 80%.

**Step 2: Run linting and type checking**

Run: `ruff check .`
Expected: no errors.

Run: `mypy src`
Expected: no errors (may need minor type annotations).

**Step 3: Fix any issues found**

Address gaps from coverage or type-checking. Add regression tests if needed.

**Step 4: Final commit**

```bash
git add -A
git commit -m "feat: complete write & erase commands (phase 2)"
```
