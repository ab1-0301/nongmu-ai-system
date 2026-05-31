"""Task 1 测试: LLM 封装"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

import pytest
from agents.llm import LLMClient, _load_config


class TestLoadConfig:
    def test_returns_dict(self):
        cfg = _load_config()
        assert isinstance(cfg, dict)
        assert "api_key" in cfg
        assert "base_url" in cfg
        assert "model" in cfg


class TestLLMClient:
    @pytest.fixture
    def client(self):
        return LLMClient()

    def test_chat_basic(self, client):
        """简单对话"""
        resp = client.chat("用一句话回答：1+1等于几？", max_tokens=50)
        assert isinstance(resp, str)
        assert len(resp) > 0
        # 应包含答案
        assert any(c in resp for c in ["2", "二", "两"])

    def test_chat_with_system(self, client):
        """带 system prompt"""
        resp = client.chat(
            "你是谁？",
            system="你叫农牧AI助手，是做养殖管理的。用中文回答，不超过20字。",
            max_tokens=50,
        )
        assert "农牧" in resp or "养殖" in resp or "AI" in resp

    def test_chat_with_tools(self, client):
        """Function Calling 格式"""
        tools = [{
            "type": "function",
            "function": {
                "name": "get_weather",
                "description": "获取城市天气",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "city": {"type": "string", "description": "城市名"}
                    },
                    "required": ["city"],
                },
            },
        }]
        result = client.chat_with_tools(
            "北京今天天气怎么样？", tools, max_tokens=200,
        )
        assert isinstance(result, dict)
        if "error" not in result:
            msg = result["choices"][0]["message"]
            # 应该返回 tool_calls 或文本
            assert "tool_calls" in msg or "content" in msg
