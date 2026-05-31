# 农牧AI · 多Agent协作系统升级 实现计划

> **For Hermes:** 分 Phase 逐个实现，每个 Task 可独立委派给 subagent。
>
> **目标:** 将现有工作流编排引擎升级为 3 个独立 LLM Agent（数据/分析/报告），每个 Agent 具备自主推理、工具调用、记忆和 Agent 间通信能力。
>
> **架构:** BaseAgent 基类 + ReAct 循环 + MessageBus 事件总线 + AgentMemory（短期+长期）。兼容现有系统，两套可共存。
>
> **技术栈:** Python 3.9+, DeepSeek API (chat/completions), FastAPI (现有), SQLite (长期记忆), asyncio (消息总线)

---

## 升级概览：三步走

```
Phase 1 (本计划)  Agent框架  ████████████  ~3天
Phase 2           三Agent上线 ████████████  ~4天
Phase 3           Agent看板   ████████████  ~3天
```

---

## Phase 1: Agent 框架搭建

> 新建 `agents/` 目录，实现核心基础设施。**不修改现有代码**，两套系统共存。
> 验证方式：运行单元测试，确认 BaseAgent 能独立完成一个简单任务。

### 文件结构（新建）

```
~/projects/农牧AI系统/
├── agents/                    # 新建
│   ├── __init__.py
│   ├── base.py                # BaseAgent 基类 + ReAct 循环
│   ├── memory.py              # AgentMemory（短期+长期）
│   ├── bus.py                 # MessageBus 事件总线
│   ├── tools.py               # Tool 注册表 + 装饰器
│   └── llm.py                 # DeepSeek LLM 调用封装
├── tests/                     # 新建
│   ├── __init__.py
│   ├── test_base_agent.py
│   ├── test_memory.py
│   ├── test_bus.py
│   └── test_tools.py
├── demo_app/                  # 现有（不动）
├── backend/                   # 现有（不动）
└── ...
```

---

### Task 1: LLM 调用封装 (`agents/llm.py`)

**Objective:** 封装 DeepSeek Chat API，支持 Function Calling 格式的工具调用。

**Files:**
- Create: `agents/llm.py`
- Create: `tests/test_llm.py`

**Step 1: 写测试**

```python
# tests/test_llm.py
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from agents.llm import LLMClient

def test_chat_basic():
    client = LLMClient()
    resp = client.chat("用一句话回答：1+1等于几？")
    assert "2" in resp or "二" in resp

def test_chat_with_tools():
    client = LLMClient()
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
                "required": ["city"]
            }
        }
    }]
    resp = client.chat_with_tools("北京今天天气怎么样？", tools)
    # 应该返回 tool_calls
    assert "tool_calls" in resp or "function" in str(resp).lower()
```

**Step 2: 运行测试确认失败**

```bash
cd ~/projects/农牧AI系统 && python3 -m pytest tests/test_llm.py -v
# Expected: FAIL — ModuleNotFoundError: No module named 'agents.llm'
```

**Step 3: 实现**

```python
# agents/llm.py
"""DeepSeek LLM 调用封装 — 支持 Function Calling"""
import json, os, re, urllib.request, urllib.error
from typing import Any, Optional

def _load_config() -> dict:
    config_path = os.path.expanduser("~/.hermes/config.yaml")
    api_key = os.environ.get("DEEPSEEK_API_KEY", "")
    base_url = "https://api.deepseek.com"
    model = "deepseek-chat"
    if os.path.exists(config_path):
        with open(config_path, encoding="utf-8") as f:
            content = f.read()
        m = re.search(r'base_url:\s*https://api\.deepseek\.com\s*\n\s*api_key:\s*(\S+)', content)
        if m:
            api_key = m.group(1)
        mm = re.search(r'base_url:\s*https://api\.deepseek\.com[\s\S]*?model:\s*(\S+)', content)
        if mm:
            model = mm.group(1)
    return {"api_key": api_key, "base_url": base_url, "model": model}


class LLMClient:
    """DeepSeek LLM 客户端"""

    def __init__(self):
        cfg = _load_config()
        self.api_key = cfg["api_key"]
        self.base_url = cfg["base_url"]
        self.model = cfg["model"]

    def _call(self, messages: list, tools: Optional[list] = None,
              temperature: float = 0.3, max_tokens: int = 1000) -> dict:
        url = f"{self.base_url}/chat/completions"
        body = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if tools:
            body["tools"] = tools
            body["tool_choice"] = "auto"

        req = urllib.request.Request(
            url, data=json.dumps(body).encode(),
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            }
        )
        try:
            resp = urllib.request.urlopen(req, timeout=60)
            return json.loads(resp.read())
        except urllib.error.HTTPError as e:
            body = e.read().decode() if e.fp else ""
            return {"error": f"HTTP {e.code}", "detail": body[:500]}
        except Exception as e:
            return {"error": str(e)}

    def chat(self, prompt: str, system: str = "",
             temperature: float = 0.3, max_tokens: int = 1000) -> str:
        """简单对话 — 返回文本"""
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})
        result = self._call(messages, temperature=temperature, max_tokens=max_tokens)
        if "error" in result:
            return f"[LLM错误: {result['error']}]"
        return result["choices"][0]["message"]["content"]

    def chat_with_tools(self, prompt: str, tools: list,
                        system: str = "", temperature: float = 0.3) -> dict:
        """带工具调用 — 返回完整响应（含 tool_calls）"""
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})
        return self._call(messages, tools=tools, temperature=temperature)
```

**Step 4: 运行测试**

