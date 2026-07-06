#!/usr/bin/env python3
"""
农牧AI系统 — 数据库层 (SQLite / MySQL 双模式)

优先尝试 MySQL（通过环境变量 MYSQL_HOST），连接失败时自动降级为 SQLite。

表结构 (8张表):
  farms, barns, environment_readings, feeding_records,
  alerts, tasks, task_state_log, workflow_runs
"""
import os
import datetime as dt
from contextlib import contextmanager
from typing import Any, Optional

import sqlite3
import re

DB_IMPORT_ERROR: Optional[Exception] = None

try:
    import pymysql
    from pymysql.cursors import DictCursor
except Exception as exc:  # pragma: no cover - depends on local runtime
    pymysql = None
    DictCursor = None
    DB_IMPORT_ERROR = exc

try:
    from dbutils.pooled_db import PooledDB
except Exception as exc:  # pragma: no cover - depends on local runtime
    PooledDB = None
    if DB_IMPORT_ERROR is None:
        DB_IMPORT_ERROR = exc

# ── 项目路径 ──
from app.core.config import BASE_DIR as U300
SQLITE_PATH = os.path.join(U300, "data", "agri_ai.db")

# ── 数据库引擎标记 ──
_engine: str = "auto"  # "mysql" | "sqlite" | "auto"
_pool: Optional[Any] = None  # MySQL 连接池
_sqlite_conn: Optional[sqlite3.Connection] = None


def detect_engine() -> str:
    """探测可用的数据库引擎，返回 'mysql' 或 'sqlite'"""
    global _engine
    if _engine != "auto":
        return _engine

    # 尝试连接 MySQL
    if pymysql is not None and PooledDB is not None:
        try:
            cfg = {
                "host": os.environ.get("MYSQL_HOST", "127.0.0.1"),
                "port": int(os.environ.get("MYSQL_PORT", 3306)),
                "user": os.environ.get("MYSQL_USER", "agri_ai"),
                "password": os.environ.get("MYSQL_PASSWORD", "agri_ai_2024"),
                "database": os.environ.get("MYSQL_DATABASE", "agri_ai"),
                "charset": "utf8mb4",
            }
            conn = pymysql.connect(**cfg, connect_timeout=3)
            conn.ping()
            conn.close()
            _engine = "mysql"
            print("[DB] 引擎: MySQL")
            return _engine
        except Exception as e:
            print(f"[DB] MySQL 连接失败 ({e})，降级为 SQLite")

    _engine = "sqlite"
    print(f"[DB] 引擎: SQLite ({SQLITE_PATH})")
    return _engine


def _mysql_config() -> dict:
    return {
        "host": os.environ.get("MYSQL_HOST", "127.0.0.1"),
        "port": int(os.environ.get("MYSQL_PORT", 3306)),
        "user": os.environ.get("MYSQL_USER", "agri_ai"),
        "password": os.environ.get("MYSQL_PASSWORD", "agri_ai_2024"),
        "database": os.environ.get("MYSQL_DATABASE", "agri_ai"),
        "charset": "utf8mb4",
    }


def _get_sqlite() -> sqlite3.Connection:
    global _sqlite_conn
    if _sqlite_conn is None:
        _sqlite_conn = sqlite3.connect(SQLITE_PATH, check_same_thread=False)
        _sqlite_conn.execute("PRAGMA journal_mode=WAL")
        _sqlite_conn.execute("PRAGMA foreign_keys=ON")
        _sqlite_conn.row_factory = sqlite3.Row
    return _sqlite_conn


