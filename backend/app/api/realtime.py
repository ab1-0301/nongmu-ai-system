"""实时数据API — 提供实时传感器数据、告警查询、WebSocket推送"""

import json
import asyncio
import threading
from collections import deque
from fastapi import APIRouter, HTTPException, Query, WebSocket, WebSocketDisconnect
from typing import Optional
from ..core import mqtt_client
from ..core import realtime_db
from ..core.scene_engine import get_engine as get_scene_engine

router = APIRouter()

# ============================================================
# 场景告警缓冲区
# ============================================================
_scene_alert_buffer: deque = deque(maxlen=500)
_scene_engine = get_scene_engine()

# ============================================================
# WebSocket连接管理
# ============================================================
_active_connections: list[WebSocket] = []
_loop: Optional[asyncio.AbstractEventLoop] = None


def _get_loop():
    """获取事件循环"""
    global _loop
    if _loop is None:
        _loop = asyncio.new_event_loop()
        threading.Thread(target=_loop.run_forever, daemon=True).start()
    return _loop


async def _broadcast(message: dict):
    """广播消息到所有WebSocket连接"""
    if not _active_connections:
        return
    data = json.dumps(message, ensure_ascii=False)
    disconnected = []
    for conn in _active_connections:
        try:
            await conn.send_text(data)
        except Exception:
            disconnected.append(conn)
    for conn in disconnected:
        _active_connections.remove(conn)


def _on_sensor_data(data: dict):
    """MQTT数据回调 -> 广播到WebSocket"""
    loop = _get_loop()
    asyncio.run_coroutine_threadsafe(
        _broadcast({"type": "sensor", "data": data}),
        loop
    )


def _on_alert(alert: dict):
    """MQTT告警回调 -> 广播到WebSocket"""
    loop = _get_loop()
    asyncio.run_coroutine_threadsafe(
        _broadcast({"type": "alert", "data": alert}),
        loop
    )


def _on_scene_alert(alert: dict):
    """场景引擎告警回调 -> 广播到WebSocket + 存入缓冲"""
    _scene_alert_buffer.appendleft(alert)
    loop = _get_loop()
    asyncio.run_coroutine_threadsafe(
        _broadcast({"type": "scene_alert", "data": alert}),
        loop
    )


# 注册MQTT回调（在模块加载时）
mqtt_client.subscribe_realtime(_on_sensor_data)
mqtt_client.subscribe_alerts(_on_alert)

# 注册场景引擎回调
_scene_engine.subscribe_alerts(_on_scene_alert)


# ============================================================
# REST API
# ============================================================

@router.get("/status")
def mqtt_status():
    """获取MQTT客户端状态"""
    db_stats = realtime_db.get_stats()
    return {
        "status": "ok",
        "mqtt": mqtt_client.get_stats(),
        "database": db_stats,
    }


@router.get("/sensors")
def get_realtime_sensors(
    limit: int = Query(default=50, ge=1, le=500, description="返回数据条数"),
    source: str = Query(default="memory", description="数据源: memory(内存缓冲) / db(数据库)")
):
    """获取最近的实时传感器数据"""
    if source == "db":
        data = realtime_db.get_readings(limit=limit)
    else:
        data = mqtt_client.get_realtime_data(limit=limit)
    return {
        "count": len(data),
        "source": source,
        "data": data
    }


@router.get("/sensors/{farm_id}/{barn_id}")
def get_barn_latest(farm_id: str, barn_id: str):
    """获取指定圈舍的最新传感器数据"""
    data = mqtt_client.get_latest_by_barn(farm_id, barn_id)
    if not data:
        data = realtime_db.get_latest_reading(farm_id, barn_id)
    if not data:
        raise HTTPException(404, f"未找到 {farm_id}/{barn_id} 的数据")
    return data


@router.get("/sensors/history/{farm_id}/{barn_id}")
def get_barn_history(
    farm_id: str,
    barn_id: str,
    limit: int = Query(default=100, ge=1, le=1000),
    since: Optional[str] = Query(default=None, description="起始时间(ISO格式)")
):
    """获取指定圈舍的历史数据（从数据库）"""
    data = realtime_db.get_readings(
        farm_id=farm_id,
        barn_id=barn_id,
        limit=limit,
        since=since
    )
    return {
        "farm_id": farm_id,
        "barn_id": barn_id,
        "count": len(data),
        "data": data
    }


