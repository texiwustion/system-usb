from __future__ import annotations

from click.testing import CliRunner

from system_usb.disk import DiskInfo, VolumeInfo
from system_usb.cli import main


def _sample_disks() -> tuple[DiskInfo, ...]:
    return (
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
            ),
        ),
    )


def test_inspect_command_is_registered() -> None:
    runner = CliRunner()

    result = runner.invoke(main, ["--help"])

    assert result.exit_code == 0
    assert "inspect" in result.output


def test_inspect_prints_human_readable_summary(monkeypatch) -> None:
    runner = CliRunner()

    monkeypatch.setattr("system_usb.cli.load_disks", lambda **_: _sample_disks())

    result = runner.invoke(main, ["inspect"])

    assert result.exit_code == 0
    assert "disk2" in result.output
    assert "USB Flash Disk" in result.output
    assert "windows-installer" in result.output
    assert "CCCOMA_X64FRE_EN-US_DV9" in result.output


def test_inspect_supports_json_output(monkeypatch) -> None:
    runner = CliRunner()

    monkeypatch.setattr("system_usb.cli.load_disks", lambda **_: _sample_disks())

    result = runner.invoke(main, ["inspect", "--json"])

    assert result.exit_code == 0
    assert '"identifier": "disk2"' in result.output
    assert '"content_hint": "windows-installer"' in result.output


def test_inspect_passes_include_all_to_disk_loader(monkeypatch) -> None:
    runner = CliRunner()
    received: dict[str, object] = {}

    def _fake_load_disks(*, include_all: bool = False, disk_identifier: str | None = None):
        received["include_all"] = include_all
        received["disk_identifier"] = disk_identifier
        return _sample_disks()

    monkeypatch.setattr("system_usb.cli.load_disks", _fake_load_disks)

    result = runner.invoke(main, ["inspect", "--all"])

    assert result.exit_code == 0
    assert received == {"include_all": True, "disk_identifier": None}


def test_inspect_passes_disk_identifier_to_disk_loader(monkeypatch) -> None:
    runner = CliRunner()
    received: dict[str, object] = {}

    def _fake_load_disks(*, include_all: bool = False, disk_identifier: str | None = None):
        received["include_all"] = include_all
        received["disk_identifier"] = disk_identifier
        return _sample_disks()

    monkeypatch.setattr("system_usb.cli.load_disks", _fake_load_disks)

    result = runner.invoke(main, ["inspect", "--disk", "disk2"])

    assert result.exit_code == 0
    assert received == {"include_all": False, "disk_identifier": "disk2"}


def test_inspect_surfaces_unknown_disk_error(monkeypatch) -> None:
    runner = CliRunner()

    def _fake_load_disks(*, include_all: bool = False, disk_identifier: str | None = None):
        raise ValueError(f"Unknown disk: {disk_identifier}")

    monkeypatch.setattr("system_usb.cli.load_disks", _fake_load_disks)

    result = runner.invoke(main, ["inspect", "--disk", "disk9"])

    assert result.exit_code != 0
    assert "Unknown disk: disk9" in result.output


def test_inspect_surfaces_backend_failure(monkeypatch) -> None:
    runner = CliRunner()

    def _fake_load_disks(*, include_all: bool = False, disk_identifier: str | None = None):
        raise RuntimeError("diskutil failed")

    monkeypatch.setattr("system_usb.cli.load_disks", _fake_load_disks)

    result = runner.invoke(main, ["inspect"])

    assert result.exit_code != 0
    assert "diskutil failed" in result.output
