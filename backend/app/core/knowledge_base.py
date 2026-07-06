"""场景知识库模块 — 场景指纹提取、聚类、规则自动生成

核心功能：
1. 场景指纹提取 — 每次分析后自动归档特征
2. 场景聚类 — K-Means自动发现相似模式
3. 规则生成 — 从历史数据提取阈值规则
4. 知识管理 — 按养殖场/场景类型查询
"""

import sqlite3
import json
import os
import math
from datetime import datetime
from typing import Optional
from collections import defaultdict

# 数据库路径
from app.core.config import BASE_DIR as U300
DB_PATH = os.path.join(U300, "data", "knowledge.db")


def _get_conn() -> sqlite3.Connection:
    """获取SQLite连接"""
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """初始化知识库表"""
    conn = _get_conn()
    cursor = conn.cursor()

    # 场景指纹表
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS scene_fingerprints (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            farm_id TEXT NOT NULL,
            barn_id TEXT NOT NULL,
            timestamp TEXT NOT NULL,
            -- 核心指标
            temp_in_c REAL,
            rh_in_pct REAL,
            ammonia_ppm REAL,
            heat_index_proxy REAL,
            -- 统计特征
            temp_mean REAL,
            temp_std REAL,
            rh_mean REAL,
            rh_std REAL,
            ammonia_mean REAL,
            ammonia_std REAL,
            -- 趋势特征
            temp_trend REAL,
            ammonia_trend REAL,
            -- 场景标签
            scene_label TEXT,
            cluster_id INTEGER,
            created_at TEXT NOT NULL
        )
    """)

    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_fp_farm
        ON scene_fingerprints(farm_id, barn_id)
    """)
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_fp_cluster
        ON scene_fingerprints(cluster_id)
    """)

    # 聚类中心表
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS cluster_centers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            cluster_id INTEGER NOT NULL,
            temp_mean REAL,
            rh_mean REAL,
            ammonia_mean REAL,
            heat_index_mean REAL,
            count INTEGER DEFAULT 0,
            label TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
    """)

    # 规则表
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS generated_rules (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            farm_id TEXT,
            rule_type TEXT NOT NULL,
            metric TEXT NOT NULL,
            operator TEXT NOT NULL,
            threshold REAL NOT NULL,
            confidence REAL NOT NULL,
            support_count INTEGER DEFAULT 0,
            description TEXT,
            source TEXT DEFAULT 'auto',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
    """)

    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_rules_farm
        ON generated_rules(farm_id)
    """)

    # 知识条目表
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS knowledge_entries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            farm_id TEXT,
            category TEXT NOT NULL,
            title TEXT NOT NULL,
            content TEXT NOT NULL,
            source TEXT DEFAULT 'manual',
            confidence REAL DEFAULT 1.0,
            usage_count INTEGER DEFAULT 0,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
    """)

    conn.commit()
    conn.close()
    print(f"✓ 知识库数据库已初始化: {DB_PATH}")


# ============================================================
# 场景指纹提取
# ============================================================

def extract_fingerprint(
    farm_id: str,
    barn_id: str,
    readings: list[dict],
    scene_label: Optional[str] = None
) -> dict:
    """
    从一组传感器读数中提取场景指纹

    Args:
        farm_id: 养殖场ID
        barn_id: 圈舍ID
        readings: 传感器读数列表（至少5条）
        scene_label: 场景标签（可选）

    Returns:
        场景指纹字典
    """
    if len(readings) < 3:
        return {}

    # 提取指标序列
    temps = [r.get("temp_in_c", 0) for r in readings]
    rhs = [r.get("rh_in_pct", 0) for r in readings]
    nh3s = [r.get("ammonia_ppm", 0) for r in readings]
    his = [r.get("heat_index_proxy", 0) for r in readings]

    # 计算统计特征
    def calc_stats(values):
        if not values:
            return 0, 0
        mean = sum(values) / len(values)
        variance = sum((x - mean) ** 2 for x in values) / len(values)
        std = math.sqrt(variance)
        return mean, std

    temp_mean, temp_std = calc_stats(temps)
    rh_mean, rh_std = calc_stats(rhs)
    nh3_mean, nh3_std = calc_stats(nh3s)

    # 计算趋势（简单线性回归斜率）
    def calc_trend(values):
        if len(values) < 2:
            return 0
        n = len(values)
        x_mean = (n - 1) / 2
        y_mean = sum(values) / n
        numerator = sum((i - x_mean) * (y - y_mean) for i, y in enumerate(values))
        denominator = sum((i - x_mean) ** 2 for i in range(n))
        return numerator / denominator if denominator != 0 else 0

    temp_trend = calc_trend(temps)
    nh3_trend = calc_trend(nh3s)

    fingerprint = {
        "farm_id": farm_id,
        "barn_id": barn_id,
        "timestamp": datetime.now().isoformat(),
        # 当前值
        "temp_in_c": temps[-1],
        "rh_in_pct": rhs[-1],
        "ammonia_ppm": nh3s[-1],
        "heat_index_proxy": his[-1],
        # 统计特征
        "temp_mean": round(temp_mean, 2),
        "temp_std": round(temp_std, 2),
        "rh_mean": round(rh_mean, 2),
        "rh_std": round(rh_std, 2),
        "ammonia_mean": round(nh3_mean, 2),
        "ammonia_std": round(nh3_std, 2),
        # 趋势特征
        "temp_trend": round(temp_trend, 4),
        "ammonia_trend": round(nh3_trend, 4),
        # 场景标签
        "scene_label": scene_label,
        "cluster_id": None,
    }

    return fingerprint


def save_fingerprint(fingerprint: dict):
    """保存场景指纹到数据库"""
    conn = _get_conn()
    cursor = conn.cursor()

    cursor.execute("""
        INSERT INTO scene_fingerprints
        (farm_id, barn_id, timestamp, temp_in_c, rh_in_pct, ammonia_ppm, heat_index_proxy,
         temp_mean, temp_std, rh_mean, rh_std, ammonia_mean, ammonia_std,
         temp_trend, ammonia_trend, scene_label, cluster_id, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        fingerprint["farm_id"],
        fingerprint["barn_id"],
        fingerprint["timestamp"],
        fingerprint["temp_in_c"],
        fingerprint["rh_in_pct"],
        fingerprint["ammonia_ppm"],
        fingerprint["heat_index_proxy"],
        fingerprint["temp_mean"],
        fingerprint["temp_std"],
        fingerprint["rh_mean"],
        fingerprint["rh_std"],
        fingerprint["ammonia_mean"],
        fingerprint["ammonia_std"],
        fingerprint["temp_trend"],
        fingerprint["ammonia_trend"],
        fingerprint.get("scene_label"),
        fingerprint.get("cluster_id"),
        datetime.now().isoformat(),
    ))

    conn.commit()
    conn.close()