```bash
cd ~/projects/农牧AI系统 && python3 -m pytest tests/test_llm.py -v
# Expected: PASS (2 tests) 或 SKIP（如果API Key不可用）
```

**Step 5: 验证**

```bash
cd ~/projects/农牧AI系统 && python3 -c "
from agents.llm import LLMClient
c = LLMClient()
print(c.chat('你好，请用一句话介绍自己'))
"
```

---

### Task 2: Tool 注册表 (`agents/tools.py`)

**Objective:** 提供一个 `@tool` 装饰器，让函数自动注册为 Agent 可用工具，生成 OpenAI Function Calling 格式的 schema。

**Files:**
- Create: `agents/tools.py`
- Create: `tests/test_tools.py`

**Step 1: 写测试**

```python
# tests/test_tools.py
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from agents.tools import ToolRegistry, tool

def test_tool_registration():
    registry = ToolRegistry()

    @tool(registry, description="读取CSV文件")
    def read_csv(path: str) -> list:
        """读取CSV文件并返回数据"""
        return []

    assert "read_csv" in registry.list_tools()
    schema = registry.get_schema("read_csv")
    assert schema["function"]["name"] == "read_csv"
    assert "path" in str(schema["function"]["parameters"])

def test_tool_execution():
    registry = ToolRegistry()

    @tool(registry, description="加两个数")
    def add(a: int, b: int) -> int:
        """返回 a+b"""
        return a + b

    result = registry.execute("add", {"a": 1, "b": 2})
    assert result == 3

def test_get_all_schemas():
    registry = ToolRegistry()

    @tool(registry, description="工具1")
    def tool1(x: str) -> str: return x

    @tool(registry, description="工具2")
    def tool2(y: int) -> int: return y

    schemas = registry.get_all_schemas()
    assert len(schemas) == 2
```

**Step 2: 运行测试确认失败**

```bash
cd ~/projects/农牧AI系统 && python3 -m pytest tests/test_tools.py -v
# Expected: FAIL
```

**Step 3: 实现**

```python
# agents/tools.py
"""Agent 工具注册表 — @tool 装饰器 + OpenAI Function Calling schema 生成"""
import inspect, json
from typing import Any, Callable, Optional, get_type_hints

_TYPE_MAP = {str: "string", int: "integer", float: "number", bool: "boolean", list: "array", dict: "object"}

def _python_type_to_json(py_type) -> str:
    origin = getattr(py_type, "__origin__", None)
    if origin is list:
        return "array"
    if origin is dict:
        return "object"
    return _TYPE_MAP.get(py_type, "string")


class ToolRegistry:
    """工具注册表 — 注册、查询、执行"""

    def __init__(self):
        self._tools: dict[str, dict] = {}  # name -> {fn, schema}

    def register(self, fn: Callable, description: str = "",
                 name: Optional[str] = None) -> None:
        tool_name = name or fn.__name__
        hints = get_type_hints(fn) if hasattr(fn, '__annotations__') else {}
        # 去掉 return
        hints.pop('return', None)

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

        schema = {
            "type": "function",
            "function": {
                "name": tool_name,
                "description": description or (fn.__doc__ or "").strip().split("\n")[0],
                "parameters": {
                    "type": "object",
                    "properties": properties,
                    "required": required,
                }
            }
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


def tool(registry: ToolRegistry, description: str = "", name: Optional[str] = None):
    """装饰器：将函数注册为 Agent 工具"""
    def decorator(fn: Callable):
        registry.register(fn, description=description, name=name)
        return fn
    return decorator
```

**Step 4: 运行测试**

```bash
cd ~/projects/农牧AI系统 && python3 -m pytest tests/test_tools.py -v
# Expected: 3 PASS
```

---

### Task 3: Agent 记忆系统 (`agents/memory.py`)

**Objective:** 双层记忆 — 短期（会话内消息列表）+ 长期（SQLite 持久化关键事实）。

**Files:**
- Create: `agents/memory.py`
- Create: `tests/test_memory.py`

**Step 1: 写测试**

```python
# tests/test_memory.py
import sys, os, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from agents.memory import AgentMemory

def test_short_term_memory():
    mem = AgentMemory("test_agent")
    mem.add_message("user", "今天氨气多少？")
    mem.add_message("assistant", "氨气平均 12.3 ppm")
    assert len(mem.get_recent(5)) == 2

def test_long_term_memory():
    db_path = os.path.join(tempfile.gettempdir(), "test_agent_memory.db")
    mem = AgentMemory("test_agent", db_path=db_path)
    mem.remember("氨气阈值", {"medium": 12, "high": 14})
    facts = mem.recall("氨气")
    assert len(facts) >= 1
    assert any("12" in str(f) for f in facts)
    # 清理
    os.remove(db_path)
    for ext in ["-shm", "-wal"]:
        p = db_path + ext
        if os.path.exists(p):
            os.remove(p)

def test_message_context_window():
    mem = AgentMemory("test_agent", max_short_term=5)
    for i in range(10):
        mem.add_message("user", f"消息{i}")
    recent = mem.get_recent(20)
    assert len(recent) == 5  # 只保留最近5条
```

**Step 2: 运行确认失败**

```bash
cd ~/projects/农牧AI系统 && python3 -m pytest tests/test_memory.py -v
```

**Step 3: 实现**

