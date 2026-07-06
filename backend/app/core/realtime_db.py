"""实时数据持久化模块 — 将MQTT收到的数据写入SQLite

表结构：
  realtime_readings  — 实时传感器读数
  realtime_alerts    — 实时告警记录
"""

import sqlite3
import json
import os
from datetime import datetime
from typing import Optional

# 数据库路径
from app.core.config import BASE_DIR as U300
DB_PATH = os.path.join(U300, "data", "agri_ai.db")


def _get_conn() -> sqlite3.Connection:
    """获取SQLite连接"""
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """初始化实时数据表"""
    conn = _get_conn()
    cursor = conn.cursor()

    # 实时传感器读数表
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS realtime_readings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,
            farm_id TEXT NOT NULL,
            barn_id TEXT NOT NULL,
            temp_in_c REAL,
            rh_in_pct REAL,
            ammonia_ppm REAL,
            heat_index_proxy REAL,
            received_at TEXT NOT NULL,
            topic TEXT
        )
    """)

    # 创建索引
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_readings_farm_barn
        ON realtime_readings(farm_id, barn_id)
    """)
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_readings_timestamp
        ON realtime_readings(timestamp DESC)
    """)

    # 实时告警表
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS realtime_alerts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,
            farm_id TEXT NOT NULL,
            barn_id TEXT NOT NULL,
            metric TEXT NOT NULL,
            value REAL NOT NULL,
            threshold REAL NOT NULL,
            severity TEXT NOT NULL,
            message TEXT,
            received_at TEXT NOT NULL
        )
    """)

    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_alerts_severity
        ON realtime_alerts(severity)
    """)
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_alerts_farm
        ON realtime_alerts(farm_id, barn_id)
    """)

    conn.commit()
    conn.close()
    print(f"✓ 实时数据库已初始化: {DB_PATH}")


def save_reading(data: dict):
    """保存一条传感器读数"""
    conn = _get_conn()
    cursor = conn.cursor()

    metrics = data.get("metrics", {})
    cursor.execute("""
        INSERT INTO realtime_readings
        (timestamp, farm_id, barn_id, temp_in_c, rh_in_pct, ammonia_ppm, heat_index_proxy, received_at, topic)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        data.get("timestamp"),
        data.get("farm_id"),
        data.get("barn_id"),
        metrics.get("temp_in_c"),
        metrics.get("rh_in_pct"),
        metrics.get("ammonia_ppm"),
        metrics.get("heat_index_proxy"),
        data.get("_received_at", datetime.now().isoformat()),
        data.get("_topic"),
    ))

    conn.commit()
    conn.close()


def save_alert(alert: dict):
    """保存一条告警"""
    conn = _get_conn()
    cursor = conn.cursor()

    cursor.execute("""
        INSERT INTO realtime_alerts
        (timestamp, farm_id, barn_id, metric, value, threshold, severity, message, received_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        alert.get("timestamp"),
        alert.get("farm_id"),
        alert.get("barn_id"),
        alert.get("metric"),
        alert.get("value"),
        alert.get("threshold"),
        alert.get("severity"),
        alert.get("message"),
        alert.get("_received_at", datetime.now().isoformat()),
    ))

    conn.commit()
    conn.close()


def get_readings(
    farm_id: Optional[str] = None,
    barn_id: Optional[str] = None,
    limit: int = 100,
    since: Optional[str] = None
) -> list[dict]:
    """查询传感器读数"""
    conn = _get_conn()
    cursor = conn.cursor()

    query = "SELECT * FROM realtime_readings WHERE 1=1"
    params = []

    if farm_id:
        query += " AND farm_id = ?"
        params.append(farm_id)
    if barn_id:
        query += " AND barn_id = ?"
        params.append(barn_id)
    if since:
        query += " AND timestamp >= ?"
        params.append(since)

    query += " ORDER BY timestamp DESC LIMIT ?"
    params.append(limit)

    cursor.execute(query, params)
    rows = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return rows


def get_alerts(
    farm_id: Optional[str] = None,
    severity: Optional[str] = None,
    limit: int = 100,
    since: Optional[str] = None
) -> list[dict]:
    """查询告警记录"""
    conn = _get_conn()
    cursor = conn.cursor()

    query = "SELECT * FROM realtime_alerts WHERE 1=1"
    params = []

    if farm_id:
        query += " AND farm_id = ?"
        params.append(farm_id)
    if severity:
        query += " AND severity = ?"
        params.append(severity)
    if since:
        query += " AND timestamp >= ?"
        params.append(since)

    query += " ORDER BY timestamp DESC LIMIT ?"
    params.append(limit)

    cursor.execute(query, params)
    rows = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return rows


def get_latest_reading(farm_id: str, barn_id: str) -> Optional[dict]:
    """获取指定圈舍最新读数"""
    conn = _get_conn()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT * FROM realtime_readings
        WHERE farm_id = ? AND barn_id = ?
        ORDER BY timestamp DESC LIMIT 1
    """, (farm_id, barn_id))

    row = cursor.fetchone()
    conn.close()
    return dict(row) if row else None


def get_stats() -> dict:
    """获取统计信息"""
    conn = _get_conn()
    cursor = conn.cursor()

    cursor.execute("SELECT COUNT(*) as cnt FROM realtime_readings")
    reading_count = cursor.fetchone()["cnt"]

    cursor.execute("SELECT COUNT(*) as cnt FROM realtime_alerts")
    alert_count = cursor.fetchone()["cnt"]

    cursor.execute("""
        SELECT COUNT(DISTINCT farm_id || '-' || barn_id) as cnt
        FROM realtime_readings
    """)
    active_sensors = cursor.fetchone()["cnt"]

    conn.close()

    return {
        "total_readings": reading_count,
        "total_alerts": alert_count,
        "active_sensors": active_sensors,
        "db_path": DB_PATH,
    }


# 模块加载时自动初始化表
init_db()
