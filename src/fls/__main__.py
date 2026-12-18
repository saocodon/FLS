"""Spawn-safe command-line entry point."""
from multiprocessing import freeze_support


def main() -> int:
    freeze_support()
    from fls.application import main as application_main

    return application_main()


if __name__ == "__main__":
    raise SystemExit(main())
