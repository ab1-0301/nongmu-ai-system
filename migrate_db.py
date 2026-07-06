#!/usr/bin/env python3
"""数据库整合迁移脚本：6 个 .db → 1 个主库（agri_ai.db）

保留 knowledge.db 独立（未来可迁移到向量数据库）。
迁移的库：realtime.db / scene_db.sqlite / trust.db / validation.db / verification.db
"""
import sqlite3
import os
import shutil
from datetime import datetime

DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
MAIN_DB = os.path.join(DATA_DIR, "agri_ai.db")

# 要迁入主库的数据库
MERGE_TARGETS = {
    "realtime.db": {
        "realtime_readings": "CREATE TABLE IF NOT EXISTS realtime_readings (id INTEGER PRIMARY KEY AUTOINCREMENT, timestamp TEXT NOT NULL, farm_id TEXT NOT NULL, barn_id TEXT NOT NULL, temp_in_c REAL, rh_in_pct REAL, ammonia_ppm REAL, heat_index_proxy REAL, received_at TEXT NOT NULL, topic TEXT)",
        "realtime_alerts": "CREATE TABLE IF NOT EXISTS realtime_alerts (id INTEGER PRIMARY KEY AUTOINCREMENT, timestamp TEXT NOT NULL, farm_id TEXT NOT NULL, barn_id TEXT NOT NULL, metric TEXT NOT NULL, value REAL NOT NULL, threshold REAL NOT NULL, severity TEXT NOT NULL, message TEXT, received_at TEXT NOT NULL)",
    },
    "scene_db.sqlite": {
        "scenes": "CREATE TABLE IF NOT EXISTS scenes (id INTEGER PRIMARY KEY AUTOINCREMENT, scene_id TEXT UNIQUE NOT NULL, dataset TEXT NOT NULL, livestock TEXT NOT NULL, season TEXT DEFAULT 'unknown', risk_profile TEXT DEFAULT 'normal', fingerprint TEXT NOT NULL, workflow_id TEXT NOT NULL, workflow_version TEXT DEFAULT '1.0.0', generation_method TEXT DEFAULT 'manual', parent_scene_id TEXT, score REAL DEFAULT 0.0, close_rate REAL DEFAULT 0.0, false_positive_rate REAL DEFAULT 0.0, times_used INTEGER DEFAULT 0, last_used_at TEXT, created_at TEXT DEFAULT (datetime('now')), updated_at TEXT DEFAULT (datetime('now')))",
        "optimization_history": "CREATE TABLE IF NOT EXISTS optimization_history (id INTEGER PRIMARY KEY AUTOINCREMENT, opt_id TEXT UNIQUE NOT NULL, dataset TEXT NOT NULL, scene_id TEXT, status TEXT DEFAULT 'pending', drift_summary TEXT NOT NULL, changes TEXT NOT NULL, suggested_workflow_id TEXT, old_workflow_id TEXT, estimated_effect TEXT, user_decision TEXT, decided_at TEXT, result_score REAL, created_at TEXT DEFAULT (datetime('now')))",
    },
    "trust.db": {
        "predictions": "CREATE TABLE IF NOT EXISTS predictions (id INTEGER PRIMARY KEY AUTOINCREMENT, farm_id TEXT NOT NULL, barn_id TEXT NOT NULL, prediction_time TEXT NOT NULL, metric TEXT NOT NULL, predicted_value REAL NOT NULL, predicted_direction TEXT, actual_value REAL, actual_direction TEXT, is_correct INTEGER, error_margin REAL, verified_at TEXT, created_at TEXT NOT NULL)",
        "ai_suggestions": "CREATE TABLE IF NOT EXISTS ai_suggestions (id INTEGER PRIMARY KEY AUTOINCREMENT, farm_id TEXT NOT NULL, barn_id TEXT NOT NULL, timestamp TEXT NOT NULL, suggestion_type TEXT NOT NULL, title TEXT NOT NULL, description TEXT NOT NULL, confidence REAL NOT NULL, confidence_level TEXT NOT NULL, data_source TEXT, historical_cases TEXT, reasoning TEXT, risk_level TEXT, status TEXT DEFAULT 'pending', user_action TEXT, created_at TEXT NOT NULL)",
        "accuracy_stats": "CREATE TABLE IF NOT EXISTS accuracy_stats (id INTEGER PRIMARY KEY AUTOINCREMENT, metric TEXT NOT NULL, scene_type TEXT, total_predictions INTEGER DEFAULT 0, correct_predictions INTEGER DEFAULT 0, accuracy_rate REAL DEFAULT 0, avg_error_margin REAL DEFAULT 0, last_updated TEXT NOT NULL)",
    },
    "validation.db": {
        "validation_results": "CREATE TABLE IF NOT EXISTS validation_results (id INTEGER PRIMARY KEY AUTOINCREMENT, validation_type TEXT NOT NULL, metric TEXT NOT NULL, farm_id TEXT, barn_id TEXT, total_samples INTEGER NOT NULL, correct_predictions INTEGER NOT NULL, accuracy_rate REAL NOT NULL, avg_error_margin REAL, true_positives INTEGER DEFAULT 0, true_negatives INTEGER DEFAULT 0, false_positives INTEGER DEFAULT 0, false_negatives INTEGER DEFAULT 0, validation_time TEXT NOT NULL, description TEXT, created_at TEXT NOT NULL)",
        "user_feedback": "CREATE TABLE IF NOT EXISTS user_feedback (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id TEXT, feedback_type TEXT NOT NULL, suggestion_id INTEGER, rating INTEGER, comment TEXT, improvement_suggestion TEXT, feedback_time TEXT NOT NULL, created_at TEXT NOT NULL)",
        "deviation_analysis": "CREATE TABLE IF NOT EXISTS deviation_analysis (id INTEGER PRIMARY KEY AUTOINCREMENT, metric TEXT NOT NULL, farm_id TEXT, mean_absolute_error REAL, mean_squared_error REAL, root_mean_squared_error REAL, r_squared REAL, deviation_causes TEXT, recommendations TEXT, analysis_time TEXT NOT NULL, created_at TEXT NOT NULL)",
    },
    "verification.db": {
        "verification_plans": "CREATE TABLE IF NOT EXISTS verification_plans (plan_id TEXT PRIMARY KEY, workflow_old TEXT NOT NULL, workflow_new TEXT NOT NULL, stage TEXT DEFAULT 'pilot', status TEXT DEFAULT 'pending', pilot_scenarios TEXT, expand_scenarios TEXT, observation_days INTEGER DEFAULT 7, rollback_threshold_close_rate REAL DEFAULT 5.0, rollback_threshold_false_positive INTEGER DEFAULT 3, baseline_close_rate REAL, baseline_false_positive INTEGER, created_at TEXT, started_at TEXT, completed_at TEXT)",
        "verification_records": "CREATE TABLE IF NOT EXISTS verification_records (record_id TEXT PRIMARY KEY, plan_id TEXT NOT NULL, scenario_id TEXT NOT NULL, workflow_id TEXT NOT NULL, day INTEGER, close_rate REAL, false_positive INTEGER, total_tasks INTEGER, closed_tasks INTEGER, is_rolled_back BOOLEAN DEFAULT FALSE, recorded_at TEXT, FOREIGN KEY (plan_id) REFERENCES verification_plans(plan_id))",
        "verification_history": "CREATE TABLE IF NOT EXISTS verification_history (history_id TEXT PRIMARY KEY, plan_id TEXT NOT NULL, workflow_old TEXT NOT NULL, workflow_new TEXT NOT NULL, result TEXT NOT NULL, reason TEXT, metrics TEXT, started_at TEXT, completed_at TEXT)",
    },
}

