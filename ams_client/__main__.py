"""Allow executing the package directly via `python -m ams_client`."""

from .main import main

if __name__ == "__main__":
    raise SystemExit(main())
