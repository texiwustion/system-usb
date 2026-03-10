"""CLI entry point for system-usb."""

from __future__ import annotations

import json
import subprocess
from dataclasses import asdict
from pathlib import Path

import click

from system_usb.disk import DiskInfo, load_disks
from system_usb.eraser import erase_disk
from system_usb.safety import build_confirmation_summary, validate_target
from system_usb.writer import validate_image, write_image


@click.group()
def main() -> None:
    """system-usb command group."""


@main.command("inspect")
@click.option("--all", "include_all", is_flag=True, help="Include internal disks.")
@click.option("--disk", "disk_identifier", type=str, help="Inspect one disk identifier.")
@click.option("--json", "as_json", is_flag=True, help="Emit JSON output.")
def inspect_command(include_all: bool, disk_identifier: str | None, as_json: bool) -> None:
    """Inspect disks in read-only mode."""
    try:
        disks = load_disks(include_all=include_all, disk_identifier=disk_identifier)
    except Exception as exc:
        raise click.ClickException(_error_message(exc)) from exc

    if as_json:
        click.echo(json.dumps([asdict(disk) for disk in disks], indent=2))
        return

    if not disks:
        click.echo("No matching disks found.")
        return

    click.echo(_render_text(disks))


@main.command("write")
@click.argument("image_path", type=click.Path(path_type=Path))
@click.option("--disk", "disk_identifier", required=True, help="Target disk identifier.")
def write_command(image_path: Path, disk_identifier: str) -> None:
    """Write an ISO or IMG image to a USB disk."""
    try:
        disk = _load_one_disk(disk_identifier)
        validate_target(disk)
        validate_image(image_path, disk)
        image_size_gb = image_path.stat().st_size / 1_000_000_000
        click.echo(
            build_confirmation_summary(
                disk,
                operation=f"Write {image_path.name} ({image_size_gb:.1f} GB)",
            )
        )
        if not click.confirm("Continue?", default=False):
            click.echo("Aborted.")
            return

        write_image(image_path, disk)
    except Exception as exc:
        raise click.ClickException(_error_message(exc)) from exc

    click.echo(f"Done. {image_path.name} written to {disk.identifier}.")


@main.command("erase")
@click.option("--disk", "disk_identifier", required=True, help="Target disk identifier.")
@click.option("--format", "fmt", default="exfat", help="File system: exfat, fat32, apfs.")
@click.option("--name", default="USB", help="Volume label.")
def erase_command(disk_identifier: str, fmt: str, name: str) -> None:
    """Erase and reformat a USB disk."""
    try:
        disk = _load_one_disk(disk_identifier)
        validate_target(disk)
        click.echo(
            build_confirmation_summary(
                disk,
                operation=f"Erase and format as {fmt.upper()}, label '{name}'",
            )
        )
        if not click.confirm("Continue?", default=False):
            click.echo("Aborted.")
            return

        erase_disk(disk, fmt=fmt, name=name)
    except Exception as exc:
        raise click.ClickException(_error_message(exc)) from exc

    click.echo(f"Done. {disk.identifier} formatted as {fmt.upper()}, label '{name}'.")


def _render_text(disks: tuple[DiskInfo, ...]) -> str:
    lines: list[str] = []
    for disk in disks:
        lines.extend(
            (
                f"{disk.identifier}: {disk.name}",
                f"  device: {disk.device_node}",
                f"  content: {disk.content_hint}",
                f"  external: {disk.is_external}",
            )
        )
        if not disk.volumes:
            lines.append("  volumes: none")
            continue

        lines.append("  volumes:")
        for volume in disk.volumes:
            lines.append(
                f"    - {volume.identifier}: {volume.name} [{volume.file_system or 'unknown'}]"
            )

    return "\n".join(lines)


def _load_one_disk(disk_identifier: str) -> DiskInfo:
    disks = load_disks(include_all=True, disk_identifier=disk_identifier)
    return disks[0]


def _error_message(exc: Exception) -> str:
    if isinstance(exc, subprocess.CalledProcessError):
        return (exc.stderr or exc.stdout or str(exc)).strip()
    return str(exc)


if __name__ == "__main__":
    main()