def _mysql_to_sqlite(sql: str) -> str:
    """将 MySQL SQL 转换为 SQLite 兼容"""
    sql = sql.replace("%s", "?")
    sql = sql.replace("INSERT IGNORE", "INSERT OR IGNORE")
    sql = sql.replace("NOW()", "datetime('now')")
    sql = sql.replace("CURRENT_TIMESTAMP", "datetime('now')")
    sql = sql.replace("ENGINE=InnoDB ", "").replace("ENGINE=InnoDB", "")
    sql = sql.replace("DEFAULT CHARSET=utf8mb4", "")
    sql = sql.replace("ON UPDATE CURRENT_TIMESTAMP", "")
    sql = sql.replace("AUTO_INCREMENT", "AUTOINCREMENT")
    sql = sql.replace("DOUBLE", "REAL")
    # 移除 AUTO_INCREMENT 后的 PRIMARY KEY 声明的 AUTOINCREMENT 冲突
    sql = sql.replace("INT AUTOINCREMENT PRIMARY KEY", "INTEGER PRIMARY KEY AUTOINCREMENT")
    # UNIQUE KEY -> UNIQUE
    sql = re.sub(r'UNIQUE KEY (\w+)', r'UNIQUE', sql)
    # INDEX -> handled below
    # 移除 FOREIGN KEY 约束（SQLite 中仅当引用表已存在时才有效）
    sql = re.sub(r',\s*FOREIGN KEY.*?(?=\n|,|\))', '', sql, flags=re.DOTALL)
    return sql


def get_pool():
    """获取 MySQL 连接池（仅 MySQL 模式）"""
    global _pool
    if _pool is None:
        if pymysql is None or PooledDB is None:
            raise RuntimeError("MySQL driver unavailable")
        _pool = PooledDB(
            creator=pymysql,
            maxconnections=10,
            mincached=2,
            blocking=True,
            **_mysql_config(),
            cursorclass=DictCursor,
        )
    return _pool


@contextmanager
def get_conn():
    """获取数据库连接（自动选择引擎）"""
    engine = detect_engine()
    if engine == "mysql":
        conn = get_pool().connection()
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
    else:
        yield _get_sqlite()


def query(sql: str, params: tuple = None) -> list[dict]:
    """执行查询"""
    engine = detect_engine()
    if engine == "mysql":
        with get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(sql, params)
                return cur.fetchall()
    else:
        conn = _get_sqlite()
        sql = _mysql_to_sqlite(sql)
        params = params or ()
        rows = conn.execute(sql, params).fetchall()
        return [dict(r) for r in rows]


def execute(sql: str, params: tuple = None) -> int:
    """执行写入，返回 lastrowid"""
    engine = detect_engine()
    if engine == "mysql":
        with get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(sql, params)
                return cur.lastrowid
    else:
        conn = _get_sqlite()
        sql = _mysql_to_sqlite(sql)
        params = params or ()
        cur = conn.execute(sql, params)
        conn.commit()
        return cur.lastrowid


def executemany(sql: str, params_list: list[tuple]) -> int:
    """批量写入"""
    engine = detect_engine()
    if engine == "mysql":
        with get_conn() as conn:
            with conn.cursor() as cur:
                return cur.executemany(sql, params_list)
    else:
        conn = _get_sqlite()
        sql = _mysql_to_sqlite(sql)
        conn.executemany(sql, params)
        conn.commit()
        return len(params_list)


