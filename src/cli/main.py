"""CLI main entry point for referral anomaly detector."""

import sys

from src.cli.commands import cli


def main():
    """Main entry point for the CLI."""
    cli(sys.argv[1:] if len(sys.argv) > 1 else ["--help"])


if __name__ == "__main__":
    main()