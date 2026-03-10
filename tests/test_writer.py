from __future__ import annotations

import subprocess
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


def test_validate_image_rejects_unreadable_file(tmp_path, monkeypatch) -> None:
    image = tmp_path / "ubuntu.iso"
    image.write_bytes(b"x" * 1024)

    def _raise_permission_error(self, mode="r", *args, **kwargs):
        raise PermissionError(f"Image is not readable: {self}")

    monkeypatch.setattr("pathlib.Path.open", _raise_permission_error)

    with pytest.raises(PermissionError, match="not readable"):
        validate_image(image, _target_disk())


def test_validate_image_rejects_oversized_file(tmp_path) -> None:
    big = tmp_path / "big.iso"
    big.write_bytes(b"xx")
    disk = _target_disk(size_bytes=1)

    with pytest.raises(ValueError, match="exceeds disk capacity"):
        validate_image(big, disk)


def test_validate_image_accepts_valid_file(tmp_path) -> None:
    iso = tmp_path / "ubuntu.iso"
    iso.write_bytes(b"x" * 1024)

    validate_image(iso, _target_disk())


def test_write_image_calls_unmount_then_dd(tmp_path, monkeypatch) -> None:
    iso = tmp_path / "ubuntu.iso"
    iso.write_bytes(b"x" * 1024)
    disk = _target_disk()
    mock_run = MagicMock(return_value=MagicMock(returncode=0, stdout="", stderr=""))
    monkeypatch.setattr("system_usb.writer.run_cmd", mock_run)

    write_image(iso, disk)

    assert mock_run.call_count == 2
    assert mock_run.call_args_list[0] == call(["diskutil", "unmountDisk", "/dev/disk4"])
    assert mock_run.call_args_list[1] == call(
        ["dd", f"if={iso}", "of=/dev/rdisk4", "bs=1m"],
        sudo=True,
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
            return MagicMock(returncode=0)
        raise subprocess.CalledProcessError(1, cmd, stderr="Permission denied")

    monkeypatch.setattr("system_usb.writer.run_cmd", _fail_dd)

    with pytest.raises(subprocess.CalledProcessError):
        write_image(iso, disk)
