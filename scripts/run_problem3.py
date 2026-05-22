"""Run the continuous-load scheduling model for problem three."""

from __future__ import annotations

import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from electrician_cup.models.continuous_dispatch import run_problem3


def main() -> int:
    """Execute problem three and print the summary table as JSON."""
    outputs = run_problem3()
    print(
        json.dumps(
            outputs["summary"].to_dict(orient="records"),
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
