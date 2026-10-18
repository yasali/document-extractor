"""Side-effect-free CLI help for the initial package scaffold."""

import argparse
from collections.abc import Sequence


def main(argv: Sequence[str] | None = None) -> int:
    """Display help; processing commands arrive in later approved tasks."""
    parser = argparse.ArgumentParser(
        prog="extract-workbench",
        description="Local document extraction workbench.",
        epilog="Only CLI help is available in this scaffold.",
    )
    parser.parse_args(argv)
    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
