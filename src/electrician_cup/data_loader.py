"""Data discovery, parsing, validation, and export pipeline."""

from __future__ import annotations

import json
import shutil
from datetime import datetime
from pathlib import Path
from zipfile import ZipFile

import pandas as pd

from electrician_cup.constants import (
    AUTO_SOURCE_CANDIDATES,
    DOCS_DIR,
    INTERIM_DIR,
    PROJECT_ROOT,
    PROCESSED_DATASET_FILES,
    PROCESSED_DIR,
    RAW_ATTACHMENT_NAMES,
    RAW_DIR,
)
from electrician_cup.preprocessing import (
    add_hour_index,
    expand_buy_price_schedule,
    melt_parameter_table,
)
from electrician_cup.validation import summarize_dataset

try:
    from pypdf import PdfReader
except ImportError:  # pragma: no cover - dependency is declared but keep fallback
    PdfReader = None


def discover_source_path(source_path: str | Path | None = None) -> Path | None:
    """Discover a usable raw data source directory or zip file."""
    candidates: list[Path] = []
    if source_path is not None:
        candidates.append(Path(source_path))
    candidates.extend(AUTO_SOURCE_CANDIDATES)

    for candidate in candidates:
        if not candidate.exists():
            continue
        if candidate.is_file() and candidate.suffix.lower() == ".zip":
            return candidate
        if candidate.is_dir():
            child_names = {item.name for item in candidate.iterdir()}
            if RAW_ATTACHMENT_NAMES["problem_statement_pdf"] in child_names:
                return candidate
    return None


def copy_or_extract_raw_materials(source_path: Path, raw_dir: Path = RAW_DIR) -> Path:
    """Copy or extract raw competition materials into ``data/raw``."""
    raw_dir.mkdir(parents=True, exist_ok=True)

    if source_path.is_file() and source_path.suffix.lower() == ".zip":
        extract_dir = raw_dir / source_path.stem
        extract_dir.mkdir(parents=True, exist_ok=True)
        with ZipFile(source_path, "r") as archive:
            archive.extractall(extract_dir)
        return extract_dir

    destination_dir = raw_dir / source_path.name
    destination_dir.mkdir(parents=True, exist_ok=True)
    for file_path in source_path.iterdir():
        if file_path.is_file():
            shutil.copy2(file_path, destination_dir / file_path.name)
    return destination_dir


def locate_raw_attachment_files(raw_dir: Path = RAW_DIR) -> dict[str, Path]:
    """Locate required attachment files inside ``data/raw``."""
    search_roots = [raw_dir, raw_dir / "A题"]
    all_files = {}
    for root in search_roots:
        if not root.exists():
            continue
        for file_path in root.rglob("*"):
            if file_path.is_file():
                all_files[file_path.name] = file_path

    located = {}
    for attachment_id, filename in RAW_ATTACHMENT_NAMES.items():
        if filename in all_files:
            located[attachment_id] = all_files[filename]
    return located


def _parse_load_profile(path: Path) -> tuple[pd.DataFrame, dict[str, object]]:
    dataframe = pd.read_excel(path)
    dataframe = dataframe.rename(
        columns={"时段": "period", "典型日常规电负荷标幺功率": "load_pu"}
    )
    dataframe = add_hour_index(dataframe, "period")
    dataframe["load_pu"] = pd.to_numeric(dataframe["load_pu"], errors="coerce")
    dataset = dataframe[["hour", "period", "load_pu"]]
    metadata = {
        "dataset_id": "load_profile",
        "output_filename": PROCESSED_DATASET_FILES["load_profile"],
        "field_units": {"hour": "h index", "period": "text", "load_pu": "p.u."},
        "time_granularity": "1 h",
        "anomaly_rule": "0 <= load_pu <= 1",
        "anomaly_columns": ["load_pu"],
        "lower_bound": 0.0,
        "upper_bound": 1.0,
        "notes": "常规电负荷为标幺值，后续需结合题面峰值 6 MW 还原。",
    }
    return dataset, metadata


