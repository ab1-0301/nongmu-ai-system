"""数据管理 API"""
import csv
import datetime as dt
import io
import json
import os
import re
import sys
import tempfile
import zipfile
from pathlib import Path
from typing import Any, Literal, Optional
import xml.etree.ElementTree as ET

from app.core.config import BASE_DIR as U300
DEMO = os.path.join(U300, "demo_app")
DATA_DIR = os.path.join(U300, "data")
USER_UPLOADS_DIR = os.path.join(DATA_DIR, "user_uploads")
sys.path.insert(0, DEMO)

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
import traceback

from data_desensitizer import desensitize_demo_data
from data_gateway import DataGateway
from app.core.auth import require_roles

router = APIRouter()

SUPPORTED_EXTENSIONS = {".csv", ".tsv", ".txt", ".json", ".xlsx"}


def _auto_analyze(dataset: str, livestock: str, file_path: str = None) -> dict:
    """上传数据后自动调用 Agent 分析，返回环境评估和行动建议"""
    try:
        from app.api.agents_api import get_agent
        agent = get_agent()

        # 优先使用上传的文件路径
        if file_path and os.path.exists(file_path):
            scene = agent._tool_registry.execute("extract_scene_from_file", {"file_path": file_path})
        else:
            # 尝试用 user_uploads/latest 中的文件
            user_env = os.path.join(USER_UPLOADS_DIR, "environment_readings.csv")
            if os.path.exists(user_env):
                scene = agent._tool_registry.execute("extract_scene_from_file", {"file_path": user_env})
            else:
                # 回退到预设数据源
                use_dataset = dataset
                scene = agent._tool_registry.execute("extract_scene", {"dataset": use_dataset})
                if "error" in scene and livestock:
                    scene = agent._tool_registry.execute("extract_scene", {"dataset": livestock})
                    if "error" not in scene:
                        use_dataset = livestock

        use_dataset = scene.get("dataset", dataset)

        # 2. 场景匹配
        match = agent._tool_registry.execute("match_scene", {"dataset": use_dataset})

        # 3. 漂移检测
        drift = agent._tool_registry.execute("detect_drift", {"dataset": use_dataset})

        return {
            "status": "analyzed",
            "livestock": scene.get("livestock", livestock),
            "season": scene.get("season", "unknown"),
            "risk_profile": scene.get("risk_profile", "normal"),
            "environment": {
                "temp_avg": scene.get("temp_avg", 0),
                "humidity_avg": scene.get("humidity_avg", 0),
                "ammonia_avg": scene.get("ammonia_avg", 0),
                "ammonia_trend": scene.get("ammonia_trend", "stable"),
            },
            "match": {
                "method": match.get("match_method", "none"),
                "score": match.get("score", 0),
                "workflow_id": match.get("workflow_id", ""),
            },
            "drift": {
                "status": drift.get("status", "unknown"),
                "score": drift.get("drift_score", 0),
                "summary": drift.get("summary", drift.get("message", "")),
                "opt_id": drift.get("opt_id", ""),
            },
            "advice": _generate_advice(scene, drift),
        }
    except Exception as e:
        traceback.print_exc()
        return {"status": "error", "reason": str(e)}


