from __future__ import annotations

from click.testing import CliRunner

from system_usb.cli import main
from system_usb.disk import DiskInfo, VolumeInfo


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


def test_write_command_is_registered() -> None:
    runner = CliRunner()

    result = runner.invoke(main, ["--help"])

    assert result.exit_code == 0
    assert "write" in result.output


def test_write_happy_path(monkeypatch, tmp_path) -> None:
    runner = CliRunner()
    iso = tmp_path / "ubuntu.iso"
    iso.write_bytes(b"x" * 1024)
    disk = _sample_disks()[0]
    written: dict[str, object] = {}

    monkeypatch.setattr("system_usb.cli.load_disks", lambda **_: (disk,))
    monkeypatch.setattr("system_usb.cli.validate_target", lambda target_disk: None)
    monkeypatch.setattr("system_usb.cli.validate_image", lambda path, target_disk: None)

    def _fake_write(path, target_disk) -> None:
        written["path"] = path
        written["disk"] = target_disk

    monkeypatch.setattr("system_usb.cli.write_image", _fake_write)

    result = runner.invoke(main, ["write", str(iso), "--disk", "disk2"], input="y\n")

    assert result.exit_code == 0
    assert "DESTROY ALL DATA" in result.output
    assert "Operation: Write ubuntu.iso (" in result.output
    assert written == {"path": iso, "disk": disk}


def test_write_aborts_on_no_confirmation(monkeypatch, tmp_path) -> None:
    runner = CliRunner()
    iso = tmp_path / "ubuntu.iso"
    iso.write_bytes(b"x" * 1024)
    disk = _sample_disks()[0]
    called = {"write": False}

    monkeypatch.setattr("system_usb.cli.load_disks", lambda **_: (disk,))
    monkeypatch.setattr("system_usb.cli.validate_target", lambda target_disk: None)
    monkeypatch.setattr("system_usb.cli.validate_image", lambda path, target_disk: None)

    def _fake_write(path, target_disk) -> None:
        called["write"] = True

    monkeypatch.setattr("system_usb.cli.write_image", _fake_write)

    result = runner.invoke(main, ["write", str(iso), "--disk", "disk2"], input="n\n")

    assert result.exit_code == 0
    assert "Aborted" in result.output
    assert called["write"] is False


def test_write_surfaces_safety_error(monkeypatch, tmp_path) -> None:
    runner = CliRunner()
    iso = tmp_path / "ubuntu.iso"
    iso.write_bytes(b"x" * 1024)
    disk = _sample_disks()[0]

    monkeypatch.setattr("system_usb.cli.load_disks", lambda **_: (disk,))

    def _reject(target_disk) -> None:
        raise ValueError("Refusing to write to system disk: disk0")

    monkeypatch.setattr("system_usb.cli.validate_target", _reject)

    result = runner.invoke(main, ["write", str(iso), "--disk", "disk2"])

    assert result.exit_code != 0
    assert "system disk" in result.output


def test_write_surfaces_image_error(monkeypatch, tmp_path) -> None:
    runner = CliRunner()
    missing = tmp_path / "nope.iso"
    disk = _sample_disks()[0]

    monkeypatch.setattr("system_usb.cli.load_disks", lambda **_: (disk,))
    monkeypatch.setattr("system_usb.cli.validate_target", lambda target_disk: None)

    def _reject(path, target_disk) -> None:
        raise FileNotFoundError(f"Image not found: {path}")

    monkeypatch.setattr("system_usb.cli.validate_image", _reject)

    result = runner.invoke(main, ["write", str(missing), "--disk", "disk2"])

    assert result.exit_code != 0
    assert "Image not found" in result.output


def test_erase_command_is_registered() -> None:
    runner = CliRunner()

    result = runner.invoke(main, ["--help"])

    assert result.exit_code == 0
    assert "erase" in result.output


def test_erase_happy_path(monkeypatch) -> None:
    runner = CliRunner()
    disk = _sample_disks()[0]
    erased: dict[str, object] = {}

    monkeypatch.setattr("system_usb.cli.load_disks", lambda **_: (disk,))
    monkeypatch.setattr("system_usb.cli.validate_target", lambda target_disk: None)

    def _fake_erase(target_disk, *, fmt: str, name: str) -> None:
        erased["disk"] = target_disk
        erased["fmt"] = fmt
        erased["name"] = name

    monkeypatch.setattr("system_usb.cli.erase_disk", _fake_erase)

    result = runner.invoke(main, ["erase", "--disk", "disk2"], input="y\n")

    assert result.exit_code == 0
    assert "DESTROY ALL DATA" in result.output
    assert erased == {"disk": disk, "fmt": "exfat", "name": "USB"}


def test_erase_aborts_on_no_confirmation(monkeypatch) -> None:
    runner = CliRunner()
    disk = _sample_disks()[0]
    called = {"erase": False}

    monkeypatch.setattr("system_usb.cli.load_disks", lambda **_: (disk,))
    monkeypatch.setattr("system_usb.cli.validate_target", lambda target_disk: None)

    def _fake_erase(target_disk, *, fmt: str, name: str) -> None:
        called["erase"] = True

    monkeypatch.setattr("system_usb.cli.erase_disk", _fake_erase)

    result = runner.invoke(main, ["erase", "--disk", "disk2"], input="n\n")

    assert result.exit_code == 0
    assert "Aborted" in result.output
    assert called["erase"] is False


def test_erase_unsupported_format(monkeypatch) -> None:
    runner = CliRunner()
    disk = _sample_disks()[0]

    monkeypatch.setattr("system_usb.cli.load_disks", lambda **_: (disk,))
    monkeypatch.setattr("system_usb.cli.validate_target", lambda target_disk: None)

    def _reject(target_disk, *, fmt: str, name: str) -> None:
        raise ValueError(f"Unsupported format: {fmt}")

    monkeypatch.setattr("system_usb.cli.erase_disk", _reject)

    result = runner.invoke(
        main,
        ["erase", "--disk", "disk2", "--format", "ntfs"],
        input="y\n",
    )

    assert result.exit_code != 0
    assert "Unsupported format" in result.output
