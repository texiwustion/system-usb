from __future__ import annotations

import plistlib
from subprocess import CompletedProcess

from system_usb.disk import DiskInfo, VolumeInfo, classify_disk, load_disks


def _completed(stdout: bytes) -> CompletedProcess[str]:
    return CompletedProcess(
        args=["diskutil"],
        returncode=0,
        stdout=stdout.decode("utf-8"),
        stderr="",
    )


def _disk_list_plist() -> bytes:
    payload = {
        "AllDisksAndPartitions": [
            {
                "DeviceIdentifier": "disk0",
                "Size": 500_000_000_000,
                "Partitions": [],
            },
            {
                "DeviceIdentifier": "disk2",
                "Size": 16_000_000_000,
                "Partitions": [
                    {
                        "DeviceIdentifier": "disk2s1",
                        "VolumeName": "CCCOMA_X64FRE_EN-US_DV9",
                    },
                    {
                        "DeviceIdentifier": "disk2s2",
                        "VolumeName": "EFI",
                    },
                ],
            },
            {
                "DeviceIdentifier": "disk3",
                "Size": 32_000_000_000,
                "Partitions": [
                    {
                        "DeviceIdentifier": "disk3s1",
                        "Content": "Apple_APFS",
                        "APFSVolumes": [
                            {
                                "DeviceIdentifier": "disk4s1",
                                "Name": "Install macOS Sonoma",
                            }
                        ],
                    }
                ],
            },
        ]
    }
    return plistlib.dumps(payload)


def _info_plists() -> dict[str, bytes]:
    return {
        "disk0": plistlib.dumps(
            {
                "DeviceIdentifier": "disk0",
                "MediaName": "Internal SSD",
                "DeviceNode": "/dev/disk0",
                "Size": 500_000_000_000,
                "Internal": True,
                "RemovableMedia": False,
            }
        ),
        "disk2": plistlib.dumps(
            {
                "DeviceIdentifier": "disk2",
                "MediaName": "USB Flash Disk",
                "DeviceNode": "/dev/disk2",
                "Size": 16_000_000_000,
                "Content": "GUID_partition_scheme",
                "Internal": False,
                "RemovableMedia": True,
            }
        ),
        "disk2s1": plistlib.dumps(
            {
                "DeviceIdentifier": "disk2s1",
                "VolumeName": "CCCOMA_X64FRE_EN-US_DV9",
                "MountPoint": "/Volumes/CCCOMA_X64FRE_EN-US_DV9",
                "FilesystemName": "MS-DOS FAT32",
                "Content": "Microsoft Basic Data",
                "TotalSize": 15_000_000_000,
            }
        ),
        "disk2s2": plistlib.dumps(
            {
                "DeviceIdentifier": "disk2s2",
                "VolumeName": "EFI",
                "MountPoint": "/Volumes/EFI",
                "FilesystemName": "MS-DOS FAT32",
                "Content": "EFI",
                "TotalSize": 209_700_000,
            }
        ),
        "disk3": plistlib.dumps(
            {
                "DeviceIdentifier": "disk3",
                "MediaName": "Portable SSD",
                "DeviceNode": "/dev/disk3",
                "Size": 32_000_000_000,
                "Content": "GUID_partition_scheme",
                "Internal": False,
                "RemovableMedia": True,
            }
        ),
        "disk3s1": plistlib.dumps(
            {
                "DeviceIdentifier": "disk3s1",
                "VolumeName": "Container",
                "Content": "Apple_APFS",
                "TotalSize": 32_000_000_000,
            }
        ),
        "disk4s1": plistlib.dumps(
            {
                "DeviceIdentifier": "disk4s1",
                "VolumeName": "Install macOS Sonoma",
                "MountPoint": "/Volumes/Install macOS Sonoma",
                "FilesystemName": "APFS",
                "Content": "Apple_APFS",
                "TotalSize": 20_000_000_000,
            }
        ),
    }


def _fake_run_cmd_factory() -> callable:
    info_plists = _info_plists()

    def _fake_run_cmd(
        cmd: list[str],
        *,
        check: bool = True,
        capture: bool = True,
    ) -> CompletedProcess[str]:
        assert check is True
        assert capture is True
        if cmd == ["diskutil", "list", "-plist"]:
            return _completed(_disk_list_plist())
        if cmd[:3] == ["diskutil", "info", "-plist"]:
            return _completed(info_plists[cmd[3]])
        raise AssertionError(f"Unexpected command: {cmd}")

    return _fake_run_cmd


def test_load_disks_defaults_to_external_only(monkeypatch) -> None:
    monkeypatch.setattr("system_usb.disk.run_cmd", _fake_run_cmd_factory())

    disks = load_disks()

    assert disks == (
        DiskInfo(
            identifier="disk2",
            name="USB Flash Disk",
            device_node="/dev/disk2",
            size_bytes=16_000_000_000,
            is_external=True,
            is_removable=True,
            content_type="GUID_partition_scheme",
            content_hint="windows-installer",
            volumes=(
                VolumeInfo(
                    identifier="disk2s1",
                    name="CCCOMA_X64FRE_EN-US_DV9",
                    mount_point="/Volumes/CCCOMA_X64FRE_EN-US_DV9",
                    file_system="MS-DOS FAT32",
                    volume_kind="Microsoft Basic Data",
                    size_bytes=15_000_000_000,
                ),
                VolumeInfo(
                    identifier="disk2s2",
                    name="EFI",
                    mount_point="/Volumes/EFI",
                    file_system="MS-DOS FAT32",
                    volume_kind="EFI",
                    size_bytes=209_700_000,
                ),
            ),
        ),
        DiskInfo(
            identifier="disk3",
            name="Portable SSD",
            device_node="/dev/disk3",
            size_bytes=32_000_000_000,
            is_external=True,
            is_removable=True,
            content_type="GUID_partition_scheme",
            content_hint="macos-installer",
            volumes=(
                VolumeInfo(
                    identifier="disk4s1",
                    name="Install macOS Sonoma",
                    mount_point="/Volumes/Install macOS Sonoma",
                    file_system="APFS",
                    volume_kind="Apple_APFS",
                    size_bytes=20_000_000_000,
                ),
            ),
        ),
    )