def _generate_advice(scene: dict, drift: dict) -> dict:
    """根据场景和分析结果生成行动建议"""
    risk = scene.get("risk_profile", "normal")
    trend = scene.get("ammonia_trend", "stable")
    drift_status = drift.get("status", "unknown")
    ammonia = scene.get("ammonia_avg", 0)

    recommendations = []
    if risk == "high_risk":
        recommendations.append("⚠️ 高风险状态：建议立即检查通风设备并降低氨气浓度")
    if risk == "attention":
        recommendations.append("⚡ 需关注：氨气或温度接近阈值，建议增加监测频率")
    if trend == "rising":
        recommendations.append(f"📈 氨气呈上升趋势（当前{ammonia}ppm），建议检查粪便清理周期")
    if drift_status == "auto_evolved":
        recommendations.append(f"🧬 自动进化完成：{drift.get('message', '工作流已更新')}")
    if drift_status == "no_baseline":
        recommendations.append("📋 首次分析该数据集，已自动生成初始工作流模板")
    if drift_status == "drift_detected":
        recommendations.append(f"🔄 检测到场景漂移(评分{drift.get('drift_score',0)})，已自动生成优化方案")

    if not recommendations:
        recommendations.append("✅ 当前环境稳定可控，维持现有管理方案")

    return {
        "level": "critical" if risk == "high_risk" else "warning" if risk == "attention" or drift_status == "drift_detected" else "normal",
        "summary": f"风险: {risk}, 氨气趋势: {trend}, 场景漂移: {drift_status}",
        "recommendations": recommendations,
    }
ENVIRONMENT_FIELDS = [
    "date",
    "farm_id",
    "barn_id",
    "temp_out_c",
    "rh_out_pct",
    "wind_out_m_s",
    "rain_mm",
    "temp_in_c",
    "rh_in_pct",
    "ammonia_ppm",
    "heat_index_proxy",
    "co2_ppm",
    "light_hours",
]
FEEDING_FIELDS = [
    "date",
    "farm_id",
    "barn_id",
    "feed_kg",
    "water_l",
    "mortality_count",
    "egg_production",
    "avg_egg_weight_g",
    "feed_conversion_g_per_egg",
]
HEADER_ALIASES = {
    "date": {"date", "日期", "采集日期", "监测日期", "day", "record_date"},
    "farm_id": {"farm_id", "farm", "farmid", "farm_code", "场区", "场区id", "养殖场", "猪场"},
    "barn_id": {"barn_id", "barn", "barnid", "barn_code", "栏舍", "栋舍", "猪舍", "棚舍", "舍id", "栋舍id"},
    "temp_out_c": {"temp_out_c", "outdoor_temp", "outside_temp", "外温", "室外温度", "室外温度c"},
    "rh_out_pct": {"rh_out_pct", "outdoor_humidity", "outside_humidity", "室外湿度", "外湿"},
    "wind_out_m_s": {"wind_out_m_s", "wind_speed", "室外风速", "风速"},
    "rain_mm": {"rain_mm", "rainfall", "降雨", "降雨量"},
    "temp_in_c": {"temp_in_c", "indoor_temp", "inside_temp", "室内温度", "棚内温度", "舍内温度", "温度"},
    "rh_in_pct": {"rh_in_pct", "indoor_humidity", "inside_humidity", "室内湿度", "棚内湿度", "舍内湿度", "湿度"},
    "ammonia_ppm": {"ammonia_ppm", "ammonia", "nh3", "氨气", "氨气浓度", "氨浓度"},
    "heat_index_proxy": {"heat_index_proxy", "thvi", "heat_index", "热应激指数", "热负荷指数"},
    "co2_ppm": {"co2_ppm", "co2", "二氧化碳", "二氧化碳浓度"},
    "light_hours": {"light_hours", "light_hour", "光照时长", "光照小时"},
    "feed_kg": {"feed_kg", "feed", "饲料量", "采食量", "喂料量"},
    "water_l": {"water_l", "water", "饮水量", "用水量"},
    "mortality_count": {"mortality_count", "mortality", "死亡数", "死淘数"},
    "egg_production": {"egg_production", "eggs", "产蛋数", "产蛋量"},
    "avg_egg_weight_g": {"avg_egg_weight_g", "egg_weight", "平均蛋重", "蛋重"},
    "feed_conversion_g_per_egg": {
        "feed_conversion_g_per_egg",
        "feed_conversion",
        "料蛋比",
        "料蛋比g",
    },
}
XML_NS = {
    "main": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
}


