from __future__ import annotations

import pytest

from system_usb.disk import DiskInfo
from system_usb.safety import build_confirmation_summary, validate_target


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
    validate_target(_external_removable_disk("disk4"))


def test_build_confirmation_summary_includes_disk_details() -> None:
    summary = build_confirmation_summary(
        _external_removable_disk("disk4"),
        operation="Write ubuntu.iso (4.7 GB)",
    )

    assert "disk4" in summary
    assert "USB Flash Disk" in summary
    assert "Write ubuntu.iso" in summary
    assert "DESTROY ALL DATA" in summary
