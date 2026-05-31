"""Agent 记忆系统 — 短期（会话内）+ 长期（SQLite 持久化）"""
import json
import os
import sqlite3
import time
from typing import Any, Optional

_DEFAULT_DB = os.path.expanduser("~/.hermes/agent_memory.db")


class AgentMemory:
    """双层记忆系统

    短期记忆: 会话内消息列表（有上限）
    长期记忆: SQLite 持久化关键事实（支持关键字召回）
    """

    def __init__(
        self,
        agent_name: str,
        db_path: Optional[str] = None,
        max_short_term: int = 50,
    ):
        self.agent_name = agent_name
        self.max_short_term = max_short_term
        self._short_term: list[dict] = []  # [{role, content, timestamp}]
        self._db_path = db_path or _DEFAULT_DB
        self._init_db()

    # ── 短期记忆 ──

    def add_message(self, role: str, content: str) -> None:
        self._short_term.append(
            {"role": role, "content": content, "timestamp": time.time()}
        )
        if len(self._short_term) > self.max_short_term:
            self._short_term = self._short_term[-self.max_short_term :]

    def get_recent(self, n: int = 10) -> list[dict]:
        return self._short_term[-n:]

    def get_messages_for_llm(self, n: int = 20) -> list[dict]:
        """转为 LLM 可用的消息格式"""
        return [
            {"role": m["role"], "content": m["content"]}
            for m in self._short_term[-n:]
        ]

    # ── 长期记忆（SQLite）──

    def _init_db(self) -> None:
        os.makedirs(os.path.dirname(self._db_path), exist_ok=True)
        with sqlite3.connect(self._db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS agent_memory (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    agent_name TEXT NOT NULL,
                    key TEXT NOT NULL,
                    value TEXT NOT NULL,
                    created_at REAL DEFAULT (strftime('%%s','now')),
                    UNIQUE(agent_name, key)
                )
            """)

    def remember(self, key: str, value: Any) -> None:
        """持久化一个事实（key-value）"""
        value_json = json.dumps(value, ensure_ascii=False)
        with sqlite3.connect(self._db_path) as conn:
            # upsert: 先试 insert，冲突则 update
            conn.execute(
                "INSERT OR REPLACE INTO agent_memory (agent_name, key, value, created_at) "
                "VALUES (?, ?, ?, strftime('%s','now'))",
                (self.agent_name, key, value_json),
            )

    def recall(self, keyword: str = "", limit: int = 10) -> list[dict]:
        """按关键字召回长期记忆"""
        with sqlite3.connect(self._db_path) as conn:
            if keyword:
                rows = conn.execute(
                    "SELECT key, value FROM agent_memory "
                    "WHERE agent_name = ? AND (key LIKE ? OR value LIKE ?) "
                    "ORDER BY created_at DESC LIMIT ?",
                    (self.agent_name, f"%{keyword}%", f"%{keyword}%", limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT key, value FROM agent_memory "
                    "WHERE agent_name = ? "
                    "ORDER BY created_at DESC LIMIT ?",
                    (self.agent_name, limit),
                ).fetchall()
        return [{"key": r[0], "value": json.loads(r[1])} for r in rows]

    def forget(self, key: str) -> None:
        with sqlite3.connect(self._db_path) as conn:
            conn.execute(
                "DELETE FROM agent_memory WHERE agent_name = ? AND key = ?",
                (self.agent_name, key),
            )

    def clear_short_term(self) -> None:
        self._short_term = []