class SensorPushRequest(BaseModel):
    dataset: str = "uploads"
    livestock: str = "pig"
    date: str = ""
    farm_id: str = Field(..., min_length=1)
    barn_id: str = Field(..., min_length=1)
    temp_in_c: float = 0
    rh_in_pct: float = 0
    ammonia_ppm: float = 0
    co2_ppm: Optional[float] = None
    light_hours: Optional[float] = None


class ManualEntryRequest(BaseModel):
    dataset: str = "uploads"
    livestock: str = "pig"
    record_type: Literal["environment", "feeding"]
    data: dict[str, Any]


def _normalize_header(value: str) -> str:
    text = str(value or "").replace("\ufeff", "").strip().lower()
    text = text.replace("℃", "c").replace("°c", "c").replace("%", "pct")
    text = re.sub(r"[：:]+", "_", text)
    text = re.sub(r"[\s\-()/\\\[\]{}]+", "_", text)
    text = re.sub(r"[^0-9a-zA-Z_\u4e00-\u9fff]+", "_", text)
    return re.sub(r"_+", "_", text).strip("_")


ALIAS_TO_FIELD = {
    _normalize_header(alias): canonical
    for canonical, aliases in HEADER_ALIASES.items()
    for alias in aliases | {canonical}
}


def _safe_stem(filename: str) -> str:
    stem = Path(filename or "upload").stem
    stem = re.sub(r"[^0-9a-zA-Z_\u4e00-\u9fff-]+", "_", stem).strip("_")
    return stem or "upload"


def _read_text_file(path: str) -> str:
    for encoding in ("utf-8-sig", "utf-8", "gbk", "gb18030"):
        try:
            with open(path, "r", encoding=encoding) as f:
                return f.read()
        except UnicodeDecodeError:
            continue
    raise ValueError("文件编码无法识别，请保存为 UTF-8、GBK 或 GB18030 后重试")


def _clean_value(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, float):
        if value.is_integer():
            return str(int(value))
        return f"{value:.6f}".rstrip("0").rstrip(".")
    return str(value).strip()


def _detect_delimiter(sample: str) -> str:
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t|")
        return dialect.delimiter
    except csv.Error:
        if "\t" in sample:
            return "\t"
        if ";" in sample:
            return ";"
        return ","


def _load_delimited_rows(path: str) -> list[dict[str, str]]:
    content = _read_text_file(path)
    delimiter = _detect_delimiter(content[:4096])
    reader = csv.DictReader(io.StringIO(content), delimiter=delimiter)
    rows = []
    for row in reader:
        clean = {str(k).strip(): _clean_value(v) for k, v in row.items() if k}
        if any(clean.values()):
            rows.append(clean)
    return rows


def _load_json_rows(path: str) -> list[dict[str, str]]:
    payload = json.loads(_read_text_file(path))
    if isinstance(payload, dict):
        for key in ("rows", "data", "items", "records"):
            if isinstance(payload.get(key), list):
                payload = payload[key]
                break
    if not isinstance(payload, list):
        raise ValueError("JSON 需为数组，或包含 rows/data/items/records 数组")

    rows = []
    for item in payload:
        if isinstance(item, dict):
            clean = {str(k).strip(): _clean_value(v) for k, v in item.items()}
            if any(clean.values()):
                rows.append(clean)
    return rows


def _col_to_index(ref: str) -> int:
    col = re.sub(r"[^A-Z]", "", ref.upper())
    idx = 0
    for ch in col:
        idx = idx * 26 + (ord(ch) - ord("A") + 1)
    return max(idx - 1, 0)


def _load_shared_strings(zf: zipfile.ZipFile) -> list[str]:
    if "xl/sharedStrings.xml" not in zf.namelist():
        return []
    root = ET.fromstring(zf.read("xl/sharedStrings.xml"))
    values = []
    for item in root.findall("main:si", XML_NS):
        parts = [node.text or "" for node in item.findall(".//main:t", XML_NS)]
        values.append("".join(parts))
    return values


