"""Stage 00: refresh processed datasets from raw competition files."""

from __future__ import annotations

import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from electrician_cup.data_loader import run_data_pipeline


def main() -> int:
    """Rebuild processed data from the existing raw-data directory."""

    summary = run_data_pipeline(copy_source=False)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
