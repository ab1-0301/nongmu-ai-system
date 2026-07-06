"""信任建设模块 — AI建议置信度、决策依据、预测回溯

核心功能：
1. 置信度计算 — 基于历史准确率和数据质量
2. 决策依据 — 为每条建议生成数据支撑
3. 预测回溯 — 记录预测vs实际结果
4. 准确率统计 — 按场景类型统计准确率
"""

import sqlite3
import json
import os
import math
from datetime import datetime, timedelta
from typing import Optional
from collections import defaultdict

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
    """初始化信任建设表"""
    conn = _get_conn()
    cursor = conn.cursor()

    # AI建议表（带置信度）
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS ai_suggestions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            farm_id TEXT NOT NULL,
            barn_id TEXT NOT NULL,
            timestamp TEXT NOT NULL,
            -- 建议内容
            suggestion_type TEXT NOT NULL,
            title TEXT NOT NULL,
            description TEXT NOT NULL,
            -- 置信度
            confidence REAL NOT NULL,
            confidence_level TEXT NOT NULL,
            -- 决策依据
            data_source TEXT,
            historical_cases TEXT,
            reasoning TEXT,
            risk_level TEXT,
            -- 状态
            status TEXT DEFAULT 'pending',
            user_action TEXT,
            created_at TEXT NOT NULL
        )
    """)

    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_suggestions_farm
        ON ai_suggestions(farm_id, barn_id)
    """)
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_suggestions_confidence
        ON ai_suggestions(confidence_level)
    """)

    # 预测记录表
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS predictions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            farm_id TEXT NOT NULL,
            barn_id TEXT NOT NULL,
            prediction_time TEXT NOT NULL,
            -- 预测内容
            metric TEXT NOT NULL,
            predicted_value REAL NOT NULL,
            predicted_direction TEXT,
            -- 实际结果
            actual_value REAL,
            actual_direction TEXT,
            -- 回溯
            is_correct INTEGER,
            error_margin REAL,
            verified_at TEXT,
            created_at TEXT NOT NULL
        )
    """)

    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_predictions_farm
        ON predictions(farm_id, barn_id)
    """)

    # 准确率统计表
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS accuracy_stats (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            metric TEXT NOT NULL,
            scene_type TEXT,
            total_predictions INTEGER DEFAULT 0,
            correct_predictions INTEGER DEFAULT 0,
            accuracy_rate REAL DEFAULT 0,
            avg_error_margin REAL DEFAULT 0,
            last_updated TEXT NOT NULL
        )
    """)

    conn.commit()
    conn.close()
    print(f"✓ 信任建设数据库已初始化: {DB_PATH}")


# ============================================================
# 置信度计算
# ============================================================

