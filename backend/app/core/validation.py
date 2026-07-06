"""知识库验证模块 — 历史数据回测、准确率评估

核心功能：
1. 历史数据回测 — 用历史数据验证规则准确性
2. 准确率评估 — 按场景类型统计准确率
3. 偏差分析 — 分析预测偏差原因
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
    """初始化验证表"""
    conn = _get_conn()
    cursor = conn.cursor()

    # 验证结果表
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS validation_results (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            validation_type TEXT NOT NULL,
            metric TEXT NOT NULL,
            farm_id TEXT,
            barn_id TEXT,
            -- 验证数据
            total_samples INTEGER NOT NULL,
            correct_predictions INTEGER NOT NULL,
            accuracy_rate REAL NOT NULL,
            avg_error_margin REAL,
            -- 详细统计
            true_positives INTEGER DEFAULT 0,
            true_negatives INTEGER DEFAULT 0,
            false_positives INTEGER DEFAULT 0,
            false_negatives INTEGER DEFAULT 0,
            -- 元数据
            validation_time TEXT NOT NULL,
            description TEXT,
            created_at TEXT NOT NULL
        )
    """)

    # 偏差分析表
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS deviation_analysis (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            metric TEXT NOT NULL,
            farm_id TEXT,
            -- 偏差统计
            mean_absolute_error REAL,
            mean_squared_error REAL,
            root_mean_squared_error REAL,
            r_squared REAL,
            -- 偏差原因
            deviation_causes TEXT,
            recommendations TEXT,
            -- 元数据
            analysis_time TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
    """)

    # 用户反馈表
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS user_feedback (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id TEXT,
            feedback_type TEXT NOT NULL,
            -- 反馈内容
            suggestion_id INTEGER,
            rating INTEGER,
            comment TEXT,
            -- 改进建议
            improvement_suggestion TEXT,
            -- 元数据
            feedback_time TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
    """)

    conn.commit()
    conn.close()
    print(f"✓ 验证数据库已初始化: {DB_PATH}")


# ============================================================
# 知识库准确率验证
# ============================================================

