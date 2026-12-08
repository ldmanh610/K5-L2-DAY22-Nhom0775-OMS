"""Allow execution via ``python -m src.oms_qc_suite``."""

from __future__ import annotations

from src.oms_qc_suite.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
