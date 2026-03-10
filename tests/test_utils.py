from __future__ import annotations

from unittest.mock import MagicMock

from system_usb.utils import run_cmd


def test_run_cmd_without_sudo(monkeypatch) -> None:
    mock_run = MagicMock(return_value=MagicMock(returncode=0, stdout="ok", stderr=""))
    monkeypatch.setattr("system_usb.utils.subprocess.run", mock_run)

    run_cmd(["echo", "hello"])

    mock_run.assert_called_once_with(
        ["echo", "hello"],
        check=True,
        capture_output=True,
        text=True,
    )


def test_run_cmd_with_sudo_prepends_sudo(monkeypatch) -> None:
    mock_run = MagicMock(return_value=MagicMock(returncode=0, stdout="ok", stderr=""))
    monkeypatch.setattr("system_usb.utils.subprocess.run", mock_run)

    run_cmd(["dd", "if=a", "of=b"], sudo=True)

    mock_run.assert_called_once_with(
        ["sudo", "dd", "if=a", "of=b"],
        check=True,
        capture_output=True,
        text=True,
    )
