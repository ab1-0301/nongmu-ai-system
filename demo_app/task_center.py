#!/usr/bin/env python3
"""农牧AI 系统 — 任务中心模块 (N2)

提供: 增强任务模型 | 状态机流转 | 流转日志 | 统计查询 | CSV/JSON 导出
状态机: OPEN → IN_PROGRESS → CLOSED
"""

from __future__ import annotations

import csv
import datetime as dt
import json
import os
from dataclasses import dataclass, field, asdict
from typing import Any, Optional

# ============================================================
# 路径常量
# ============================================================
U300_ROOT = "/Users/sudai/Projects/农牧AI系统"
OUT_DIR = os.path.join(U300_ROOT, "demo_app", "output", "tasks")

# ============================================================
# 状态机定义
# ============================================================
VALID_TRANSITIONS = {
    "OPEN": {"IN_PROGRESS"},
    "IN_PROGRESS": {"CLOSED"},
    "CLOSED": set(),  # 终态, 不可再流转
}

STATUS_LABELS = {
    "OPEN": "待处理",
    "IN_PROGRESS": "处理中",
    "CLOSED": "已关闭",
}

# ============================================================
# 增强任务模型
# ============================================================
@dataclass
class Task:
    """增强任务模型 — 完整字段 + 状态流转时间戳"""

    task_id: str
    workflow_run_id: str
    date: str                          # 业务日期
    farm_id: str
    barn_id: str
    alert_type: str                    # AMMONIA_HIGH / HEAT_STRESS_RISK
    severity: str                      # HIGH / MEDIUM

    # 指派信息
    title: str
    assignee: str
    suggestion: str                    # 处置建议

    # 状态字段
    status: str = "OPEN"               # OPEN / IN_PROGRESS / CLOSED
    result: str = ""                   # 处理结果描述
    action_taken: str = ""             # 具体处置措施
    operator: str = ""                 # 实际操作人

    # 附件与时间戳
    attachment_url: str = ""           # 附件链接(可空)
    created_at: str = ""               # 创建时间 ISO
    updated_at: str = ""               # 最后更新时间
    closed_at: str = ""                # 关闭时间
    in_progress_at: str = ""           # 开始处理时间

    # 流转日志
    state_history: list[dict] = field(default_factory=list)  # [{from, to, timestamp, operator, note}]

    # 来源数据(用于追溯)
    source_data: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        """转为扁平字典(不含 state_history 嵌套), 适合 CSV 导出"""
        d = asdict(self)
        # 将 state_history 转为 JSON 字符串
        d["state_history"] = json.dumps(d["state_history"], ensure_ascii=False)
        d["source_data"] = json.dumps(d["source_data"], ensure_ascii=False)
        return d

    @classmethod
    def from_dict(cls, d: dict) -> Task:
        d = dict(d)
        # 解析 JSON 字段
        if isinstance(d.get("state_history"), str) and d["state_history"]:
            d["state_history"] = json.loads(d["state_history"])
        if isinstance(d.get("source_data"), str) and d["source_data"]:
            d["source_data"] = json.loads(d["source_data"])
        return cls(**{k: v for k, v in d.items() if k in cls.__dataclass_fields__})


