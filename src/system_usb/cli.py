"""CLI entry point for system-usb."""

from __future__ import annotations

import click


@click.group()
def main() -> None:
    """system-usb command group."""


@main.command("inspect")
def inspect_command() -> None:
    """Inspect disks in read-only mode."""
    click.echo("inspect not yet implemented")


if __name__ == "__main__":
    main()
