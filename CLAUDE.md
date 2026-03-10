# system-usb

## Project Overview

macOS 上的跨平台系统安装盘制作工具。在 Mac 上自由地将 ISO/DMG/IMG 镜像写入 USB，制作可启动的 macOS、Windows、Linux 安装盘，或将已有安装介质转换为其他平台可用的 U 盘。面向需要频繁制作多平台启动盘的技术用户。

- **Language**: Python 3.10+
- **Framework**: CLI (click)
- **Package Manager**: uv + pyproject.toml
- **Test Framework**: pytest (via `uv run pytest`)
- **Virtual Env**: `.venv/` managed by uv

## Critical Rules

1. **Small files** — ≤ 300 LOC per file; split when exceeded
2. **Immutability** — prefer tuple over list for fixed data; use frozen dataclass
3. **No emoji** — in code or comments
4. **Error handling** — all subprocess calls wrapped in try/except; validate disk paths before any destructive op
5. **Disk safety** — NEVER auto-select target disk; ALWAYS require explicit user confirmation with disk identifier display before any write/erase operation; reject /dev/disk0 and system volumes
6. **TDD** — tests first; coverage >= 80%; mock all subprocess calls in tests

## File Structure

```
system-usb/
├── .claude/
│   ├── settings.json
│   ├── rules/
│   │   ├── common/
│   │   └── python/
│   └── commands/
├── src/
│   └── system_usb/
│       ├── __init__.py
│       ├── cli.py              # click CLI entry point
│       ├── disk.py             # disk detection, listing, validation
│       ├── writer.py           # image writing (dd, asr, createinstallmedia)
│       ├── converter.py        # image format conversion (hdiutil convert)
│       ├── platforms/
│       │   ├── __init__.py
│       │   ├── macos.py        # macOS installer USB (createinstallmedia / asr)
│       │   ├── windows.py      # Windows ISO -> bootable USB (NTFS/exFAT, WIM split)
│       │   └── linux.py        # Linux ISO -> bootable USB (dd / hybrid ISO)
│       └── utils.py            # common helpers (sudo prompt, progress, validation)
├── tests/
│   ├── conftest.py
│   ├── test_disk.py
│   ├── test_writer.py
│   ├── test_converter.py
│   └── test_platforms/
│       ├── test_macos.py
│       ├── test_windows.py
│       └── test_linux.py
├── pyproject.toml
├── README.md
└── CLAUDE.md
```

## Key Patterns

### Disk safety guard — always validate before destructive ops

```python
from dataclasses import dataclass

@dataclass(frozen=True)
class DiskInfo:
    identifier: str      # e.g. "disk4"
    name: str
    size_bytes: int
    is_removable: bool
    mount_points: tuple[str, ...]

def validate_target_disk(disk: DiskInfo) -> None:
    """Raise if disk is not safe to write to."""
    if disk.identifier in ("disk0", "disk1"):
        raise ValueError(f"Refusing to write to system disk: {disk.identifier}")
    if not disk.is_removable:
        raise ValueError(f"Disk {disk.identifier} is not removable")
```

### Subprocess wrapper — all external commands go through this

```python
import subprocess

def run_cmd(
    cmd: list[str],
    *,
    check: bool = True,
    sudo: bool = False,
    capture: bool = True,
) -> subprocess.CompletedProcess:
    """Run a system command with safety checks."""
    if sudo:
        cmd = ["sudo"] + cmd
    return subprocess.run(
        cmd,
        check=check,
        capture_output=capture,
        text=True,
    )
```

### Platform strategy — each OS target is a strategy class

```python
from abc import ABC, abstractmethod
from pathlib import Path

class PlatformWriter(ABC):
    """Base class for platform-specific USB writing."""

    @abstractmethod
    def validate_image(self, image_path: Path) -> None: ...

    @abstractmethod
    def write(self, image_path: Path, target_disk: str) -> None: ...

    @abstractmethod
    def supported_formats(self) -> tuple[str, ...]: ...
```

## Available Commands

| Command | Description |
|---------|-------------|
| `/plan` | Requirements analysis -> design |
| `/tdd` | Red-Green-Refactor cycle |
| `/build-fix` | Compile error fix loop |
| `/code-review` | 6-dimension code review |
| `/python-review` | Python-specific review (PEP 8, types, security) |

## Git Workflow

- **Commits**: Conventional Commits (`feat:`, `fix:`, `refactor:`, `test:`, `docs:`, `chore:`)
- **Branches**: `main` + `feat/xxx`, `fix/xxx`
- **Frequency**: commit after each independent unit of work

## Running Tests

```bash
# ALWAYS use uv run — bare pytest/python will fail (not in PATH outside venv)
uv run pytest --cov=src/system_usb --cov-report=term-missing
```

> **CRITICAL**: Never run bare `pytest`, `python`, or `python -m pytest`.
> Always prefix with `uv run` which auto-activates the .venv.

## Building

```bash
# Install all deps (project + dev) into .venv
uv pip install -e ".[dev]"

# Or sync from lockfile
uv sync
```

## Running CLI

```bash
uv run susb inspect
uv run susb write <iso> --disk <diskN>
uv run susb erase --disk <diskN> --format exfat --name USB
```

## Platform-Specific Notes

### macOS Installer USB
- Use `createinstallmedia` for official macOS installers (requires full installer app)
- Use `asr restore` for DMG-based cloning
- `hdiutil convert` for DMG <-> ISO conversion

### Windows Installer USB
- Format USB as exFAT (or NTFS via ntfs-3g if needed)
- Split `install.wim` > 4GB with `wimlib-imagex split` for FAT32/exFAT UEFI boot
- Copy ISO contents after formatting; set up UEFI boot structure

### Linux Installer USB
- Most modern Linux ISOs are hybrid — `dd` directly to disk works
- Verify with `file` command for "ISO 9660" + "DOS/MBR boot sector" markers
- Optionally use `rsync` + syslinux/GRUB for more control