```python
# agents/memory.py
"""Agent 记忆系统 — 短期（会话内）+ 长期（SQLite 持久化）"""
import json, os, sqlite3, time
from typing import Any, Optional

_DEFAULT_DB = os.path.expanduser("~/.hermes/agent_memory.db")


class AgentMemory:
    """双层记忆系统"""

    def __init__(self, agent_name: str, db_path: Optional[str] = None,
                 max_short_term: int = 50):
        self.agent_name = agent_name
        self.max_short_term = max_short_term
        self._short_term: list[dict] = []  # [{role, content, timestamp}]
        self._db_path = db_path or _DEFAULT_DB
        self._init_db()

    # ── 短期记忆 ──

    def add_message(self, role: str, content: str) -> None:
        self._short_term.append({
            "role": role, "content": content,
            "timestamp": time.time()
        })
        if len(self._short_term) > self.max_short_term:
            self._short_term = self._short_term[-self.max_short_term:]

    def get_recent(self, n: int = 10) -> list[dict]:
        return self._short_term[-n:]

    def get_messages_for_llm(self, n: int = 20) -> list[dict]:
        return [{"role": m["role"], "content": m["content"]}
                for m in self._short_term[-n:]]

    # ── 长期记忆 ──

    def _init_db(self) -> None:
        os.makedirs(os.path.dirname(self._db_path), exist_ok=True)
        with sqlite3.connect(self._db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS agent_memory (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    agent_name TEXT NOT NULL,
                    key TEXT NOT NULL,
                    value TEXT NOT NULL,
                    created_at REAL DEFAULT (strftime('%s','now'))
                )
            """)
            conn.execute("CREATE INDEX IF NOT EXISTS idx_agent_key ON agent_memory(agent_name, key)")

    def remember(self, key: str, value: Any) -> None:
        with sqlite3.connect(self._db_path) as conn:
            # upsert
            conn.execute("""
                INSERT INTO agent_memory (agent_name, key, value)
                VALUES (?, ?, ?)
                ON CONFLICT DO NOTHING
            """, (self.agent_name, key, json.dumps(value, ensure_ascii=False)))
            # update if exists
            conn.execute("""
                UPDATE agent_memory SET value = ?, created_at = strftime('%s','now')
                WHERE agent_name = ? AND key = ?
            """, (json.dumps(value, ensure_ascii=False), self.agent_name, key))

    def recall(self, keyword: str = "", limit: int = 10) -> list[dict]:
        with sqlite3.connect(self._db_path) as conn:
            if keyword:
                rows = conn.execute("""
                    SELECT key, value FROM agent_memory
                    WHERE agent_name = ? AND (key LIKE ? OR value LIKE ?)
                    ORDER BY created_at DESC LIMIT ?
                """, (self.agent_name, f"%{keyword}%", f"%{keyword}%", limit)).fetchall()
            else:
                rows = conn.execute("""
                    SELECT key, value FROM agent_memory
                    WHERE agent_name = ?
                    ORDER BY created_at DESC LIMIT ?
                """, (self.agent_name, limit)).fetchall()
        return [{"key": r[0], "value": json.loads(r[1])} for r in rows]

    def forget(self, key: str) -> None:
        with sqlite3.connect(self._db_path) as conn:
            conn.execute("DELETE FROM agent_memory WHERE agent_name = ? AND key = ?",
                        (self.agent_name, key))

    def clear_short_term(self) -> None:
        self._short_term = []
```

**Step 4: 运行测试**

```bash
cd ~/projects/农牧AI系统 && python3 -m pytest tests/test_memory.py -v
# Expected: 3 PASS
```

---

### Task 4: MessageBus 事件总线 (`agents/bus.py`)

**Objective:** Agent 间通信基础设施 — 发布/订阅模式，支持异步消息传递。

**Files:**
- Create: `agents/bus.py`
- Create: `tests/test_bus.py`

**Step 1: 写测试**

```python
# tests/test_bus.py
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from agents.bus import MessageBus

def test_publish_subscribe():
    bus = MessageBus()
    received = []

    def handler(msg):
        received.append(msg)

    bus.subscribe("data.ready", handler)
    bus.publish("data.ready", {"source": "demo_farm", "rows": 100})
    assert len(received) == 1
    assert received[0]["source"] == "demo_farm"

def test_multiple_subscribers():
    bus = MessageBus()
    results = []

    bus.subscribe("alert", lambda m: results.append("A:" + m["level"]))
    bus.subscribe("alert", lambda m: results.append("B:" + m["level"]))
    bus.publish("alert", {"level": "HIGH"})
    assert len(results) == 2

def test_unsubscribe():
    bus = MessageBus()
    received = []

    def handler(msg):
        received.append(msg)

    sub_id = bus.subscribe("test", handler)
    bus.publish("test", {"x": 1})
    bus.unsubscribe("test", sub_id)
    bus.publish("test", {"x": 2})
    assert len(received) == 1
```

**Step 2: 运行确认失败**

```bash
cd ~/projects/农牧AI系统 && python3 -m pytest tests/test_bus.py -v
```

**Step 3: 实现**

