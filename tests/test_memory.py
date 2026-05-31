"""Task 3 测试: Agent 记忆系统"""
import sys, os, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

import pytest
from agents.memory import AgentMemory


class TestShortTermMemory:
    @pytest.fixture
    def mem(self):
        return AgentMemory("test_agent")

    def test_add_and_retrieve(self, mem):
        mem.add_message("user", "今天氨气多少？")
        mem.add_message("assistant", "氨气平均 12.3 ppm")
        recent = mem.get_recent(5)
        assert len(recent) == 2
        assert recent[0]["role"] == "user"
        assert recent[1]["role"] == "assistant"

    def test_max_limit(self):
        mem = AgentMemory("test_agent", max_short_term=5)
        for i in range(10):
            mem.add_message("user", f"消息{i}")
        recent = mem.get_recent(20)
        assert len(recent) == 5
        # 应保留最近5条
        assert recent[0]["content"] == "消息5"
        assert recent[-1]["content"] == "消息9"

    def test_get_messages_for_llm(self, mem):
        mem.add_message("user", "问题")
        mem.add_message("assistant", "回答")
        msgs = mem.get_messages_for_llm()
        assert len(msgs) == 2
        assert msgs[0]["role"] == "user"
        assert "timestamp" not in msgs[0]  # 只保留 role+content

    def test_clear_short_term(self, mem):
        mem.add_message("user", "测试")
        mem.clear_short_term()
        assert len(mem.get_recent(10)) == 0


class TestLongTermMemory:
    @pytest.fixture
    def mem(self):
        db_path = os.path.join(tempfile.gettempdir(), "test_agent_memory.db")
        m = AgentMemory("test_agent", db_path=db_path)
        yield m
        # 清理
        for ext in ["", "-shm", "-wal"]:
            p = db_path + ext
            if os.path.exists(p):
                os.remove(p)

    def test_remember_and_recall(self, mem):
        mem.remember("氨气阈值", {"medium": 12, "high": 14})
        facts = mem.recall("氨气")
        assert len(facts) >= 1
        assert facts[0]["value"]["medium"] == 12

    def test_recall_no_match(self, mem):
        mem.remember("温度阈值", {"high": 35})
        facts = mem.recall("氨气")
        assert len(facts) == 0

    def test_forget(self, mem):
        mem.remember("key_to_forget", "value")
        assert len(mem.recall("key_to_forget")) == 1
        mem.forget("key_to_forget")
        assert len(mem.recall("key_to_forget")) == 0

    def test_upsert(self, mem):
        mem.remember("key", "v1")
        mem.remember("key", "v2")
        facts = mem.recall("key", limit=5)
        assert len(facts) == 1
        assert facts[0]["value"] == "v2"
