"""
任务中心 — MySQL 版本

完全基于 MySQL 的任务 CRUD + 状态机流转。
保留原 task_center.py 的文件模式作为 fallback。
"""
import datetime as dt
import json, os, sys
from typing import Optional

from app.core.config import BASE_DIR as U300
sys.path.insert(0, os.path.join(U300, "backend"))

from app.core.database import query, execute, get_tasks, get_stats

VALID_TRANSITIONS = {
    "OPEN": {"IN_PROGRESS"},
    "IN_PROGRESS": {"CLOSED"},
    "CLOSED": set(),
}


class TaskCenterDB:
    """MySQL 版任务中心"""

    def __init__(self, workflow_run_id: str):
        self.workflow_run_id = workflow_run_id
        self._counter = 0

    def create_task(self, date: str, farm_id: str, barn_id: str,
                    alert_type: str, severity: str,
                    title: str = "", assignee: str = "",
                    suggestion: str = "", source_data: dict = None) -> dict:
        self._counter += 1
        task_id = f"TASK-{self._counter:04d}"
        now = dt.datetime.now().isoformat(timespec="seconds")

        execute("""
            INSERT INTO tasks (task_id, workflow_run_id, date, farm_id, barn_id,
                alert_type, severity, title, assignee, suggestion, status, created_at, updated_at)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,'OPEN',%s,%s)
        """, (task_id, self.workflow_run_id, date, farm_id, barn_id,
              alert_type, severity,
              title or f"{alert_type}处置（{severity}）",
              assignee or "值班人员", suggestion or "", now, now))

        execute("""
            INSERT INTO task_state_log (task_id, from_status, to_status, operator, note, timestamp)
            VALUES (%s,NULL,'OPEN','system','任务创建',%s)
        """, (task_id, now))

        return self.get_task(task_id)

    def transition(self, task_id: str, to_status: str,
                   operator: str = "", result: str = "",
                   action_taken: str = "") -> dict:
        task = self.get_task(task_id)
        if not task:
            raise ValueError(f"任务不存在: {task_id}")

        from_status = task["status"]
        if to_status not in VALID_TRANSITIONS.get(from_status, set()):
            raise ValueError(f"非法状态流转: {from_status} → {to_status}")

        now = dt.datetime.now().isoformat(timespec="seconds")
        updates = ["status = %s", "updated_at = %s"]
        params = [to_status, now]

        if to_status == "IN_PROGRESS":
            updates.append("in_progress_at = %s")
            params.append(now)
        elif to_status == "CLOSED":
            updates.append("closed_at = %s")
            params.append(now)

        if operator:
            updates.append("operator = %s")
            params.append(operator)
        if result:
            updates.append("result = %s")
            params.append(result)
        if action_taken:
            updates.append("action_taken = %s")
            params.append(action_taken)

        params.append(task_id)
        execute(f"UPDATE tasks SET {', '.join(updates)} WHERE task_id = %s", tuple(params))

        execute("""
            INSERT INTO task_state_log (task_id, from_status, to_status, operator, note, timestamp)
            VALUES (%s,%s,%s,%s,%s,%s)
        """, (task_id, from_status, to_status, operator,
              result or action_taken or f"流转至 {to_status}", now))

        return self.get_task(task_id)

    def get_task(self, task_id: str) -> Optional[dict]:
        rows = query("SELECT * FROM tasks WHERE task_id = %s", (task_id,))
        return rows[0] if rows else None

    def get_all(self) -> list[dict]:
        return get_tasks(workflow_run_id=self.workflow_run_id, limit=10000)

    def get_state_log(self, task_id: str) -> list[dict]:
        return query(
            "SELECT * FROM task_state_log WHERE task_id = %s ORDER BY timestamp",
            (task_id,)
        )

    def stats(self) -> dict:
        rows = query("""
            SELECT status, COUNT(*) as cnt
            FROM tasks WHERE workflow_run_id = %s
            GROUP BY status
        """, (self.workflow_run_id,))
        by_status = {r["status"]: r["cnt"] for r in rows}
        total = sum(by_status.values())
        closed = by_status.get("CLOSED", 0)
        return {
            "total": total,
            "by_status": by_status,
            "closed": closed,
            "close_rate": round(closed / max(total, 1) * 100, 1),
        }

    def simulate_disposition(self, close_rate: float = 0.9) -> dict:
        """批量模拟处置（用于 Demo）"""
        import random
        random.seed(42)
        tasks = self.get_all()
        transitions = 0

        for t in tasks:
            if t["status"] != "OPEN":
                continue
            try:
                op = t.get("assignee", "值班人员")
                self.transition(t["task_id"], "IN_PROGRESS",
                                operator=op, result="已受理", action_taken="开始处置")
                transitions += 1
            except ValueError:
                pass

        tasks = self.get_all()
        for t in tasks:
            if t["status"] != "IN_PROGRESS":
                continue
            if random.random() < close_rate:
                try:
                    self.transition(t["task_id"], "CLOSED",
                                    operator=t.get("assignee", "值班人员"),
                                    result="处置完成", action_taken="已恢复正常")
                    transitions += 1
                except ValueError:
                    pass

        return {"tasks_count": len(tasks), "transitions": transitions,
                **self.stats()}

    def __len__(self):
        rows = query(
            "SELECT COUNT(*) as cnt FROM tasks WHERE workflow_run_id = %s",
            (self.workflow_run_id,)
        )
        return rows[0]["cnt"] if rows else 0