def _parse_typical_re_profile(path: Path) -> tuple[pd.DataFrame, dict[str, object]]:
    dataframe = pd.read_excel(path)
    dataframe = dataframe.rename(
        columns={"时段": "period", "风电标幺值": "wind_pu", "光伏标幺值": "pv_pu"}
    )
    dataframe = add_hour_index(dataframe, "period")
    for column in ["wind_pu", "pv_pu"]:
        dataframe[column] = pd.to_numeric(dataframe[column], errors="coerce")
    dataset = dataframe[["hour", "period", "wind_pu", "pv_pu"]]
    metadata = {
        "dataset_id": "typical_re_profile",
        "output_filename": PROCESSED_DATASET_FILES["typical_re_profile"],
        "field_units": {
            "hour": "h index",
            "period": "text",
            "wind_pu": "p.u.",
            "pv_pu": "p.u.",
        },
        "time_granularity": "1 h",
        "anomaly_rule": "0 <= wind_pu, pv_pu <= 1",
        "anomaly_columns": ["wind_pu", "pv_pu"],
        "lower_bound": 0.0,
        "upper_bound": 1.0,
        "notes": "用于问题一典型风光场景。",
    }
    return dataset, metadata


def _parse_wind_scenarios(path: Path) -> tuple[pd.DataFrame, dict[str, object]]:
    dataframe = pd.read_excel(path)
    rename_map = {"时段": "period"}
    for index in range(1, 7):
        rename_map[f"风电场景{index}"] = f"wind_scenario_{index}"
    dataframe = dataframe.rename(columns=rename_map)
    dataframe = add_hour_index(dataframe, "period")
    scenario_columns = [f"wind_scenario_{index}" for index in range(1, 7)]
    for column in scenario_columns:
        dataframe[column] = pd.to_numeric(dataframe[column], errors="coerce")
    dataset = dataframe[["hour", "period", *scenario_columns]]
    metadata = {
        "dataset_id": "wind_scenarios",
        "output_filename": PROCESSED_DATASET_FILES["wind_scenarios"],
        "field_units": {"hour": "h index", "period": "text", **{column: "p.u." for column in scenario_columns}},
        "time_granularity": "1 h",
        "anomaly_rule": "0 <= wind scenario values <= 1",
        "anomaly_columns": scenario_columns,
        "lower_bound": 0.0,
        "upper_bound": 1.0,
        "notes": "6 类风电典型场景，后续与光伏 4 场景组合为 24 个场景。",
    }
    return dataset, metadata


def _parse_pv_scenarios(path: Path) -> tuple[pd.DataFrame, dict[str, object]]:
    dataframe = pd.read_excel(path)
    rename_map = {"时段": "period"}
    for index in range(1, 5):
        rename_map[f"光伏场景{index}"] = f"pv_scenario_{index}"
    dataframe = dataframe.rename(columns=rename_map)
    dataframe = add_hour_index(dataframe, "period")
    scenario_columns = [f"pv_scenario_{index}" for index in range(1, 5)]
    for column in scenario_columns:
        dataframe[column] = pd.to_numeric(dataframe[column], errors="coerce")
    dataset = dataframe[["hour", "period", *scenario_columns]]
    metadata = {
        "dataset_id": "pv_scenarios",
        "output_filename": PROCESSED_DATASET_FILES["pv_scenarios"],
        "field_units": {"hour": "h index", "period": "text", **{column: "p.u." for column in scenario_columns}},
        "time_granularity": "1 h",
        "anomaly_rule": "0 <= pv scenario values <= 1",
        "anomaly_columns": scenario_columns,
        "lower_bound": 0.0,
        "upper_bound": 1.0,
        "notes": "4 类光伏典型场景。",
    }
    return dataset, metadata


def _parse_generation_hydrogen_params(path: Path) -> tuple[pd.DataFrame, dict[str, object]]:
    raw_table = pd.read_excel(path, header=None)
    dataset = melt_parameter_table(raw_table)
    metadata = {
        "dataset_id": "generation_hydrogen_params",
        "output_filename": PROCESSED_DATASET_FILES["generation_hydrogen_params"],
        "field_units": {
            "metric": "text",
            "component": "text",
            "raw_value": "text",
            "numeric_values": "text",
            "value_numeric": "mixed",
        },
        "time_granularity": "static parameter",
        "anomaly_rule": "参数表仅做结构化整理，不做统一数值阈值筛查",
        "anomaly_columns": [],
        "notes": "包含风电、光伏、碱性电解槽、PEM 电解槽的成本、寿命、效率等参数。",
    }
    return dataset, metadata


