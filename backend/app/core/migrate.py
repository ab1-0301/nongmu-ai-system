"""
数据迁移脚本: CSV/JSON → MySQL

用法: python -m app.core.migrate
"""
import csv, os, sys, json

# 确保路径
from app.core.config import BASE_DIR as U300
sys.path.insert(0, os.path.join(U300, "demo_app"))
sys.path.insert(0, os.path.join(U300, "backend"))

from app.core.database import init_db, execute, executemany, query


def _read_csv(path: str) -> list[dict]:
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _to_float(v, default=0.0):
    try:
        return float(v) if v and v != "" else default
    except (ValueError, TypeError):
        return default


def _to_int(v, default=0):
    try:
        return int(v) if v and v != "" else default
    except (ValueError, TypeError):
        return default


def migrate_farms_barns():
    """迁移养殖场和圈舍"""
    farms = [
        ("FARM-001", "示范养殖场", "pig", "北京"),
        ("FARM-POULTRY-001", "家禽示范场", "poultry", "北京"),
    ]
    for fid, name, livestock, loc in farms:
        execute(
            "INSERT IGNORE INTO farms (farm_id, name, livestock, location) VALUES (%s,%s,%s,%s)",
            (fid, name, livestock, loc)
        )
    barns = [
        ("BARN-001", "FARM-001", 500),
        ("BARN-P001", "FARM-POULTRY-001", 5000),
    ]
    for bid, fid, cap in barns:
        execute(
            "INSERT IGNORE INTO barns (barn_id, farm_id, capacity) VALUES (%s,%s,%s)",
            (bid, fid, cap)
        )
    print(f"[migrate] farms: 2, barns: 2")


def migrate_environment():
    """迁移环境读数"""
    datasets = [
        ("data/demo_farm/environment_readings_daily.csv", "pig"),
        ("data/demo_poultry/environment_readings_daily.csv", "poultry"),
    ]
    total = 0
    for rel_path, livestock in datasets:
        path = os.path.join(U300, rel_path)
        if not os.path.exists(path):
            print(f"  ⏭ 跳过: {rel_path}")
            continue
        rows = _read_csv(path)
        for r in rows:
            execute("""
                INSERT IGNORE INTO environment_readings
                (date, farm_id, barn_id, livestock, temp_out_c, rh_out_pct,
                 wind_out_m_s, rain_mm, temp_in_c, rh_in_pct, ammonia_ppm,
                 heat_index_proxy, co2_ppm, light_hours, source_type)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
            """, (
                r.get("date", ""), r.get("farm_id", ""), r.get("barn_id", ""),
                livestock,
                _to_float(r.get("temp_out_c")), _to_float(r.get("rh_out_pct")),
                _to_float(r.get("wind_out_m_s")), _to_float(r.get("rain_mm")),
                _to_float(r.get("temp_in_c")), _to_float(r.get("rh_in_pct")),
                _to_float(r.get("ammonia_ppm")),
                _to_float(r.get("heat_index_proxy", r.get("thvi", 0))),
                _to_float(r.get("co2_ppm")) if "co2_ppm" in r else None,
                _to_float(r.get("light_hours")) if "light_hours" in r else None,
                "csv"
            ))
        total += len(rows)
    print(f"[migrate] environment_readings: {total} 行")


def migrate_feeding():
    """迁移饲喂记录"""
    datasets = [
        ("data/demo_farm/feeding_daily.csv", "pig"),
        ("data/demo_poultry/feeding_daily.csv", "poultry"),
    ]
    total = 0
    for rel_path, livestock in datasets:
        path = os.path.join(U300, rel_path)
        if not os.path.exists(path):
            continue
        rows = _read_csv(path)
        for r in rows:
            execute("""
                INSERT IGNORE INTO feeding_records
                (date, farm_id, barn_id, livestock, feed_kg, water_l,
                 mortality_count, egg_production, avg_egg_weight_g,
                 feed_conversion_g_per_egg, source_type)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
            """, (
                r.get("date", ""), r.get("farm_id", ""), r.get("barn_id", ""),
                livestock,
                _to_float(r.get("feed_kg")), _to_float(r.get("water_l")),
                _to_float(r.get("mortality_count")) if "mortality_count" in r else None,
                _to_int(r.get("egg_production")) if "egg_production" in r else None,
                _to_float(r.get("avg_egg_weight_g")) if "avg_egg_weight_g" in r else None,
                _to_float(r.get("feed_conversion_g_per_egg")) if "feed_conversion_g_per_egg" in r else None,
                "csv"
            ))
        total += len(rows)
    print(f"[migrate] feeding_records: {total} 行")


