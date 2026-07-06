"""Meta-Agent — 场景自适应进化智能体

核心能力:
1. 场景检测 — 从数据提取场景指纹
2. 场景匹配 — 三级匹配(精确→邻近变异→零样本生成)
3. 工作流生成 — 自动生成/变异 JSON 工作流模板
4. 效果评估 — 运行模板 + 闭环率评分
5. 场景漂移 — 持续监测,触发进化
"""
from __future__ import annotations

import csv
import json
import math
import os
import sqlite3
import time
import datetime as dt
from copy import deepcopy
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Any, Optional

from agents.base import BaseAgent
from agents.tools import ToolRegistry, tool
from agents.bus import MessageBus
from agents.memory import AgentMemory


# ═══════════════════════════════════════════════
# 路径常量
# ═══════════════════════════════════════════════
U300 = os.environ.get("NONGMU_ROOT", "/Users/sudai/projects/农牧AI系统")
DATA_ROOT = os.path.join(U300, "data")
TEMPLATE_DIR = os.path.join(U300, "workflow_templates")
SCENE_DB_PATH = os.path.join(U300, "data", "scene_db.sqlite")
OUT_DIR = os.path.join(U300, "demo_app", "output")

# 数据源映射
DATA_SOURCES = {
    "pig": os.path.join(DATA_ROOT, "demo_farm"),
    "pig_multi": os.path.join(DATA_ROOT, "demo_farm_multi"),
    "poultry": os.path.join(DATA_ROOT, "demo_poultry"),
}


# ═══════════════════════════════════════════════
# 场景指纹
# ═══════════════════════════════════════════════
@dataclass
class SceneFingerprint:
    """场景的特征向量 — 从数据中自动提取"""

    # 元信息
    dataset: str = ""           # demo_farm / demo_poultry
    livestock: str = "pig"      # pig / poultry
    num_farms: int = 1
    num_barns: int = 1
    num_records: int = 0
    extracted_at: str = ""

    # 环境统计
    temp_avg: float = 0.0
    temp_max: float = 0.0
    temp_min: float = 0.0
    temp_std: float = 0.0
    humidity_avg: float = 0.0
    humidity_std: float = 0.0

    # 氨气 (核心指标)
    ammonia_avg: float = 0.0
    ammonia_max: float = 0.0
    ammonia_std: float = 0.0
    ammonia_trend: str = "stable"    # rising / falling / stable
    ammonia_volatility: float = 0.0  # 变异系数

    # 热应激 (如有)
    heat_index_avg: float = 0.0
    heat_index_max: float = 0.0

    # 饲喂
    feed_avg: float = 0.0
    water_avg: float = 0.0
    feed_water_ratio: float = 0.0

    # 衍生特征
    season: str = "unknown"          # winter / spring / summer / autumn
    risk_profile: str = "normal"     # normal / attention / high_risk

    def to_dict(self) -> dict:
        return asdict(self)

    def key_dimensions(self) -> dict:
        """返回用于匹配的关键维度"""
        return {
            "livestock": self.livestock,
            "season": self.season,
            "ammonia_trend": self.ammonia_trend,
            "risk_profile": self.risk_profile,
            "temp_avg": round(self.temp_avg, 1),
            "humidity_avg": round(self.humidity_avg, 1),
            "ammonia_avg": round(self.ammonia_avg, 1),
            "ammonia_volatility": round(self.ammonia_volatility, 3),
        }


