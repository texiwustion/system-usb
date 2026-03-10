"""Shared safety checks for destructive disk operations."""

from __future__ import annotations

from system_usb.disk import DiskInfo

SYSTEM_DISKS: frozenset[str] = frozenset({"disk0", "disk1"})


def validate_target(disk: DiskInfo) -> None:
    """Raise `ValueError` when a disk is unsafe for destructive operations."""
    if disk.identifier in SYSTEM_DISKS:
        raise ValueError(f"Refusing to write to system disk: {disk.identifier}")
    if not disk.is_removable:
        raise ValueError(f"{disk.identifier} is not removable")
    if not disk.is_external:
        raise ValueError(f"{disk.identifier} is not external")


def build_confirmation_summary(disk: DiskInfo, *, operation: str) -> str:
    """Build a confirmation summary for a destructive operation."""
    size_gb = disk.size_bytes / 1_000_000_000
    return "\n".join(
        (
            "Target: "
            f"{disk.identifier} — {disk.name} ({size_gb:.1f} GB, external, removable)",
            f"Operation: {operation}",
            "",
            f"THIS WILL DESTROY ALL DATA ON {disk.identifier}.",
        )
    )
