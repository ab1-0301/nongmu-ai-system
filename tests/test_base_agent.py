"""Task 5 测试: BaseAgent + ReAct 循环"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

import pytest
from agents.base import BaseAgent
from agents.tools import ToolRegistry, tool
from agents.bus import MessageBus


class TestBaseAgentCreation:
    def test_agent_has_name(self):
        agent = BaseAgent(name="test_agent")
        assert agent.name == "test_agent"

    def test_agent_has_system_prompt(self):
        agent = BaseAgent(name="test", system_prompt="你是一个助手")
        assert agent.system_prompt == "你是一个助手"

    def test_default_bus_and_memory(self):
        agent = BaseAgent(name="test")
        assert agent.bus is not None
        assert agent.memory is not None

    def test_shared_bus(self):
        bus = MessageBus()
        a1 = BaseAgent(name="agent1", bus=bus)
        a2 = BaseAgent(name="agent2", bus=bus)
        assert a1.bus is a2.bus


class TestToolIntegration:
    @pytest.fixture
    def agent(self):
        return BaseAgent(name="test_agent")

    def test_register_external_registry(self, agent):
        registry = ToolRegistry()

        @tool(registry, description="获取当前温度")
        def get_temperature() -> float:
            return 25.5

        agent.register_tools(registry)
        assert "get_temperature" in agent.list_tools()

    def test_register_single_fn(self, agent):
        agent.register_tool_fn(
            lambda x: x * 2,
            description="乘以2",
            name="double",
        )
        assert "double" in agent.list_tools()


class TestMessageBusIntegration:
    def test_publish_from_agent(self):
        bus = MessageBus()
        agent = BaseAgent(name="sender", bus=bus)
        received = []

        bus.subscribe("test.event", lambda m: received.append(m))
        agent.publish("test.event", {"key": "value"})

        assert len(received) == 1
        assert received[0]["sender"] == "sender"
        assert received[0]["data"]["key"] == "value"


class TestMemoryIntegration:
    def test_remember_and_recall(self):
        agent = BaseAgent(name="test_agent")
        agent.remember("preference", {"language": "zh"})
        facts = agent.recall("preference")
        assert len(facts) >= 1


class TestReActLoop:
    @pytest.fixture
    def agent(self):
        return BaseAgent(
            name="math_agent",
            system_prompt="你是数学助手。用中文回答。只输出最终计算结果，不要解释过程。",
        )

    def test_simple_no_tools(self, agent):
        """端到端：无工具调用的简单任务"""
        result = agent.run("1+2+3等于多少？", max_steps=2)
        assert isinstance(result, str)
        assert "6" in result or "六" in result

    def test_with_tool_calling(self):
        """端到端：带工具调用的任务"""
        agent = BaseAgent(
            name="calc_agent",
            system_prompt="你是计算助手。用工具完成计算。只输出最终结果。",
        )
        registry = ToolRegistry()

        @tool(registry, description="计算 a + b")
        def add(a: int, b: int) -> int:
            return a + b

        @tool(registry, description="计算 a * b")
        def multiply(a: int, b: int) -> int:
            return a * b

        agent.register_tools(registry)
        result = agent.run("3加4再乘以2等于多少？先加后乘。", max_steps=5)
        assert isinstance(result, str)
        assert "14" in result