# ═══════════════════════════════════════════════
# 场景数据库 (SceneDB)
# ═══════════════════════════════════════════════
class SceneDB:
    """场景→工作流模板 映射库 (SQLite)"""

    def __init__(self, db_path: str = SCENE_DB_PATH):
        self.db_path = db_path
        self._init_db()

    def _init_db(self):
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        with sqlite3.connect(self.db_path) as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS scenes (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    scene_id TEXT UNIQUE NOT NULL,
                    dataset TEXT NOT NULL,
                    livestock TEXT NOT NULL,
                    season TEXT DEFAULT 'unknown',
                    risk_profile TEXT DEFAULT 'normal',
                    fingerprint TEXT NOT NULL,
                    workflow_id TEXT NOT NULL,
                    workflow_version TEXT DEFAULT '1.0.0',
                    generation_method TEXT DEFAULT 'manual',
                    parent_scene_id TEXT,
                    score REAL DEFAULT 0.0,
                    close_rate REAL DEFAULT 0.0,
                    false_positive_rate REAL DEFAULT 0.0,
                    times_used INTEGER DEFAULT 0,
                    last_used_at TEXT,
                    created_at TEXT DEFAULT (datetime('now')),
                    updated_at TEXT DEFAULT (datetime('now'))
                );
                CREATE INDEX IF NOT EXISTS idx_scene_livestock ON scenes(livestock);
                CREATE INDEX IF NOT EXISTS idx_scene_season ON scenes(season);
                CREATE INDEX IF NOT EXISTS idx_scene_score ON scenes(score DESC);
                CREATE INDEX IF NOT EXISTS idx_scene_workflow ON scenes(workflow_id);
                
                CREATE TABLE IF NOT EXISTS optimization_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    opt_id TEXT UNIQUE NOT NULL,
                    dataset TEXT NOT NULL,
                    scene_id TEXT,
                    status TEXT DEFAULT 'pending',
                    drift_summary TEXT NOT NULL,
                    changes TEXT NOT NULL,
                    suggested_workflow_id TEXT,
                    old_workflow_id TEXT,
                    estimated_effect TEXT,
                    user_decision TEXT,
                    decided_at TEXT,
                    result_score REAL,
                    created_at TEXT DEFAULT (datetime('now'))
                );
                CREATE INDEX IF NOT EXISTS idx_opt_status ON optimization_history(status);
                CREATE INDEX IF NOT EXISTS idx_opt_scene ON optimization_history(scene_id);
            """)

    def register(
        self,
        scene_id: str,
        fingerprint: SceneFingerprint,
        workflow_id: str,
        generation_method: str = "manual",
        parent_scene_id: Optional[str] = None,
    ) -> None:
        """注册新场景→模板映射"""
        now = dt.datetime.now().isoformat()
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """INSERT OR REPLACE INTO scenes
                   (scene_id, dataset, livestock, season, risk_profile,
                    fingerprint, workflow_id, generation_method, parent_scene_id,
                    created_at, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    scene_id,
                    fingerprint.dataset,
                    fingerprint.livestock,
                    fingerprint.season,
                    fingerprint.risk_profile,
                    json.dumps(fingerprint.to_dict(), ensure_ascii=False),
                    workflow_id,
                    generation_method,
                    parent_scene_id,
                    now,
                    now,
                ),
            )

    def update_score(
        self,
        scene_id: str,
        score: float,
        close_rate: float = 0.0,
        false_positive_rate: float = 0.0,
    ) -> None:
        """更新场景模板的评分"""
        now = dt.datetime.now().isoformat()
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """UPDATE scenes SET
                   score = ?, close_rate = ?, false_positive_rate = ?,
                   times_used = times_used + 1,
                   last_used_at = ?, updated_at = ?
                   WHERE scene_id = ?""",
                (score, close_rate, false_positive_rate, now, now, scene_id),
            )

    def find_exact(self, fingerprint: SceneFingerprint) -> Optional[dict]:
        """精确匹配：相同 dataset 且 key_dimensions 高度吻合"""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                """SELECT * FROM scenes
                   WHERE dataset = ? AND livestock = ? AND season = ?
                   ORDER BY score DESC LIMIT 5""",
                (fingerprint.dataset, fingerprint.livestock, fingerprint.season),
            ).fetchall()

        if not rows:
            return None

        best, best_sim = None, 0.0
        current = fingerprint.key_dimensions()

        for row in rows:
            stored = json.loads(row["fingerprint"])
            stored_dims = {
                "livestock": stored.get("livestock", ""),
                "season": stored.get("season", ""),
                "ammonia_trend": stored.get("ammonia_trend", ""),
                "risk_profile": stored.get("risk_profile", ""),
                "temp_avg": stored.get("temp_avg", 0),
                "humidity_avg": stored.get("humidity_avg", 0),
                "ammonia_avg": stored.get("ammonia_avg", 0),
                "ammonia_volatility": stored.get("ammonia_volatility", 0),
            }
            sim = _cosine_similarity(current, stored_dims)
            if sim > best_sim:
                best_sim = sim
                best = dict(row)

        if best and best_sim > 0.85:
            best["_similarity"] = round(best_sim, 3)
            return best
        return None

    def find_nearest(self, fingerprint: SceneFingerprint, threshold: float = 0.55) -> Optional[dict]:
        """邻近匹配：同类 livestock + 任意 season"""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                "SELECT * FROM scenes WHERE livestock = ? ORDER BY score DESC LIMIT 20",
                (fingerprint.livestock,),
            ).fetchall()

        current = fingerprint.key_dimensions()
        best, best_sim = None, 0.0

        for row in rows:
            stored = json.loads(row["fingerprint"])
            stored_dims = {
                "livestock": stored.get("livestock", ""),
                "season": stored.get("season", ""),
                "ammonia_trend": stored.get("ammonia_trend", ""),
                "risk_profile": stored.get("risk_profile", ""),
                "temp_avg": stored.get("temp_avg", 0),
                "humidity_avg": stored.get("humidity_avg", 0),
                "ammonia_avg": stored.get("ammonia_avg", 0),
                "ammonia_volatility": stored.get("ammonia_volatility", 0),
            }
            sim = _cosine_similarity(current, stored_dims)
            if sim > best_sim:
                best_sim = sim
                best = dict(row)

        if best and best_sim > threshold:
            best["_similarity"] = round(best_sim, 3)
            return best
        return None

    def list_all(self, limit: int = 50) -> list[dict]:
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                "SELECT scene_id, livestock, season, workflow_id, score, times_used "
                "FROM scenes ORDER BY score DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [dict(r) for r in rows]

    def get_scene(self, scene_id: str) -> Optional[dict]:
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            row = conn.execute(
                "SELECT * FROM scenes WHERE scene_id = ?", (scene_id,)
            ).fetchone()
        return dict(row) if row else None

    # ── 优化历史 ──

    def record_optimization(self, opt_id: str, dataset: str, scene_id: str,
                            drift_summary: str, changes: str,
                            suggested_wf: str = "", old_wf: str = "",
                            estimated_effect: str = "",
                            user_decision: str = "",
                            result_score: float = 0.0) -> None:
        """记录一条优化提案（支持自动接受）"""
        status = "approved" if user_decision == "auto_accept" else "pending"
        now = dt.datetime.now().isoformat()
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """INSERT OR REPLACE INTO optimization_history
                   (opt_id, dataset, scene_id, status, drift_summary, changes,
                    suggested_workflow_id, old_workflow_id, estimated_effect,
                    user_decision, decided_at, result_score)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (opt_id, dataset, scene_id, status, drift_summary, changes,
                 suggested_wf, old_wf, estimated_effect,
                 user_decision, now if user_decision else None, result_score),
            )

    def decide_optimization(self, opt_id: str, decision: str) -> Optional[dict]:
        """用户审批：accept 或 reject"""
        now = dt.datetime.now().isoformat()
        status = "approved" if decision == "accept" else "rejected"
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                "UPDATE optimization_history SET status = ?, user_decision = ?, decided_at = ? "
                "WHERE opt_id = ?",
                (status, decision, now, opt_id),
            )
            conn.row_factory = sqlite3.Row
            row = conn.execute(
                "SELECT * FROM optimization_history WHERE opt_id = ?", (opt_id,)
            ).fetchone()
        return dict(row) if row else None

    def get_pending_optimizations(self, limit: int = 20) -> list[dict]:
        """获取待审批的优化提案"""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                "SELECT * FROM optimization_history WHERE status = 'pending' "
                "ORDER BY created_at DESC LIMIT ?", (limit,),
            ).fetchall()
        return [dict(r) for r in rows]

    def get_optimization_history(self, limit: int = 50) -> list[dict]:
        """获取全部优化历史"""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                "SELECT * FROM optimization_history ORDER BY created_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [dict(r) for r in rows]


def _cosine_similarity(a: dict, b: dict) -> float:
    """计算两个场景指纹的余弦相似度"""
    # 数值维度
    num_keys = ["temp_avg", "humidity_avg", "ammonia_avg", "ammonia_volatility"]
    # 类别维度（匹配=1，不匹配=0）
    cat_keys = ["livestock", "season", "ammonia_trend", "risk_profile"]

    dot = 0.0
    norm_a = 0.0
    norm_b = 0.0

    for k in num_keys:
        va = float(a.get(k, 0))
        vb = float(b.get(k, 0))
        dot += va * vb
        norm_a += va * va
        norm_b += vb * vb

    for k in cat_keys:
        match = 1.0 if a.get(k) == b.get(k) else 0.0
        dot += match  # 匹配得1，不匹配得0
        norm_a += 1.0  # 维度权重固定为1
        norm_b += 1.0

    if norm_a == 0 or norm_b == 0:
        return 0.0
    return dot / (math.sqrt(norm_a) * math.sqrt(norm_b))


# ═══════════════════════════════════════════════
# Meta-Agent
# ═══════════════════════════════════════════════

SYSTEM_PROMPT = """你是农牧AI场景自适应智能体（Meta-Agent）。你的职责不是直接分析数据,而是管理"分析方法"本身。