# 索引
INDEXES = [
    "CREATE INDEX IF NOT EXISTS idx_readings_farm_barn ON realtime_readings(farm_id, barn_id)",
    "CREATE INDEX IF NOT EXISTS idx_readings_timestamp ON realtime_readings(timestamp DESC)",
    "CREATE INDEX IF NOT EXISTS idx_alerts_severity ON realtime_alerts(severity)",
    "CREATE INDEX IF NOT EXISTS idx_alerts_farm ON realtime_alerts(farm_id, barn_id)",
    "CREATE INDEX IF NOT EXISTS idx_scene_livestock ON scenes(livestock)",
    "CREATE INDEX IF NOT EXISTS idx_scene_season ON scenes(season)",
    "CREATE INDEX IF NOT EXISTS idx_scene_score ON scenes(score DESC)",
    "CREATE INDEX IF NOT EXISTS idx_scene_workflow ON scenes(workflow_id)",
    "CREATE INDEX IF NOT EXISTS idx_opt_status ON optimization_history(status)",
    "CREATE INDEX IF NOT EXISTS idx_opt_scene ON optimization_history(scene_id)",
    "CREATE INDEX IF NOT EXISTS idx_predictions_farm ON predictions(farm_id, barn_id)",
    "CREATE INDEX IF NOT EXISTS idx_suggestions_farm ON ai_suggestions(farm_id, barn_id)",
    "CREATE INDEX IF NOT EXISTS idx_suggestions_confidence ON ai_suggestions(confidence_level)",
]