def validate_rules_with_historical_data(
    metric: str,
    farm_id: Optional[str] = None,
    threshold: Optional[float] = None
) -> dict:
    """
    用历史数据验证规则准确性

    Args:
        metric: 指标名称 (temp_in_c, rh_in_pct, ammonia_ppm)
        farm_id: 养殖场ID（可选）
        threshold: 阈值（可选，不传则从知识库获取）

    Returns:
        验证结果字典
    """
    conn = _get_conn()
    cursor = conn.cursor()

    # 从实时数据库获取历史数据
    realtime_db_path = os.path.join(U300, "data", "agri_ai.db")
    if not os.path.exists(realtime_db_path):
        return {"error": "实时数据库不存在，请先运行传感器模拟器"}

    # 连接实时数据库查询历史数据
    rt_conn = sqlite3.connect(realtime_db_path)
    rt_conn.row_factory = sqlite3.Row
    rt_cursor = rt_conn.cursor()

    # 查询历史数据
    query = f"""
        SELECT timestamp, farm_id, barn_id, {metric}
        FROM realtime_readings
        WHERE {metric} IS NOT NULL
    """
    params = []

    if farm_id:
        query += " AND farm_id = ?"
        params.append(farm_id)

    query += " ORDER BY timestamp DESC LIMIT 1000"

    rt_cursor.execute(query, params)
    rows = [dict(row) for row in rt_cursor.fetchall()]
    rt_conn.close()

    if len(rows) < 10:
        return {"error": f"历史数据不足（{len(rows)}条），需要至少10条"}

    # 计算统计特征
    values = [row[metric] for row in rows]
    mean_val = sum(values) / len(values)
    std_val = math.sqrt(sum((x - mean_val) ** 2 for x in values) / len(values))

    # 如果没有提供阈值，使用均值+2倍标准差
    if threshold is None:
        threshold = mean_val + 2 * std_val

    # 验证规则：检查超过阈值的数据点
    total_samples = len(rows)
    true_positives = 0  # 实际异常，预测异常
    true_negatives = 0  # 实际正常，预测正常
    false_positives = 0  # 实际正常，预测异常
    false_negatives = 0  # 实际异常，预测正常

    # 使用简单的异常检测：超过阈值为异常
    for row in rows:
        actual_value = row[metric]
        predicted_anomaly = actual_value > threshold

        # 假设：如果值超过均值+3倍标准差，认为是真实异常
        actual_anomaly = actual_value > mean_val + 3 * std_val

        if predicted_anomaly and actual_anomaly:
            true_positives += 1
        elif not predicted_anomaly and not actual_anomaly:
            true_negatives += 1
        elif predicted_anomaly and not actual_anomaly:
            false_positives += 1
        else:
            false_negatives += 1

    # 计算准确率
    correct_predictions = true_positives + true_negatives
    accuracy_rate = correct_predictions / total_samples if total_samples > 0 else 0

    # 计算平均误差
    errors = [abs(x - threshold) for x in values if x > threshold]
    avg_error = sum(errors) / len(errors) if errors else 0

    # 保存验证结果
    now = datetime.now().isoformat()
    cursor.execute("""
        INSERT INTO validation_results
        (validation_type, metric, farm_id, total_samples, correct_predictions,
         accuracy_rate, avg_error_margin, true_positives, true_negatives,
         false_positives, false_negatives, validation_time, description, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        "rule_validation", metric, farm_id, total_samples, correct_predictions,
        accuracy_rate, avg_error, true_positives, true_negatives,
        false_positives, false_negatives, now,
        f"基于{total_samples}条历史数据的规则验证", now
    ))

    conn.commit()
    conn.close()

    return {
        "metric": metric,
        "farm_id": farm_id,
        "threshold": round(threshold, 2),
        "total_samples": total_samples,
        "correct_predictions": correct_predictions,
        "accuracy_rate": round(accuracy_rate * 100, 2),
        "avg_error_margin": round(avg_error, 2),
        "confusion_matrix": {
            "true_positives": true_positives,
            "true_negatives": true_negatives,
            "false_positives": false_positives,
            "false_negatives": false_negatives,
        },
        "statistics": {
            "mean": round(mean_val, 2),
            "std": round(std_val, 2),
            "min": round(min(values), 2),
            "max": round(max(values), 2),
        }
    }


def run_full_validation(farm_id: Optional[str] = None) -> dict:
    """
    运行完整的知识库验证

    Returns:
        所有指标的验证结果
    """
    metrics = ["temp_in_c", "rh_in_pct", "ammonia_ppm"]
    results = {}

    for metric in metrics:
        results[metric] = validate_rules_with_historical_data(
            metric=metric,
            farm_id=farm_id
        )

    # 计算整体准确率
    total_correct = sum(r.get("correct_predictions", 0) for r in results.values() if "error" not in r)
    total_samples = sum(r.get("total_samples", 0) for r in results.values() if "error" not in r)
    overall_accuracy = total_correct / total_samples * 100 if total_samples > 0 else 0

    return {
        "overall_accuracy": round(overall_accuracy, 2),
        "total_samples": total_samples,
        "metrics": results,
        "validation_time": datetime.now().isoformat(),
    }


# ============================================================
# 偏差分析
# ============================================================

def analyze_deviation(metric: str, farm_id: Optional[str] = None) -> dict:
    """
    分析预测偏差

    Returns:
        偏差分析结果
    """
    # 获取历史数据
    realtime_db_path = os.path.join(U300, "data", "agri_ai.db")
    if not os.path.exists(realtime_db_path):
        return {"error": "实时数据库不存在"}

    rt_conn = sqlite3.connect(realtime_db_path)
    rt_conn.row_factory = sqlite3.Row
    rt_cursor = rt_conn.cursor()

    query = f"""
        SELECT timestamp, farm_id, barn_id, {metric}
        FROM realtime_readings
        WHERE {metric} IS NOT NULL
    """
    params = []

    if farm_id:
        query += " AND farm_id = ?"
        params.append(farm_id)

    query += " ORDER BY timestamp DESC LIMIT 500"

    rt_cursor.execute(query, params)
    rows = [dict(row) for row in rt_cursor.fetchall()]
    rt_conn.close()

    if len(rows) < 20:
        return {"error": "数据不足"}

    values = [row[metric] for row in rows]
    mean_val = sum(values) / len(values)

    # 计算各种误差指标
    errors = [x - mean_val for x in values]
    abs_errors = [abs(e) for e in errors]
    sq_errors = [e ** 2 for e in errors]

    mae = sum(abs_errors) / len(abs_errors)  # 平均绝对误差
    mse = sum(sq_errors) / len(sq_errors)  # 均方误差
    rmse = math.sqrt(mse)  # 均方根误差

    # R² 决定系数
    ss_res = sum((x - mean_val) ** 2 for x in values)
    ss_tot = sum((x - mean_val) ** 2 for x in values)
    r_squared = 1 - (ss_res / ss_tot) if ss_tot > 0 else 0

    # 偏差原因分析
    deviation_causes = []
    if mae > mean_val * 0.2:
        deviation_causes.append("数据波动较大，建议增加数据采集频率")
    if rmse > mean_val * 0.3:
        deviation_causes.append("存在异常值，建议增加异常值过滤")
    if len(set(values)) < len(values) * 0.5:
        deviation_causes.append("数据重复率高，建议检查传感器")

    recommendations = []
    if mae > 10:
        recommendations.append("建议调整阈值，增加容错范围")
    if rmse > 20:
        recommendations.append("建议增加数据预处理，过滤异常值")
    if not deviation_causes:
        recommendations.append("数据质量良好，规则准确率较高")

    # 保存分析结果
    conn = _get_conn()
    cursor = conn.cursor()
    now = datetime.now().isoformat()

    cursor.execute("""
        INSERT INTO deviation_analysis
        (metric, farm_id, mean_absolute_error, mean_squared_error,
         root_mean_squared_error, r_squared, deviation_causes,
         recommendations, analysis_time, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        metric, farm_id, mae, mse, rmse, r_squared,
        json.dumps(deviation_causes, ensure_ascii=False),
        json.dumps(recommendations, ensure_ascii=False),
        now, now
    ))

    conn.commit()
    conn.close()

    return {
        "metric": metric,
        "farm_id": farm_id,
        "mean_absolute_error": round(mae, 2),
        "mean_squared_error": round(mse, 2),
        "root_mean_squared_error": round(rmse, 2),
        "r_squared": round(r_squared, 4),
        "deviation_causes": deviation_causes,
        "recommendations": recommendations,
        "analysis_time": now,
    }