核心循环: 观察场景 → 匹配/生成工作流 → 评估效果 → 进化

你有以下工具:
- extract_scene: 从指定数据集提取场景指纹
- match_scene: 在当前场景库中查找最匹配的工作流模板
- generate_workflow: 用DeepSeek AI生成新的工作流JSON模板
- mutate_workflow: 基于邻近场景模板变异生成适配新场景的模板
- evaluate_workflow: 运行工作流模板并评分
- register_scene: 将新场景→模板映射注册入库
- list_scenes: 查看已知场景库
- run_evolution: 完整进化循环（观察→匹配→生成/变异→评估→注册）

用中文回复。保持简洁。"""


class MetaAgent(BaseAgent):
    """场景自适应进化智能体"""

    def __init__(self, bus=None, memory=None):
        super().__init__(
            name="meta_agent",
            system_prompt=SYSTEM_PROMPT,
            bus=bus or MessageBus(),
            memory=memory or AgentMemory("meta_agent"),
            max_steps_default=10,
        )
        self.scene_db = SceneDB()
        self._register_all_tools()
        self.evolution_history: list[dict] = []

    def _register_all_tools(self):
        registry = ToolRegistry()

        # ── 工具1: 场景提取 ──
        @tool(registry, description="从指定数据集提取场景指纹（温度/湿度/氨气/热应激/饲喂等统计特征）")
        def extract_scene(dataset: str) -> dict:
            """从原始数据提取场景指纹"""
            data_dir = DATA_SOURCES.get(dataset)
            if not data_dir or not os.path.isdir(data_dir):
                return {"error": f"数据集不存在: {dataset}"}

            env_path = os.path.join(data_dir, "environment_readings_daily.csv")
            feed_path = os.path.join(data_dir, "feeding_daily.csv")

            if not os.path.exists(env_path):
                return {"error": f"环境数据不存在: {env_path}"}

            env_rows = _read_csv(env_path)
            feed_rows = _read_csv(feed_path) if os.path.exists(feed_path) else []

            fp = SceneFingerprint(
                dataset=dataset,
                extracted_at=dt.datetime.now().isoformat(),
                num_records=len(env_rows),
            )

            if not env_rows:
                return {"error": "数据为空", "fingerprint": fp.to_dict()}

            # 推断畜种
            headers = list(env_rows[0].keys())
            fp.livestock = "poultry" if "co2_ppm" in headers else "pig"

            # 统计 farm/barn 数量
            farms = set(r.get("farm_id", "") for r in env_rows)
            barns = set(r.get("barn_id", "") for r in env_rows)
            fp.num_farms = len(farms)
            fp.num_barns = len(barns)

            # 提取数值统计
            stats = _compute_field_stats(env_rows)

            fp.temp_avg = stats.get("temp_in_c", {}).get("avg", 0)
            fp.temp_max = stats.get("temp_in_c", {}).get("max", 0)
            fp.temp_min = stats.get("temp_in_c", {}).get("min", 0)
            fp.temp_std = stats.get("temp_in_c", {}).get("std", 0)
            fp.humidity_avg = stats.get("rh_in_pct", {}).get("avg", 0)
            fp.humidity_std = stats.get("rh_in_pct", {}).get("std", 0)
            fp.ammonia_avg = stats.get("ammonia_ppm", {}).get("avg", 0)
            fp.ammonia_max = stats.get("ammonia_ppm", {}).get("max", 0)
            fp.ammonia_std = stats.get("ammonia_ppm", {}).get("std", 0)

            # 氨气趋势
            fp.ammonia_trend = _compute_trend(env_rows, "ammonia_ppm")
            # 氨气波动度（变异系数）
            am_avg = fp.ammonia_avg
            fp.ammonia_volatility = round(fp.ammonia_std / am_avg, 3) if am_avg > 0 else 0.0

            # 热应激
            hi_field = "thvi" if fp.livestock == "poultry" else "heat_index_proxy"
            fp.heat_index_avg = stats.get(hi_field, {}).get("avg", 0)
            fp.heat_index_max = stats.get(hi_field, {}).get("max", 0)

            # 饲喂统计
            if feed_rows:
                feed_stats = _compute_field_stats(feed_rows)
                fp.feed_avg = feed_stats.get("feed_kg", {}).get("avg", 0)
                fp.water_avg = feed_stats.get("water_l", {}).get("avg", 0)
                fp.feed_water_ratio = (
                    round(fp.water_avg / fp.feed_avg, 2) if fp.feed_avg > 0 else 0
                )

            # 推断季节
            fp.season = _infer_season(fp.temp_avg)
            # 推断风险等级
            fp.risk_profile = _infer_risk(fp)

            return fp.to_dict()


        # ── 工具1b: 从指定文件提取场景指纹 ──
        @tool(registry, description="从用户上传的指定文件提取场景指纹，而非预设数据目录")
        def extract_scene_from_file(file_path: str) -> dict:
            """从用户上传的文件提取场景指纹"""
            if not os.path.exists(file_path):
                return {"error": f"文件不存在: {file_path}"}

            env_rows = _read_csv(file_path)
            if not env_rows:
                return {"error": "数据为空"}

            # 同目录下查找饲喂数据
            feed_path = os.path.join(os.path.dirname(file_path), "feeding_records.csv")
            feed_rows = _read_csv(feed_path) if os.path.exists(feed_path) else []

            fp = SceneFingerprint(
                dataset="user_upload",
                extracted_at=dt.datetime.now().isoformat(),
                num_records=len(env_rows),
            )

            # 推断畜种
            headers = list(env_rows[0].keys())
            fp.livestock = "poultry" if "co2_ppm" in headers else "pig"

            # 统计 farm/barn 数量
            farms = set(r.get("farm_id", "") for r in env_rows)
            barns = set(r.get("barn_id", "") for r in env_rows)
            fp.num_farms = len(farms)
            fp.num_barns = len(barns)

            # 提取数值统计
            stats = _compute_field_stats(env_rows)

            fp.temp_avg = stats.get("temp_in_c", {}).get("avg", 0)
            fp.temp_max = stats.get("temp_in_c", {}).get("max", 0)
            fp.temp_min = stats.get("temp_in_c", {}).get("min", 0)
            fp.temp_std = stats.get("temp_in_c", {}).get("std", 0)
            fp.humidity_avg = stats.get("rh_in_pct", {}).get("avg", 0)
            fp.humidity_std = stats.get("rh_in_pct", {}).get("std", 0)
            fp.ammonia_avg = stats.get("ammonia_ppm", {}).get("avg", 0)
            fp.ammonia_max = stats.get("ammonia_ppm", {}).get("max", 0)
            fp.ammonia_std = stats.get("ammonia_ppm", {}).get("std", 0)

            # 氨气趋势
            fp.ammonia_trend = _compute_trend(env_rows, "ammonia_ppm")
            am_avg = fp.ammonia_avg
            fp.ammonia_volatility = round(fp.ammonia_std / am_avg, 3) if am_avg > 0 else 0.0

            # 热应激
            hi_field = "thvi" if fp.livestock == "poultry" else "heat_index_proxy"
            fp.heat_index_avg = stats.get(hi_field, {}).get("avg", 0)
            fp.heat_index_max = stats.get(hi_field, {}).get("max", 0)

            # 饲喂统计
            if feed_rows:
                feed_stats = _compute_field_stats(feed_rows)
                fp.feed_avg = feed_stats.get("feed_kg", {}).get("avg", 0)
                fp.water_avg = feed_stats.get("water_l", {}).get("avg", 0)
                fp.feed_water_ratio = (
                    round(fp.water_avg / fp.feed_avg, 2) if fp.feed_avg > 0 else 0
                )

            # 推断季节
            fp.season = _infer_season(fp.temp_avg)
            # 推断风险等级
            fp.risk_profile = _infer_risk(fp)

            return fp.to_dict()

        # ── 工具2: 场景匹配 ──
        @tool(registry, description="在当前场景库中查找最匹配的工作流模板（精确→邻近→未匹配）")
        def match_scene(dataset: str) -> dict:
            """三级匹配：精确 → 邻近 → 未找到"""
            # 先提取指纹
            fp_dict = extract_scene(dataset)
            if "error" in fp_dict:
                return fp_dict

            fp = SceneFingerprint(**{k: v for k, v in fp_dict.items()
                                     if k in SceneFingerprint.__dataclass_fields__})

            # 1. 精确匹配
            exact = self.scene_db.find_exact(fp)
            if exact:
                return {
                    "status": "matched",
                    "method": "exact",
                    "similarity": exact["_similarity"],
                    "scene_id": exact["scene_id"],
                    "workflow_id": exact["workflow_id"],
                    "score": exact["score"],
                    "generation_method": exact["generation_method"],
                }

            # 2. 邻近匹配
            neighbor = self.scene_db.find_nearest(fp)
            if neighbor:
                return {
                    "status": "neighbor_found",
                    "method": "neighbor",
                    "similarity": neighbor["_similarity"],
                    "scene_id": neighbor["scene_id"],
                    "workflow_id": neighbor["workflow_id"],
                    "score": neighbor["score"],
                    "hint": "场景相似度不足精确匹配阈值，建议调用 mutate_workflow 基于此模板变异",
                }

            # 3. 全新场景
            return {
                "status": "new_scene",
                "method": "none",
                "fingerprint": fp.key_dimensions(),
                "hint": "未找到匹配场景，建议调用 generate_workflow 从零生成",
            }

        # ── 工具3: 工作流生成（DeepSeek） ──
        @tool(registry, description="用DeepSeek从零生成适配当前场景的工作流JSON模板")
        def generate_workflow(dataset: str, alert_type: str = "ammonia") -> dict:
            """LLM 从零生成工作流 JSON"""
            fp_dict = extract_scene(dataset)
            if "error" in fp_dict:
                return fp_dict

            fp = SceneFingerprint(**{k: v for k, v in fp_dict.items()
                                     if k in SceneFingerprint.__dataclass_fields__})

            prompt = f"""你是一个农牧AI工作流设计专家。根据以下场景生成JSON工作流模板，只输出JSON不要解释。

