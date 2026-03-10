from click.testing import CliRunner

from system_usb.cli import main


def test_inspect_command_is_registered() -> None:
    runner = CliRunner()

    result = runner.invoke(main, ["--help"])

    assert result.exit_code == 0
    assert "inspect" in result.output
