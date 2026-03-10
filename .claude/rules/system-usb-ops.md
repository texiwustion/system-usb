# System USB Disk Operations Rules

## Disk Safety (CRITICAL)

- NEVER operate on disk0 or disk1 — these are always system disks on macOS
- ALWAYS call `diskutil list` to enumerate disks; parse output programmatically
- ALWAYS show the user: disk identifier, name, size, partition scheme BEFORE any write
- REQUIRE explicit confirmation (type disk identifier to confirm, not just y/n)
- Unmount all volumes on target disk before writing: `diskutil unmountDisk /dev/diskN`
- Use `/dev/rdiskN` (raw disk) for dd operations — 2-10x faster than `/dev/diskN`
- After writing, eject disk cleanly: `diskutil eject /dev/diskN`

## Image Format Handling

- Detect format via `file` command and magic bytes, not just extension
- Supported input formats: ISO (9660), DMG (UDIF), IMG (raw disk image)
- Use `hdiutil imageinfo` for detailed DMG/ISO metadata
- Conversion chain: `hdiutil convert -format UDRW -o output.dmg input.iso`

## macOS Installer Specifics

- Official path: `/Applications/Install macOS *.app/Contents/Resources/createinstallmedia`
- Requires: `--volume /Volumes/USB_NAME --nointeraction`
- For older macOS: support `asr restore --source image.dmg --target /dev/diskN --erase`
- Verify installer app exists and is not corrupted before proceeding

## Windows Installer Specifics

- UEFI boot requires FAT32 or exFAT partition
- `install.wim` often > 4GB; FAT32 has 4GB file limit
- Strategy: use exFAT for single-partition UEFI, or split WIM with wimlib
- Must copy all ISO contents preserving directory structure
- Verify `bootmgfw.efi` exists in `EFI/Boot/` after copy

## Linux Installer Specifics

- Most modern Linux ISOs are hybrid (isohybrid) — dd works directly
- Verify hybrid status: `file image.iso` should show both "ISO 9660" and "MBR boot sector"
- For non-hybrid ISOs: mount, copy contents, install bootloader (syslinux/GRUB)
- Persistence partition is optional; document but don't implement in v1

## Subprocess Discipline

- All external commands go through a single `run_cmd()` wrapper
- Log every command before execution (at DEBUG level)
- Capture both stdout and stderr
- Set reasonable timeouts (dd can take 30+ minutes for large images)
- Use `pv` or manual progress tracking for long operations when available
- Never use `shell=True` in subprocess calls — always pass command as list

## Error Messages

- Include the actual system error in user-facing messages
- Suggest specific remediation: "Try: sudo diskutil unmountDisk /dev/disk4"
- Distinguish between permission errors (need sudo) and genuine failures