def _parse_storage_ammonia_params(path: Path) -> tuple[pd.DataFrame, dict[str, object]]:
    raw_table = pd.read_excel(path, header=None)
    dataset = melt_parameter_table(raw_table)
    metadata = {
        "dataset_id": "storage_ammonia_params",
        "output_filename": PROCESSED_DATASET_FILES["storage_ammonia_params"],
        "field_units": {
            "metric": "text",
            "component": "text",
            "raw_value": "text",
            "numeric_values": "text",
            "value_numeric": "mixed",
        },
        "time_granularity": "static parameter",
        "anomaly_rule": "参数表仅做结构化整理，不做统一数值阈值筛查",
        "anomaly_columns": [],
        "notes": "包含储能与合成氨装置投资、运维、寿命和能耗参数。",
    }
    return dataset, metadata


def _parse_buy_price(path: Path) -> tuple[list[tuple[pd.DataFrame, dict[str, object]]], pd.DataFrame]:
    schedule = pd.read_excel(path).rename(
        columns={"时段": "time_period", "分时电价（元/kWh）": "buy_price_yuan_per_kwh"}
    )
    schedule["buy_price_yuan_per_kwh"] = pd.to_numeric(
        schedule["buy_price_yuan_per_kwh"], errors="coerce"
    )
    hourly = expand_buy_price_schedule(schedule)
    schedule_metadata = {
        "dataset_id": "buy_price_schedule",
        "output_filename": PROCESSED_DATASET_FILES["buy_price_schedule"],
        "field_units": {
            "time_period": "text",
            "buy_price_yuan_per_kwh": "yuan/kWh",
        },
        "time_granularity": "time-band definition",
        "anomaly_rule": "buy_price_yuan_per_kwh >= 0",
        "anomaly_columns": ["buy_price_yuan_per_kwh"],
        "lower_bound": 0.0,
        "upper_bound": None,
        "notes": "原始分时电价表。",
    }
    hourly_metadata = {
        "dataset_id": "buy_price_hourly",
        "output_filename": PROCESSED_DATASET_FILES["buy_price_hourly"],
        "field_units": {
            "hour": "h index",
            "price_band": "text",
            "buy_price_yuan_per_kwh": "yuan/kWh",
        },
        "time_granularity": "1 h",
        "anomaly_rule": "buy_price_yuan_per_kwh >= 0",
        "anomaly_columns": ["buy_price_yuan_per_kwh"],
        "lower_bound": 0.0,
        "upper_bound": None,
        "notes": "由附件 7 扩展得到的 24 小时分时电价序列。",
    }
    return [(schedule, schedule_metadata), (hourly, hourly_metadata)], hourly


def _parse_sell_price(path: Path) -> tuple[pd.DataFrame, dict[str, object]]:
    dataframe = pd.read_excel(path).rename(
        columns={
            "电源类型": "source_type",
            "上网电价（元/kWh）": "sell_price_yuan_per_kwh",
            "说明": "note",
        }
    )
    dataframe["sell_price_yuan_per_kwh"] = pd.to_numeric(
        dataframe["sell_price_yuan_per_kwh"], errors="coerce"
    )
    metadata = {
        "dataset_id": "sell_price_table",
        "output_filename": PROCESSED_DATASET_FILES["sell_price_table"],
        "field_units": {
            "source_type": "text",
            "sell_price_yuan_per_kwh": "yuan/kWh",
            "note": "text",
        },
        "time_granularity": "static parameter",
        "anomaly_rule": "sell_price_yuan_per_kwh >= 0",
        "anomaly_columns": ["sell_price_yuan_per_kwh"],
        "lower_bound": 0.0,
        "upper_bound": None,
        "notes": "风电与光伏余电上网电价。",
    }
    return dataframe, metadata