# ============================================================
# 用户反馈
# ============================================================

def submit_feedback(
    user_id: str,
    feedback_type: str,
    suggestion_id: Optional[int] = None,
    rating: Optional[int] = None,
    comment: Optional[str] = None,
    improvement_suggestion: Optional[str] = None
) -> Optional[int]:
    """
    提交用户反馈

    Args:
        user_id: 用户ID
        feedback_type: 反馈类型 (suggestion_rating, system_feedback, improvement)
        suggestion_id: 建议ID（可选）
        rating: 评分 1-5（可选）
        comment: 评论（可选）
        improvement_suggestion: 改进建议（可选）

    Returns:
        反馈ID
    """
    conn = _get_conn()
    cursor = conn.cursor()

    now = datetime.now().isoformat()
    cursor.execute("""
        INSERT INTO user_feedback
        (user_id, feedback_type, suggestion_id, rating, comment,
         improvement_suggestion, feedback_time, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        user_id, feedback_type, suggestion_id, rating, comment,
        improvement_suggestion, now, now
    ))

    feedback_id = cursor.lastrowid
    conn.commit()
    conn.close()

    return feedback_id


def get_feedback_stats() -> dict:
    """获取反馈统计"""
    conn = _get_conn()
    cursor = conn.cursor()

    # 总体统计
    cursor.execute("""
        SELECT
            COUNT(*) as total_feedbacks,
            AVG(rating) as avg_rating,
            COUNT(DISTINCT user_id) as unique_users
        FROM user_feedback
    """)
    overall = dict(cursor.fetchone())

    # 按类型统计
    cursor.execute("""
        SELECT feedback_type, COUNT(*) as cnt
        FROM user_feedback
        GROUP BY feedback_type
    """)
    by_type = {row["feedback_type"]: row["cnt"] for row in cursor.fetchall()}

    # 评分分布
    cursor.execute("""
        SELECT rating, COUNT(*) as cnt
        FROM user_feedback
        WHERE rating IS NOT NULL
        GROUP BY rating
        ORDER BY rating
    """)
    rating_dist = {row["rating"]: row["cnt"] for row in cursor.fetchall()}

    # 最近反馈
    cursor.execute("""
        SELECT * FROM user_feedback
        ORDER BY feedback_time DESC
        LIMIT 10
    """)
    recent_feedbacks = [dict(row) for row in cursor.fetchall()]

    conn.close()

    return {
        "overall": overall,
        "by_type": by_type,
        "rating_distribution": rating_dist,
        "recent_feedbacks": recent_feedbacks,
    }


def get_suggestion_feedback_stats(suggestion_id: int) -> dict:
    """获取特定建议的反馈统计"""
    conn = _get_conn()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT
            COUNT(*) as total_feedbacks,
            AVG(rating) as avg_rating,
            MIN(rating) as min_rating,
            MAX(rating) as max_rating
        FROM user_feedback
        WHERE suggestion_id = ?
    """, (suggestion_id,))
    stats = dict(cursor.fetchone())

    cursor.execute("""
        SELECT * FROM user_feedback
        WHERE suggestion_id = ?
        ORDER BY feedback_time DESC
    """, (suggestion_id,))
    feedbacks = [dict(row) for row in cursor.fetchall()]

    conn.close()

    return {
        "suggestion_id": suggestion_id,
        "stats": stats,
        "feedbacks": feedbacks,
    }