def migrate():
    # 备份主库
    backup = f"{MAIN_DB}.bak.{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    shutil.copy2(MAIN_DB, backup)
    print(f"✅ 主库已备份: {os.path.basename(backup)}")

    main = sqlite3.connect(MAIN_DB)

    # 创建 ai_call_log 表（AI 工作流日志）
    main.execute("""
        CREATE TABLE IF NOT EXISTS ai_call_log (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            prompt_id     TEXT NOT NULL,
            prompt_ver    TEXT NOT NULL,
            scene_id      TEXT,
            run_id        TEXT,
            input_json    TEXT,
            raw_prompt    TEXT,
            system_prompt TEXT,
            raw_response  TEXT,
            tokens_in     INTEGER,
            tokens_out    INTEGER,
            latency_ms    INTEGER,
            quality_score REAL,
            quality_issues TEXT,
            model         TEXT,
            temperature   REAL,
            created_at    TEXT DEFAULT (datetime('now','localtime'))
        )
    """)
    print("✅ ai_call_log 表已创建")

    total_migrated = 0

    for db_file, table_defs in MERGE_TARGETS.items():
        src_path = os.path.join(DATA_DIR, db_file)
        if not os.path.exists(src_path):
            print(f"⚠️  跳过 {db_file}（不存在）")
            continue

        src = sqlite3.connect(src_path)

        for table_name, create_sql in table_defs.items():
            # 在主库创建表
            main.execute(create_sql)

            # 检查源表是否有数据
            try:
                row_count = src.execute(f"SELECT COUNT(*) FROM {table_name}").fetchone()[0]
            except sqlite3.OperationalError:
                print(f"  跳过 {db_file}.{table_name}（不存在）")
                continue

            if row_count == 0:
                print(f"  ⏭️  {db_file}.{table_name} → 0 行，跳过")
                continue

            # 获取列数
            cols = src.execute(f"PRAGMA table_info({table_name})").fetchall()
            n_cols = len(cols)
            placeholders = ",".join(["?"] * n_cols)

            # 迁移数据（INSERT OR IGNORE 避免主键冲突）
            rows = src.execute(f"SELECT * FROM {table_name}").fetchall()
            main.executemany(f"INSERT OR IGNORE INTO {table_name} VALUES ({placeholders})", rows)
            migrated = main.total_changes
            print(f"  ✅ {db_file}.{table_name} → 主库（{row_count} 行）")
            total_migrated += row_count

        src.close()

    # 创建索引
    for idx_sql in INDEXES:
        try:
            main.execute(idx_sql)
        except sqlite3.OperationalError:
            pass  # 表可能不存在

    main.commit()
    main.close()

    # 验证
    conn = sqlite3.connect(MAIN_DB)
    tables = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name").fetchall()]
    conn.close()

    print(f"\n{'='*50}")
    print(f"迁移完成！总计迁移 {total_migrated} 行数据")
    print(f"主库表数量: {len(tables)}")
    print(f"主库表列表: {', '.join(tables)}")
    print(f"{'='*50}")

    # 重命名旧文件（不删除，留作备份）
    for db_file in MERGE_TARGETS:
        src_path = os.path.join(DATA_DIR, db_file)
        if os.path.exists(src_path):
            archive = src_path + ".archived"
            os.rename(src_path, archive)
            print(f"📦 已归档: {db_file} → {db_file}.archived")


if __name__ == "__main__":
    migrate()