def _load_xlsx_rows(path: str) -> list[dict[str, str]]:
    with zipfile.ZipFile(path) as zf:
        shared = _load_shared_strings(zf)
        sheets = sorted(name for name in zf.namelist() if name.startswith("xl/worksheets/sheet") and name.endswith(".xml"))
        if not sheets:
            raise ValueError("Excel 文件中未找到工作表")
        root = ET.fromstring(zf.read(sheets[0]))

        matrix: list[list[str]] = []
        for row in root.findall(".//main:sheetData/main:row", XML_NS):
            values: list[str] = []
            for cell in row.findall("main:c", XML_NS):
                cell_ref = cell.attrib.get("r", "A1")
                col_index = _col_to_index(cell_ref)
                while len(values) <= col_index:
                    values.append("")
                cell_type = cell.attrib.get("t")
                raw = ""
                if cell_type == "inlineStr":
                    raw = "".join(node.text or "" for node in cell.findall(".//main:t", XML_NS))
                else:
                    raw = (cell.findtext("main:v", default="", namespaces=XML_NS) or "").strip()
                    if cell_type == "s" and raw.isdigit():
                        raw = shared[int(raw)] if int(raw) < len(shared) else ""
                values[col_index] = raw
            if any(v.strip() for v in values):
                matrix.append(values)

    if not matrix:
        return []

    header_row = matrix[0]
    headers = [_clean_value(item) for item in header_row]
    rows: list[dict[str, str]] = []
    for row in matrix[1:]:
        expanded = row + [""] * max(0, len(headers) - len(row))
        record = {headers[idx]: _clean_value(expanded[idx]) for idx in range(len(headers)) if headers[idx]}
        if any(record.values()):
            rows.append(record)
    return rows


def _load_tabular_rows(path: str, ext: str) -> list[dict[str, str]]:
    if ext in {".csv", ".tsv", ".txt"}:
        return _load_delimited_rows(path)
    if ext == ".json":
        return _load_json_rows(path)
    if ext == ".xlsx":
        return _load_xlsx_rows(path)
    raise ValueError(f"暂不支持 {ext} 文件，请上传 CSV / TSV / TXT / JSON / XLSX")


def _detect_record_type(headers: set[str]) -> str:
    feeding_markers = {"feed_kg", "water_l", "mortality_count", "egg_production"}
    environment_markers = {"temp_in_c", "rh_in_pct", "ammonia_ppm", "heat_index_proxy", "co2_ppm", "light_hours"}
    if headers & feeding_markers:
        return "feeding"
    if headers & environment_markers:
        return "environment"
    raise ValueError("无法识别数据类型，请确保包含环境或饲喂相关字段")


def _canonicalize_rows(rows: list[dict[str, str]]) -> tuple[str, list[dict[str, str]], list[str]]:
    normalized_rows: list[dict[str, str]] = []
    detected_fields: set[str] = set()

    for row in rows:
        normalized: dict[str, str] = {}
        for key, value in row.items():
            norm_key = _normalize_header(key)
            canonical = ALIAS_TO_FIELD.get(norm_key)
            if canonical:
                normalized[canonical] = _clean_value(value)
        if normalized and any(normalized.values()):
            normalized_rows.append(normalized)
            detected_fields.update(normalized.keys())

    if not normalized_rows:
        raise ValueError("未识别到可用字段，请检查表头名称是否正确")

    record_type = _detect_record_type(detected_fields)
    target_fields = FEEDING_FIELDS if record_type == "feeding" else ENVIRONMENT_FIELDS
    standardized = [{field: row.get(field, "") for field in target_fields} for row in normalized_rows]
    return record_type, standardized, [field for field in target_fields if field in detected_fields]


def _write_standard_csv(path: str, rows: list[dict[str, str]], record_type: str) -> None:
    fields = FEEDING_FIELDS if record_type == "feeding" else ENVIRONMENT_FIELDS
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field, "") for field in fields})