SCHEMA = """
CREATE TABLE IF NOT EXISTS farms (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    farm_id     VARCHAR(64) UNIQUE NOT NULL,
    name        VARCHAR(128),
    livestock   VARCHAR(16) DEFAULT 'pig',
    location    VARCHAR(256),
    created_at  DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS barns (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    barn_id     VARCHAR(64) UNIQUE NOT NULL,
    farm_id     VARCHAR(64) NOT NULL,
    capacity    INT,
    created_at  DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS environment_readings (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    date            DATE NOT NULL,
    farm_id         VARCHAR(64) NOT NULL,
    barn_id         VARCHAR(64) NOT NULL,
    livestock       VARCHAR(16) DEFAULT 'pig',
    temp_out_c      REAL,
    rh_out_pct      REAL,
    wind_out_m_s    REAL,
    rain_mm         REAL,
    temp_in_c       REAL,
    rh_in_pct       REAL,
    ammonia_ppm     REAL,
    heat_index_proxy REAL,
    co2_ppm         REAL,
    light_hours     REAL,
    source_type     VARCHAR(16) DEFAULT 'csv',
    ingested_at     DATETIME DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (date, farm_id, barn_id, source_type)
);

CREATE INDEX IF NOT EXISTS idx_env_date ON environment_readings(date);
CREATE INDEX IF NOT EXISTS idx_env_farm ON environment_readings(farm_id);

CREATE TABLE IF NOT EXISTS feeding_records (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    date                DATE NOT NULL,
    farm_id             VARCHAR(64) NOT NULL,
    barn_id             VARCHAR(64) NOT NULL,
    livestock           VARCHAR(16) DEFAULT 'pig',
    feed_kg             REAL,
    water_l             REAL,
    mortality_count     REAL,
    egg_production      INT,
    avg_egg_weight_g    REAL,
    feed_conversion_g_per_egg REAL,
    source_type         VARCHAR(16) DEFAULT 'csv',
    ingested_at         DATETIME DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (date, farm_id, barn_id, source_type)
);

CREATE INDEX IF NOT EXISTS idx_feed_date ON feeding_records(date);
CREATE INDEX IF NOT EXISTS idx_feed_farm ON feeding_records(farm_id);

CREATE TABLE IF NOT EXISTS alerts (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    date            DATE NOT NULL,
    alert_type      VARCHAR(64),
    severity        VARCHAR(16) DEFAULT 'MEDIUM',
    farm_id         VARCHAR(64),
    barn_id         VARCHAR(64),
    livestock       VARCHAR(16) DEFAULT 'pig',
    title           VARCHAR(256),
    detail          TEXT,
    suggestion      TEXT,
    workflow_run_id VARCHAR(64),
    created_at      DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_alert_date ON alerts(date);
CREATE INDEX IF NOT EXISTS idx_alert_type ON alerts(alert_type);
CREATE INDEX IF NOT EXISTS idx_alert_farm ON alerts(farm_id);

CREATE TABLE IF NOT EXISTS tasks (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    task_id         VARCHAR(64) UNIQUE NOT NULL,
    workflow_run_id VARCHAR(64) NOT NULL,
    date            DATE NOT NULL,
    farm_id         VARCHAR(64),
    barn_id         VARCHAR(64),
    alert_type      VARCHAR(64),
    severity        VARCHAR(16) DEFAULT 'MEDIUM',
    title           VARCHAR(256),
    assignee        VARCHAR(128),
    suggestion      TEXT,
    status          VARCHAR(16) DEFAULT 'OPEN',
    result          TEXT,
    action_taken    TEXT,
    operator        VARCHAR(128),
    attachment_url  VARCHAR(512) DEFAULT '',
    created_at      DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at      DATETIME DEFAULT CURRENT_TIMESTAMP,
    closed_at       DATETIME,
    in_progress_at  DATETIME
);

CREATE INDEX IF NOT EXISTS idx_task_status ON tasks(status);
CREATE INDEX IF NOT EXISTS idx_task_run ON tasks(workflow_run_id);
CREATE INDEX IF NOT EXISTS idx_task_date ON tasks(date);
CREATE INDEX IF NOT EXISTS idx_task_farm ON tasks(farm_id);

CREATE TABLE IF NOT EXISTS task_state_log (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    task_id     VARCHAR(64) NOT NULL,
    from_status VARCHAR(16),
    to_status   VARCHAR(16) NOT NULL,
    operator    VARCHAR(128) DEFAULT '',
    note        TEXT,
    timestamp   DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_log_task ON task_state_log(task_id);

CREATE TABLE IF NOT EXISTS workflow_runs (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id          VARCHAR(64) UNIQUE NOT NULL,
    workflow_id     VARCHAR(64) NOT NULL,
    total_tasks     INT DEFAULT 0,
    closed          INT DEFAULT 0,
    close_rate      REAL DEFAULT 0,
    state_transitions INT DEFAULT 0,
    status          VARCHAR(16) DEFAULT 'completed',
    started_at      DATETIME DEFAULT CURRENT_TIMESTAMP,
    finished_at     DATETIME
);

CREATE INDEX IF NOT EXISTS idx_wf_run_workflow ON workflow_runs(workflow_id);
"""


