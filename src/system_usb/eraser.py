"""Disk erase helpers."""

from __future__ import annotations

from system_usb.disk import DiskInfo
from system_usb.utils import run_cmd

SUPPORTED_FORMATS: frozenset[str] = frozenset({"exfat", "fat32", "apfs"})

FORMAT_NAMES: dict[str, str] = {
    "exfat": "ExFAT",
    "fat32": "MS-DOS FAT32",
    "apfs": "APFS",
}


def erase_disk(disk: DiskInfo, *, fmt: str = "exfat", name: str = "USB") -> None:
    """Erase and reformat a disk."""
    normalized = fmt.lower()
    if normalized not in SUPPORTED_FORMATS:
        choices = ", ".join(sorted(SUPPORTED_FORMATS))
        raise ValueError(f"Unsupported format: {fmt}. Choices: {choices}")

    run_cmd(["diskutil", "eraseDisk", FORMAT_NAMES[normalized], name, disk.identifier])