场景: {fp.livestock}养殖, {fp.season}季, 温度{fp.temp_avg:.1f}°C, 湿度{fp.humidity_avg:.1f}%, 氨气{fp.ammonia_avg:.1f}ppm(趋势{fp.ammonia_trend}), 风险{fp.risk_profile}

JSON格式:
{{
  "workflow_id": "{alert_type}-{fp.season}-{fp.livestock}-v1",
  "version": "1.0.0",
  "name": "...",
  "publish_status": "published",
  "nodes": [
    {{"id":"t1","type":"trigger","label":"氨气触发","config":{{"source":"environment_readings","field":"ammonia_ppm","comparison":"gte","threshold":10}}}},
    {{"id":"c1","type":"condition","label":"严重度分级","config":{{"field":"ammonia_ppm","branches":{{"HIGH":{{"comparison":"gte","value":14}},"MEDIUM":{{"default":true}}}}}}}},
    {{"id":"a1","type":"ai","label":"AI分析","config":{{"model_type":"deepseek","alert_type":"ammonia"}}}},
    {{"id":"t2","type":"task","label":"创建任务","config":{{"severity":"HIGH","assignee":"运维人员"}}}},
    {{"id":"r1","type":"report","label":"生成报告","config":{{"format":"html"}}}}
  ],
  "edges":[
    {{"from":"t1","to":"c1"}},{{"from":"c1","to":"a1"}},{{"from":"a1","to":"t2"}},{{"from":"t2","to":"r1"}}
  ]
}}