# ============================================================
# 任务中心
# ============================================================
class TaskCenter:
    """任务中心: 创建、流转、查询、统计、导出"""

    def __init__(self, workflow_run_id: str):
        self.workflow_run_id = workflow_run_id
        self._tasks: dict[str, Task] = {}   # task_id → Task
        self._counter = 0

    # ---- 创建 ----

    def create_task(self,
                    date: str,
                    farm_id: str,
                    barn_id: str,
                    alert_type: str,
                    severity: str,
                    title: str = "",
                    assignee: str = "",
                    suggestion: str = "",
                    attachment_url: str = "",
                    source_data: Optional[dict] = None,
                    ) -> Task:
        """创建新任务 (初始状态: OPEN)"""
        self._counter += 1
        task_id = f"TASK-{self._counter:04d}"
        now = dt.datetime.now().isoformat(timespec="seconds")

        task = Task(
            task_id=task_id,
            workflow_run_id=self.workflow_run_id,
            date=date,
            farm_id=farm_id,
            barn_id=barn_id,
            alert_type=alert_type,
            severity=severity,
            title=title or f"{alert_type}处置（{severity}）",
            assignee=assignee or "值班人员",
            suggestion=suggestion,
            status="OPEN",
            created_at=now,
            updated_at=now,
            source_data=source_data or {},
            state_history=[{
                "from": None,
                "to": "OPEN",
                "timestamp": now,
                "operator": "system",
                "note": "任务自动创建",
            }],
        )
        self._tasks[task_id] = task
        return task

    # ---- 状态流转 ----

    def transition(self, task_id: str, to_status: str,
                   operator: str = "", result: str = "",
                   action_taken: str = "", attachment_url: str = "",
                   note: str = "") -> Task:
        """执行状态流转: OPEN → IN_PROGRESS → CLOSED

        Args:
            task_id: 任务ID
            to_status: 目标状态 (IN_PROGRESS / CLOSED)
            operator: 操作人
            result: 处理结果
            action_taken: 处置措施
            attachment_url: 附件URL
            note: 备注

        Returns:
            更新后的 Task

        Raises:
            ValueError: 状态机不允许此流转
            KeyError: 任务不存在
        """
        task = self._tasks.get(task_id)
        if task is None:
            raise KeyError(f"任务不存在: {task_id}")

        # 验证状态机
        allowed = VALID_TRANSITIONS.get(task.status, set())
        if to_status not in allowed:
            valid_str = " / ".join(allowed) if allowed else "(终态, 不可流转)"
            raise ValueError(
                f"状态流转被拒绝: {task.status} → {to_status} (允许: {task.status} → {valid_str})"
            )

        # 执行流转
        from_status = task.status
        now = dt.datetime.now().isoformat(timespec="seconds")

        task.status = to_status
        task.updated_at = now

        if operator:
            task.operator = operator
        if result:
            task.result = result
        if action_taken:
            task.action_taken = action_taken
        if attachment_url:
            task.attachment_url = attachment_url

        # 特定流转的时间戳
        if to_status == "IN_PROGRESS":
            task.in_progress_at = now
        elif to_status == "CLOSED":
            task.closed_at = now

        # 记录流转日志
        task.state_history.append({
            "from": from_status,
            "to": to_status,
            "timestamp": now,
            "operator": operator or "system",
            "note": note or f"状态流转: {STATUS_LABELS.get(from_status,'?')} → {STATUS_LABELS.get(to_status,'?')}",
        })

        return task

    def bulk_transition(self, task_ids: list[str], to_status: str,
                        operator: str = "", result: str = "",
                        action_taken: str = "") -> list[Task]:
        """批量状态流转"""
        results = []
        for tid in task_ids:
            try:
                t = self.transition(tid, to_status, operator=operator,
                                   result=result, action_taken=action_taken)
                results.append(t)
            except (ValueError, KeyError) as e:
                # 跳过不允许的流转
                pass
        return results

    # ---- 模拟流转 (Demo用) ----

    def simulate_disposition(self, close_rate: float = 0.9,
                              actions: Optional[list[str]] = None,
                              operators: Optional[list[str]] = None) -> dict:
        """模拟完整处置流程: OPEN → IN_PROGRESS → (随机)CLOSED

        返回汇总统计。
        """
        import random as _random
        _random.seed(42)

        actions = actions or ["已检查", "已处理", "通风降温", "设备检修"]
        operators = operators or ["张三", "李四", "王五"]
        stats = {"total": len(self._tasks), "in_progress": 0, "closed": 0, "errors": 0}

        for task in self._tasks.values():
            # Step 1: OPEN → IN_PROGRESS
            try:
                op = _random.choice(operators)
                self.transition(task.task_id, "IN_PROGRESS",
                               operator=op,
                               result="现场确认中",
                               action_taken="已到场确认（demo）",
                               note="开始处置")
                stats["in_progress"] += 1
            except ValueError:
                stats["errors"] += 1
                continue

            # Step 2: IN_PROGRESS → CLOSED (根据 close_rate)
            if _random.random() < close_rate:
                try:
                    act = "、".join(_random.sample(actions, min(2, len(actions))))
                    self.transition(task.task_id, "CLOSED",
                                   operator=op,
                                   result="已处置完成",
                                   action_taken=act + "（demo回写）",
                                   note="处置完成并关闭")
                    stats["closed"] += 1
                except ValueError:
                    stats["errors"] += 1

        return stats

    # ---- 查询 ----

    def get_task(self, task_id: str) -> Optional[Task]:
        return self._tasks.get(task_id)

    def get_all(self) -> list[Task]:
        return list(self._tasks.values())

    def get_by_status(self, status: str) -> list[Task]:
        return [t for t in self._tasks.values() if t.status == status]

    def get_by_assignee(self, assignee: str) -> list[Task]:
        return [t for t in self._tasks.values() if t.assignee == assignee]

    def get_by_severity(self, severity: str) -> list[Task]:
        return [t for t in self._tasks.values() if t.severity == severity]

    # ---- 统计 ----

    def stats(self) -> dict:
        """任务统计摘要"""
        all_tasks = list(self._tasks.values())
        total = len(all_tasks)
        by_status = {"OPEN": 0, "IN_PROGRESS": 0, "CLOSED": 0}
        by_severity = {}
        by_type = {}
        for t in all_tasks:
            by_status[t.status] = by_status.get(t.status, 0) + 1
            by_severity[t.severity] = by_severity.get(t.severity, 0) + 1
            by_type[t.alert_type] = by_type.get(t.alert_type, 0) + 1

        closed = by_status.get("CLOSED", 0)
        return {
            "total": total,
            "by_status": by_status,
            "by_severity": by_severity,
            "by_alert_type": by_type,
            "close_rate": round(closed / max(total, 1) * 100, 1),
            "avg_disposition_minutes": self._avg_disposition_time(),
        }

    def _avg_disposition_time(self) -> float:
        """计算平均处置时长(分钟), 从 created_at → closed_at"""
        times = []
        for t in self._tasks.values():
            if t.created_at and t.closed_at:
                try:
                    start = dt.datetime.fromisoformat(t.created_at)
                    end = dt.datetime.fromisoformat(t.closed_at)
                    times.append((end - start).total_seconds() / 60)
                except Exception:
                    pass
        return round(sum(times) / len(times), 1) if times else 0

    def state_history_all(self) -> list[dict]:
        """获取所有任务的状态流转汇总"""
        history = []
        for t in self._tasks.values():
            for h in t.state_history:
                history.append({"task_id": t.task_id, **h})
        return history

    # ---- 导出 ----

    def export_csv(self, path: Optional[str] = None) -> str:
        """导出任务列表为 CSV"""
        if path is None:
            path = os.path.join(OUT_DIR, f"tasks_{self.workflow_run_id}.csv")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tasks = self.get_all()
        if not tasks:
            with open(path, "w", encoding="utf-8", newline="") as f:
                f.write("note\nno_tasks\n")
            return path
        rows = [t.to_dict() for t in tasks]
        headers = list(rows[0].keys())
        # state_history 和 source_data 太大会撑爆 CSV, 移到单独文件
        for r in rows:
            r.pop("state_history", None)
            r.pop("source_data", None)
        with open(path, "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=headers)
            w.writeheader()
            for r in rows:
                w.writerow(r)
        return path

    def export_json(self, path: Optional[str] = None) -> str:
        """导出完整任务数据(含流转日志)为 JSON"""
        if path is None:
            path = os.path.join(OUT_DIR, f"tasks_{self.workflow_run_id}.json")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        data = {
            "workflow_run_id": self.workflow_run_id,
            "stats": self.stats(),
            "tasks": [t.to_dict() for t in self.get_all()],
        }
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        return path

    def export_state_log(self, path: Optional[str] = None) -> str:
        """单独导出状态流转日志为 CSV"""
        if path is None:
            path = os.path.join(OUT_DIR, f"state_log_{self.workflow_run_id}.csv")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        history = self.state_history_all()
        if not history:
            with open(path, "w", encoding="utf-8", newline="") as f:
                f.write("note\nno_history\n")
            return path
        headers = list(history[0].keys())
        with open(path, "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=headers)
            w.writeheader()
            for h in history:
                w.writerow(h)
        return path

    def __len__(self) -> int:
        return len(self._tasks)


# ============================================================
# 演示
# ============================================================
if __name__ == "__main__":
    # 创建任务中心
    tc = TaskCenter("demo-run-001")

    # 创建任务
    t1 = tc.create_task(
        date="2024-01-15", farm_id="FARM-001", barn_id="BARN-001",
        alert_type="AMMONIA_HIGH", severity="HIGH",
        title="氨气超标处置", assignee="运维-通风设备",
        suggestion="检查风机运行状态",
        source_data={"ammonia_ppm": 25.3, "threshold": 14.0},
    )
    print(f"✓ 创建任务: {t1.task_id} → {t1.status}")

    # 状态流转演示
    t1 = tc.transition(t1.task_id, "IN_PROGRESS", operator="张三",
                        result="正在排查", action_taken="已开启强排风")
    print(f"✓ 流转: {t1.task_id} → {t1.status} (操作人: {t1.operator})")

    t1 = tc.transition(t1.task_id, "CLOSED", operator="张三",
                        result="已处置完成", action_taken="通风恢复正常, 氨气降至安全值")
    print(f"✓ 流转: {t1.task_id} → {t1.status}")

    # 尝试非法流转 (应报错)
    try:
        tc.transition(t1.task_id, "IN_PROGRESS")
    except ValueError as e:
        print(f"✗ 非法流转被拒绝: {e}")

    # 统计
    print(f"\n📊 统计: {json.dumps(tc.stats(), ensure_ascii=False, indent=2)}")

    # 流转日志
    print(f"\n📜 流转日志:")
    for h in t1.state_history:
        print(f"  [{h['timestamp']}] {h['from']} → {h['to']} ({h['operator']}: {h['note']})")

    # 模拟批量处置
    tc2 = TaskCenter("demo-run-002")
    for i in range(10):
        tc2.create_task(
            date=f"2024-01-{i+1:02d}", farm_id="FARM-001", barn_id="BARN-001",
            alert_type="HEAT_STRESS_RISK", severity="HIGH" if i % 3 == 0 else "MEDIUM",
            title="热应激处置", assignee="场长-环境调控",
            suggestion="启动降温计划",
        )
    stats = tc2.simulate_disposition(close_rate=0.8)
    print(f"\n📊 批量模拟 ({len(tc2)}个任务): {json.dumps(stats)}")
    print(f"   统计: 闭环率={tc2.stats()['close_rate']}%")
