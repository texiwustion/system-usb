"""Image validation and writing helpers."""

from __future__ import annotations

from pathlib import Path

from system_usb.disk import DiskInfo
from system_usb.utils import run_cmd


def validate_image(image_path: Path, disk: DiskInfo) -> None:
    """Validate an image before writing it to disk."""
    if not image_path.exists():
        raise FileNotFoundError(f"Image not found: {image_path}")
    if not image_path.is_file():
        raise ValueError(f"Image path is not a file: {image_path}")
    try:
        with image_path.open("rb"):
            pass
    except PermissionError as exc:
        raise PermissionError(f"Image is not readable: {image_path}") from exc

    size = image_path.stat().st_size
    if size == 0:
        raise ValueError(f"Image file is empty: {image_path}")
    if size > disk.size_bytes:
        image_gb = size / 1_000_000_000
        disk_gb = disk.size_bytes / 1_000_000_000
        raise ValueError(
            f"Image ({image_gb:.1f} GB) exceeds disk capacity ({disk_gb:.1f} GB)"
        )


def write_image(image_path: Path, disk: DiskInfo) -> None:
    """Write an image to a disk with `dd`."""
    raw_device = disk.device_node.replace("/dev/disk", "/dev/rdisk")
    run_cmd(["diskutil", "unmountDisk", disk.device_node])
    run_cmd(
        ["dd", f"if={image_path}", f"of={raw_device}", "bs=1m"],
        sudo=True,
    )
