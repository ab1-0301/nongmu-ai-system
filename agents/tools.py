"""Agent 工具注册表 — @tool 装饰器 + OpenAI Function Calling schema 生成"""
import inspect
import json
from typing import Any, Callable, Optional, get_type_hints

_TYPE_MAP = {
    str: "string",
    int: "integer",
    float: "number",
    bool: "boolean",
    list: "array",
    dict: "object",
}


def _python_type_to_json(py_type) -> str:
    origin = getattr(py_type, "__origin__", None)
    if origin is list:
        return "array"
    if origin is dict:
        return "object"
    return _TYPE_MAP.get(py_type, "string")


class ToolRegistry:
    """工具注册表 — 注册、schema生成、执行"""

    def __init__(self):
        self._tools: dict[str, dict] = {}  # name -> {fn, schema}

    def register(
        self,
        fn: Callable,
        description: str = "",
        name: Optional[str] = None,
    ) -> None:
        """注册一个工具函数"""
        tool_name = name or fn.__name__
        hints = get_type_hints(fn) if hasattr(fn, "__annotations__") else {}
        hints.pop("return", None)  # 不关心返回值类型

        properties = {}
        required = []
        sig = inspect.signature(fn)
        for param_name, param in sig.parameters.items():
            py_type = hints.get(param_name, str)
            json_type = _python_type_to_json(py_type)
            prop = {"type": json_type, "description": f"参数: {param_name}"}
            if param.default is inspect.Parameter.empty:
                required.append(param_name)
            properties[param_name] = prop

        doc_first_line = (fn.__doc__ or "").strip().split("\n")[0]

        schema = {
            "type": "function",
            "function": {
                "name": tool_name,
                "description": description or doc_first_line,
                "parameters": {
                    "type": "object",
                    "properties": properties,
                    "required": required,
                },
            },
        }
        self._tools[tool_name] = {"fn": fn, "schema": schema}

    def get_schema(self, name: str) -> Optional[dict]:
        entry = self._tools.get(name)
        return entry["schema"] if entry else None

    def get_all_schemas(self) -> list[dict]:
        return [entry["schema"] for entry in self._tools.values()]

    def list_tools(self) -> list[str]:
        return list(self._tools.keys())

    def execute(self, name: str, args: dict) -> Any:
        entry = self._tools.get(name)
        if not entry:
            raise ValueError(f"工具不存在: {name}")
        return entry["fn"](**args)


def tool(
    registry: ToolRegistry,
    description: str = "",
    name: Optional[str] = None,
):
    """装饰器：将函数注册为 Agent 工具"""

    def decorator(fn: Callable):
        registry.register(fn, description=description, name=name)
        return fn

    return decorator