```python
# agents/bus.py
"""MessageBus — Agent 间事件总线（发布/订阅）"""
import time, uuid
from collections import defaultdict
from typing import Any, Callable, Optional


class MessageBus:
    """轻量事件总线 — Agent 间通信"""

    def __init__(self):
        self._subscribers: dict[str, dict[str, Callable]] = defaultdict(dict)
        self._history: list[dict] = []  # 消息历史（调试用）
        self._max_history = 500

    def subscribe(self, event: str, callback: Callable) -> str:
        """订阅事件，返回 subscription_id"""
        sub_id = str(uuid.uuid4())[:8]
        self._subscribers[event][sub_id] = callback
        return sub_id

    def unsubscribe(self, event: str, sub_id: str) -> None:
        self._subscribers[event].pop(sub_id, None)

    def publish(self, event: str, data: dict, sender: str = "system") -> None:
        """发布事件到所有订阅者"""
        msg = {
            "event": event,
            "data": data,
            "sender": sender,
            "timestamp": time.time(),
        }
        self._history.append(msg)
        if len(self._history) > self._max_history:
            self._history = self._history[-self._max_history:]

        for callback in self._subscribers.get(event, {}).values():
            try:
                callback(msg)
            except Exception as e:
                print(f"[MessageBus] 回调异常 ({event}): {e}")

    def get_history(self, event: Optional[str] = None, limit: int = 50) -> list[dict]:
        if event:
            return [m for m in self._history if m["event"] == event][-limit:]
        return self._history[-limit:]

    def clear(self) -> None:
        self._subscribers.clear()
        self._history = []
```

**Step 4: 运行测试**

```bash
cd ~/projects/农牧AI系统 && python3 -m pytest tests/test_bus.py -v
# Expected: 3 PASS
```

---

### Task 5: BaseAgent 基类 + ReAct 循环 (`agents/base.py`)

**Objective:** 所有 Agent 的统一基类 — ReAct 推理循环、工具调用、记忆管理和消息总线集成。

**Files:**
- Create: `agents/base.py`
- Create: `tests/test_base_agent.py`

**Step 1: 写测试**

```python
# tests/test_base_agent.py
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from agents.base import BaseAgent
from agents.tools import ToolRegistry, tool
from agents.bus import MessageBus
from agents.memory import AgentMemory

def test_agent_creation():
    agent = BaseAgent(name="test_agent", system_prompt="你是一个测试助手")
    assert agent.name == "test_agent"
    assert agent.system_prompt == "你是一个测试助手"

def test_tool_registration():
    agent = BaseAgent(name="test_agent")
    registry = ToolRegistry()

    @tool(registry, description="获取当前温度")
    def get_temperature() -> float:
        return 25.5

    agent.register_tools(registry)
    assert "get_temperature" in agent.list_tools()

def test_message_bus_integration():
    bus = MessageBus()
    agent = BaseAgent(name="listener", bus=bus)
    received = []

    def on_data(msg):
        received.append(msg)

    bus.subscribe("data.new", on_data)
    agent.publish("data.new", {"rows": 10})
    assert len(received) == 1

def test_memory_integration():
    agent = BaseAgent(name="test_agent")
    agent.remember("preference", {"language": "zh"})
    facts = agent.recall("preference")
    assert len(facts) >= 1

def test_run_simple_no_tools():
    """端到端：无工具调用的简单任务"""
    agent = BaseAgent(
        name="test_agent",
        system_prompt="你是数学助手。用中文回答。只输出最终结果，不要解释。"
    )
    result = agent.run("1+2+3等于多少？", max_steps=1)
    assert "6" in result or "六" in result
```

**Step 2: 运行确认失败**

```bash
cd ~/projects/农牧AI系统 && python3 -m pytest tests/test_base_agent.py -v
```

**Step 3: 实现**

```python
# agents/base.py
"""BaseAgent — 统一 Agent 基类 + ReAct 推理循环"""
import json
from typing import Any, Callable, Optional

from agents.llm import LLMClient
from agents.memory import AgentMemory
from agents.bus import MessageBus
from agents.tools import ToolRegistry


class BaseAgent:
    """LLM Agent 基类 — ReAct (Reasoning + Acting) 循环"""

    def __init__(self, name: str, system_prompt: str = "",
                 bus: Optional[MessageBus] = None,
                 memory: Optional[AgentMemory] = None,
                 max_steps_default: int = 5):
        self.name = name
        self.system_prompt = system_prompt
        self.llm = LLMClient()
        self.bus = bus or MessageBus()
        self.memory = memory or AgentMemory(name)
        self._tool_registry = ToolRegistry()
        self.max_steps_default = max_steps_default

        # 注册到消息总线
        self._sub_id = self.bus.subscribe(f"agent.{name}", self._on_message)

    # ── 工具管理 ──

    def register_tools(self, registry: ToolRegistry) -> None:
        """导入外部 ToolRegistry 的所有工具"""
        for name in registry.list_tools():
            schema = registry.get_schema(name)
            if schema:
                self._tool_registry._tools[name] = registry._tools[name]

    def register_tool_fn(self, fn: Callable, description: str = "",
                         name: Optional[str] = None) -> None:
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
        """收到消息总线消息时的回调（子类可覆盖）"""
        pass

    # ── 记忆 ──

    def remember(self, key: str, value: Any) -> None:
        self.memory.remember(key, value)

    def recall(self, keyword: str = "", limit: int = 10) -> list[dict]:
        return self.memory.recall(keyword, limit)

    def add_thought(self, content: str) -> None:
        self.memory.add_message("assistant", content)

    # ── ReAct 核心循环 ──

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

        for step in range(max_steps):
            tools = self._tool_registry.get_all_schemas() if self._tool_registry.list_tools() else None
            result = self.llm._call(messages, tools=tools, temperature=0.3)

            if "error" in result:
                return f"[Agent错误] {result['error']}"

            choice = result["choices"][0]
            msg = choice["message"]

            # 检查是否有工具调用
            tool_calls = msg.get("tool_calls", [])
            if tool_calls:
                # 执行工具 → 观察结果 → 继续循环
                messages.append({"role": "assistant", "content": msg.get("content") or "",
                                "tool_calls": tool_calls})
                for tc in tool_calls:
                    fn_name = tc["function"]["name"]
                    fn_args = json.loads(tc["function"]["arguments"])
                    try:
                        fn_result = self._execute_tool(fn_name, fn_args)
                    except Exception as e:
                        fn_result = f"[工具错误] {e}"
                    messages.append({
                        "role": "tool",
                        "tool_call_id": tc["id"],
                        "content": json.dumps(fn_result, ensure_ascii=False)
                    })
                    self.memory.add_message("tool", f"{fn_name}({fn_args}) → {str(fn_result)[:200]}")
                continue  # 下一轮推理

            # 无工具调用 = 最终回答
            content = msg.get("content", "")
            self.memory.add_message("assistant", content)
            return content

        return "[Agent] 达到最大推理步数，任务未完成"
```

