"""Task 4 测试: MessageBus 事件总线"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

import pytest
from agents.bus import MessageBus


class TestMessageBus:
    @pytest.fixture
    def bus(self):
        return MessageBus()

    def test_publish_subscribe(self, bus):
        received = []

        def handler(msg):
            received.append(msg)

        bus.subscribe("data.ready", handler)
        bus.publish("data.ready", {"source": "demo_farm", "rows": 100})

        assert len(received) == 1
        assert received[0]["data"]["source"] == "demo_farm"
        assert received[0]["event"] == "data.ready"

    def test_multiple_subscribers(self, bus):
        results = []

        bus.subscribe("alert", lambda m: results.append("A:" + m["data"]["level"]))
        bus.subscribe("alert", lambda m: results.append("B:" + m["data"]["level"]))
        bus.publish("alert", {"level": "HIGH"})

        assert len(results) == 2
        assert "A:HIGH" in results
        assert "B:HIGH" in results

    def test_unsubscribe(self, bus):
        received = []

        def handler(msg):
            received.append(msg)

        sub_id = bus.subscribe("test", handler)
        bus.publish("test", {"x": 1})
        assert len(received) == 1

        bus.unsubscribe("test", sub_id)
        bus.publish("test", {"x": 2})
        assert len(received) == 1  # 第二次没有被接收

    def test_different_events(self, bus):
        results_a = []
        results_b = []

        bus.subscribe("event.a", lambda m: results_a.append(m))
        bus.subscribe("event.b", lambda m: results_b.append(m))

        bus.publish("event.a", {"x": 1})
        bus.publish("event.b", {"y": 2})

        assert len(results_a) == 1
        assert len(results_b) == 1

    def test_sender_field(self, bus):
        received = []

        bus.subscribe("test", lambda m: received.append(m))
        bus.publish("test", {}, sender="data_agent")

        assert received[0]["sender"] == "data_agent"

    def test_history(self, bus):
        bus.publish("event.a", {"x": 1})
        bus.publish("event.b", {"y": 2})
        bus.publish("event.a", {"x": 3})

        history_all = bus.get_history()
        assert len(history_all) == 3

        history_a = bus.get_history(event="event.a")
        assert len(history_a) == 2

    def test_handler_exception_does_not_crash(self, bus):
        def bad_handler(msg):
            raise RuntimeError("故意报错")

        good_results = []

        bus.subscribe("test", bad_handler)
        bus.subscribe("test", lambda m: good_results.append("ok"))
        bus.publish("test", {})

        assert good_results == ["ok"]  # 好的 handler 仍然执行
