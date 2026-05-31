"""MessageBus — Agent 间事件总线（发布/订阅）"""
import time
import uuid
from collections import defaultdict
from typing import Any, Callable, Optional


class MessageBus:
    """轻量事件总线 — Agent 间解耦通信

    用法:
        bus = MessageBus()
        bus.subscribe("data.ready", lambda msg: print(msg))
        bus.publish("data.ready", {"rows": 100})
    """

    def __init__(self):
        self._subscribers: dict[str, dict[str, Callable]] = defaultdict(dict)
        self._history: list[dict] = []  # 消息历史（调试用）
        self._max_history = 500

    def subscribe(self, event: str, callback: Callable) -> str:
        """订阅事件，返回 subscription_id（用于取消订阅）"""
        sub_id = str(uuid.uuid4())[:8]
        self._subscribers[event][sub_id] = callback
        return sub_id

    def unsubscribe(self, event: str, sub_id: str) -> None:
        """取消订阅"""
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
            self._history = self._history[-self._max_history :]

        for callback in self._subscribers.get(event, {}).values():
            try:
                callback(msg)
            except Exception as e:
                print(f"[MessageBus] 回调异常 ({event}): {e}")

    def get_history(
        self, event: Optional[str] = None, limit: int = 50
    ) -> list[dict]:
        """获取消息历史"""
        if event:
            return [m for m in self._history if m["event"] == event][-limit:]
        return self._history[-limit:]

    def clear(self) -> None:
        self._subscribers.clear()
        self._history = []
