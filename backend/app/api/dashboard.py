"""看板/报告 API (MySQL with file fallback)"""
import json
import os, sys
import datetime as dt
from collections import Counter, defaultdict
from pathlib import Path
from typing import Optional

from app.core.config import BASE_DIR as U300
DEMO = os.path.join(U300, "demo_app")
REPORT_DIR = os.path.join(DEMO, "output", "reports")
TASK_DIR = os.path.join(DEMO, "output", "tasks")
sys.path.insert(0, DEMO)
sys.path.insert(0, os.path.join(U300, "backend"))

from fastapi import APIRouter, HTTPException
from app.core.database import query, get_stats

router = APIRouter()


def _read_json(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def _run_meta_files() -> list[Path]:
    if not os.path.exists(REPORT_DIR):
        return []
    return sorted(
        [p for p in Path(REPORT_DIR).glob("run_*.json") if not p.name.startswith("._")],
        reverse=True,
    )


def _run_id_to_iso(run_id: str) -> str:
    for fmt in ("%Y%m%d_%H%M%S_%f", "%Y%m%d_%H%M%S"):
        try:
            return dt.datetime.strptime(run_id, fmt).isoformat()
        except ValueError:
            continue
    return run_id


def _run_history_from_files(limit: Optional[int] = None) -> list[dict]:
    history = []
    for path in _run_meta_files():
        meta = _read_json(path)
        stats = meta.get("task_center_stats", {})
        status_counts = stats.get("by_status", {})
        run_id = meta.get("run_id", path.stem.replace("run_", "", 1))
        history.append({
            "run_id": run_id,
            "workflow_id": meta.get("workflow_id", ""),
            "workflow_name": meta.get("workflow_name", meta.get("workflow_id", "")),
            "version": meta.get("version"),
            "total_tasks": meta.get("counts", {}).get("tasks", stats.get("total", 0)),
            "closed": status_counts.get("CLOSED", 0),
            "close_rate": stats.get("close_rate", 0),
            "state_transitions": meta.get("counts", {}).get("state_transitions", 0),
            "status": meta.get("status", "completed"),
            "started_at": meta.get("started_at", _run_id_to_iso(run_id)),
            "finished_at": meta.get("finished_at", _run_id_to_iso(run_id)),
        })
    return history[:limit] if limit is not None else history


def _report_entry_from_meta(path: Path) -> Optional[dict]:
    meta = _read_json(path)
    run_id = meta.get("run_id", path.stem.replace("run_", "", 1))
    report_name = f"dashboard_{run_id}.html"
    report_path = Path(REPORT_DIR) / report_name
    if not report_path.exists():
        return None

    stats = meta.get("task_center_stats", {})
    status_counts = stats.get("by_status", {})
    return {
        "run_id": run_id,
        "workflow_id": meta.get("workflow_id", ""),
        "workflow_name": meta.get("workflow_name", meta.get("workflow_id", "")),
        "version": meta.get("version", "1.0.0"),
        "status": meta.get("status", "completed"),
        "started_at": meta.get("started_at", _run_id_to_iso(run_id)),
        "finished_at": meta.get("finished_at", _run_id_to_iso(run_id)),
        "total_tasks": meta.get("counts", {}).get("tasks", stats.get("total", 0)),
        "closed": status_counts.get("CLOSED", 0),
        "close_rate": stats.get("close_rate", 0),
        "state_transitions": meta.get("counts", {}).get("state_transitions", 0),
        "report_file": report_name,
        "report_url": f"/api/reports/{report_name}",
        "size_kb": round(report_path.stat().st_size / 1024, 1),
    }


def _report_entries(limit: Optional[int] = None) -> list[dict]:
    entries = []
    for path in _run_meta_files():
        entry = _report_entry_from_meta(path)
        if entry:
            entries.append(entry)
    return entries[:limit] if limit is not None else entries


def _latest_runs_by_workflow() -> list[dict]:
    latest: dict[str, dict] = {}
    for item in _run_history_from_files():
        workflow_id = item.get("workflow_id")
        if workflow_id and workflow_id not in latest:
            latest[workflow_id] = item
    return list(latest.values())


def _load_latest_tasks() -> list[dict]:
    tasks = []
    for item in _latest_runs_by_workflow():
        path = Path(TASK_DIR) / f"tasks_{item['run_id']}.json"
        if not path.exists():
            continue
        payload = _read_json(path)
        tasks.extend(payload.get("tasks", []))
    tasks.sort(key=lambda row: (
        row.get("created_at", ""),
        row.get("date", ""),
        row.get("task_id", ""),
    ), reverse=True)
    return tasks


def _fallback_stats() -> dict:
    tasks = _load_latest_tasks()
    by_status = Counter((task.get("status") or "OPEN") for task in tasks)
    total_tasks = len(tasks)
    closed = by_status.get("CLOSED", 0)
    close_rate = round(closed / max(total_tasks, 1) * 100, 1)
    
    # 统计场景数
    scene_count = 0
    scene_db_path = os.path.join(U300, "data", "agri_ai.db")
    if os.path.exists(scene_db_path):
        try:
            import sqlite3
            with sqlite3.connect(scene_db_path) as conn:
                scene_count = conn.execute("SELECT COUNT(*) FROM scenes").fetchone()[0]
        except Exception:
            pass
    
    # 统计工作流数
    workflow_count = 0
    template_dir = os.path.join(U300, "workflow_templates")
    if os.path.exists(template_dir):
        workflow_count = len([f for f in os.listdir(template_dir) if f.endswith('.json') and not f.startswith('._') and f not in ('schema.json', 'registry.json')])
    
    # 统计数据记录数
    data_count = 0
    data_dir = os.path.join(U300, "data")
    if os.path.exists(data_dir):
        for root, dirs, files in os.walk(data_dir):
            for f in files:
                if f.endswith('.csv') and not f.startswith('._'):
                    try:
                        with open(os.path.join(root, f), 'r', encoding='utf-8') as fh:
                            data_count += max(0, sum(1 for _ in fh) - 1)
                    except Exception:
                        pass
    
    return {
        "total_tasks": total_tasks,
        "open_tasks": by_status.get("OPEN", 0),
        "in_progress": by_status.get("IN_PROGRESS", 0),
        "closed": closed,
        "close_rate": close_rate,
        "total_runs": len(_run_history_from_files()),
        "total_alerts": total_tasks,
        "avg_close_rate": close_rate,
        "total_scenes": scene_count,
        "total_workflows": workflow_count,
        "total_records": data_count,
    }


def _fallback_tasks_by_status() -> list[dict]:
    counts = Counter((task.get("status") or "OPEN") for task in _load_latest_tasks())
    return [{"status": status, "count": count} for status, count in counts.most_common()]


def _fallback_tasks_by_farm() -> list[dict]:
    grouped: dict[str, dict] = defaultdict(lambda: {"farm_id": "", "total": 0, "closed": 0})
    for task in _load_latest_tasks():
        farm_id = task.get("farm_id") or "UNKNOWN"
        grouped[farm_id]["farm_id"] = farm_id
        grouped[farm_id]["total"] += 1
        if task.get("status") == "CLOSED":
            grouped[farm_id]["closed"] += 1
    rows = []
    for item in grouped.values():
        item["close_rate"] = round(item["closed"] / max(item["total"], 1) * 100, 1)
        rows.append(item)
    return sorted(rows, key=lambda item: item["total"], reverse=True)


def _fallback_alerts_summary() -> list[dict]:
    counts = Counter((task.get("alert_type") or "UNKNOWN", task.get("severity") or "MEDIUM") for task in _load_latest_tasks())
    rows = []
    for (alert_type, severity), count in counts.items():
        # 获取受影响的农场
        affected = list(set(
            task.get("farm_id", "") for task in _load_latest_tasks()
            if task.get("alert_type") == alert_type and task.get("severity") == severity
        ))[:3]
        
        # 获取最新时间和值
        matching_tasks = [
            t for t in _load_latest_tasks()
            if t.get("alert_type") == alert_type and t.get("severity") == severity
        ]
        latest_time = max((t.get("created_at", "") or t.get("date", "")) for t in matching_tasks) if matching_tasks else ""
        
        rows.append({
            "id": f"{alert_type}_{severity}",
            "type": alert_type,
            "severity": severity.lower() if severity else "medium",
            "title": _alert_type_label(alert_type),
            "count": count,
            "affected": affected,
            "latest_time": latest_time,
            "latest_value": "",
        })
    return sorted(rows, key=lambda item: item["count"], reverse=True)


def _alert_type_label(alert_type: str) -> str:
    labels = {
        "ammonia": "氨气超标",
        "heat_stress": "高温预警",
        "mortality": "死亡率异常",
        "feed": "饲料异常",
        "water": "饮水异常",
        "egg_drop": "产蛋率下降",
        "UNKNOWN": "未知告警",
    }
    return labels.get(alert_type, alert_type)


@router.get("/reports")
def list_reports():
    return _report_entries(50)


@router.get("/reports/latest")
def latest_report():
    entries = _report_entries(1)
    if not entries:
        raise HTTPException(404, "No reports found")
    return entries[0]


@router.get("/tasks/latest")
def latest_tasks(limit: int = 50):
    try:
        rows = query("SELECT * FROM tasks ORDER BY created_at DESC LIMIT %s", (limit,))
        return {"tasks": rows, "stats": get_stats()}
    except Exception:
        tasks = _load_latest_tasks()[:limit]
        return {"tasks": tasks, "stats": _fallback_stats()}


@router.get("/run-history")
def run_history(limit: int = 20):
    try:
        rows = query("SELECT * FROM workflow_runs ORDER BY started_at DESC LIMIT %s", (limit,))
        if rows:
            return rows
        # 查询结果为空时，降级到文件读取
        return _run_history_from_files(limit)
    except Exception:
        return _run_history_from_files(limit)


@router.get("/stats")
def global_stats():
    try:
        return get_stats()
    except Exception:
        return _fallback_stats()


@router.get("/tasks/by-status")
def tasks_by_status():
    try:
        return query("SELECT status, COUNT(*) as count FROM tasks GROUP BY status ORDER BY count DESC")
    except Exception:
        return _fallback_tasks_by_status()


@router.get("/tasks/by-farm")
def tasks_by_farm():
    try:
        return query("""
            SELECT farm_id, COUNT(*) as total,
                   SUM(status='CLOSED') as closed,
                   ROUND(SUM(status='CLOSED')/COUNT(*)*100, 1) as close_rate
            FROM tasks GROUP BY farm_id
        """)
    except Exception:
        return _fallback_tasks_by_farm()


@router.get("/alerts/summary")
def alerts_summary():
    try:
        return query("""
            SELECT alert_type, severity, COUNT(*) as count
            FROM alerts GROUP BY alert_type, severity ORDER BY count DESC
        """)
    except Exception:
        return _fallback_alerts_summary()