def _extract_pdf_text(pdf_path: Path, output_path: Path) -> str:
    """Extract problem statement text for local verification."""
    if PdfReader is None:
        return "pypdf 未安装，未提取 PDF 文本。"
    reader = PdfReader(str(pdf_path))
    text = "\n\n".join((page.extract_text() or "").strip() for page in reader.pages)
    output_path.write_text(text, encoding="utf-8")
    return text


def _markdown_table(headers: list[str], rows: list[list[object]]) -> str:
    """Render a compact Markdown table."""
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join(["---"] * len(headers)) + " |",
    ]
    for row in rows:
        lines.append("| " + " | ".join(str(value) for value in row) + " |")
    return "\n".join(lines)


def _write_data_description(
    raw_inventory: pd.DataFrame,
    quality_summary: pd.DataFrame,
    source_label: str,
    missing_attachments: list[str],
) -> None:
    """Write ``docs/02_data_description.md`` from processed metadata."""
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M")
    raw_rows = raw_inventory[["attachment_id", "file_name", "file_type", "size_bytes", "path"]].values.tolist()
    quality_rows = quality_summary[
        [
            "dataset_id",
            "output_filename",
            "rows",
            "columns",
            "time_granularity",
            "missing_values",
            "anomaly_count",
        ]
    ].values.tolist()

    sections = [
        "# 数据说明",
        "",
        "## 原始数据接入概况",
        f"- 生成时间：{timestamp}",
        f"- 项目内原始数据目录：`{source_label}`",
        f"- 已识别原始附件数量：{len(raw_inventory)}",
        f"- 缺失附件：{', '.join(missing_attachments) if missing_attachments else '无'}",
        "",
        "## 原始附件清单",
        _markdown_table(
            ["附件ID", "文件名", "类型", "大小(B)", "路径"],
            raw_rows,
        ),
        "",
        "## 处理结果清单",
        _markdown_table(
            ["数据集", "输出文件", "行数", "列数", "时间粒度", "缺失值", "异常值"],
            quality_rows,
        ),
        "",
        "## 各附件数据口径说明",
    ]

    for _, row in quality_summary.iterrows():
        sections.extend(
            [
                "",
                f"### {row['dataset_id']}",
                f"- 输出文件：`data/processed/{row['output_filename']}`",
                f"- 字段与单位：{row['field_units']}",
                f"- 时间粒度：{row['time_granularity']}",
                f"- 缺失值检查：{row['missing_values']} 个",
                f"- 异常值检查：规则 `{row['anomaly_rule']}`，异常 {row['anomaly_count']} 个",
                f"- 备注：{row['notes']}",
            ]
        )

    (DOCS_DIR / "02_data_description.md").write_text("\n".join(sections), encoding="utf-8")


