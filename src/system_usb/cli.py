"""CLI entry point for system-usb."""

from __future__ import annotations

import json
from dataclasses import asdict

import click

from system_usb.disk import DiskInfo, load_disks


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
    except ValueError as exc:
        raise click.ClickException(str(exc)) from exc
    except Exception as exc:
        raise click.ClickException(str(exc)) from exc

    if as_json:
        click.echo(json.dumps([asdict(disk) for disk in disks], indent=2))
        return

    if not disks:
        click.echo("No matching disks found.")
        return

    click.echo(_render_text(disks))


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


if __name__ == "__main__":
    main()
