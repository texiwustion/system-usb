# Write & Erase Commands Design

**Date:** 2026-03-10
**Status:** Approved

## Goal

Add two destructive commands to complete the USB lifecycle: write a Linux ISO to USB, then erase the USB back to a cross-platform format.

## Scope

### In scope
- `system-usb write <image-path> --disk <diskN>` — write Linux hybrid ISO via dd
- `system-usb erase --disk <diskN> [--format exfat|fat32|apfs] [--name USB]` — erase and reformat
- Shared safety layer: disk validation + user confirmation before any destructive operation
- `sudo` support in subprocess wrapper

### Out of scope
- Windows ISO writing (WIM split, NTFS formatting)
- macOS installer creation (createinstallmedia, asr)
- PlatformWriter abstraction / strategy pattern
- Progress bar during dd (deferred to a polish phase)
- Non-macOS backends

## Command Interface

### `system-usb write`

```
system-usb write <image-path> --disk <diskN>
```

- `<image-path>` — ISO/IMG file path (required positional argument)
- `--disk diskN` — target disk identifier (required, no auto-selection)
- Flow: validate image -> validate disk -> show summary -> wait for user confirmation -> unmount -> dd -> done

### `system-usb erase`

```
system-usb erase --disk <diskN> [--format exfat|fat32|apfs] [--name USB]
```

- `--disk diskN` — target disk (required)
- `--format` — file system, default `exfat` (best cross-platform Linux/macOS choice)
- `--name` — volume label, default `USB`
- Flow: validate disk -> show summary -> wait for user confirmation -> diskutil eraseDisk -> done

### Safety confirmation

Both commands display a summary before execution:

```
Target: disk4 — SanDisk Ultra (15.4 GB, external, removable)
Operation: Write ubuntu-24.04-desktop-amd64.iso (4.7 GB)

THIS WILL DESTROY ALL DATA ON disk4. Continue? [y/N]
```

Must type `y` to proceed. disk0/disk1 and non-removable disks are always rejected.

## Architecture

### New files

```
src/system_usb/
├── writer.py          # image writing (dd wrapper)
├── eraser.py          # disk erase (diskutil eraseDisk wrapper)
└── safety.py          # disk safety validation + user confirmation (shared)
```

No `platforms/` directory. Phase 2 only handles Linux hybrid ISO (dd direct write). PlatformWriter abstraction deferred to Phase 3 when multiple platform strategies are actually needed. YAGNI.

### Module responsibilities

| Module | Responsibility | External commands |
|--------|---------------|-------------------|
| `safety.py` | Validate disk is safe to write (reject disk0/disk1/non-removable/non-external); generate confirmation summary; accept/reject user input | None |
| `writer.py` | Validate image file exists and is readable; unmount target disk; write via dd to raw disk (`/dev/rdiskN`); report completion | `diskutil unmountDisk`, `sudo dd` |
| `eraser.py` | Call `diskutil eraseDisk` to format; support exFAT / FAT32 / APFS | `diskutil eraseDisk` |
| `utils.py` | Existing `run_cmd` extended with `sudo=True` support | `sudo` |

### Data flow

```
write command:
  CLI -> safety.validate_target(disk) -> safety.confirm_destructive(summary)
      -> writer.validate_image(path) -> writer.write_image(image, disk)
      -> [unmount -> dd -> done]

erase command:
  CLI -> safety.validate_target(disk) -> safety.confirm_destructive(summary)
      -> eraser.erase_disk(disk, format, name)
      -> [diskutil eraseDisk -> done]
```

### `utils.py` changes

`run_cmd` gains `sudo: bool = False` parameter:

```python
def run_cmd(cmd, *, check=True, capture=True, sudo=False):
    if sudo:
        cmd = ["sudo"] + list(cmd)
    ...
```

### dd write details

- Use `/dev/rdiskN` (raw disk) instead of `/dev/diskN` for 10-20x speed
- `bs=1m` (macOS dd uses lowercase m)
- Must `diskutil unmountDisk /dev/diskN` before writing
- Requires `sudo`

## Error handling

### Safety interception (`safety.py`)

| Scenario | Behavior |
|----------|----------|
| disk0 or disk1 | Reject: `ValueError("Refusing to write to system disk: disk0")` |
| Non-removable disk | Reject: `ValueError("disk3 is not removable")` |
| Non-external disk | Reject: `ValueError("disk3 is not external")` |
| User input is not `y` | Silent exit, exit code 0, print `Aborted.` |

### Image validation (`writer.py`)

| Scenario | Behavior |
|----------|----------|
| File does not exist | `FileNotFoundError` |
| File not readable | `PermissionError` |
| File size is 0 | `ValueError("Image file is empty")` |
| Image larger than disk | `ValueError("Image (4.7 GB) exceeds disk capacity (2.0 GB)")` |

### Write process (`writer.py`)

| Scenario | Behavior |
|----------|----------|
| unmountDisk fails | Raise with stderr, do not proceed |
| dd fails (permission/IO) | Raise with stderr |
| sudo password wrong | Handled by system sudo, dd returns non-zero exit code |

### Erase process (`eraser.py`)

| Scenario | Behavior |
|----------|----------|
| diskutil eraseDisk fails | Raise with stderr |
| Unsupported format | `ValueError("Unsupported format: ntfs. Choices: exfat, fat32, apfs")` |

### CLI unified error handling

All `ValueError`, `FileNotFoundError`, `subprocess.CalledProcessError` are converted to `click.ClickException` at the CLI layer with friendly messages and exit code 1. Consistent with Phase 1 inspect command.

## Testing strategy

All subprocess calls mocked. No real disk operations.

### Unit tests

**`tests/test_safety.py`**
- Reject disk0, disk1
- Reject non-removable
- Reject non-external
- Accept valid external removable disk
- Confirmation summary includes disk name/size/operation

**`tests/test_writer.py`**
- Image does not exist -> FileNotFoundError
- Image is empty -> ValueError
- Image exceeds disk capacity -> ValueError
- Normal write -> calls unmountDisk + dd with correct args (rdiskN, bs=1m, sudo)
- Unmount failure -> raises
- dd failure -> raises

**`tests/test_eraser.py`**
- Normal erase exfat -> calls `diskutil eraseDisk ExFAT USB diskN`
- Normal erase fat32 / apfs -> correct arguments
- Unsupported format -> ValueError
- eraseDisk failure -> raises

### CLI integration tests

**`tests/test_cli.py` (extended)**
- `write` command is registered and visible
- `write` happy path: mock safety + writer, verify output
- `write` image not found -> friendly error
- `write` disk rejected -> friendly error
- `erase` command is registered and visible
- `erase` happy path
- `erase` unsupported format -> friendly error

## Acceptance criteria

- `system-usb write ubuntu.iso --disk disk4` writes a Linux USB
- `system-usb erase --disk disk4` restores USB to exFAT
- `system-usb erase --disk disk4 --format fat32 --name MYUSB` supports format/label options
- All destructive operations show confirmation summary, require manual `y` input
- disk0/disk1/non-removable/non-external always rejected
- Image validation covers: missing, empty, oversized
- Test coverage >= 80%, no real disk operations