**Step 4: 运行测试**

```bash
cd ~/projects/农牧AI系统 && python3 -m pytest tests/test_base_agent.py -v
# Expected: 5 PASS（可能部分SKIP如果API Key不可用）
```

---

## Phase 2: 三 Agent 上线

> 将现有功能模块包装为三个专业 Agent，通过 MessageBus 协作完成端到端流程。

### 新建文件

```
agents/
├── data_agent.py      # DataAgent — 数据接入+清洗
├── analysis_agent.py  # AnalysisAgent — 异常分析+AI推理
├── report_agent.py    # ReportAgent — 报告生成+任务管理
└── orchestrator.py    # 编排器 — 协调三Agent完成完整流水线
```

### Task 6: DataAgent (`agents/data_agent.py`)

```python
# agents/data_agent.py
"""DataAgent — 数据接入与清洗"""
import csv, os
from agents.base import BaseAgent
from agents.tools import ToolRegistry, tool

U300 = "/Users/sudai/Projects/农牧AI系统"
DATA_DIR = os.path.join(U300, "data")

SYSTEM_PROMPT = """你是农牧AI数据智能体。你的职责：
1. 读取 CSV/JSON 数据文件
2. 验证数据质量（缺失率、异常值、格式规范）
3. 将清洗后的数据发布到消息总线，供分析Agent使用

可用工具：
- read_csv: 读取CSV文件
- validate_data: 检查数据质量
- list_datasets: 列出可用数据集
- load_staging: 加载暂存区数据

完成数据准备后，发布 "data.ready" 事件。用中文回复。"""


class DataAgent(BaseAgent):
    def __init__(self, bus=None, memory=None):
        super().__init__(
            name="data_agent",
            system_prompt=SYSTEM_PROMPT,
            bus=bus, memory=memory,
            max_steps_default=5
        )
        self._register_data_tools()

    def _register_data_tools(self):
        registry = ToolRegistry()

        @tool(registry, description="列出所有可用数据集（demo_farm/demo_poultry/demo_farm_multi）")
        def list_datasets() -> dict:
            sets = {}
            for d in os.listdir(DATA_DIR):
                dpath = os.path.join(DATA_DIR, d)
                if os.path.isdir(dpath) and not d.startswith("."):
                    files = [f for f in os.listdir(dpath) if f.endswith(".csv")]
                    sets[d] = files
            return sets

        @tool(registry, description="读取指定CSV文件，返回前N行预览和统计信息")
        def read_csv(dataset: str, filename: str, preview_rows: int = 5) -> dict:
            path = os.path.join(DATA_DIR, dataset, filename)
            if not os.path.exists(path):
                return {"error": f"文件不存在: {path}"}
            with open(path, "r", encoding="utf-8") as f:
                reader = list(csv.DictReader(f))
            headers = list(reader[0].keys()) if reader else []
            return {
                "file": filename,
                "total_rows": len(reader),
                "headers": headers,
                "preview": reader[:preview_rows],
            }

        @tool(registry, description="验证数据质量：检查缺失率、数值范围、记录数等")
        def validate_data(dataset: str, filename: str) -> dict:
            path = os.path.join(DATA_DIR, dataset, filename)
            if not os.path.exists(path):
                return {"error": f"文件不存在: {path}"}
            with open(path, "r", encoding="utf-8") as f:
                reader = list(csv.DictReader(f))
            total = len(reader)
            headers = list(reader[0].keys()) if reader else []
            # 统计每列缺失率
            missing = {}
            for h in headers:
                missing_count = sum(1 for r in reader if not r.get(h))
                missing[h] = f"{round(missing_count/total*100, 1)}%"
            return {
                "file": filename,
                "total_rows": total,
                "columns": len(headers),
                "missing_rate": missing,
                "status": "valid" if total > 0 else "empty",
            }

        @tool(registry, description="加载暂存区JSON文件")
        def load_staging() -> dict:
            staging_dir = os.path.join(DATA_DIR, "staging")
            files = [f for f in os.listdir(staging_dir) if f.endswith(".json")]
            data = {}
            import json as _json
            for f in files:
                with open(os.path.join(staging_dir, f)) as fh:
                    data[f] = _json.load(fh)
            return {"files": files, "data_keys": list(data.keys())}

        self.register_tools(registry)
```

### Task 7: AnalysisAgent (`agents/analysis_agent.py`)