def test_load_disks_can_include_internal_devices(monkeypatch) -> None:
    monkeypatch.setattr("system_usb.disk.run_cmd", _fake_run_cmd_factory())

    disks = load_disks(include_all=True)

    assert tuple(disk.identifier for disk in disks) == ("disk0", "disk2", "disk3")


def test_load_disks_can_select_single_disk(monkeypatch) -> None:
    monkeypatch.setattr("system_usb.disk.run_cmd", _fake_run_cmd_factory())

    disks = load_disks(disk_identifier="disk2")

    assert tuple(disk.identifier for disk in disks) == ("disk2",)


def test_classify_disk_detects_windows_installer() -> None:
    disk = DiskInfo(
        identifier="disk2",
        name="USB Flash Disk",
        device_node="/dev/disk2",
        size_bytes=16_000_000_000,
        is_external=True,
        is_removable=True,
        content_type="GUID_partition_scheme",
        content_hint="unknown",
        volumes=(
            VolumeInfo(
                identifier="disk2s1",
                name="CCCOMA_X64FRE_EN-US_DV9",
                mount_point="/Volumes/CCCOMA_X64FRE_EN-US_DV9",
                file_system="MS-DOS FAT32",
                volume_kind="Microsoft Basic Data",
                size_bytes=15_000_000_000,
            ),
        ),
    )

    assert classify_disk(disk) == "windows-installer"


def test_classify_disk_detects_linux_installer() -> None:
    disk = DiskInfo(
        identifier="disk5",
        name="Linux USB",
        device_node="/dev/disk5",
        size_bytes=8_000_000_000,
        is_external=True,
        is_removable=True,
        content_type="GUID_partition_scheme",
        content_hint="unknown",
        volumes=(
            VolumeInfo(
                identifier="disk5s1",
                name="Ubuntu 24.04 LTS amd64",
                mount_point="/Volumes/Ubuntu 24.04 LTS amd64",
                file_system="ISO9660",
                volume_kind="Linux",
                size_bytes=8_000_000_000,
            ),
        ),
    )

    assert classify_disk(disk) == "linux-installer"


def test_classify_disk_detects_macos_installer() -> None:
    disk = DiskInfo(
        identifier="disk3",
        name="Portable SSD",
        device_node="/dev/disk3",
        size_bytes=32_000_000_000,
        is_external=True,
        is_removable=True,
        content_type="GUID_partition_scheme",
        content_hint="unknown",
        volumes=(
            VolumeInfo(
                identifier="disk4s1",
                name="Install macOS Sonoma",
                mount_point="/Volumes/Install macOS Sonoma",
                file_system="APFS",
                volume_kind="Apple_APFS",
                size_bytes=20_000_000_000,
            ),
        ),
    )

    assert classify_disk(disk) == "macos-installer"


def test_classify_disk_falls_back_to_generic_data() -> None:
    disk = DiskInfo(
        identifier="disk7",
        name="Backup Drive",
        device_node="/dev/disk7",
        size_bytes=64_000_000_000,
        is_external=True,
        is_removable=True,
        content_type="GUID_partition_scheme",
        content_hint="unknown",
        volumes=(
            VolumeInfo(
                identifier="disk7s1",
                name="Backup",
                mount_point="/Volumes/Backup",
                file_system="ExFAT",
                volume_kind="Microsoft Basic Data",
                size_bytes=64_000_000_000,
            ),
        ),
    )

    assert classify_disk(disk) == "generic-data"


def test_classify_disk_returns_unknown_without_useful_metadata() -> None:
    disk = DiskInfo(
        identifier="disk8",
        name="Mystery Disk",
        device_node="/dev/disk8",
        size_bytes=0,
        is_external=True,
        is_removable=True,
        content_type=None,
        content_hint="unknown",
        volumes=(),
    )

    assert classify_disk(disk) == "unknown"


def test_classify_disk_does_not_treat_archive_name_as_linux_installer() -> None:
    disk = DiskInfo(
        identifier="disk9",
        name="Archive Drive",
        device_node="/dev/disk9",
        size_bytes=64_000_000_000,
        is_external=True,
        is_removable=True,
        content_type="GUID_partition_scheme",
        content_hint="unknown",
        volumes=(
            VolumeInfo(
                identifier="disk9s1",
                name="Archive",
                mount_point="/Volumes/Archive",
                file_system="ExFAT",
                volume_kind="Microsoft Basic Data",
                size_bytes=64_000_000_000,
            ),
        ),
    )

    assert classify_disk(disk) == "generic-data"


def test_classify_disk_does_not_treat_generic_installers_volume_as_macos() -> None:
    disk = DiskInfo(
        identifier="disk10",
        name="Portable SSD",
        device_node="/dev/disk10",
        size_bytes=64_000_000_000,
        is_external=True,
        is_removable=True,
        content_type="GUID_partition_scheme",
        content_hint="unknown",
        volumes=(
            VolumeInfo(
                identifier="disk10s1",
                name="Installers",
                mount_point="/Volumes/Installers",
                file_system="APFS",
                volume_kind="Apple_APFS",
                size_bytes=64_000_000_000,
            ),
        ),
    )

    assert classify_disk(disk) == "generic-data"
