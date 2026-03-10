# Inspect Command Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Build a read-only `system-usb inspect` command for macOS that lists disks, defaults to external disks, supports `--all`, `--disk`, and `--json`, and classifies likely installer media.

**Architecture:** The CLI will delegate to a disk service built on top of `diskutil` plist output. Parsing, filtering, and classification stay in `disk.py`, while command execution remains in `utils.py`. Tests will drive the implementation from parsing, to classification, to CLI output.

**Tech Stack:** Python 3.10+, click, pytest, plistlib, dataclasses

---

### Task 1: Bootstrap package and command runner

**Files:**
- Create: `src/system_usb/__init__.py`
- Create: `src/system_usb/utils.py`
- Create: `src/system_usb/cli.py`
- Create: `tests/conftest.py`
- Test: `tests/test_cli.py`

**Step 1: Write the failing test**

Add a CLI smoke test in `tests/test_cli.py` asserting the command group exists and `inspect` is registered.

**Step 2: Run test to verify it fails**

Run: `pytest tests/test_cli.py -v`
Expected: FAIL because package and CLI files do not exist.

**Step 3: Write minimal implementation**

Create the package, add a click group, register an `inspect` command placeholder, and add a subprocess wrapper in `utils.py`.

**Step 4: Run test to verify it passes**

Run: `pytest tests/test_cli.py -v`
Expected: PASS

**Step 5: Commit**

```bash
git add src/system_usb/__init__.py src/system_usb/utils.py src/system_usb/cli.py tests/conftest.py tests/test_cli.py
git commit -m "feat: bootstrap inspect cli"
```

### Task 2: Parse and filter macOS disk metadata

**Files:**
- Create: `src/system_usb/disk.py`
- Test: `tests/test_disk.py`

**Step 1: Write the failing test**

Add tests for:
- parsing `diskutil list -plist`
- parsing `diskutil info -plist`
- default filtering to external disks
- selecting a specific `diskN`

**Step 2: Run test to verify it fails**

Run: `pytest tests/test_disk.py -v`
Expected: FAIL because `disk.py` functionality is missing.

**Step 3: Write minimal implementation**

Add frozen dataclasses for disks and volumes, a reader that uses `plistlib`, and selection/filtering functions.

**Step 4: Run test to verify it passes**

Run: `pytest tests/test_disk.py -v`
Expected: PASS

**Step 5: Commit**

```bash
git add src/system_usb/disk.py tests/test_disk.py
git commit -m "feat: parse and filter diskutil metadata"
```

### Task 3: Add installer classification heuristics

**Files:**
- Modify: `src/system_usb/disk.py`
- Test: `tests/test_disk.py`

**Step 1: Write the failing test**

Add tests covering classification as:
- `windows-installer`
- `linux-installer`
- `macos-installer`
- `generic-data`
- `unknown`

**Step 2: Run test to verify it fails**

Run: `pytest tests/test_disk.py -v`
Expected: FAIL on missing or incorrect classification.

**Step 3: Write minimal implementation**

Implement conservative heuristics from disk and volume metadata only.

**Step 4: Run test to verify it passes**

Run: `pytest tests/test_disk.py -v`
Expected: PASS

**Step 5: Commit**

```bash
git add src/system_usb/disk.py tests/test_disk.py
git commit -m "feat: classify installer media types"
```

### Task 4: Render inspect output in text and JSON

**Files:**
- Modify: `src/system_usb/cli.py`
- Test: `tests/test_cli.py`

**Step 1: Write the failing test**

Add CLI tests for:
- default text output
- `--all`
- `--disk diskN`
- `--json`
- unknown disk error handling

**Step 2: Run test to verify it fails**

Run: `pytest tests/test_cli.py -v`
Expected: FAIL because output behavior is incomplete.

**Step 3: Write minimal implementation**

Wire the CLI to the disk service and implement text and JSON renderers.

**Step 4: Run test to verify it passes**

Run: `pytest tests/test_cli.py -v`
Expected: PASS

**Step 5: Commit**

```bash
git add src/system_usb/cli.py tests/test_cli.py
git commit -m "feat: add inspect output modes"
```

### Task 5: Run full validation and polish

**Files:**
- Modify: `src/system_usb/*.py`
- Modify: `tests/*.py`
- Optional: `README.md`

**Step 1: Write the failing test**

If any acceptance gap remains, add one focused regression test first.

**Step 2: Run test to verify it fails**

Run: `pytest --cov=src/system_usb --cov-report=term-missing`
Expected: either a failing regression or missing behavior to address.

**Step 3: Write minimal implementation**

Fix only the validated gap, then run formatting/lint/type checks.

**Step 4: Run test to verify it passes**

Run:
- `pytest --cov=src/system_usb --cov-report=term-missing`
- `ruff check .`
- `mypy src`

Expected: all pass.

**Step 5: Commit**

```bash
git add -A
git commit -m "feat: complete inspect command MVP"
```