```python
# agents/analysis_agent.py
"""AnalysisAgent — 异常检测 + AI 推理"""
import csv, os, math
from agents.base import BaseAgent
from agents.tools import ToolRegistry, tool

U300 = "/Users/sudai/Projects/农牧AI系统"
DATA_DIR = os.path.join(U300, "data")

SYSTEM_PROMPT = """你是农牧AI分析智能体。你的职责：
1. 对数据Agent提供的清洗数据做异常检测
2. 使用统计模型（Z-score、偏离检测）和DeepSeek AI做专业分析
3. 生成分析结论和建议，发布 "analysis.complete" 事件

分析时请包含：
- 异常严重程度评估
- 可能原因（2-3条）
- 可执行处置建议
用中文回复。"""


class AnalysisAgent(BaseAgent):
    def __init__(self, bus=None, memory=None):
        super().__init__(
            name="analysis_agent",
            system_prompt=SYSTEM_PROMPT,
            bus=bus, memory=memory,
            max_steps_default=8
        )
        self._register_analysis_tools()

    def _register_analysis_tools(self):
        registry = ToolRegistry()

        @tool(registry, description="Z-score异常检测：对时间序列做滑动窗口异常检测")
        def zscore_anomaly(dataset: str, filename: str, field: str,
                           window: int = 7, threshold: float = 2.0) -> dict:
            path = os.path.join(DATA_DIR, dataset, filename)
            if not os.path.exists(path):
                return {"error": f"文件不存在: {path}"}
            with open(path, "r", encoding="utf-8") as f:
                reader = list(csv.DictReader(f))

            values = []
            for r in reader:
                v = r.get(field)
                if v and v != "":
                    try:
                        values.append(float(v))
                    except ValueError:
                        pass

            if len(values) < window:
                return {"error": f"数据不足，需要至少{window}条，实际{len(values)}条"}

            anomalies = []
            for i in range(window, len(values)):
                w = values[i-window:i]
                mean = sum(w) / len(w)
                variance = sum((x-mean)**2 for x in w) / len(w)
                std = math.sqrt(variance) if variance > 0 else 1e-6
                z = (values[i] - mean) / std
                if abs(z) > threshold:
                    anomalies.append({
                        "index": i,
                        "value": round(values[i], 2),
                        "zscore": round(z, 3),
                        "mean": round(mean, 2),
                        "date": reader[i].get("date", str(i)) if i < len(reader) else str(i),
                    })

            return {
                "method": "zscore",
                "total_samples": len(values),
                "anomalies_found": len(anomalies),
                "anomaly_rate": f"{round(len(anomalies)/max(len(values),1)*100,1)}%",
                "anomalies": anomalies[:10],  # 最多返回10条
            }

        @tool(registry, description="使用DeepSeek AI对养殖数据做专业分析，给出处置建议")
        def ai_analyze(
            alert_type: str,          # ammonia / heat_stress / feeding / mortality
            values_summary: str,      # 数据摘要文本
            thresholds: str = ""      # 阈值信息
        ) -> dict:
            from agents.llm import LLMClient
            llm = LLMClient()

            system = "你是农牧养殖AI专家，精通猪舍/禽舍环境管理。用简洁中文给出专业分析和可执行建议。"
            prompt = f"""请分析以下养殖监测数据：

类型: {alert_type}
数据摘要: {values_summary}
阈值参考: {thresholds}

请给出：
1. 风险评估（正常/关注/严重/紧急）
2. 可能原因（2-3条）
3. 处置建议（2-3条，具体可操作）"""

            response = llm.chat(prompt, system=system, temperature=0.2, max_tokens=400)
            return {
                "method": "deepseek",
                "alert_type": alert_type,
                "advice": response.strip(),
            }

        @tool(registry, description="偏离检测：检测当前值相对滑动平均的偏离程度")
        def deviation_detect(dataset: str, filename: str, field: str,
                             window: int = 7, deviation_pct: float = 20.0) -> dict:
            path = os.path.join(DATA_DIR, dataset, filename)
            if not os.path.exists(path):
                return {"error": f"文件不存在: {path}"}
            with open(path, "r", encoding="utf-8") as f:
                reader = list(csv.DictReader(f))

            values = []
            for r in reader:
                v = r.get(field)
                if v and v != "":
                    try:
                        values.append(float(v))
                    except ValueError:
                        pass

            deviations = []
            for i in range(window, len(values)):
                w = values[i-window:i]
                ma = sum(w) / len(w)
                dev = abs(values[i] - ma) / ma * 100 if ma > 0 else 0
                if dev > deviation_pct:
                    deviations.append({
                        "index": i,
                        "value": round(values[i], 2),
                        "moving_avg": round(ma, 2),
                        "deviation_pct": round(dev, 1),
                        "date": reader[i].get("date", str(i)) if i < len(reader) else str(i),
                    })

            return {
                "method": "deviation",
                "total_samples": len(values),
                "deviations_found": len(deviations),
                "deviations": deviations[:10],
            }

        @tool(registry, description="读取并统计数据集，返回数据概况")
        def summarize_data(dataset: str, filename: str) -> dict:
            path = os.path.join(DATA_DIR, dataset, filename)
            if not os.path.exists(path):
                return {"error": f"文件不存在: {path}"}
            with open(path, "r", encoding="utf-8") as f:
                reader = list(csv.DictReader(f))

            headers = list(reader[0].keys()) if reader else []
            numeric_fields = {}
            for h in headers:
                vals = []
                for r in reader:
                    v = r.get(h)
                    if v and v != "":
                        try:
                            vals.append(float(v))
                        except ValueError:
                            pass
                if vals:
                    numeric_fields[h] = {
                        "count": len(vals),
                        "min": round(min(vals), 2),
                        "max": round(max(vals), 2),
                        "avg": round(sum(vals)/len(vals), 2),
                    }

            return {
                "file": filename,
                "total_rows": len(reader),
                "date_range": f"{reader[0].get('date','?')} ~ {reader[-1].get('date','?')}",
                "numeric_fields": numeric_fields,
            }

        self.register_tools(registry)
```

