"""Tests for CLI main module."""

import sys
from unittest.mock import patch

import pytest
from click.testing import CliRunner

from src.cli.main import cli, main


class TestCliMain:
    """Tests for cli main function."""

    def test_cli_main_help(self):
        """Test that main CLI help works."""
        runner = CliRunner()
        result = runner.invoke(cli, ["--help"])
        assert result.exit_code == 0
        assert "referral-anomaly-detector" in result.output.lower() or "import" in result.output.lower()

    def test_main_function_calls_cli(self):
        """Test that main() function calls cli with sys.argv."""
        # Mock sys.argv to simulate direct invocation
        # Click calls sys.exit() in standalone mode, so we expect SystemExit
        with patch.object(sys, 'argv', ['referral-anomaly-detector', '--help']):
            with pytest.raises(SystemExit) as exc_info:
                main()
            assert exc_info.value.code == 0

    def test_main_function_default_args(self):
        """Test that main() uses --help when no arguments."""
        # When sys.argv has only the script name, main() should call cli with ["--help"]
        with patch.object(sys, 'argv', ['referral-anomaly-detector']):
            with pytest.raises(SystemExit) as exc_info:
                main()
            assert exc_info.value.code == 0
