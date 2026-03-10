# Inspect Command Design

**Date:** 2026-03-10
**Status:** Approved

## Goal

Add a safe, read-only macOS disk inspection command that lists disks, defaults to external disks, supports targeting a specific disk, and can emit both human-readable and JSON output.

## Scope

### In scope
- Add `system-usb inspect`
- Use macOS `diskutil` as the source of truth
- Default to showing external/removable disks only
- Support `--all` to show all disks
- Support `--disk diskN` to inspect a single disk
- Support `--json` for structured output
- Infer likely media type:
  - `unknown`
  - `windows-installer`
  - `linux-installer`
  - `macos-installer`
  - `generic-data`

### Out of scope
- Any destructive action
- Auto-selection of target disks
- Writing, erasing, mounting, or unmounting disks
- Non-macOS inspection backends

## Approach

Use `diskutil list -plist` for disk enumeration and `diskutil info -plist` for per-disk and per-volume detail. Keep all subprocess usage in a shared wrapper and treat all classification as best-effort inference.

## Architecture

### CLI
- Add `inspect` command in `src/system_usb/cli.py`
- Options:
  - `--all`
  - `--disk TEXT`
  - `--json`

### Disk layer
- `src/system_usb/disk.py`
- Responsibilities:
  - call `diskutil`
  - parse plist responses
  - model disks and volumes with frozen dataclasses
  - filter default view to external disks
  - classify likely installer type from read-only metadata

### Shared utilities
- `src/system_usb/utils.py`
- Add subprocess wrapper for safe command execution

## Data model

Use frozen dataclasses:
- `VolumeInfo`
  - `identifier`
  - `name`
  - `mount_point`
  - `file_system`
  - `volume_kind`
  - `size_bytes`
- `DiskInfo`
  - `identifier`
  - `name`
  - `device_node`
  - `size_bytes`
  - `is_external`
  - `is_removable`
  - `content_hint`
  - `volumes`

## Classification rules

Classification is heuristic and should stay conservative.

### `windows-installer`
Likely if one or more of these appear:
- volume names like `CCCOMA_*`, `ESD-ISO`, `WIN*`
- mounted paths or names strongly associated with Windows setup media
- EFI partition plus Windows install media style volumes

### `linux-installer`
Likely if one or more of these appear:
- volume names such as `Ubuntu*`, `Fedora*`, `Debian*`, `Arch*`, `Manjaro*`
- filesystem/layout patterns common to hybrid Linux installer media
- boot/EFI style partitions combined with Linux distribution naming

### `macos-installer`
Likely if one or more of these appear:
- `Install macOS*`, `OS X Base System`, `InstallESD`
- Apple/APFS/HFS+ installer naming patterns
- layouts consistent with macOS installer media

### `generic-data`
Use when the disk is external and readable but does not match installer heuristics.

### `unknown`
Use when metadata is incomplete or parsing fails for classification.

## Error handling

- If `diskutil` is unavailable, show a clear CLI error
- If `--disk` points to a missing disk, fail with a user-facing message
- If a single disk or volume info call fails, surface the error without any write action
- Keep all operations read-only

## Testing strategy

Use TDD with mocked subprocess results only.

### Unit tests
- plist parsing for disk list output
- per-disk info parsing
- external-only filtering
- single-disk selection
- content classification rules

### CLI tests
- human-readable output format
- JSON output format
- `--all` behavior
- `--disk diskN` behavior
- expected error messages

## Acceptance criteria

- `system-usb inspect` works on macOS using `diskutil`
- Default output shows external disks only
- `system-usb inspect --all` shows all disks
- `system-usb inspect --disk diskN` shows the selected disk only
- `system-usb inspect --json` emits machine-readable JSON
- Tests do not depend on real hardware
- No destructive command is introduced