@router.get("/alerts")
def get_alerts(
    limit: int = Query(default=50, ge=1, le=500, description="返回告警条数"),
    severity: Optional[str] = Query(default=None, description="严重级别过滤: CRITICAL/HIGH/LOW"),
    source: str = Query(default="memory", description="数据源: memory / db")
):
    """获取最近的告警数据"""
    if source == "db":
        alerts = realtime_db.get_alerts(severity=severity, limit=limit)
    else:
        alerts = mqtt_client.get_alerts(limit=limit * 2)
        if severity:
            severity = severity.upper()
            alerts = [a for a in alerts if a.get("severity") == severity]
        alerts = alerts[:limit]

    return {
        "count": len(alerts),
        "source": source,
        "data": alerts
    }


@router.get("/alerts/stats")
def get_alert_stats():
    """获取告警统计信息"""
    all_alerts = mqtt_client.get_alerts(limit=1000)

    stats = {
        "total": len(all_alerts),
        "by_severity": {},
        "by_metric": {},
        "by_farm": {},
    }

    for alert in all_alerts:
        sev = alert.get("severity", "UNKNOWN")
        stats["by_severity"][sev] = stats["by_severity"].get(sev, 0) + 1

        metric = alert.get("metric", "unknown")
        stats["by_metric"][metric] = stats["by_metric"].get(metric, 0) + 1

        farm = alert.get("farm_id", "unknown")
        stats["by_farm"][farm] = stats["by_farm"].get(farm, 0) + 1

    return stats


# ============================================================
# WebSocket端点
# ============================================================

@router.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    """WebSocket端点 — 实时推送传感器数据和告警
    
    连接后自动推送：
    - {"type": "sensor", "data": {...}} — 新的传感器数据
    - {"type": "alert", "data": {...}} — 新的告警
    """
    await websocket.accept()
    _active_connections.append(websocket)
    print(f"WebSocket连接建立，当前连接数: {len(_active_connections)}")

    try:
        while True:
            data = await websocket.receive_text()
            if data == "ping":
                await websocket.send_text(json.dumps({"type": "pong"}))
    except WebSocketDisconnect:
        _active_connections.remove(websocket)
        print(f"WebSocket断开，当前连接数: {len(_active_connections)}")
    except Exception as e:
        if websocket in _active_connections:
            _active_connections.remove(websocket)
        print(f"WebSocket异常: {e}")


# ============================================================
# 测试接口
# ============================================================

@router.post("/test/publish")
def test_publish(
    farm_id: str = Query(default="FARM-001"),
    barn_id: str = Query(default="BARN-001"),
    temp: float = Query(default=28.0),
    humidity: float = Query(default=65.0),
    ammonia: float = Query(default=12.0),
):
    """测试接口：直接发布一条传感器数据到MQTT（用于调试）"""
    import json
    from datetime import datetime

    try:
        import paho.mqtt.publish as publish

        data = {
            "timestamp": datetime.now().isoformat(),
            "farm_id": farm_id,
            "barn_id": barn_id,
            "metrics": {
                "temp_in_c": temp,
                "rh_in_pct": humidity,
                "ammonia_ppm": ammonia,
                "heat_index_proxy": round((temp * 0.8 + humidity * 0.2) / 10, 1)
            }
        }

        topic = f"nongmu/sensors/{farm_id}/{barn_id}/environment"
        publish.single(topic, json.dumps(data), hostname="localhost")

        return {
            "status": "published",
            "topic": topic,
            "data": data
        }
    except Exception as e:
        raise HTTPException(500, f"发布失败: {e}")


# ============================================================
# 场景引擎API
# ============================================================

@router.get("/scene/status")
def scene_status():
    """获取场景引擎状态"""
    return {
        "status": "ok",
        "engine": _scene_engine.get_stats(),
        "scene_alerts_count": len(_scene_alert_buffer),
    }


@router.get("/scene/alerts")
def get_scene_alerts(
    limit: int = Query(default=50, ge=1, le=200),
    scene: Optional[str] = Query(default=None, description="场景类型过滤"),
):
    """获取场景引擎检测到的告警"""
    alerts = list(_scene_alert_buffer)
    if scene:
        alerts = [a for a in alerts if a.get("scene") == scene.upper()]
    return {
        "count": len(alerts[:limit]),
        "data": alerts[:limit],
    }


@router.get("/scene/patterns")
def get_scene_patterns():
    """获取已注册的场景模式"""
    patterns = []
    for p in _scene_engine._patterns:
        patterns.append({
            "name": p.name,
            "description": p.description,
            "severity": p.severity,
            "cooldown_seconds": p.cooldown_seconds,
        })
    return {"patterns": patterns}
