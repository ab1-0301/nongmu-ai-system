"""Task 2 测试: Tool 注册表"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

import pytest
from agents.tools import ToolRegistry, tool


class TestToolRegistry:
    @pytest.fixture
    def registry(self):
        return ToolRegistry()

    def test_register_tool(self, registry):
        @tool(registry, description="读取CSV文件")
        def read_csv(path: str) -> list:
            """读取CSV文件并返回数据"""
            return []

        assert "read_csv" in registry.list_tools()
        schema = registry.get_schema("read_csv")
        assert schema is not None
        assert schema["function"]["name"] == "read_csv"
        assert "path" in str(schema["function"]["parameters"])

    def test_execute_tool(self, registry):
        @tool(registry, description="加两个数")
        def add(a: int, b: int) -> int:
            return a + b

        result = registry.execute("add", {"a": 1, "b": 2})
        assert result == 3

    def test_multiple_tools(self, registry):
        @tool(registry, description="工具1")
        def tool1(x: str) -> str:
            return x

        @tool(registry, description="工具2")
        def tool2(y: int) -> int:
            return y

        schemas = registry.get_all_schemas()
        assert len(schemas) == 2

    def test_unknown_tool(self, registry):
        with pytest.raises(ValueError, match="不存在"):
            registry.execute("nonexistent", {})

    def test_custom_name(self, registry):
        @tool(registry, description="自定义名称", name="my_tool")
        def original_name(x: str) -> str:
            return x

        assert "my_tool" in registry.list_tools()
        assert registry.execute("my_tool", {"x": "hello"}) == "hello"

    def test_no_param_tool(self, registry):
        @tool(registry, description="无参数工具")
        def get_time() -> str:
            return "12:00"

        assert "get_time" in registry.list_tools()
        assert registry.execute("get_time", {}) == "12:00"