### Task 8: ReportAgent (`agents/report_agent.py`)

```python
# agents/report_agent.py
"""ReportAgent — 报告生成 + 任务管理"""
import os, json, datetime as dt
from agents.base import BaseAgent
from agents.tools import ToolRegistry, tool

U300 = "/Users/sudai/Projects/农牧AI系统"

SYSTEM_PROMPT = """你是农牧AI报告智能体。你的职责：
1. 根据分析Agent的结果生成HTML看板报告
2. 创建处置任务（TaskCenter集成）
3. 发送通知

完成报告后发布 "report.complete" 事件。用中文回复。"""


class ReportAgent(BaseAgent):
    def __init__(self, bus=None, memory=None):
        super().__init__(
            name="report_agent",
            system_prompt=SYSTEM_PROMPT,
            bus=bus, memory=memory,
            max_steps_default=5
        )
        self._register_report_tools()

    def _register_report_tools(self):
        registry = ToolRegistry()

        @tool(registry, description="生成HTML分析报告看板")
        def generate_html_report(title: str, summary: str,
                                  analysis_results: str = "",
                                  recommendations: str = "") -> str:
            run_id = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
            report_dir = os.path.join(U300, "demo_app", "output", "reports")
            os.makedirs(report_dir, exist_ok=True)

            html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<title>{title}</title>
<style>
*{{margin:0;padding:0;box-sizing:border-box}}
body{{font-family:'PingFang SC','Microsoft YaHei',sans-serif;background:#f0f2f5;color:#333;padding:24px}}
.card{{background:#fff;border-radius:12px;padding:24px;margin-bottom:16px;box-shadow:0 1px 3px rgba(0,0,0,.06)}}
.card h2{{color:#1a365d;margin-bottom:12px;font-size:18px}}
.card pre{{background:#f7fafc;padding:12px;border-radius:8px;white-space:pre-wrap;font-size:13px;line-height:1.6}}
.header{{background:linear-gradient(135deg,#1a365d,#2b6cb0);color:#fff;padding:24px;border-radius:12px;margin-bottom:24px}}
.header h1{{font-size:24px}}
.header .meta{{font-size:13px;opacity:.8;margin-top:8px}}
</style>
</head>
<body>
<div class="header">
  <h1>🐄 {title}</h1>
  <div class="meta">生成时间: {dt.datetime.now().strftime('%Y-%m-%d %H:%M:%S')} | 运行ID: {run_id}</div>
</div>
<div class="card">
  <h2>📊 摘要</h2>
  <pre>{summary}</pre>
</div>
<div class="card">
  <h2>🔬 分析结果</h2>
  <pre>{analysis_results or '无'}</pre>
</div>
<div class="card">
  <h2>💡 建议</h2>
  <pre>{recommendations or '无'}</pre>
</div>
</body>
</html>"""
            path = os.path.join(report_dir, f"dashboard_{run_id}.html")
            with open(path, "w", encoding="utf-8") as f:
                f.write(html)
            return f"报告已生成: {path}"

        @tool(registry, description="创建处置任务")
        def create_task(alert_type: str, severity: str,
                        description: str, assignee: str = "值班人员") -> dict:
            task_dir = os.path.join(U300, "demo_app", "output", "tasks")
            os.makedirs(task_dir, exist_ok=True)
            task = {
                "task_id": f"TASK-{dt.datetime.now().strftime('%H%M%S')}",
                "alert_type": alert_type,
                "severity": severity,
                "description": description,
                "assignee": assignee,
                "status": "OPEN",
                "created_at": dt.datetime.now().isoformat(),
            }
            path = os.path.join(task_dir, f"task_{task['task_id']}.json")
            with open(path, "w", encoding="utf-8") as f:
                json.dump(task, f, ensure_ascii=False, indent=2)
            return task

        @tool(registry, description="发送系统通知")
        def send_notification(message: str, level: str = "INFO") -> dict:
            # 当前阶段：记录到日志
            log_path = os.path.join(U300, "demo_app", "output", "notifications.log")
            os.makedirs(os.path.dirname(log_path), exist_ok=True)
            entry = f"[{dt.datetime.now().isoformat()}] [{level}] {message}\n"
            with open(log_path, "a", encoding="utf-8") as f:
                f.write(entry)
            return {"sent": True, "level": level, "message": message[:100]}

        @tool(registry, description="获取历史报告列表")
        def list_reports() -> dict:
            report_dir = os.path.join(U300, "demo_app", "output", "reports")
            if not os.path.exists(report_dir):
                return {"reports": []}
            files = sorted(
                [f for f in os.listdir(report_dir)
                 if f.startswith("dashboard_") and f.endswith(".html")],
                reverse=True
            )
            return {"reports": files[:20], "total": len(files)}

        self.register_tools(registry)
```

### Task 9: Orchestrator 编排器 (`agents/orchestrator.py`)