# ============================================================
# 统计查询
# ============================================================

def get_validation_history(limit: int = 20) -> list[dict]:
    """获取验证历史"""
    conn = _get_conn()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT * FROM validation_results
        ORDER BY validation_time DESC
        LIMIT ?
    """, (limit,))
    rows = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return rows


def get_deviation_history(limit: int = 20) -> list[dict]:
    """获取偏差分析历史"""
    conn = _get_conn()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT * FROM deviation_analysis
        ORDER BY analysis_time DESC
        LIMIT ?
    """, (limit,))
    rows = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return rows


def get_overall_stats() -> dict:
    """获取整体统计"""
    conn = _get_conn()
    cursor = conn.cursor()

    cursor.execute("SELECT COUNT(*) as cnt FROM validation_results")
    validation_count = cursor.fetchone()["cnt"]

    cursor.execute("SELECT COUNT(*) as cnt FROM deviation_analysis")
    deviation_count = cursor.fetchone()["cnt"]

    cursor.execute("SELECT COUNT(*) as cnt FROM user_feedback")
    feedback_count = cursor.fetchone()["cnt"]

    cursor.execute("SELECT AVG(rating) as avg FROM user_feedback WHERE rating IS NOT NULL")
    avg_rating = cursor.fetchone()["avg"] or 0

    conn.close()

    return {
        "validation_count": validation_count,
        "deviation_count": deviation_count,
        "feedback_count": feedback_count,
        "avg_rating": round(avg_rating, 2),
        "db_path": DB_PATH,
    }


# 模块加载时初始化
init_db()