def init_db():
    """初始化数据库（建表），幂等"""
    engine = detect_engine()

    if engine == "mysql":
        cfg = dict(_mysql_config())
        db_name = cfg.pop("database")
        conn = pymysql.connect(**cfg, cursorclass=DictCursor)
        with conn.cursor() as cur:
            cur.execute(f"CREATE DATABASE IF NOT EXISTS `{db_name}` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
        conn.close()

        cfg["database"] = db_name
        conn = pymysql.connect(**cfg, cursorclass=DictCursor)
        with conn.cursor() as cur:
            for stmt in SCHEMA.split(";"):
                stmt = stmt.strip()
                if stmt:
                    cur.execute(stmt)
        conn.commit()
        conn.close()
        host = _mysql_config()['host']
        print(f"[DB] MySQL 初始化完成: {host}:{_mysql_config()['port']}/{db_name}")
    else:
        conn = _get_sqlite()
        for stmt in SCHEMA.split(";"):
            stmt = stmt.strip()
            if stmt:
                try:
                    conn.execute(stmt)
                except Exception as e:
                    print(f"[DB] SQLite 建表跳过: {e}")
        conn.commit()
        print(f"[DB] SQLite 初始化完成: {SQLITE_PATH}")


# ── 便捷查询 ──

def get_env_readings(farm_id: str = None, barn_id: str = None,
                     livestock: str = None, limit: int = None) -> list[dict]:
    where, params = [], []
    if farm_id:
        where.append("farm_id = ?"); params.append(farm_id)
    if barn_id:
        where.append("barn_id = ?"); params.append(barn_id)
    if livestock:
        where.append("livestock = ?"); params.append(livestock)
    sql = "SELECT * FROM environment_readings"
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " ORDER BY date DESC"
    if limit:
        sql += f" LIMIT {limit}"
    return query(sql, tuple(params))


def get_tasks(status: str = None, workflow_run_id: str = None,
              farm_id: str = None, limit: int = 50) -> list[dict]:
    where, params = [], []
    if status:
        where.append("status = ?"); params.append(status)
    if workflow_run_id:
        where.append("workflow_run_id = ?"); params.append(workflow_run_id)
    if farm_id:
        where.append("farm_id = ?"); params.append(farm_id)
    sql = "SELECT * FROM tasks"
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " ORDER BY created_at DESC"
    if limit:
        sql += f" LIMIT {limit}"
    return query(sql, tuple(params))


def get_stats() -> dict:
    """全局统计（单次查询）"""
    engine = detect_engine()
    rows = query("""
        SELECT
            COUNT(*) AS total_tasks,
            SUM(CASE WHEN status='OPEN' THEN 1 ELSE 0 END) AS open_tasks,
            SUM(CASE WHEN status='IN_PROGRESS' THEN 1 ELSE 0 END) AS in_progress,
            SUM(CASE WHEN status='CLOSED' THEN 1 ELSE 0 END) AS closed,
            ROUND(CAST(SUM(CASE WHEN status='CLOSED' THEN 1 ELSE 0 END) AS REAL) / MAX(COUNT(*), 1) * 100, 1) AS close_rate
        FROM tasks
    """)
    r = rows[0] if rows else {"total_tasks": 0, "open_tasks": 0, "in_progress": 0, "closed": 0, "close_rate": 0.0}
    r["total_runs"] = (query("SELECT COUNT(*) AS n FROM workflow_runs") or [{"n": 0}])[0]["n"]
    r["total_alerts"] = (query("SELECT COUNT(*) AS n FROM alerts") or [{"n": 0}])[0]["n"]
    return r


if __name__ == "__main__":
    init_db()
