"""macOS disk inspection helpers."""

from __future__ import annotations

import plistlib
from dataclasses import dataclass
from typing import cast

from system_usb.utils import run_cmd


@dataclass(frozen=True)
class VolumeInfo:
    """Metadata for a single disk volume."""

    identifier: str
    name: str
    mount_point: str | None
    file_system: str | None
    volume_kind: str | None
    size_bytes: int


@dataclass(frozen=True)
class DiskInfo:
    """Metadata for a single disk and its volumes."""

    identifier: str
    name: str
    device_node: str
    size_bytes: int
    is_external: bool
    is_removable: bool
    content_type: str | None
    content_hint: str
    volumes: tuple[VolumeInfo, ...]


def load_disks(
    *,
    include_all: bool = False,
    disk_identifier: str | None = None,
) -> tuple[DiskInfo, ...]:
    """Load disk metadata from `diskutil` in read-only mode."""
    disk_list = _load_plist(["diskutil", "list", "-plist"])
    all_disks = _plist_list(disk_list.get("AllDisksAndPartitions"))
    disks = tuple(_build_disk_info(entry) for entry in all_disks)

    if disk_identifier is not None:
        disks = tuple(disk for disk in disks if disk.identifier == disk_identifier)
        if not disks:
            raise ValueError(f"Unknown disk: {disk_identifier}")
        return disks

    if include_all:
        return disks

    return tuple(disk for disk in disks if disk.is_external)


def classify_disk(disk: DiskInfo) -> str:
    """Classify a disk from read-only metadata."""
    if not disk.volumes and disk.content_type is None:
        return "unknown"

    names = tuple(_normalized_text(volume.name) for volume in disk.volumes)
    mounts = tuple(_normalized_text(volume.mount_point) for volume in disk.volumes)
    file_systems = tuple(_normalized_text(volume.file_system) for volume in disk.volumes)
    if _contains_prefix(names + mounts, ("cccoma_", "esd-iso", "win10", "win11")):
        return "windows-installer"
    if any(name.startswith("windows") and "install" in name for name in names + mounts):
        return "windows-installer"

    if _contains_prefix(
        names + mounts,
        ("ubuntu", "fedora", "debian", "arch linux", "manjaro", "linux mint"),
    ):
        return "linux-installer"
    if "iso9660" in file_systems and _contains_prefix(
        names + mounts,
        ("ubuntu", "fedora", "debian"),
    ):
        return "linux-installer"

    if _contains_prefix(names + mounts, ("install macos",)):
        return "macos-installer"
    if any(name in {"os x base system", "installesd"} for name in names):
        return "macos-installer"
    if any(name.startswith("install os x") for name in names):
        return "macos-installer"

    if disk.volumes:
        return "generic-data"

    return "unknown"


def _build_disk_info(entry: dict[str, object]) -> DiskInfo:
    disk_identifier = str(entry["DeviceIdentifier"])
    disk_info = _load_plist(["diskutil", "info", "-plist", disk_identifier])
    volumes = tuple(_iter_volume_info(entry.get("Partitions", [])))
    is_external = not bool(disk_info.get("Internal", True))

    disk = DiskInfo(
        identifier=disk_identifier,
        name=str(disk_info.get("MediaName", disk_identifier)),
        device_node=str(disk_info.get("DeviceNode", f"/dev/{disk_identifier}")),
        size_bytes=_as_int(disk_info.get("Size", entry.get("Size", 0))),
        is_external=is_external,
        is_removable=bool(disk_info.get("RemovableMedia", False)),
        content_type=_optional_string(disk_info.get("Content")),
        content_hint="unknown",
        volumes=volumes,
    )

    return DiskInfo(
        identifier=disk.identifier,
        name=disk.name,
        device_node=disk.device_node,
        size_bytes=disk.size_bytes,
        is_external=disk.is_external,
        is_removable=disk.is_removable,
        content_type=disk.content_type,
        content_hint=classify_disk(disk),
        volumes=disk.volumes,
    )


def _build_volume_info(entry: dict[str, object]) -> VolumeInfo:
    volume_identifier = str(entry["DeviceIdentifier"])
    volume_info = _load_plist(["diskutil", "info", "-plist", volume_identifier])

    return VolumeInfo(
        identifier=volume_identifier,
        name=str(volume_info.get("VolumeName", volume_identifier)),
        mount_point=_optional_string(volume_info.get("MountPoint")),
        file_system=_optional_string(volume_info.get("FilesystemName")),
        volume_kind=_optional_string(volume_info.get("Content")),
        size_bytes=_as_int(volume_info.get("TotalSize", 0)),
    )


def _iter_volume_info(entries: object) -> tuple[VolumeInfo, ...]:
    volumes: list[VolumeInfo] = []
    if not isinstance(entries, list):
        return tuple(volumes)

    for entry in entries:
        if not isinstance(entry, dict):
            continue

        apfs_volumes = entry.get("APFSVolumes")
        if isinstance(apfs_volumes, list) and apfs_volumes:
            for apfs_volume in apfs_volumes:
                if isinstance(apfs_volume, dict):
                    volumes.append(_build_volume_info(apfs_volume))
            continue

        volumes.append(_build_volume_info(entry))

    return tuple(volumes)


def _load_plist(cmd: list[str]) -> dict[str, object]:
    result = run_cmd(cmd)
    return cast(dict[str, object], plistlib.loads(result.stdout.encode("utf-8")))


def _plist_list(value: object) -> list[dict[str, object]]:
    if not isinstance(value, list):
        return []

    items: list[dict[str, object]] = []
    for entry in value:
        if isinstance(entry, dict):
            items.append(cast(dict[str, object], entry))
    return items


def _as_int(value: object) -> int:
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return int(value)
    if isinstance(value, str):
        return int(value)
    return 0


def _optional_string(value: object) -> str | None:
    if value in (None, ""):
        return None
    return str(value)


def _normalized_text(value: object) -> str:
    if value is None:
        return ""
    return str(value).strip().lower()


def _contains_prefix(values: tuple[str, ...], prefixes: tuple[str, ...]) -> bool:
    return any(value.startswith(prefix) for value in values for prefix in prefixes)
