---
paths:
  - "**/*.py"
  - "**/*.pyi"
---
# Python Testing

> This file extends [common/testing.md](../common/testing.md) with Python specific content.

## Framework

Use **pytest** as the testing framework, always invoked through **uv**.

## CRITICAL: Command Prefix

**NEVER** run bare `pytest`, `python -m pytest`, or `python` commands.
**ALWAYS** use `uv run` prefix:

```bash
# Correct
uv run pytest
uv run pytest --cov=src --cov-report=term-missing
uv run pytest tests/test_disk.py -v
uv run python -c "..."

# WRONG — will fail with "command not found"
pytest
python -m pytest
python
```

`uv run` auto-discovers `.venv/` and runs the command inside it.

## Coverage

```bash
uv run pytest --cov=src --cov-report=term-missing
```

## Test Organization

Use `pytest.mark` for test categorization:

```python
import pytest

@pytest.mark.unit
def test_calculate_total():
    ...

@pytest.mark.integration
def test_database_connection():
    ...
```

## Reference

See skill: `python-testing` for detailed pytest patterns and fixtures.
