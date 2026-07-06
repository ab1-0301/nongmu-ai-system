"""流式场景匹配引擎 — 实时检测异常模式

场景类型：
  RISING_TEMP      — 温度持续上升
  AMMONIA_BUILDUP  — 氨气累积
  HUMIDITY_SPIKE   — 湿度骤升
  HEAT_STRESS      — 热应激综合
  RAPID_CHANGE     — 参数剧烈波动

匹配方式：滑动窗口 + 趋势分析
"""

import time
from collections import deque, defaultdict
from datetime import datetime, timedelta
from typing import Optional, Callable
from dataclasses import dataclass, field


@dataclass
class ScenePattern:
    """场景模式定义"""
    name: str
    description: str
    check_fn: Callable  # 检查函数
    severity: str = "MEDIUM"  # 默认严重级别
    cooldown_seconds: int = 300  # 告警冷却时间（避免重复告警）


class StreamingSceneEngine:
    """流式场景匹配引擎"""

    def __init__(self, window_size: int = 20):
        """
        Args:
            window_size: 滑动窗口大小（保存最近N条数据）
        """
        self.window_size = window_size
        # 按farm_id+barn_id分组存储历史数据
        self._buffers: dict[str, deque] = defaultdict(
            lambda: deque(maxlen=window_size)
        )
        # 告警冷却记录
        self._cooldowns: dict[str, float] = {}
        # 场景模式注册表
        self._patterns: list[ScenePattern] = []
        # 告警回调
        self._alert_callbacks: list[Callable] = []

        # 注册默认场景模式
        self._register_default_patterns()

    def _register_default_patterns(self):
        """注册默认场景模式"""
        self._patterns = [
            ScenePattern(
                name="RISING_TEMP",
                description="温度持续上升（连续5次上升，累计升幅>5°C）",
                check_fn=self._check_rising_temp,
                severity="HIGH",
                cooldown_seconds=600,
            ),
            ScenePattern(
                name="AMMONIA_BUILDUP",
                description="氨气累积（连续3次上升，超过警戒值）",
                check_fn=self._check_ammonia_buildup,
                severity="CRITICAL",
                cooldown_seconds=300,
            ),
            ScenePattern(
                name="HUMIDITY_SPIKE",
                description="湿度骤升（短时间内上升>20%）",
                check_fn=self._check_humidity_spike,
                severity="MEDIUM",
                cooldown_seconds=300,
            ),
            ScenePattern(
                name="HEAT_STRESS",
                description="热应激综合（温度>32°C 且 湿度>70%）",
                check_fn=self._check_heat_stress,
                severity="HIGH",
                cooldown_seconds=600,
            ),
            ScenePattern(
                name="RAPID_CHANGE",
                description="参数剧烈波动（温度10分钟内变化>8°C）",
                check_fn=self._check_rapid_change,
                severity="MEDIUM",
                cooldown_seconds=300,
            ),
        ]

    def subscribe_alerts(self, callback: Callable):
        """订阅场景告警"""
        self._alert_callbacks.append(callback)

    def _emit_alert(self, alert: dict):
        """触发告警"""
        key = f"{alert['scene']}:{alert['farm_id']}:{alert['barn_id']}"
        now = time.time()

        # 检查冷却
        if key in self._cooldowns:
            if now - self._cooldowns[key] < alert.get("cooldown", 300):
                return  # 还在冷却期

        self._cooldowns[key] = now

        # 通知回调
        for callback in self._alert_callbacks:
            try:
                callback(alert)
            except Exception as e:
                print(f"场景告警回调失败: {e}")

    def process(self, data: dict):
        """
        处理一条传感器数据

        Args:
            data: 传感器数据，格式：
                {
                    "timestamp": "...",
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
        farm_id = data.get("farm_id", "unknown")
        barn_id = data.get("barn_id", "unknown")
        metrics = data.get("metrics", {})
        timestamp = data.get("timestamp")

        if not metrics:
            return

        # 添加到缓冲区
        key = f"{farm_id}:{barn_id}"
        self._buffers[key].append({
            "timestamp": timestamp,
            "metrics": metrics,
        })

        # 检查所有场景模式
        for pattern in self._patterns:
            try:
                result = pattern.check_fn(self._buffers[key], metrics)
                if result:
                    alert = {
                        "scene": pattern.name,
                        "description": pattern.description,
                        "severity": pattern.severity,
                        "farm_id": farm_id,
                        "barn_id": barn_id,
                        "timestamp": timestamp,
                        "details": result,
                        "cooldown": pattern.cooldown_seconds,
                        "detected_at": datetime.now().isoformat(),
                    }
                    self._emit_alert(alert)
            except Exception as e:
                print(f"场景检查失败 [{pattern.name}]: {e}")

    def get_stats(self) -> dict:
        """获取引擎统计"""
        return {
            "buffer_count": len(self._buffers),
            "total_readings": sum(len(b) for b in self._buffers.values()),
            "patterns_registered": len(self._patterns),
            "active_cooldowns": len(self._cooldowns),
        }

    # ============================================================
    # 场景检测函数
    # ============================================================

    def _check_rising_temp(self, buffer: deque, current: dict) -> Optional[dict]:
        """检测温度持续上升"""
        if len(buffer) < 5:
            return None

        recent = list(buffer)[-5:]
        temps = [r["metrics"].get("temp_in_c", 0) for r in recent]

        # 检查是否连续上升
        rising = all(temps[i] < temps[i+1] for i in range(len(temps)-1))
        total_rise = temps[-1] - temps[0]

        if rising and total_rise > 5:
            return {
                "pattern": "连续5次上升",
                "start_temp": temps[0],
                "current_temp": temps[-1],
                "total_rise": round(total_rise, 1),
            }
        return None

    def _check_ammonia_buildup(self, buffer: deque, current: dict) -> Optional[dict]:
        """检测氨气累积"""
        if len(buffer) < 3:
            return None

        recent = list(buffer)[-3:]
        nh3 = [r["metrics"].get("ammonia_ppm", 0) for r in recent]
        current_nh3 = current.get("ammonia_ppm", 0)

        # 连续上升且超过15ppm
        rising = all(nh3[i] < nh3[i+1] for i in range(len(nh3)-1))

        if rising and current_nh3 > 15:
            return {
                "pattern": "氨气连续上升",
                "start_nh3": nh3[0],
                "current_nh3": current_nh3,
                "threshold": 15,
            }
        return None

    def _check_humidity_spike(self, buffer: deque, current: dict) -> Optional[dict]:
        """检测湿度骤升"""
        if len(buffer) < 3:
            return None

        recent = list(buffer)[-3:]
        rhs = [r["metrics"].get("rh_in_pct", 0) for r in recent]
        current_rh = current.get("rh_in_pct", 0)

        # 短时间内上升>20%
        spike = current_rh - rhs[0] > 20

        if spike:
            return {
                "pattern": "湿度骤升",
                "start_rh": rhs[0],
                "current_rh": current_rh,
                "spike": round(current_rh - rhs[0], 1),
            }
        return None

    def _check_heat_stress(self, buffer: deque, current: dict) -> Optional[dict]:
        """检测热应激综合"""
        temp = current.get("temp_in_c", 0)
        rh = current.get("rh_in_pct", 0)

        if temp > 32 and rh > 70:
            return {
                "pattern": "热应激条件",
                "temp": temp,
                "humidity": rh,
                "temp_threshold": 32,
                "humidity_threshold": 70,
            }
        return None

    def _check_rapid_change(self, buffer: deque, current: dict) -> Optional[dict]:
        """检测参数剧烈波动"""
        if len(buffer) < 5:
            return None

        recent = list(buffer)[-5:]
        temps = [r["metrics"].get("temp_in_c", 0) for r in recent]
        current_temp = current.get("temp_in_c", 0)

        # 10分钟内变化>8°C
        max_change = max(abs(current_temp - t) for t in temps)

        if max_change > 8:
            return {
                "pattern": "温度剧烈波动",
                "max_change": round(max_change, 1),
                "threshold": 8,
            }
        return None


# ============================================================
# 全局单例
# ============================================================
_engine: Optional[StreamingSceneEngine] = None


def get_engine() -> StreamingSceneEngine:
    """获取全局场景引擎实例"""
    global _engine
    if _engine is None:
        _engine = StreamingSceneEngine()
    return _engine


def process_sensor_data(data: dict):
    """处理传感器数据（便捷函数）"""
    engine = get_engine()
    engine.process(data)
