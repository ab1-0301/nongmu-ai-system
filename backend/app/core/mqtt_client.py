"""MQTT客户端模块 — 接收传感器实时数据

主题规范：
  nongmu/sensors/{farm_id}/{barn_id}/environment  — 环境数据（温湿度、氨气等）
  nongmu/sensors/{farm_id}/{barn_id}/feeding       — 饲喂数据（投喂量、饮水量）
  nongmu/alerts/{farm_id}/{barn_id}                — 告警数据

数据格式：JSON
{
    "timestamp": "2026-06-07T14:30:00",
    "farm_id": "FARM-001",
    "barn_id": "BARN-001",
    "metrics": {
        "temp_in_c": 28.5,
        "rh_in_pct": 65.2,
        "ammonia_ppm": 12.3,
        "heat_index_proxy": 7.8
    }
}
"""

import json
import time
import threading
import logging
from datetime import datetime
from typing import Callable, Optional
from collections import deque

logger = logging.getLogger("mqtt_client")

# ============================================================
# 实时数据缓冲区（内存，最近1000条）
# ============================================================
_realtime_buffer: deque = deque(maxlen=1000)
_alert_buffer: deque = deque(maxlen=500)
_subscribers: list[Callable] = []
_alert_subscribers: list[Callable] = []


def get_realtime_data(limit: int = 50) -> list[dict]:
    """获取最近的实时数据"""
    return list(_realtime_buffer)[-limit:]


def get_alerts(limit: int = 50) -> list[dict]:
    """获取最近的告警数据"""
    return list(_alert_buffer)[-limit:]


def get_latest_by_barn(farm_id: str, barn_id: str) -> Optional[dict]:
    """获取指定圈舍的最新数据"""
    for item in reversed(_realtime_buffer):
        if item.get("farm_id") == farm_id and item.get("barn_id") == barn_id:
            return item
    return None


def subscribe_realtime(callback: Callable):
    """订阅实时数据更新（用于WebSocket推送等）"""
    _subscribers.append(callback)


def subscribe_alerts(callback: Callable):
    """订阅告警数据更新"""
    _alert_subscribers.append(callback)


# ============================================================
# 告警规则引擎
# ============================================================
ALERT_THRESHOLDS = {
    "temp_in_c": {"high": 35, "critical": 38, "low": 5, "critical_low": 0},
    "rh_in_pct": {"high": 85, "critical": 95, "low": 30, "critical_low": 20},
    "ammonia_ppm": {"high": 15, "critical": 25, "low": 0, "critical_low": 0},
    "heat_index_proxy": {"high": 8, "critical": 9.5, "low": 0, "critical_low": 0},
}


def _check_alerts(data: dict) -> list[dict]:
    """检查数据是否触发告警"""
    alerts = []
    metrics = data.get("metrics", {})
    farm_id = data.get("farm_id", "unknown")
    barn_id = data.get("barn_id", "unknown")

    for metric, value in metrics.items():
        if metric not in ALERT_THRESHOLDS:
            continue
        threshold = ALERT_THRESHOLDS[metric]

        if value >= threshold.get("critical", float("inf")):
            alerts.append({
                "timestamp": data.get("timestamp"),
                "farm_id": farm_id,
                "barn_id": barn_id,
                "metric": metric,
                "value": value,
                "threshold": threshold["critical"],
                "severity": "CRITICAL",
                "message": f"{metric} 达到危险值 {value}（阈值 {threshold['critical']}）"
            })
        elif value >= threshold.get("high", float("inf")):
            alerts.append({
                "timestamp": data.get("timestamp"),
                "farm_id": farm_id,
                "barn_id": barn_id,
                "metric": metric,
                "value": value,
                "threshold": threshold["high"],
                "severity": "HIGH",
                "message": f"{metric} 超过警戒值 {value}（阈值 {threshold['high']}）"
            })
        elif value <= threshold.get("critical_low", 0):
            alerts.append({
                "timestamp": data.get("timestamp"),
                "farm_id": farm_id,
                "barn_id": barn_id,
                "metric": metric,
                "value": value,
                "threshold": threshold["critical_low"],
                "severity": "CRITICAL",
                "message": f"{metric} 低于危险值 {value}（阈值 {threshold['critical_low']}）"
            })
        elif value <= threshold.get("low", 0):
            alerts.append({
                "timestamp": data.get("timestamp"),
                "farm_id": farm_id,
                "barn_id": barn_id,
                "metric": metric,
                "value": value,
                "threshold": threshold["low"],
                "severity": "LOW",
                "message": f"{metric} 低于警戒值 {value}（阈值 {threshold['low']}）"
            })

    return alerts


