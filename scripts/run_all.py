"""Run the full reproducible workflow for the final paper support package."""

from __future__ import annotations

import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
CHECK_DIR = PROJECT_ROOT / "reports" / "checks"


STAGES = [
    ("00_prepare_data.py", "阶段 00：重建处理数据"),
    ("01_run_all_models.py", "阶段 01：运行问题一至问题四模型"),
    ("02_generate_tables.py", "阶段 02：生成核心表格"),
    ("03_generate_figures.py", "阶段 03：生成最终论文图"),
    ("05_validate_results.py", "阶段 05：执行一致性检查与灵敏度分析"),
    ("04_generate_paper_assets.py", "阶段 04：生成论文草稿与公式文档"),
]


def run_stage(script_name: str, label: str) -> dict[str, object]:
    """Run one pipeline stage and capture its console output."""

    script_path = PROJECT_ROOT / "scripts" / script_name
    completed = subprocess.run(
        [sys.executable, str(script_path)],
        cwd=PROJECT_ROOT,
        capture_output=True,
        text=False,
    )
    stdout_text = completed.stdout.decode("utf-8", errors="replace").strip()
    stderr_text = completed.stderr.decode("utf-8", errors="replace").strip()
    if completed.returncode != 0:
        raise RuntimeError(
            f"{label}失败。\nSTDOUT:\n{stdout_text}\nSTDERR:\n{stderr_text}"
        )
    return {
        "script": script_name,
        "label": label,
        "returncode": completed.returncode,
        "stdout": stdout_text,
    }


def main() -> int:
    """Run the full workflow and persist a pipeline log."""

    CHECK_DIR.mkdir(parents=True, exist_ok=True)
    records = []
    for script_name, label in STAGES:
        records.append(run_stage(script_name, label))

    log_lines = [
        "# 全流程运行日志",
        "",
        f"- 运行时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        f"- 运行目录：`{PROJECT_ROOT}`",
        "",
    ]
    for record in records:
        log_lines.extend(
            [
                f"## {record['label']}",
                "",
                f"- 脚本：`scripts/{record['script']}`",
                f"- 返回码：`{record['returncode']}`",
                "",
                "```json",
                record["stdout"] or "{}",
                "```",
                "",
            ]
        )
    (CHECK_DIR / "pipeline_run_log.md").write_text("\n".join(log_lines), encoding="utf-8")

    payload = {
        "stage_count": len(records),
        "log_file": str(CHECK_DIR / "pipeline_run_log.md"),
        "final_paper_draft": str(PROJECT_ROOT / "reports" / "paper" / "final_paper_draft.md"),
    }
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