def run_data_pipeline(source_path: str | Path | None = None, copy_source: bool = True) -> dict[str, object]:
    """Run the full raw-data extraction and processed-data export pipeline."""
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    INTERIM_DIR.mkdir(parents=True, exist_ok=True)

    discovered_source = discover_source_path(source_path)
    working_raw_root: Path | None = None
    if discovered_source is not None and copy_source:
        working_raw_root = copy_or_extract_raw_materials(discovered_source, RAW_DIR)

    raw_files = locate_raw_attachment_files(RAW_DIR)
    missing_attachments = [
        attachment_id
        for attachment_id in RAW_ATTACHMENT_NAMES
        if attachment_id not in raw_files
    ]

    raw_inventory_records = []
    for attachment_id, file_path in raw_files.items():
        raw_inventory_records.append(
            {
                "attachment_id": attachment_id,
                "file_name": file_path.name,
                "file_type": file_path.suffix.lower(),
                "size_bytes": int(file_path.stat().st_size),
                "path": str(file_path.relative_to(PROJECT_ROOT)),
            }
        )
    raw_inventory = pd.DataFrame(raw_inventory_records).sort_values("attachment_id")
    raw_inventory.to_csv(
        PROCESSED_DIR / PROCESSED_DATASET_FILES["raw_file_inventory"],
        index=False,
        encoding="utf-8-sig",
    )

    quality_records: list[dict[str, object]] = []
    manifest: dict[str, str] = {}

    parser_map = {
        "attachment1_load_curve": _parse_load_profile,
        "attachment2_typical_re_curve": _parse_typical_re_profile,
        "attachment3_wind_scenarios": _parse_wind_scenarios,
        "attachment4_pv_scenarios": _parse_pv_scenarios,
        "attachment5_generation_hydrogen_params": _parse_generation_hydrogen_params,
        "attachment6_storage_ammonia_params": _parse_storage_ammonia_params,
        "attachment8_sell_price": _parse_sell_price,
    }

    for attachment_id, parser in parser_map.items():
        if attachment_id not in raw_files:
            continue
        dataset, metadata = parser(raw_files[attachment_id])
        output_path = PROCESSED_DIR / metadata["output_filename"]
        dataset.to_csv(output_path, index=False, encoding="utf-8-sig")
        quality_records.append(
            summarize_dataset(
                dataset_id=metadata["dataset_id"],
                dataframe=dataset,
                output_filename=metadata["output_filename"],
                field_units=metadata["field_units"],
                time_granularity=metadata["time_granularity"],
                anomaly_rule=metadata["anomaly_rule"],
                anomaly_columns=metadata.get("anomaly_columns"),
                lower_bound=metadata.get("lower_bound"),
                upper_bound=metadata.get("upper_bound"),
                notes=metadata.get("notes", ""),
            )
        )
        manifest[metadata["dataset_id"]] = str(output_path.relative_to(PROJECT_ROOT))

    if "attachment7_buy_price" in raw_files:
        price_datasets, _ = _parse_buy_price(raw_files["attachment7_buy_price"])
        for dataset, metadata in price_datasets:
            output_path = PROCESSED_DIR / metadata["output_filename"]
            dataset.to_csv(output_path, index=False, encoding="utf-8-sig")
            quality_records.append(
                summarize_dataset(
                    dataset_id=metadata["dataset_id"],
                    dataframe=dataset,
                    output_filename=metadata["output_filename"],
                    field_units=metadata["field_units"],
                    time_granularity=metadata["time_granularity"],
                    anomaly_rule=metadata["anomaly_rule"],
                    anomaly_columns=metadata.get("anomaly_columns"),
                    lower_bound=metadata.get("lower_bound"),
                    upper_bound=metadata.get("upper_bound"),
                    notes=metadata.get("notes", ""),
                )
            )
            manifest[metadata["dataset_id"]] = str(output_path.relative_to(PROJECT_ROOT))

    if "problem_statement_pdf" in raw_files:
        pdf_text_path = INTERIM_DIR / "problem_statement_text.txt"
        _extract_pdf_text(raw_files["problem_statement_pdf"], pdf_text_path)

    quality_summary = pd.DataFrame(quality_records).sort_values("dataset_id")
    quality_summary.to_csv(
        PROCESSED_DIR / PROCESSED_DATASET_FILES["data_quality_summary"],
        index=False,
        encoding="utf-8-sig",
    )

    manifest_path = PROCESSED_DIR / PROCESSED_DATASET_FILES["processed_manifest"]
    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    _write_data_description(
        raw_inventory=raw_inventory,
        quality_summary=quality_summary,
        source_label=str(
            (working_raw_root or RAW_DIR).relative_to(PROJECT_ROOT)
        ),
        missing_attachments=missing_attachments,
    )

    return {
        "source_path": str(discovered_source) if discovered_source is not None else None,
        "raw_inventory_path": str(PROCESSED_DIR / PROCESSED_DATASET_FILES["raw_file_inventory"]),
        "quality_summary_path": str(PROCESSED_DIR / PROCESSED_DATASET_FILES["data_quality_summary"]),
        "manifest_path": str(manifest_path),
        "missing_attachments": missing_attachments,
    }


def load_processed_dataset(dataset_id: str, processed_dir: Path = PROCESSED_DIR) -> pd.DataFrame:
    """Load one processed dataset by its standardized identifier."""
    if dataset_id not in PROCESSED_DATASET_FILES:
        raise KeyError(f"未知数据集标识: {dataset_id}")
    file_path = processed_dir / PROCESSED_DATASET_FILES[dataset_id]
    if not file_path.exists():
        raise FileNotFoundError(f"找不到处理后数据文件: {file_path}")
    return pd.read_csv(file_path)
