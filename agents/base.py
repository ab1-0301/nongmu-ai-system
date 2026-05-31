"""BaseAgent — 统一 Agent 基类 + ReAct 推理循环"""
import json
from typing import Any, Callable, Optional

from agents.llm import LLMClient
from agents.memory import AgentMemory
from agents.bus import MessageBus
from agents.tools import ToolRegistry


class BaseAgent:
    """LLM Agent 基类 — ReAct (Reasoning + Acting) 循环

    子类只需:
    1. 设置 name + system_prompt
    2. 注册工具 (register_tools / register_tool_fn)
    3. 调用 run(task)
    """

    def __init__(
        self,
        name: str,
        system_prompt: str = "",
        bus: Optional[MessageBus] = None,
        memory: Optional[AgentMemory] = None,
        max_steps_default: int = 5,
    ):
        self.name = name
        self.system_prompt = system_prompt
        self.llm = LLMClient()
        self.bus = bus or MessageBus()
        self.memory = memory or AgentMemory(name)
        self._tool_registry = ToolRegistry()
        self.max_steps_default = max_steps_default

        # 注册到消息总线（接收发给自己的消息）
        self._sub_id = self.bus.subscribe(f"agent.{name}", self._on_message)

    # ── 工具管理 ──

    def register_tools(self, registry: ToolRegistry) -> None:
        """导入外部 ToolRegistry 的所有工具"""
        for tool_name in registry.list_tools():
            schema = registry.get_schema(tool_name)
            if schema and tool_name in registry._tools:
                self._tool_registry._tools[tool_name] = registry._tools[tool_name]

    def register_tool_fn(
        self,
        fn: Callable,
        description: str = "",
        name: Optional[str] = None,
    ) -> None:
        self._tool_registry.register(fn, description=description, name=name)

    def list_tools(self) -> list[str]:
        return self._tool_registry.list_tools()

    def _execute_tool(self, name: str, args: dict) -> Any:
        return self._tool_registry.execute(name, args)

    # ── 消息总线 ──

    def publish(self, event: str, data: dict) -> None:
        self.bus.publish(event, data, sender=self.name)

    def subscribe(self, event: str, callback: Callable) -> str:
        return self.bus.subscribe(event, callback)

    def _on_message(self, msg: dict) -> None:
        """收到消息时的回调（子类可覆盖）"""
        pass

    # ── 记忆快捷方式 ──

    def remember(self, key: str, value: Any) -> None:
        self.memory.remember(key, value)

    def recall(self, keyword: str = "", limit: int = 10) -> list[dict]:
        return self.memory.recall(keyword, limit)

    # ── ReAct 核心循环 ──

    def _build_initial_messages(self, task: str) -> list[dict]:
        """构建初始消息列表"""
        messages = []
        if self.system_prompt:
            messages.append({"role": "system", "content": self.system_prompt})
        messages.append({"role": "user", "content": task})
        return messages

    def run(self, task: str, max_steps: Optional[int] = None) -> str:
        """执行 ReAct 循环直到完成或达到最大步数

        Args:
            task: 用户任务描述
            max_steps: 最大推理步数（默认 5）

        Returns:
            最终回答文本
        """
        max_steps = max_steps or self.max_steps_default
        messages = self._build_initial_messages(task)
        self.memory.add_message("user", task)

        for step in range(max_steps):
            tool_schemas = (
                self._tool_registry.get_all_schemas()
                if self._tool_registry.list_tools()
                else None
            )
            result = self.llm._call(messages, tools=tool_schemas, temperature=0.3)

            if "error" in result:
                error_msg = f"[Agent错误] {result['error']}"
                self.memory.add_message("system", error_msg)
                return error_msg

            choice = result["choices"][0]
            msg = choice["message"]

            # 检查是否有工具调用
            tool_calls = msg.get("tool_calls", [])
            if tool_calls:
                # 记录 assistant 消息（含 tool_calls）
                assistant_msg = {
                    "role": "assistant",
                    "content": msg.get("content") or "",
                }
                if tool_calls:
                    assistant_msg["tool_calls"] = tool_calls
                messages.append(assistant_msg)

                # 执行每个工具 → 观察结果
                for tc in tool_calls:
                    fn_name = tc["function"]["name"]
                    try:
                        fn_args = json.loads(tc["function"]["arguments"])
                    except json.JSONDecodeError:
                        fn_args = {}

                    try:
                        fn_result = self._execute_tool(fn_name, fn_args)
                    except Exception as e:
                        fn_result = f"[工具错误] {e}"

                    # 工具结果返回给 LLM
                    messages.append({
                        "role": "tool",
                        "tool_call_id": tc["id"],
                        "content": json.dumps(fn_result, ensure_ascii=False),
                    })
                    self.memory.add_message(
                        "tool",
                        f"{fn_name}(...) → {str(fn_result)[:200]}",
                    )
                continue  # 下一轮推理

            # 无工具调用 = 最终回答
            content = msg.get("content", "")
            self.memory.add_message("assistant", content)
            return content

        return "[Agent] 达到最大推理步数，任务未完成"