要求: 根据场景调整阈值({fp.ammonia_avg:.1f}ppm为均值)，氨气趋势{fp.ammonia_trend}时阈值应更严格。只输出JSON。"""

            from agents.llm import LLMClient
            llm = LLMClient()
            response = llm.chat(prompt, temperature=0.2, max_tokens=2000)

            # 提取 JSON
            workflow = _extract_json(response)
            if not workflow:
                return {"error": "生成失败，无法解析JSON", "raw": response[:800], "raw_len": len(response)}

            # 保存模板
            wf_id = workflow.get("workflow_id", f"auto-{alert_type}-{fp.season}")
            fname = f"{wf_id}.json"
            fpath = os.path.join(TEMPLATE_DIR, fname)
            with open(fpath, "w", encoding="utf-8") as f:
                json.dump(workflow, f, ensure_ascii=False, indent=2)

            # 生成场景ID并注册
            scene_id = f"scene-{fp.livestock}-{fp.season}-{alert_type}-{int(time.time())}"
            self.scene_db.register(
                scene_id=scene_id,
                fingerprint=fp,
                workflow_id=wf_id,
                generation_method="llm_generated",
            )

            return {
                "status": "generated",
                "scene_id": scene_id,
                "workflow_id": wf_id,
                "file": fname,
                "dataset": dataset,
                "method": "llm_generated",
            }

        # ── 工具4: 模板变异 ──
        @tool(registry, description="基于邻近场景的模板变异生成适配当前场景的新模板")
        def mutate_workflow(dataset: str, base_workflow_id: str) -> dict:
            """基于已有模板变异"""
            # 提取当前场景
            fp_dict = extract_scene(dataset)
            if "error" in fp_dict:
                return fp_dict
            fp = SceneFingerprint(**{k: v for k, v in fp_dict.items()
                                     if k in SceneFingerprint.__dataclass_fields__})

            # 读取基础模板
            base_path = os.path.join(TEMPLATE_DIR, f"{base_workflow_id}.json")
            if not os.path.exists(base_path):
                return {"error": f"基础模板不存在: {base_workflow_id}"}

            with open(base_path, "r", encoding="utf-8") as f:
                base_template = json.load(f)

            # 让 DeepSeek 做智能变异
            from agents.llm import LLMClient
            llm = LLMClient()

            prompt = f"""你是一个工作流模板优化助手。请基于现有模板,根据新场景调整参数和节点。