def calculate_confidence(
    metric: str,
    farm_id: str,
    current_value: float,
    historical_mean: float,
    historical_std: float,
    data_quality: float = 1.0
) -> tuple[float, str]:
    """
    计算AI建议的置信度

    Args:
        metric: 指标名称
        farm_id: 养殖场ID
        current_value: 当前值
        historical_mean: 历史均值
        historical_std: 历史标准差
        data_quality: 数据质量（0-1）

    Returns:
        (置信度分数, 置信度等级)
    """
    # 基础置信度：基于数据偏离程度
    if historical_std > 0:
        z_score = abs(current_value - historical_mean) / historical_std
        # z_score越大，异常可能性越高，置信度越高
        base_confidence = min(0.5 + z_score * 0.1, 0.95)
    else:
        base_confidence = 0.5

    # 历史准确率调整
    conn = _get_conn()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT accuracy_rate FROM accuracy_stats
        WHERE metric = ? AND (scene_type = ? OR scene_type IS NULL)
        ORDER BY last_updated DESC LIMIT 1
    """, (metric, farm_id))
    row = cursor.fetchone()
    conn.close()

    historical_accuracy = row["accuracy_rate"] if row else 0.5

    # 综合置信度
    confidence = (base_confidence * 0.6 + historical_accuracy * 0.4) * data_quality
    confidence = max(0.1, min(confidence, 0.99))

    # 置信度等级
    if confidence >= 0.85:
        level = "HIGH"
    elif confidence >= 0.60:
        level = "MEDIUM"
    else:
        level = "LOW"

    return round(confidence, 3), level


# ============================================================
# 决策依据生成
# ============================================================

def generate_decision_basis(
    farm_id: str,
    barn_id: str,
    metric: str,
    current_value: float,
    threshold: float,
    recent_readings: list[dict]
) -> dict:
    """
    生成决策依据

    Returns:
        {
            "data_source": "数据来源说明",
            "historical_cases": "历史案例",
            "reasoning": "推理过程",
            "risk_level": "风险等级",
            "recommended_action": "建议操作"
        }
    """
    # 数据来源
    data_source = f"基于{len(recent_readings)}条近期传感器数据"

    # 历史案例
    conn = _get_conn()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT COUNT(*) as total,
               SUM(CASE WHEN is_correct = 1 THEN 1 ELSE 0 END) as correct
        FROM predictions
        WHERE farm_id = ? AND metric = ?
    """, (farm_id, metric))
    stats = dict(cursor.fetchone())
    conn.close()

    if stats["total"] > 0:
        accuracy = stats["correct"] / stats["total"] * 100
        historical_cases = f"过去{stats['total']}次类似预测中，准确率{accuracy:.1f}%"
    else:
        historical_cases = "暂无历史案例参考"

    # 推理过程
    deviation = current_value - threshold
    deviation_pct = (deviation / threshold) * 100 if threshold != 0 else 0

    if deviation > 0:
        reasoning = f"当前值{current_value}超过阈值{threshold}，偏离{deviation_pct:.1f}%。"
        if deviation_pct > 50:
            reasoning += "偏离程度较大，建议立即处理。"
        elif deviation_pct > 20:
            reasoning += "偏离程度中等，建议尽快处理。"
        else:
            reasoning += "偏离程度较小，建议关注。"
    else:
        reasoning = f"当前值{current_value}在阈值{threshold}范围内，系统正常。"

    # 风险等级
    if deviation_pct > 50:
        risk_level = "HIGH"
        recommended_action = "立即处理"
    elif deviation_pct > 20:
        risk_level = "MEDIUM"
        recommended_action = "尽快处理"
    elif deviation > 0:
        risk_level = "LOW"
        recommended_action = "持续关注"
    else:
        risk_level = "NONE"
        recommended_action = "无需操作"

    return {
        "data_source": data_source,
        "historical_cases": historical_cases,
        "reasoning": reasoning,
        "risk_level": risk_level,
        "recommended_action": recommended_action,
    }


# ============================================================
# 建议管理
# ============================================================

def create_suggestion(
    farm_id: str,
    barn_id: str,
    suggestion_type: str,
    title: str,
    description: str,
    confidence: float,
    confidence_level: str,
    decision_basis: dict
) -> Optional[int]:
    """创建一条AI建议"""
    conn = _get_conn()
    cursor = conn.cursor()

    now = datetime.now().isoformat()
    cursor.execute("""
        INSERT INTO ai_suggestions
        (farm_id, barn_id, timestamp, suggestion_type, title, description,
         confidence, confidence_level, data_source, historical_cases, reasoning,
         risk_level, status, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending', ?)
    """, (
        farm_id, barn_id, now, suggestion_type, title, description,
        confidence, confidence_level,
        decision_basis.get("data_source"),
        decision_basis.get("historical_cases"),
        decision_basis.get("reasoning"),
        decision_basis.get("risk_level"),
        now,
    ))

    suggestion_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return suggestion_id


def get_suggestions(
    farm_id: Optional[str] = None,
    status: Optional[str] = None,
    limit: int = 50
) -> list[dict]:
    """查询AI建议"""
    conn = _get_conn()
    cursor = conn.cursor()

    query = "SELECT * FROM ai_suggestions WHERE 1=1"
    params = []

    if farm_id:
        query += " AND farm_id = ?"
        params.append(farm_id)
    if status:
        query += " AND status = ?"
        params.append(status)

    query += " ORDER BY created_at DESC LIMIT ?"
    params.append(limit)

    cursor.execute(query, params)
    rows = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return rows


def update_suggestion_status(
    suggestion_id: int,
    status: str,
    user_action: Optional[str] = None
):
    """更新建议状态"""
    conn = _get_conn()
    cursor = conn.cursor()

    cursor.execute("""
        UPDATE ai_suggestions
        SET status = ?, user_action = ?
        WHERE id = ?
    """, (status, user_action, suggestion_id))

    conn.commit()
    conn.close()


# ============================================================
# 预测回溯
# ============================================================

