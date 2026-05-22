"""Extract and standardize the raw Electrician Cup A-problem data files."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from electrician_cup.data_loader import run_data_pipeline


def build_argument_parser() -> argparse.ArgumentParser:
    """Build the command-line interface for the data extraction script."""
    parser = argparse.ArgumentParser(description="提取并标准化电工杯 A 题原始数据")
    parser.add_argument(
        "--source-path",
        type=str,
        default=None,
        help="原始数据来源路径，可为目录或 A题.zip 文件路径。",
    )
    parser.add_argument(
        "--skip-copy",
        action="store_true",
        help="只扫描 data/raw，不从外部来源复制或解压数据。",
    )
    return parser


def main() -> int:
    """Run the extraction pipeline and print a compact summary."""
    args = build_argument_parser().parse_args()
    summary = run_data_pipeline(
        source_path=args.source_path,
        copy_source=not args.skip_copy,
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
