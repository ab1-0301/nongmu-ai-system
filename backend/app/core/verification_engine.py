"""渐进式验证引擎 — 牧原模式：小范围试点→扩大→全面推广

核心思想：
- 不A/B同时运行，而是先后运行
- 小范围试点控制风险
- 快速回滚，快速失败
- 渐进式验证，逐步扩大覆盖
"""

import sqlite3
import json
import uuid
from datetime import datetime, timedelta
from typing import Optional, List, Dict
from dataclasses import dataclass, asdict


# 数据库路径
from app.core.config import BASE_DIR as U300
DB_PATH = f"{U300}/data/agri_ai.db"


def _get_conn() -> sqlite3.Connection:
    """获取SQLite连接"""
    import os
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """初始化验证数据库"""
    conn = _get_conn()
    cursor = conn.cursor()

    # 验证计划表
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS verification_plans (
            plan_id TEXT PRIMARY KEY,
            workflow_old TEXT NOT NULL,
            workflow_new TEXT NOT NULL,
            stage TEXT DEFAULT 'pilot',
            status TEXT DEFAULT 'pending',
            pilot_scenarios TEXT,
            expand_scenarios TEXT,
            observation_days INTEGER DEFAULT 7,
            rollback_threshold_close_rate REAL DEFAULT 5.0,
            rollback_threshold_false_positive INTEGER DEFAULT 3,
            baseline_close_rate REAL,
            baseline_false_positive INTEGER,
            created_at TEXT,
            started_at TEXT,
            completed_at TEXT
        )
    """)

    # 验证记录表
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS verification_records (
            record_id TEXT PRIMARY KEY,
            plan_id TEXT NOT NULL,
            scenario_id TEXT NOT NULL,
            workflow_id TEXT NOT NULL,
            day INTEGER,
            close_rate REAL,
            false_positive INTEGER,
            total_tasks INTEGER,
            closed_tasks INTEGER,
            is_rolled_back BOOLEAN DEFAULT FALSE,
            recorded_at TEXT,
            FOREIGN KEY (plan_id) REFERENCES verification_plans(plan_id)
        )
    """)

    # 验证历史表（记录所有验证结果）
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS verification_history (
            history_id TEXT PRIMARY KEY,
            plan_id TEXT NOT NULL,
            workflow_old TEXT NOT NULL,
            workflow_new TEXT NOT NULL,
            result TEXT NOT NULL,
            reason TEXT,
            metrics TEXT,
            started_at TEXT,
            completed_at TEXT
        )
    """)

    conn.commit()
    conn.close()


# 初始化数据库
init_db()


@dataclass
class VerificationPlan:
    """验证计划"""
    plan_id: str
    workflow_old: str
    workflow_new: str
    stage: str = "pilot"  # pilot/expand/full
    status: str = "pending"  # pending/running/completed/rolled_back
    pilot_scenarios: List[str] = None
    expand_scenarios: List[str] = None
    observation_days: int = 7
    rollback_threshold_close_rate: float = 5.0
    rollback_threshold_false_positive: int = 3
    baseline_close_rate: float = 0.0
    baseline_false_positive: int = 0
    created_at: str = None
    started_at: str = None
    completed_at: str = None

    def __post_init__(self):
        if self.pilot_scenarios is None:
            self.pilot_scenarios = []
        if self.expand_scenarios is None:
            self.expand_scenarios = []
        if self.created_at is None:
            self.created_at = datetime.now().isoformat()


@dataclass
class VerificationRecord:
    """验证记录"""
    record_id: str
    plan_id: str
    scenario_id: str
    workflow_id: str
    day: int
    close_rate: float
    false_positive: int
    total_tasks: int
    closed_tasks: int
    is_rolled_back: bool = False
    recorded_at: str = None

    def __post_init__(self):
        if self.recorded_at is None:
            self.recorded_at = datetime.now().isoformat()


class VerificationEngine:
    """渐进式验证引擎"""

    def __init__(self):
        self.db_path = DB_PATH

    def create_plan(
        self,
        workflow_old: str,
        workflow_new: str,
        pilot_scenarios: List[str],
        observation_days: int = 7,
        rollback_threshold_close_rate: float = 5.0,
        rollback_threshold_false_positive: int = 3
    ) -> VerificationPlan:
        """创建验证计划"""
        plan_id = f"verify_{uuid.uuid4().hex[:8]}"

        plan = VerificationPlan(
            plan_id=plan_id,
            workflow_old=workflow_old,
            workflow_new=workflow_new,
            stage="pilot",
            status="pending",
            pilot_scenarios=pilot_scenarios,
            observation_days=observation_days,
            rollback_threshold_close_rate=rollback_threshold_close_rate,
            rollback_threshold_false_positive=rollback_threshold_false_positive
        )

        # 获取基线数据（旧工作流的历史表现）
        baseline = self._get_workflow_baseline(workflow_old)
        plan.baseline_close_rate = baseline.get("close_rate", 0.0)
        plan.baseline_false_positive = baseline.get("false_positive", 0)

        # 保存到数据库
        self._save_plan(plan)

        return plan

    def start_plan(self, plan_id: str) -> dict:
        """开始验证计划"""
        plan = self._get_plan(plan_id)
        if not plan:
            return {"error": "验证计划不存在"}

        if plan.status != "pending":
            return {"error": f"计划状态为{plan.status}，无法启动"}

        plan.status = "running"
        plan.started_at = datetime.now().isoformat()
        self._save_plan(plan)

        return {
            "plan_id": plan.plan_id,
            "stage": plan.stage,
            "status": plan.status,
            "message": f"验证计划已启动，试点场景: {plan.pilot_scenarios}"
        }

    def record_result(
        self,
        plan_id: str,
        scenario_id: str,
        close_rate: float,
        false_positive: int,
        total_tasks: int,
        closed_tasks: int
    ) -> dict:
        """记录验证结果"""
        plan = self._get_plan(plan_id)
        if not plan:
            return {"error": "验证计划不存在"}

        if plan.status != "running":
            return {"error": f"计划状态为{plan.status}，无法记录"}

        # 计算当前是第几天
        started_at = datetime.fromisoformat(plan.started_at)
        current_day = (datetime.now() - started_at).days + 1

        # 创建记录
        record = VerificationRecord(
            record_id=f"rec_{uuid.uuid4().hex[:8]}",
            plan_id=plan_id,
            scenario_id=scenario_id,
            workflow_id=plan.workflow_new,
            day=current_day,
            close_rate=close_rate,
            false_positive=false_positive,
            total_tasks=total_tasks,
            closed_tasks=closed_tasks
        )

        # 保存记录
        self._save_record(record)

        # 检查是否需要回滚
        rollback_check = self.check_rollback(plan_id)

        return {
            "record_id": record.record_id,
            "day": current_day,
            "rollback_check": rollback_check
        }

    def check_rollback(self, plan_id: str) -> dict:
        """检查是否需要回滚"""
        plan = self._get_plan(plan_id)
        if not plan:
            return {"error": "验证计划不存在"}

        records = self._get_records(plan_id)
        if not records:
            return {"should_rollback": False, "reason": "暂无记录"}

        # 计算平均指标
        avg_close_rate = sum(r.close_rate for r in records) / len(records)
        total_false_positive = sum(r.false_positive for r in records)

        # 对比基线
        close_rate_drop = plan.baseline_close_rate - avg_close_rate
        false_positive_increase = total_false_positive - plan.baseline_false_positive

        # 检查阈值
        if close_rate_drop > plan.rollback_threshold_close_rate:
            return {
                "should_rollback": True,
                "reason": f"闭环率下降{close_rate_drop:.1f}%，超过阈值{plan.rollback_threshold_close_rate}%",
                "metrics": {
                    "avg_close_rate": avg_close_rate,
                    "baseline_close_rate": plan.baseline_close_rate,
                    "drop": close_rate_drop
                }
            }

        if false_positive_increase > plan.rollback_threshold_false_positive:
            return {
                "should_rollback": True,
                "reason": f"误报增加{false_positive_increase}个，超过阈值{plan.rollback_threshold_false_positive}",
                "metrics": {
                    "total_false_positive": total_false_positive,
                    "baseline_false_positive": plan.baseline_false_positive,
                    "increase": false_positive_increase
                }
            }

        return {
            "should_rollback": False,
            "metrics": {
                "avg_close_rate": avg_close_rate,
                "total_false_positive": total_false_positive,
                "days_elapsed": len(set(r.day for r in records)),
                "observation_days": plan.observation_days
            }
        }

    def rollback(self, plan_id: str, reason: str = "") -> dict:
        """回滚到旧版本"""
        plan = self._get_plan(plan_id)
        if not plan:
            return {"error": "验证计划不存在"}

        # 更新计划状态
        plan.status = "rolled_back"
        plan.completed_at = datetime.now().isoformat()
        self._save_plan(plan)

        # 记录到历史
        self._record_history(plan, "rolled_back", reason)

        return {
            "plan_id": plan_id,
            "status": "rolled_back",
            "reason": reason,
            "message": f"已回滚到旧版本: {plan.workflow_old}"
        }

    def expand(self, plan_id: str, expand_scenarios: List[str]) -> dict:
        """扩大验证范围"""
        plan = self._get_plan(plan_id)
        if not plan:
            return {"error": "验证计划不存在"}

        if plan.stage != "pilot":
            return {"error": f"当前阶段为{plan.stage}，无法扩大"}

        # 检查试点是否完成
        records = self._get_records(plan_id)
        days_elapsed = len(set(r.day for r in records))
        if days_elapsed < plan.observation_days:
            return {"error": f"试点未完成，已观察{days_elapsed}天，需{plan.observation_days}天"}

        # 更新计划
        plan.stage = "expand"
        plan.expand_scenarios = expand_scenarios
        self._save_plan(plan)

        return {
            "plan_id": plan_id,
            "stage": "expand",
            "expand_scenarios": expand_scenarios,
            "message": f"已扩大验证范围，新增场景: {expand_scenarios}"
        }

    def full_rollout(self, plan_id: str) -> dict:
        """全面推广"""
        plan = self._get_plan(plan_id)
        if not plan:
            return {"error": "验证计划不存在"}

        if plan.stage != "expand":
            return {"error": f"当前阶段为{plan.stage}，无法全面推广"}

        # 检查扩大验证是否完成
        records = self._get_records(plan_id)
        days_elapsed = len(set(r.day for r in records))
        if days_elapsed < plan.observation_days * 2:  # 扩大阶段需要更长时间
            return {"error": f"扩大验证未完成，已观察{days_elapsed}天，需{plan.observation_days * 2}天"}

        # 更新计划
        plan.stage = "full"
        plan.status = "completed"
        plan.completed_at = datetime.now().isoformat()
        self._save_plan(plan)

        # 记录到历史
        self._record_history(plan, "completed", "全面推广成功")

        return {
            "plan_id": plan_id,
            "stage": "full",
            "status": "completed",
            "message": f"验证完成，新工作流已全面推广: {plan.workflow_new}"
        }

    def get_plan(self, plan_id: str) -> Optional[dict]:
        """获取验证计划"""
        plan = self._get_plan(plan_id)
        if not plan:
            return None

        records = self._get_records(plan_id)

        return {
            "plan": asdict(plan),
            "records": [asdict(r) for r in records],
            "summary": self._calculate_summary(plan, records)
        }

    def list_plans(self, status: str = None) -> List[dict]:
        """列出验证计划"""
        conn = _get_conn()
        if status:
            rows = conn.execute(
                "SELECT * FROM verification_plans WHERE status = ? ORDER BY created_at DESC",
                (status,)
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM verification_plans ORDER BY created_at DESC"
            ).fetchall()
        conn.close()

        return [dict(row) for row in rows]

    # ── 内部方法 ──

    def _get_plan(self, plan_id: str) -> Optional[VerificationPlan]:
        """获取验证计划（内部）"""
        conn = _get_conn()
        row = conn.execute(
            "SELECT * FROM verification_plans WHERE plan_id = ?",
            (plan_id,)
        ).fetchone()
        conn.close()

        if not row:
            return None

        return VerificationPlan(
            plan_id=row["plan_id"],
            workflow_old=row["workflow_old"],
            workflow_new=row["workflow_new"],
            stage=row["stage"],
            status=row["status"],
            pilot_scenarios=json.loads(row["pilot_scenarios"]) if row["pilot_scenarios"] else [],
            expand_scenarios=json.loads(row["expand_scenarios"]) if row["expand_scenarios"] else [],
            observation_days=row["observation_days"],
            rollback_threshold_close_rate=row["rollback_threshold_close_rate"],
            rollback_threshold_false_positive=row["rollback_threshold_false_positive"],
            baseline_close_rate=row["baseline_close_rate"],
            baseline_false_positive=row["baseline_false_positive"],
            created_at=row["created_at"],
            started_at=row["started_at"],
            completed_at=row["completed_at"]
        )

    def _save_plan(self, plan: VerificationPlan):
        """保存验证计划"""
        conn = _get_conn()
        conn.execute("""
            INSERT OR REPLACE INTO verification_plans
            (plan_id, workflow_old, workflow_new, stage, status,
             pilot_scenarios, expand_scenarios, observation_days,
             rollback_threshold_close_rate, rollback_threshold_false_positive,
             baseline_close_rate, baseline_false_positive,
             created_at, started_at, completed_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            plan.plan_id, plan.workflow_old, plan.workflow_new,
            plan.stage, plan.status,
            json.dumps(plan.pilot_scenarios), json.dumps(plan.expand_scenarios),
            plan.observation_days,
            plan.rollback_threshold_close_rate, plan.rollback_threshold_false_positive,
            plan.baseline_close_rate, plan.baseline_false_positive,
            plan.created_at, plan.started_at, plan.completed_at
        ))
        conn.commit()
        conn.close()

    def _get_records(self, plan_id: str) -> List[VerificationRecord]:
        """获取验证记录"""
        conn = _get_conn()
        rows = conn.execute(
            "SELECT * FROM verification_records WHERE plan_id = ? ORDER BY recorded_at",
            (plan_id,)
        ).fetchall()
        conn.close()

        return [
            VerificationRecord(
                record_id=row["record_id"],
                plan_id=row["plan_id"],
                scenario_id=row["scenario_id"],
                workflow_id=row["workflow_id"],
                day=row["day"],
                close_rate=row["close_rate"],
                false_positive=row["false_positive"],
                total_tasks=row["total_tasks"],
                closed_tasks=row["closed_tasks"],
                is_rolled_back=row["is_rolled_back"],
                recorded_at=row["recorded_at"]
            )
            for row in rows
        ]

    def _save_record(self, record: VerificationRecord):
        """保存验证记录"""
        conn = _get_conn()
        conn.execute("""
            INSERT INTO verification_records
            (record_id, plan_id, scenario_id, workflow_id, day,
             close_rate, false_positive, total_tasks, closed_tasks,
             is_rolled_back, recorded_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            record.record_id, record.plan_id, record.scenario_id,
            record.workflow_id, record.day,
            record.close_rate, record.false_positive,
            record.total_tasks, record.closed_tasks,
            record.is_rolled_back, record.recorded_at
        ))
        conn.commit()
        conn.close()

    def _get_workflow_baseline(self, workflow_id: str) -> dict:
        """获取工作流基线数据"""
        # 从workflow_runs表获取历史数据
        try:
            conn = _get_conn()
            rows = conn.execute("""
                SELECT close_rate, false_positive
                FROM workflow_runs
                WHERE workflow_id = ?
                ORDER BY started_at DESC
                LIMIT 10
            """, (workflow_id,)).fetchall()
            conn.close()

            if rows:
                avg_close_rate = sum(r["close_rate"] for r in rows) / len(rows)
                avg_false_positive = sum(r["false_positive"] for r in rows) / len(rows)
                return {
                    "close_rate": round(avg_close_rate, 2),
                    "false_positive": int(avg_false_positive)
                }
        except Exception:
            pass

        return {"close_rate": 0.0, "false_positive": 0}

    def _calculate_summary(self, plan: VerificationPlan, records: List[VerificationRecord]) -> dict:
        """计算验证摘要"""
        if not records:
            return {"status": "no_data"}

        avg_close_rate = sum(r.close_rate for r in records) / len(records)
        total_false_positive = sum(r.false_positive for r in records)
        total_tasks = sum(r.total_tasks for r in records)
        days_elapsed = len(set(r.day for r in records))

        # 计算相对基线的变化
        close_rate_change = avg_close_rate - plan.baseline_close_rate
        false_positive_change = total_false_positive - plan.baseline_false_positive

        return {
            "avg_close_rate": round(avg_close_rate, 2),
            "total_false_positive": total_false_positive,
            "total_tasks": total_tasks,
            "days_elapsed": days_elapsed,
            "observation_days": plan.observation_days,
            "baseline_close_rate": plan.baseline_close_rate,
            "baseline_false_positive": plan.baseline_false_positive,
            "close_rate_change": round(close_rate_change, 2),
            "false_positive_change": false_positive_change,
            "is_improving": close_rate_change > 0 and false_positive_change <= 0
        }

    def _record_history(self, plan: VerificationPlan, result: str, reason: str):
        """记录验证历史"""
        conn = _get_conn()
        conn.execute("""
            INSERT INTO verification_history
            (history_id, plan_id, workflow_old, workflow_new, result,
             reason, metrics, started_at, completed_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            f"hist_{uuid.uuid4().hex[:8]}",
            plan.plan_id,
            plan.workflow_old,
            plan.workflow_new,
            result,
            reason,
            json.dumps({"stage": plan.stage}),
            plan.started_at,
            plan.completed_at
        ))
        conn.commit()
        conn.close()