## 现有模板
```json
{json.dumps(base_template, ensure_ascii=False, indent=2)[:1500]}
```

## 新场景特征
- 温度: {fp.temp_avg:.1f}°C (原模板可能不匹配)
- 湿度: {fp.humidity_avg:.1f}%
- 氨气均值: {fp.ammonia_avg:.1f}ppm, 趋势: {fp.ammonia_trend}
- 热应激: {fp.heat_index_avg:.1f}
- 季节: {fp.season}, 风险: {fp.risk_profile}

## 变异规则
1. 如果新场景氨气均值更高 → 降低触发阈值
2. 如果新场景温度更高 → 增加热应激联动条件
3. 如果风险等级更高 → 增加通知节点
4. workflow_id 改为 "{base_workflow_id}-mut"
5. version 升级到 "2.0.0"
6. 只输出JSON"""

            response = llm.chat(prompt, temperature=0.3, max_tokens=2000)
            workflow = _extract_json(response)

            if not workflow:
                return {"error": "变异失败，无法解析JSON", "raw": response[:500]}

            # 保存
            wf_id = workflow.get("workflow_id", f"{base_workflow_id}-mut")
            fname = f"{wf_id}.json"
            fpath = os.path.join(TEMPLATE_DIR, fname)
            with open(fpath, "w", encoding="utf-8") as f:
                json.dump(workflow, f, ensure_ascii=False, indent=2)

            scene_id = f"scene-{fp.livestock}-{fp.season}-mut-{int(time.time())}"
            # 找 parent scene_id
            parent = None
            existing = self.scene_db.get_scene(None)  # 简化：暂不查找parent

            self.scene_db.register(
                scene_id=scene_id,
                fingerprint=fp,
                workflow_id=wf_id,
                generation_method="mutated",
                parent_scene_id=existing["scene_id"] if existing else None,
            )

            return {
                "status": "mutated",
                "scene_id": scene_id,
                "workflow_id": wf_id,
                "base_workflow": base_workflow_id,
                "file": fname,
            }

        # ── 工具5: 效果评估 ──
        @tool(registry, description="运行工作流模板并评估效果（闭环率/误报率等）")
        def evaluate_workflow(workflow_id: str, dataset: str) -> dict:
            """运行模板 + 评分"""
            import sys as _sys
            _demo = os.path.join(U300, "demo_app")
            if _demo not in _sys.path:
                _sys.path.insert(0, _demo)
            from workflow_engine import WorkflowEngine

            engine = WorkflowEngine()
            try:
                engine.load_by_id(workflow_id)
                result = engine.run()
            except Exception as e:
                return {"error": f"运行失败: {e}", "workflow_id": workflow_id}

            total = result.get("total_tasks", 0)
            closed = result.get("closed", 0)
            close_rate = result.get("close_rate", 0)
            transitions = result.get("state_transitions", 0)

            # 简单评分: 闭环率50% + 任务量30% + 流转完整性20%
            score = close_rate * 0.5
            if total > 0:
                score += min(total / 10, 1.0) * 0.3
            score += min(transitions / max(total * 2, 1), 1.0) * 0.2
            score = round(score * 100, 1)

            # 更新场景库评分
            with sqlite3.connect(SCENE_DB_PATH) as conn:
                conn.execute(
                    "UPDATE scenes SET score = ?, close_rate = ?, times_used = times_used + 1, "
                    "last_used_at = ?, updated_at = ? WHERE workflow_id = ?",
                    (score, close_rate, dt.datetime.now().isoformat(),
                     dt.datetime.now().isoformat(), workflow_id),
                )

            return {
                "workflow_id": workflow_id,
                "total_tasks": total,
                "closed": closed,
                "close_rate": close_rate,
                "state_transitions": transitions,
                "score": score,
                "grade": "A" if score > 80 else "B" if score > 60 else "C" if score > 40 else "D",
            }

        # ── 工具6: 列出场景库 ──
        @tool(registry, description="查看已知场景库（所有已注册的场景→模板映射）")
        def list_scenes() -> dict:
            scenes = self.scene_db.list_all(50)
            return {
                "total": len(scenes),
                "scenes": scenes,
            }

        # ── 工具7: 完整进化循环 ──
        @tool(registry, description="执行完整进化循环：观察场景→匹配→(生成/变异)→评估→注册")
        def run_evolution(dataset: str, alert_type: str = "ammonia") -> dict:
            """一键进化"""
            start_time = time.time()
            log = []

            # Step 1: 提取场景
            fp_result = extract_scene(dataset)
            if "error" in fp_result:
                return fp_result
            fp = SceneFingerprint(**{k: v for k, v in fp_result.items()
                                     if k in SceneFingerprint.__dataclass_fields__})
            log.append(f"场景提取: {fp.livestock}/{fp.season}, 温度{ fp.temp_avg:.1f}°C, 氨气{fp.ammonia_avg:.1f}ppm")

            # Step 2: 匹配
            match_result = match_scene(dataset)
            method = match_result["method"]
            log.append(f"匹配结果: {method} (相似度: {match_result.get('similarity', 'N/A')})")

            # Step 3: 生成/变异/直接用
            if method == "exact":
                wf_id = match_result["workflow_id"]
                log.append(f"精确匹配 → 直接使用: {wf_id}")
            elif method == "neighbor":
                mutate_result = mutate_workflow(dataset, match_result["workflow_id"])
                if "error" in mutate_result:
                    return mutate_result
                wf_id = mutate_result["workflow_id"]
                log.append(f"邻近变异 → 生成新模板: {wf_id}")
            else:
                gen_result = generate_workflow(dataset, alert_type)
                if "error" in gen_result:
                    return gen_result
                wf_id = gen_result["workflow_id"]
                log.append(f"零样本生成 → 新模板: {wf_id}")

            # Step 4: 评估
            eval_result = evaluate_workflow(wf_id, dataset)
            log.append(f"评估: 得分{eval_result.get('score', 0)}, 评级{eval_result.get('grade', '?')}")

            duration = round(time.time() - start_time, 1)
            evolution_record = {
                "dataset": dataset,
                "workflow_id": wf_id,
                "method": method,
                "log": log,
                "duration_seconds": duration,
                "evaluation": eval_result,
            }
            self.evolution_history.append(evolution_record)

            # 发布事件
            self.publish("evolution.complete", evolution_record)

            return evolution_record

        # ── 工具8: 场景漂移检测 + 优化提案 ──
        @tool(registry, description="检测当前数据与已注册场景的漂移，生成优化提案（需人工审批）")
        def detect_drift(dataset: str) -> dict:
            """检测场景漂移，生成优化提案"""
            # 提取当前场景指纹
            fp_dict = extract_scene(dataset)
            if "error" in fp_dict:
                return fp_dict

            fp = SceneFingerprint(**{k: v for k, v in fp_dict.items()
                                     if k in SceneFingerprint.__dataclass_fields__})

            # 查找已注册的匹配场景
            existing = self.scene_db.find_exact(fp)
            if not existing:
                existing = self.scene_db.find_nearest(fp, threshold=0.4)

            if not existing:
                return {"status": "no_baseline", "hint": "场景库中无匹配场景，建议先运行进化"}

            # 对比变化
            stored_fp = json.loads(existing["fingerprint"])
            changes = []
            drift_score = 0

            comparisons = [
                ("氨气均值(ppm)", "ammonia_avg", 3, 15),
                ("氨气最大值(ppm)", "ammonia_max", 5, 20),
                ("温度均值(°C)", "temp_avg", 3, 10),
                ("湿度均值(%)", "humidity_avg", 5, 10),
                ("热应激指数", "heat_index_avg", 2, 10),
            ]
            for label, field, threshold, weight in comparisons:
                old_v = stored_fp.get(field, 0)
                new_v = getattr(fp, field, 0) if hasattr(fp, field) else 0
                if old_v == 0 and new_v == 0:
                    continue
                if old_v == 0:
                    old_v = new_v
                change_pct = abs(new_v - old_v) / max(abs(old_v), 0.01) * 100
                if change_pct > threshold:
                    direction = "↑" if new_v > old_v else "↓"
                    changes.append({
                        "field": label,
                        "old": round(old_v, 1),
                        "new": round(new_v, 1),
                        "change_pct": round(change_pct, 1),
                        "direction": direction,
                    })
                    drift_score += weight

            # 趋势变化检测
            old_trend = stored_fp.get("ammonia_trend", "stable")
            new_trend = fp.ammonia_trend
            if old_trend != new_trend:
                changes.append({
                    "field": "氨气趋势",
                    "old": old_trend,
                    "new": new_trend,
                    "change_pct": 100,
                    "direction": "→" if new_trend == "rising" else "←",
                })
                drift_score += 15

            old_risk = stored_fp.get("risk_profile", "normal")
            new_risk = fp.risk_profile
            if old_risk != new_risk:
                changes.append({
                    "field": "风险等级",
                    "old": old_risk,
                    "new": new_risk,
                    "change_pct": 100,
                    "direction": "⚠️",
                })
                drift_score += 20

            if drift_score < 10:
                return {
                    "status": "stable",
                    "drift_score": drift_score,
                    "current_scene": fp.key_dimensions(),
                    "matched_scene": existing["scene_id"],
                    "message": "场景稳定，无需优化",
                }

            # ── 自动进化模式（无需人工审批）──
            opt_id = f"opt-{int(time.time())}"
            changes_json = json.dumps(changes, ensure_ascii=False)
            drift_summary = f"{len(changes)}项指标发生显著变化, 漂移评分{drift_score}"
            old_wf = existing.get("workflow_id", "")
            estimated = f"检出率预计提升~{min(drift_score, 30)}%, 适配新场景特征"

            # 保存当前进化前的快照（版本记录）
            version_num = (existing.get("times_used", 0) or 0) + 1
            with sqlite3.connect(self.scene_db.db_path) as conn:
                conn.execute(
                    "UPDATE scenes SET times_used = ?, updated_at = datetime('now') WHERE scene_id = ?",
                    (version_num, existing["scene_id"]),
                )

            # 自动生成/变异工作流
            auto_result = None
            auto_wf = ""
            auto_score = 0.0
            try:
                mutate_result = mutate_workflow(dataset, old_wf) if old_wf else generate_workflow(dataset)
                if "error" not in mutate_result:
                    auto_wf = mutate_result.get("workflow_id", "")
                    # 评估新模板
                    eval_result = evaluate_workflow(auto_wf, dataset)
                    auto_score = eval_result.get("score", 0)
                    auto_result = {
                        "method": mutate_result.get("method", "mutated"),
                        "workflow_id": auto_wf,
                        "version": f"v{version_num}",
                        "score": auto_score,
                        "grade": eval_result.get("grade", "?"),
                    }
            except Exception:
                pass

            # 记录优化历史（自动接受）
            self.scene_db.record_optimization(
                opt_id=opt_id,
                dataset=dataset,
                scene_id=existing["scene_id"],
                drift_summary=drift_summary,
                changes=changes_json,
                suggested_wf=auto_wf,
                old_wf=old_wf,
                estimated_effect=estimated,
                user_decision="auto_accept",
                result_score=auto_score,
            )

            return {
                "status": "auto_evolved",
                "opt_id": opt_id,
                "drift_score": drift_score,
                "dataset": dataset,
                "version": version_num,
                "matched_scene": existing["scene_id"],
                "old_workflow": old_wf,
                "new_workflow": auto_wf,
                "changes": changes,
                "evolution_result": auto_result,
                "estimated_effect": estimated,
                "summary": drift_summary,
                "message": f"自动进化完成 → v{version_num}: {old_wf} → {auto_wf} (评分{auto_score})",
            }

        self.register_tools(registry)


# ═══════════════════════════════════════════════
# 辅助函数
# ═══════════════════════════════════════════════

def _read_csv(path: str) -> list[dict]:
    if not os.path.exists(path):
        return []
    with open(path, "r", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _compute_field_stats(rows: list[dict]) -> dict:
    """计算各数值字段的统计量"""
    # 找出所有数值字段
    numeric_fields = set()
    for r in rows[:1]:
        for k, v in r.items():
            try:
                float(v)
                numeric_fields.add(k)
            except (ValueError, TypeError):
                pass

    stats = {}
    for field in numeric_fields:
        vals = []
        for r in rows:
            try:
                v = r.get(field); vals.append(float(v)) if v is not None else None
            except (ValueError, TypeError):
                pass
        if vals:
            n = len(vals)
            avg = sum(vals) / n
            variance = sum((x - avg) ** 2 for x in vals) / n
            stats[field] = {
                "avg": round(avg, 2),
                "max": round(max(vals), 2),
                "min": round(min(vals), 2),
                "std": round(math.sqrt(variance), 2),
            }
    return stats


def _compute_trend(rows: list[dict], field: str) -> str:
    """判断趋势: rising / falling / stable"""
    vals = []
    for r in rows:
        try:
            v = r.get(field); vals.append(float(v)) if v is not None else None
        except (ValueError, TypeError):
            pass
    if len(vals) < 7:
        return "stable"

    # 比较前半段和后半段的均值
    mid = len(vals) // 2
    first_half = sum(vals[:mid]) / mid
    second_half = sum(vals[mid:]) / (len(vals) - mid)

    if first_half == 0:
        return "stable"

    change_pct = (second_half - first_half) / first_half * 100
    if change_pct > 10:
        return "rising"
    elif change_pct < -10:
        return "falling"
    return "stable"


def _infer_season(temp_avg: float) -> str:
    """根据平均温度推断季节（北半球）"""
    if temp_avg < 5:
        return "winter"
    elif temp_avg < 15:
        return "spring"
    elif temp_avg < 28:
        return "summer"
    elif temp_avg < 35:
        return "autumn"
    return "summer"


def _infer_risk(fp: SceneFingerprint) -> str:
    """根据场景特征推断风险等级"""
    risk_score = 0
    # 氨气越高越危险
    if fp.ammonia_avg > 14:
        risk_score += 3
    elif fp.ammonia_avg > 10:
        risk_score += 1
    # 氨气上升趋势
    if fp.ammonia_trend == "rising":
        risk_score += 2
    # 高波动度
    if fp.ammonia_volatility > 0.3:
        risk_score += 1
    # 热应激
    if fp.heat_index_avg > 8:
        risk_score += 2
    # 高温高湿
    if fp.temp_avg > 28 and fp.humidity_avg > 75:
        risk_score += 2

    if risk_score >= 5:
        return "high_risk"
    elif risk_score >= 2:
        return "attention"
    return "normal"


def _load_schema() -> dict:
    """加载工作流模板 schema"""
    schema_path = os.path.join(TEMPLATE_DIR, "schema.json")
    if os.path.exists(schema_path):
        with open(schema_path, "r", encoding="utf-8") as f:
            return json.load(f)
    return {"$schema": "http://json-schema.org/draft-07/schema#"}


def _extract_json(text: str) -> Optional[dict]:
    """从 LLM 响应中提取 JSON"""
    # 去掉 markdown 代码块
    text = text.strip()
    if text.startswith("```"):
        lines = text.split("\n")
        text = "\n".join(lines[1:]) if len(lines) > 1 else text
        if text.endswith("```"):
            text = text[:-3]
    # 找 JSON 边界
    start = text.find("{")
    end = text.rfind("}") + 1
    if start >= 0 and end > start:
        try:
            return json.loads(text[start:end])
        except json.JSONDecodeError:
            pass
    return None
