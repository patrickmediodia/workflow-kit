"""Compatibility imports for the original __main__ module."""

from workflow_kit.monitoring import cli

main = cli.main


if __name__ == "__main__":
    main()