def record_prediction(
    farm_id: str,
    barn_id: str,
    metric: str,
    predicted_value: float,
    predicted_direction: str
) -> Optional[int]:
    """记录一条预测"""
    conn = _get_conn()
    cursor = conn.cursor()

    now = datetime.now().isoformat()
    cursor.execute("""
        INSERT INTO predictions
        (farm_id, barn_id, prediction_time, metric, predicted_value, predicted_direction, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (farm_id, barn_id, now, metric, predicted_value, predicted_direction, now))

    prediction_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return prediction_id


def verify_prediction(
    prediction_id: int,
    actual_value: float,
    actual_direction: str
):
    """验证预测结果"""
    conn = _get_conn()
    cursor = conn.cursor()

    # 获取预测
    cursor.execute("SELECT * FROM predictions WHERE id = ?", (prediction_id,))
    pred = dict(cursor.fetchone())

    # 计算误差
    error_margin = abs(actual_value - pred["predicted_value"])
    is_correct = 1 if pred["predicted_direction"] == actual_direction else 0

    now = datetime.now().isoformat()
    cursor.execute("""
        UPDATE predictions
        SET actual_value = ?, actual_direction = ?, is_correct = ?, error_margin = ?, verified_at = ?
        WHERE id = ?
    """, (actual_value, actual_direction, is_correct, error_margin, now, prediction_id))

    conn.commit()
    conn.close()

    # 更新准确率统计
    _update_accuracy_stats(pred["metric"], pred["farm_id"])


def _update_accuracy_stats(metric: str, scene_type: Optional[str] = None):
    """更新准确率统计"""
    conn = _get_conn()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT
            COUNT(*) as total,
            SUM(CASE WHEN is_correct = 1 THEN 1 ELSE 0 END) as correct,
            AVG(error_margin) as avg_error
        FROM predictions
        WHERE metric = ? AND is_correct IS NOT NULL
    """, (metric,))
    stats = dict(cursor.fetchone())

    if stats["total"] > 0:
        accuracy_rate = stats["correct"] / stats["total"]
        now = datetime.now().isoformat()

        cursor.execute("""
            INSERT INTO accuracy_stats
            (metric, scene_type, total_predictions, correct_predictions, accuracy_rate, avg_error_margin, last_updated)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (metric, scene_type, stats["total"], stats["correct"], accuracy_rate, stats["avg_error"], now))

    conn.commit()
    conn.close()


# ============================================================
# 统计查询
# ============================================================

def get_accuracy_stats(metric: Optional[str] = None) -> list[dict]:
    """获取准确率统计"""
    conn = _get_conn()
    cursor = conn.cursor()

    query = "SELECT * FROM accuracy_stats WHERE 1=1"
    params = []

    if metric:
        query += " AND metric = ?"
        params.append(metric)

    query += " ORDER BY last_updated DESC"
    cursor.execute(query, params)
    rows = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return rows


def get_overall_accuracy() -> dict:
    """获取整体准确率"""
    conn = _get_conn()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT
            COUNT(*) as total_predictions,
            SUM(CASE WHEN is_correct = 1 THEN 1 ELSE 0 END) as correct_predictions,
            AVG(CASE WHEN is_correct IS NOT NULL THEN error_margin END) as avg_error
        FROM predictions
    """)
    stats = dict(cursor.fetchone())

    cursor.execute("""
        SELECT confidence_level, COUNT(*) as cnt
        FROM ai_suggestions
        GROUP BY confidence_level
    """)
    confidence_dist = {row["confidence_level"]: row["cnt"] for row in cursor.fetchall()}

    cursor.execute("""
        SELECT status, COUNT(*) as cnt
        FROM ai_suggestions
        GROUP BY status
    """)
    status_dist = {row["status"]: row["cnt"] for row in cursor.fetchall()}

    conn.close()

    return {
        "total_predictions": stats["total_predictions"],
        "correct_predictions": stats["correct_predictions"] or 0,
        "accuracy_rate": round(stats["correct_predictions"] / stats["total_predictions"], 3) if stats["total_predictions"] > 0 else 0,
        "avg_error_margin": round(stats["avg_error"] or 0, 2),
        "confidence_distribution": confidence_dist,
        "status_distribution": status_dist,
    }


def get_predictions(
    farm_id: Optional[str] = None,
    verified_only: bool = False,
    limit: int = 100
) -> list[dict]:
    """获取预测记录"""
    conn = _get_conn()
    cursor = conn.cursor()

    query = "SELECT * FROM predictions WHERE 1=1"
    params = []

    if farm_id:
        query += " AND farm_id = ?"
        params.append(farm_id)
    if verified_only:
        query += " AND is_correct IS NOT NULL"

    query += " ORDER BY prediction_time DESC LIMIT ?"
    params.append(limit)

    cursor.execute(query, params)
    rows = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return rows


# 模块加载时初始化
init_db()