```python
# agents/orchestrator.py
"""Orchestrator — 协调三Agent完成完整端到端流水线"""
import json, time
from agents.bus import MessageBus
from agents.memory import AgentMemory
from agents.data_agent import DataAgent
from agents.analysis_agent import AnalysisAgent
from agents.report_agent import ReportAgent


class AgentOrchestrator:
    """编排器 — 管理三Agent协作执行完整流水线"""

    def __init__(self):
        self.bus = MessageBus()
        self.data_agent = DataAgent(bus=self.bus)
        self.analysis_agent = AnalysisAgent(bus=self.bus)
        self.report_agent = ReportAgent(bus=self.bus)
        self._results = {}

    def run_pipeline(self, task: str = "",
                     dataset: str = "demo_farm",
                     alert_type: str = "ammonia") -> dict:
        """执行完整三Agent流水线

        流程: DataAgent → AnalysisAgent → ReportAgent
        """
        results = {"pipeline": "3-agent", "steps": []}

        # Step 1: DataAgent — 数据准备
        step1 = {
            "step": "data_preparation",
            "agent": "data_agent",
            "started_at": time.time(),
        }
        if not task:
            task = f"读取 {dataset} 数据集的所有CSV文件，验证数据质量，然后发布 data.ready 事件"
        step1["task"] = task
        step1["result"] = self.data_agent.run(task)
        step1["finished_at"] = time.time()
        results["steps"].append(step1)

        # Step 2: AnalysisAgent — 分析
        step2 = {
            "step": "analysis",
            "agent": "analysis_agent",
            "started_at": time.time(),
        }
        analysis_task = (
            f"对 {dataset} 数据集的 environment_readings_daily.csv "
            f"做 {alert_type} 异常检测，先用 summarize_data 了解数据概况，"
            f"再用 zscore_anomaly 做统计异常检测，"
            f"最后用 ai_analyze 调用DeepSeek做专业分析。"
            f"完成后发布 analysis.complete 事件。"
        )
        step2["task"] = analysis_task
        step2["result"] = self.analysis_agent.run(analysis_task, max_steps=8)
        step2["finished_at"] = time.time()
        results["steps"].append(step2)

        # Step 3: ReportAgent — 报告生成
        step3 = {
            "step": "report_generation",
            "agent": "report_agent",
            "started_at": time.time(),
        }
        report_task = (
            f"根据分析结果生成HTML报告，标题为'农牧AI-{alert_type}分析报告'。"
            f"用 generate_html_report 生成看板，"
            f"如果发现异常，用 create_task 创建处置任务。"
            f"完成后发布 report.complete 事件。"
        )
        step3["task"] = report_task
        step3["result"] = self.report_agent.run(report_task)
        step3["finished_at"] = time.time()
        results["steps"].append(step3)

        results["completed_at"] = time.time()
        self._results = results
        return results

    def run_with_user_task(self, user_task: str) -> dict:
        """用户直接给自然语言指令，由DataAgent解析并启动流水线"""
        # DataAgent 解析任务 → 准备数据
        data_result = self.data_agent.run(
            f"用户请求: {user_task}\n请判断需要哪个数据集，读取并验证数据。"
        )
        # AnalysisAgent 分析
        analysis_result = self.analysis_agent.run(
            f"用户请求: {user_task}\n数据已就绪。请进行分析。"
        )
        # ReportAgent 生成报告
        report_result = self.report_agent.run(
            f"用户请求: {user_task}\n分析已完成。请生成报告和任务。"
        )
        return {
            "user_task": user_task,
            "data": data_result,
            "analysis": analysis_result,
            "report": report_result,
        }
```

---

## Phase 3: API 集成 + Agent 看板

> 新增 FastAPI 路由暴露 Agent 能力，前端新增 Agent 监控面板。

### Task 10: Agent API 路由

在 `backend/app/api/` 下新增 `agents_api.py`，暴露 3 个端点：
- `POST /api/agents/run` — 运行完整流水线
- `GET /api/agents/status` — 获取 Agent 状态
- `POST /api/agents/chat` — 与单个 Agent 自然语言对话

### Task 11: 前端 Agent 面板

在 `frontend/src/` 下新增 AgentDashboard 组件：
- Agent 状态卡片（3个Agent的运行状态）
- ReAct 思考过程展示（Thought→Action→Observation 链）
- 消息总线历史
- 一键运行按钮 + 结果展示

---

## 验证方案

### 端到端测试

```bash
cd ~/projects/农牧AI系统

# 1. 运行全部单元测试
python3 -m pytest tests/ -v

# 2. 端到端：三Agent协作流水线
python3 -c "
from agents.orchestrator import AgentOrchestrator
orch = AgentOrchestrator()
result = orch.run_pipeline(dataset='demo_farm', alert_type='ammonia')
import json
print(json.dumps(result, ensure_ascii=False, indent=2))
"

# 3. 用户自然语言指令
python3 -c "
from agents.orchestrator import AgentOrchestrator
orch = AgentOrchestrator()
result = orch.run_with_user_task('检查最近氨气有没有超标，给出处置建议')
print(result['report'][:500])
"
```

### 兼容性验证

```bash
# 确保原有系统不受影响
python3 demo_app/run_all.py --list
curl http://localhost:8080/api/workflows/
```

---

## 风险与缓解

| 风险 | 缓解 |
|------|------|
| DeepSeek Function Calling 不稳定 | 每个工具调用加 try/except + 回退到纯文本模式 |
| Agent 推理步数过多（Token 消耗） | max_steps=5 默认，config.yaml 可配 |
| 消息总线在单进程中无异步优势 | Phase 1 同步即可，Phase 3 再引入 asyncio |
| 与现有 workflow_engine 路径冲突 | agents/ 完全独立目录，不修改现有代码 |

---

## 下一步

Plan 就绪。建议实现顺序：
1. Task 1→2→3→4→5（Agent 框架，约 2 小时）
2. Task 6→7→8→9（三 Agent + 编排器，约 2 小时）
3. Task 10→11（API + 前端面板，约 2 小时）

**需要我开始实现吗？** 从 Task 1（LLM 封装）开始。
