from __future__ import annotations

import subprocess
from unittest.mock import MagicMock

import pytest

from system_usb.disk import DiskInfo
from system_usb.eraser import SUPPORTED_FORMATS, erase_disk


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

    mock_run.assert_called_once_with(["diskutil", "eraseDisk", "ExFAT", "USB", "disk4"])


def test_erase_disk_fat32(monkeypatch) -> None:
    mock_run = MagicMock(return_value=MagicMock(returncode=0, stdout="", stderr=""))
    monkeypatch.setattr("system_usb.eraser.run_cmd", mock_run)

    erase_disk(_target_disk(), fmt="fat32", name="MYUSB")

    mock_run.assert_called_once_with(["diskutil", "eraseDisk", "MS-DOS FAT32", "MYUSB", "disk4"])


def test_erase_disk_apfs(monkeypatch) -> None:
    mock_run = MagicMock(return_value=MagicMock(returncode=0, stdout="", stderr=""))
    monkeypatch.setattr("system_usb.eraser.run_cmd", mock_run)

    erase_disk(_target_disk(), fmt="apfs", name="Portable")

    mock_run.assert_called_once_with(["diskutil", "eraseDisk", "APFS", "Portable", "disk4"])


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
    assert frozenset({"exfat", "fat32", "apfs"}) == SUPPORTED_FORMATS