# ============================================================
# 场景聚类（简化版K-Means）
# ============================================================

def run_clustering(n_clusters: int = 5) -> dict:
    """
    对所有场景指纹进行聚类

    Args:
        n_clusters: 聚类数量

    Returns:
        聚类结果统计
    """
    conn = _get_conn()
    cursor = conn.cursor()

    # 获取所有指纹
    cursor.execute("SELECT * FROM scene_fingerprints")
    rows = [dict(row) for row in cursor.fetchall()]

    if len(rows) < n_clusters:
        conn.close()
        return {"error": f"数据不足，需要至少{n_clusters}条指纹", "count": len(rows)}

    # 提取特征向量
    features = []
    for row in rows:
        features.append([
            row["temp_mean"],
            row["rh_mean"],
            row["ammonia_mean"],
            row["heat_index_proxy"],
        ])

    # 简化版K-Means
    import random
    centroids = random.sample(features, n_clusters)

    for _ in range(10):  # 迭代10次
        # 分配到最近的聚类
        clusters = defaultdict(list)
        for i, feat in enumerate(features):
            distances = [
                sum((f - c) ** 2 for f, c in zip(feat, cent))
                for cent in centroids
            ]
            cluster_id = distances.index(min(distances))
            clusters[cluster_id].append(i)

        # 更新聚类中心
        for cid in range(n_clusters):
            if cid in clusters and clusters[cid]:
                members = [features[i] for i in clusters[cid]]
                centroids[cid] = [
                    sum(m[i] for m in members) / len(members)
                    for i in range(len(members[0]))
                ]

    # 更新数据库中的聚类ID
    for i, feat in enumerate(features):
        distances = [
            sum((f - c) ** 2 for f, c in zip(feat, cent))
            for cent in centroids
        ]
        cluster_id = distances.index(min(distances))
        row_id = rows[i]["id"]
        cursor.execute(
            "UPDATE scene_fingerprints SET cluster_id = ? WHERE id = ?",
            (cluster_id, row_id)
        )

    # 保存聚类中心
    now = datetime.now().isoformat()
    cursor.execute("DELETE FROM cluster_centers")
    for cid, cent in enumerate(centroids):
        count = len([i for i, feat in enumerate(features)
                     if min(range(n_clusters),
                            key=lambda k: sum((f - c) ** 2 for f, c in zip(feat, centroids[k]))) == cid])
        cursor.execute("""
            INSERT INTO cluster_centers
            (cluster_id, temp_mean, rh_mean, ammonia_mean, heat_index_mean, count, label, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            cid,
            round(cent[0], 2),
            round(cent[1], 2),
            round(cent[2], 2),
            round(cent[3], 2),
            count,
            f"场景{cid}",
            now,
            now,
        ))

    conn.commit()
    conn.close()

    return {
        "clusters": n_clusters,
        "total_samples": len(rows),
        "centroids": [
            {
                "cluster_id": cid,
                "temp_mean": round(cent[0], 2),
                "rh_mean": round(cent[1], 2),
                "ammonia_mean": round(cent[2], 2),
                "heat_index_mean": round(cent[3], 2),
            }
            for cid, cent in enumerate(centroids)
        ],
    }


# ============================================================
# 规则自动生成
# ============================================================

def generate_rules(farm_id: Optional[str] = None) -> list[dict]:
    """
    从历史数据自动生成阈值规则

    Args:
        farm_id: 养殖场ID（可选，None表示全局）

    Returns:
        生成的规则列表
    """
    conn = _get_conn()
    cursor = conn.cursor()

    # 查询条件
    where = "WHERE 1=1"
    params = []
    if farm_id:
        where += " AND farm_id = ?"
        params.append(farm_id)

    # 计算各指标的统计分布
    cursor.execute(f"""
        SELECT
            AVG(temp_mean) as temp_avg,
            AVG(temp_std) as temp_std_avg,
            AVG(rh_mean) as rh_avg,
            AVG(rh_std) as rh_std_avg,
            AVG(ammonia_mean) as nh3_avg,
            AVG(ammonia_std) as nh3_std_avg,
            COUNT(*) as total
        FROM scene_fingerprints {where}
    """, params)
    stats = dict(cursor.fetchone())

    if stats["total"] < 5:
        conn.close()
        return []

    now = datetime.now().isoformat()
    rules = []

    # 温度规则：均值 + 2倍标准差
    temp_threshold = round(stats["temp_avg"] + 2 * stats["temp_std_avg"], 1)
    rules.append({
        "farm_id": farm_id,
        "rule_type": "threshold",
        "metric": "temp_in_c",
        "operator": ">",
        "threshold": temp_threshold,
        "confidence": 0.85,
        "support_count": stats["total"],
        "description": f"温度异常阈值（基于{stats['total']}条历史数据）",
    })

    # 氨气规则
    nh3_threshold = round(stats["nh3_avg"] + 2 * stats["nh3_std_avg"], 1)
    rules.append({
        "farm_id": farm_id,
        "rule_type": "threshold",
        "metric": "ammonia_ppm",
        "operator": ">",
        "threshold": nh3_threshold,
        "confidence": 0.80,
        "support_count": stats["total"],
        "description": f"氨气异常阈值（基于{stats['total']}条历史数据）",
    })

    # 湿度规则
    rh_threshold = round(stats["rh_avg"] + 2 * stats["rh_std_avg"], 1)
    rules.append({
        "farm_id": farm_id,
        "rule_type": "threshold",
        "metric": "rh_in_pct",
        "operator": ">",
        "threshold": rh_threshold,
        "confidence": 0.75,
        "support_count": stats["total"],
        "description": f"湿度异常阈值（基于{stats['total']}条历史数据）",
    })

    # 保存规则
    cursor.execute("DELETE FROM generated_rules WHERE farm_id " + ("IS NULL" if not farm_id else "= ?"), params if farm_id else [])
    for rule in rules:
        cursor.execute("""
            INSERT INTO generated_rules
            (farm_id, rule_type, metric, operator, threshold, confidence, support_count, description, source, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'auto', ?, ?)
        """, (
            rule["farm_id"], rule["rule_type"], rule["metric"], rule["operator"],
            rule["threshold"], rule["confidence"], rule["support_count"],
            rule["description"], now, now
        ))

    conn.commit()
    conn.close()

    return rules


# ============================================================
# 知识查询
# ============================================================

def get_fingerprints(
    farm_id: Optional[str] = None,
    barn_id: Optional[str] = None,
    cluster_id: Optional[int] = None,
    limit: int = 100
) -> list[dict]:
    """查询场景指纹"""
    conn = _get_conn()
    cursor = conn.cursor()

    query = "SELECT * FROM scene_fingerprints WHERE 1=1"
    params = []

    if farm_id:
        query += " AND farm_id = ?"
        params.append(farm_id)
    if barn_id:
        query += " AND barn_id = ?"
        params.append(barn_id)
    if cluster_id is not None:
        query += " AND cluster_id = ?"
        params.append(cluster_id)

    query += " ORDER BY timestamp DESC LIMIT ?"
    params.append(limit)

    cursor.execute(query, params)
    rows = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return rows


def get_clusters() -> list[dict]:
    """获取所有聚类中心"""
    conn = _get_conn()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM cluster_centers ORDER BY cluster_id")
    rows = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return rows


def get_rules(farm_id: Optional[str] = None) -> list[dict]:
    """获取生成的规则"""
    conn = _get_conn()
    cursor = conn.cursor()

    query = "SELECT * FROM generated_rules WHERE 1=1"
    params = []

    if farm_id:
        query += " AND (farm_id = ? OR farm_id IS NULL)"
        params.append(farm_id)
    else:
        query += " AND farm_id IS NULL"

    query += " ORDER BY confidence DESC"
    cursor.execute(query, params)
    rows = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return rows


def get_stats() -> dict:
    """获取知识库统计"""
    conn = _get_conn()
    cursor = conn.cursor()

    cursor.execute("SELECT COUNT(*) as cnt FROM scene_fingerprints")
    fp_count = cursor.fetchone()["cnt"]

    cursor.execute("SELECT COUNT(*) as cnt FROM cluster_centers")
    cluster_count = cursor.fetchone()["cnt"]

    cursor.execute("SELECT COUNT(*) as cnt FROM generated_rules")
    rule_count = cursor.fetchone()["cnt"]

    cursor.execute("SELECT COUNT(*) as cnt FROM knowledge_entries")
    entry_count = cursor.fetchone()["cnt"]

    conn.close()

    return {
        "fingerprints": fp_count,
        "clusters": cluster_count,
        "rules": rule_count,
        "entries": entry_count,
        "db_path": DB_PATH,
    }


# 模块加载时初始化
init_db()