def _standard_filename(record_type: str) -> str:
    return "feeding_daily.csv" if record_type == "feeding" else "environment_readings_daily.csv"


@router.get("/sources")
def list_data_sources():
    """列出所有数据源目录"""
    sources = []
    for d in sorted(os.listdir(DATA_DIR)):
        if d.startswith(".") or d.startswith("_"):
            continue
        dp = os.path.join(DATA_DIR, d)
        if os.path.isdir(dp):
            files = sorted([f for f in os.listdir(dp) if not f.startswith("._")], key=lambda f: os.path.getmtime(os.path.join(dp, f)), reverse=True)
            sources.append({"name": d, "files": len(files), "files_list": files[:20]})
    return sources


@router.get("/preview/{dataset}/{filename}")
def preview_data(dataset: str, filename: str, rows: int = 20):
    """预览数据文件前N行"""
    path = os.path.join(DATA_DIR, dataset, filename)
    if not os.path.exists(path):
        raise HTTPException(404, f"File not found: {dataset}/{filename}")
    with open(path, "r", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        data = [row for _, row in zip(range(rows), reader)]
    return {"headers": list(data[0].keys()) if data else [], "rows": data, "total_preview": len(data)}


@router.post("/upload")
async def upload_data(
    file: UploadFile = File(...),
    dataset: str = Form("uploads"),
    livestock: str = Form("pig"),
    _: dict = Depends(require_roles("admin", "operator", "data_admin")),
):
    """上传并自动转换为标准 CSV"""
    os.makedirs(os.path.join(DATA_DIR, dataset), exist_ok=True)
    original_name = file.filename or "upload.csv"
    ext = Path(original_name).suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise HTTPException(400, f"仅支持 {', '.join(sorted(SUPPORTED_EXTENSIONS))} 文件")

    stamp = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    safe_stem = _safe_stem(original_name)
    content = await file.read()

    with tempfile.NamedTemporaryFile(delete=False, suffix=ext) as tmp:
        tmp.write(content)
        tmp_path = tmp.name

    try:
        rows = _load_tabular_rows(tmp_path, ext)
        record_type, standardized_rows, detected_fields = _canonicalize_rows(rows)
        normalized_file = f"{safe_stem}_{stamp}.csv"
        normalized_path = os.path.join(DATA_DIR, dataset, normalized_file)
        _write_standard_csv(normalized_path, standardized_rows, record_type)

        # 复制到 user_uploads/latest/ 供场景分析使用
        os.makedirs(USER_UPLOADS_DIR, exist_ok=True)
        if record_type == "environment":
            dest_name = "environment_readings.csv"
        elif record_type == "feeding":
            dest_name = "feeding_records.csv"
        else:
            dest_name = normalized_file
        dest_path = os.path.join(USER_UPLOADS_DIR, dest_name)
        import shutil
        shutil.copy2(normalized_path, dest_path)

        # 记录上传元数据
        meta = {
            "filename": normalized_file,
            "record_type": record_type,
            "livestock": livestock,
            "rows": len(standardized_rows),
            "fields": detected_fields,
            "uploaded_at": dt.datetime.now().isoformat(),
            "source_path": normalized_path,
        }
        meta_path = os.path.join(USER_UPLOADS_DIR, "latest_upload.json")
        with open(meta_path, "w", encoding="utf-8") as mf:
            json.dump(meta, mf, ensure_ascii=False, indent=2)

        gw = DataGateway()
        recs = gw.import_csv(normalized_path, record_type, livestock=livestock)

        note_parts = []
        if ext != ".csv":
            note_parts.append(f"已自动从 {ext[1:].upper()} 转换为标准 CSV")
        note_parts.append(f"识别字段: {', '.join(detected_fields) if detected_fields else '无'}")

        # ── 自动触发 Agent 分析（使用上传的文件） ──
        auto_analysis = _auto_analyze(dataset, livestock, file_path=dest_path)

        return {
            "filename": normalized_file,
            "rows": len(recs),
            "status": "imported",
            "record_type": record_type,
            "note": "；".join(note_parts),
            "source_format": ext[1:],
            "normalized_file": normalized_file,
            "detected_fields": detected_fields,
            "auto_analysis": auto_analysis,
        }
    except Exception as e:
        raw_name = f"{safe_stem}_{stamp}{ext}"
        raw_path = os.path.join(DATA_DIR, dataset, raw_name)
        with open(raw_path, "wb") as f:
            f.write(content)
        return {
            "filename": raw_name,
            "rows": 0,
            "status": "saved",
            "record_type": "environment",
            "note": f"未能自动转换，已保留原文件；{e}",
            "source_format": ext[1:],
            "normalized_file": "",
            "detected_fields": [],
        }
    finally:
        try:
            os.remove(tmp_path)
        except OSError:
            pass


@router.post("/sensor")
def push_sensor_data(
    req: SensorPushRequest,
    _: dict = Depends(require_roles("admin", "operator", "data_admin")),
):
    gw = DataGateway()
    payload = req.model_dump()
    dataset = payload.pop("dataset")
    livestock = payload.pop("livestock")
    record = gw.push_sensor(payload, livestock=livestock)
    target_dir = os.path.join(DATA_DIR, dataset)
    saved_path = gw.standardize([record], target_dir, filename=_standard_filename("environment"))

    # ── 自动触发 Agent 分析 ──
    auto_analysis = _auto_analyze(dataset, livestock)

    return {
        "status": "ingested",
        "record_type": "environment",
        "rows": 1,
        "dataset": dataset,
        "saved_file": os.path.basename(saved_path),
        "note": "传感器推送已写入标准环境数据文件",
        "auto_analysis": auto_analysis,
    }


@router.post("/manual-entry")
def create_manual_entry(
    req: ManualEntryRequest,
    _: dict = Depends(require_roles("admin", "operator", "data_admin")),
):
    gw = DataGateway()
    record = gw.manual_entry(req.record_type, req.data, livestock=req.livestock)
    target_dir = os.path.join(DATA_DIR, req.dataset)
    saved_path = gw.standardize([record], target_dir, filename=_standard_filename(req.record_type))

    # ── 自动触发 Agent 分析 ──
    auto_analysis = _auto_analyze(req.dataset, req.livestock)

    return {
        "status": "ingested",
        "record_type": req.record_type,
        "rows": 1,
        "dataset": req.dataset,
        "saved_file": os.path.basename(saved_path),
        "note": "人工录入已写入标准数据文件",
        "auto_analysis": auto_analysis,
    }


@router.post("/desensitize")
def run_desensitization(_: dict = Depends(require_roles("admin", "data_admin"))):
    """运行一键脱敏"""
    result = desensitize_demo_data()
    return {"status": "completed", "datasets": len(result)}


@router.get("/desensitized/list")
def list_desensitized():
    """列出已脱敏数据"""
    ddir = os.path.join(DATA_DIR, "desensitized")
    if not os.path.exists(ddir):
        return []
    files = []
    for root, dirs, fnames in os.walk(ddir):
        for fn in fnames:
            if fn.startswith("._"):
                continue
            fp = os.path.join(root, fn)
            files.append({"path": os.path.relpath(fp, ddir), "size_kb": round(os.path.getsize(fp) / 1024, 1)})
    return files


@router.get("/desensitized/download/{path:path}")
def download_desensitized(path: str):
    """下载脱敏后的文件"""
    fp = os.path.join(DATA_DIR, "desensitized", path)
    if os.path.exists(fp):
        return FileResponse(fp, media_type="text/csv", filename=os.path.basename(path))
    raise HTTPException(404)