def migrate_alerts():
    """迁移告警记录"""
    datasets = [
        "data/demo_farm/alerts_daily.csv",
        "data/demo_poultry/alerts_daily.csv",
    ]
    total = 0
    for rel_path in datasets:
        path = os.path.join(U300, rel_path)
        if not os.path.exists(path):
            continue
        rows = _read_csv(path)
        for r in rows:
            if r.get("note") == "no alerts":
                continue
            title_val = f"{r.get('alert_type', '')}: value={r.get('value', '')}, threshold={r.get('threshold', '')}"
            execute("""
                INSERT INTO alerts (date, farm_id, barn_id, alert_type, severity, livestock, title, detail, suggestion)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)
            """, (
                r.get("date", ""), r.get("farm_id", ""), r.get("barn_id", ""),
                r.get("alert_type", ""), r.get("severity", "MEDIUM"),
                r.get("livestock", "poultry"),
                title_val,
                f"value={r.get('value', '')}, threshold={r.get('threshold', '')}",
                r.get("suggestion", "")
            ))
        total += len([r for r in rows if r.get("note") != "no alerts"])
    print(f"[migrate] alerts: {total} 行")


def migrate_tasks():
    """迁移任务数据（从最近的 JSON 文件）"""
    task_dir = os.path.join(U300, "demo_app", "output", "tasks")
    if not os.path.exists(task_dir):
        print("[migrate] tasks: 无历史数据")
        return
    json_files = sorted(
        [f for f in os.listdir(task_dir) if f.endswith(".json") and not f.startswith("._")],
        reverse=True
    )
    total = 0
    for jf in json_files[:10]:  # 最近10次运行
        with open(os.path.join(task_dir, jf), "r") as f:
            data = json.load(f)
        for t in data.get("tasks", []):
            execute("""
                INSERT IGNORE INTO tasks
                (task_id, workflow_run_id, date, farm_id, barn_id, alert_type,
                 severity, title, assignee, suggestion, status, result,
                 action_taken, operator, created_at, closed_at, in_progress_at)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
            """, (
                t.get("task_id"), t.get("workflow_run_id"), t.get("date"),
                t.get("farm_id"), t.get("barn_id"), t.get("alert_type"),
                t.get("severity"), t.get("title"), t.get("assignee"),
                t.get("suggestion"), t.get("status", "OPEN"),
                t.get("result", ""), t.get("action_taken", ""),
                t.get("operator", ""), t.get("created_at"),
                t.get("closed_at"), t.get("in_progress_at"),
            ))
            # 流转日志
            sh = t.get("state_history", [])
            if isinstance(sh, str):
                try:
                    sh = json.loads(sh)
                except:
                    sh = []
            for h in sh:
                execute("""
                    INSERT INTO task_state_log (task_id, from_status, to_status, operator, note, timestamp)
                    VALUES (%s,%s,%s,%s,%s,%s)
                """, (
                    t.get("task_id"), h.get("from"), h.get("to"),
                    h.get("operator", ""), h.get("note", ""),
                    h.get("timestamp", ""),
                ))
        total += len(data.get("tasks", []))
    print(f"[migrate] tasks: {total} 行 (含流转日志)")


def migrate_all():
    """一键迁移全部"""
    print("=" * 50)
    print("  数据迁移: CSV/JSON → MySQL")
    print("=" * 50)
    init_db()
    migrate_farms_barns()
    migrate_environment()
    migrate_feeding()
    migrate_alerts()
    migrate_tasks()

    # 统计
    stats = query("""
        SELECT
            (SELECT COUNT(*) FROM environment_readings) AS env,
            (SELECT COUNT(*) FROM feeding_records) AS feed,
            (SELECT COUNT(*) FROM alerts) AS alerts,
            (SELECT COUNT(*) FROM tasks) AS tasks,
            (SELECT COUNT(*) FROM task_state_log) AS state_log
    """)
    s = stats[0]
    print("\n✅ 迁移完成")
    print(f"  环境读数: {s['env']} 行")
    print(f"  饲喂记录: {s['feed']} 行")
    print(f"  告警记录: {s['alerts']} 行")
    print(f"  任务数据: {s['tasks']} 行")
    print(f"  流转日志: {s['state_log']} 行")


if __name__ == "__main__":
    migrate_all()