# ============================================================
# MQTT消息处理
# ============================================================
def _on_message(client, userdata, msg):
    """处理接收到的MQTT消息"""
    try:
        topic = msg.topic
        payload = json.loads(msg.payload.decode("utf-8"))

        # 添加接收时间戳
        payload["_received_at"] = datetime.now().isoformat()
        payload["_topic"] = topic

        # 解析主题获取farm_id和barn_id
        parts = topic.split("/")
        if len(parts) >= 4:
            payload.setdefault("farm_id", parts[2])
            payload.setdefault("barn_id", parts[3])

        # 根据主题类型处理
        if "sensors" in topic:
            _realtime_buffer.append(payload)
            logger.info(f"收到传感器数据: {topic} -> {payload.get('metrics', {})}")

            # 持久化到SQLite
            try:
                from .realtime_db import save_reading
                save_reading(payload)
            except Exception as e:
                logger.error(f"数据持久化失败: {e}")

            # 流式场景匹配
            try:
                from .scene_engine import process_sensor_data
                process_sensor_data(payload)
            except Exception as e:
                logger.error(f"场景匹配失败: {e}")

            # 检查告警
            alerts = _check_alerts(payload)
            for alert in alerts:
                _alert_buffer.append(alert)
                logger.warning(f"触发告警: {alert['message']}")

                # 持久化告警
                try:
                    from .realtime_db import save_alert
                    save_alert(alert)
                except Exception as e:
                    logger.error(f"告警持久化失败: {e}")

                # 通知告警订阅者
                for callback in _alert_subscribers:
                    try:
                        callback(alert)
                    except Exception as e:
                        logger.error(f"告警回调失败: {e}")

            # 通知数据订阅者
            for callback in _subscribers:
                try:
                    callback(payload)
                except Exception as e:
                    logger.error(f"数据回调失败: {e}")

        elif "alerts" in topic:
            _alert_buffer.append(payload)
            logger.warning(f"收到告警: {topic} -> {payload}")
            for callback in _alert_subscribers:
                try:
                    callback(payload)
                except Exception as e:
                    logger.error(f"告警回调失败: {e}")

    except json.JSONDecodeError:
        logger.error(f"JSON解析失败: {msg.payload}")
    except Exception as e:
        logger.error(f"消息处理异常: {e}")


# ============================================================
# MQTT客户端管理
# ============================================================
_mqtt_client = None
_mqtt_thread = None
_running = False


def start_mqtt(broker_host: str = "localhost", broker_port: int = 1883):
    """启动MQTT客户端连接"""
    global _mqtt_client, _mqtt_thread, _running

    if _running:
        logger.warning("MQTT客户端已在运行")
        return

    try:
        import paho.mqtt.client as mqtt

        _mqtt_client = mqtt.Client(
            client_id="nongmu-ai-backend",
            protocol=mqtt.MQTTv311
        )
        _mqtt_client.on_message = _on_message
        _mqtt_client.on_connect = lambda c, u, f, rc: logger.info(f"MQTT连接成功: {rc}")
        _mqtt_client.on_disconnect = lambda c, u, rc: logger.warning(f"MQTT断开: {rc}")

        _mqtt_client.connect(broker_host, broker_port, 60)
        _mqtt_client.subscribe("nongmu/#")  # 订阅所有nongmu主题

        _running = True
        _mqtt_thread = threading.Thread(target=_mqtt_client.loop_forever, daemon=True)
        _mqtt_thread.start()

        logger.info(f"MQTT客户端已启动，连接 {broker_host}:{broker_port}")

    except ImportError:
        logger.error("paho-mqtt 未安装，请运行: pip install paho-mqtt")
        raise
    except Exception as e:
        logger.error(f"MQTT客户端启动失败: {e}")
        raise


def stop_mqtt():
    """停止MQTT客户端"""
    global _mqtt_client, _running

    if _mqtt_client and _running:
        _mqtt_client.disconnect()
        _running = False
        logger.info("MQTT客户端已停止")


def is_running() -> bool:
    """检查MQTT客户端是否运行中"""
    return _running


def get_stats() -> dict:
    """获取MQTT客户端统计信息"""
    return {
        "running": _running,
        "realtime_buffer_size": len(_realtime_buffer),
        "alert_buffer_size": len(_alert_buffer),
        "subscribers": len(_subscribers),
        "alert_subscribers": len(_alert_subscribers),
    }
