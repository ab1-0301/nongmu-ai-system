#!/usr/bin/env python3
"""传感器数据模拟器 — 通过MQTT推送模拟的养殖场传感器数据

用法：
    python sensor_simulator.py                    # 默认配置运行
    python sensor_simulator.py --interval 10      # 每10秒推送一次
    python sensor_simulator.py --farms 3          # 模拟3个养殖场
    python sensor_simulator.py --scenario summer  # 夏季高温场景
    python sensor_simulator.py --alert-test       # 触发告警测试

依赖：
    pip install paho-mqtt
"""

import json
import time
import random
import argparse
from datetime import datetime
from typing import Optional

try:
    import paho.mqtt.client as mqtt
    import paho.mqtt.publish as publish
except ImportError:
    print("请先安装 paho-mqtt: pip install paho-mqtt")
    exit(1)


# ============================================================
# 养殖场配置
# ============================================================
DEFAULT_FARMS = [
    {
        "farm_id": "FARM-001",
        "name": "阳光养殖场",
        "barns": ["BARN-001", "BARN-002", "BARN-003"],
        "animal_type": "生猪",
    },
    {
        "farm_id": "FARM-002",
        "name": "绿源养殖场",
        "barns": ["BARN-001", "BARN-002"],
        "animal_type": "家禽",
    },
    {
        "farm_id": "FARM-003",
        "name": "丰收养殖场",
        "barns": ["BARN-001", "BARN-002", "BARN-003"],
        "animal_type": "生猪",
    },
]


# ============================================================
# 场景参数
# ============================================================
SCENARIOS = {
    "normal": {
        "name": "正常",
        "temp_range": (18, 28),
        "humidity_range": (45, 70),
        "ammonia_range": (5, 12),
        "description": "温湿度正常，氨气在安全范围",
    },
    "summer": {
        "name": "夏季高温",
        "temp_range": (30, 40),
        "humidity_range": (60, 90),
        "ammonia_range": (10, 20),
        "description": "高温高湿，氨气偏高",
    },
    "winter": {
        "name": "冬季低温",
        "temp_range": (0, 10),
        "humidity_range": (30, 55),
        "ammonia_range": (3, 8),
        "description": "低温干燥，氨气较低",
    },
    "alert": {
        "name": "告警测试",
        "temp_range": (36, 42),
        "humidity_range": (80, 95),
        "ammonia_range": (20, 35),
        "description": "触发高温和氨气告警",
    },
    "gradual": {
        "name": "渐变异常",
        "temp_range": (25, 38),
        "humidity_range": (55, 85),
        "ammonia_range": (8, 25),
        "description": "参数逐渐恶化，测试趋势预警",
    },
}


# ============================================================
# 数据生成器
# ============================================================
class SensorSimulator:
    def __init__(self, farms: list, scenario: str = "normal", interval: int = 5):
        self.farms = farms
        self.scenario = SCENARIOS.get(scenario, SCENARIOS["normal"])
        self.interval = interval
        self.tick = 0
        self._gradual_offset = 0  # 用于渐变场景

    def _generate_metrics(self, animal_type: str) -> dict:
        """生成一组传感器指标"""
        s = self.scenario

        # 渐变场景：参数随时间逐渐恶化
        if s["name"] == "渐变异常":
            self._gradual_offset = min(self._gradual_offset + 0.5, 15)
        else:
            self._gradual_offset = 0

        temp = round(random.uniform(*s["temp_range"]) + self._gradual_offset * 0.3, 1)
        humidity = round(random.uniform(*s["humidity_range"]) + self._gradual_offset * 0.2, 1)
        ammonia = round(random.uniform(*s["ammonia_range"]) + self._gradual_offset * 0.5, 1)

        # 限制在合理范围
        humidity = min(humidity, 100)
        temp = max(temp, -10)

        # 计算热应激指数
        heat_index = round((temp * 0.6 + humidity * 0.3 + ammonia * 0.1) / 10, 1)

        return {
            "temp_in_c": temp,
            "rh_in_pct": humidity,
            "ammonia_ppm": ammonia,
            "heat_index_proxy": heat_index,
        }

    def generate_reading(self, farm: dict, barn_id: str) -> dict:
        """生成一条传感器读数"""
        return {
            "timestamp": datetime.now().isoformat(),
            "farm_id": farm["farm_id"],
            "barn_id": barn_id,
            "metrics": self._generate_metrics(farm["animal_type"]),
        }

    def generate_all(self) -> list[dict]:
        """为所有养殖场和圈舍生成数据"""
        readings = []
        for farm in self.farms:
            for barn_id in farm["barns"]:
                readings.append(self.generate_reading(farm, barn_id))
        self.tick += 1
        return readings


# ============================================================
# MQTT发布器
# ============================================================
class MQTTPublisher:
    def __init__(self, broker_host: str = "localhost", broker_port: int = 1883):
        self.broker_host = broker_host
        self.broker_port = broker_port
        self.client: Optional[mqtt.Client] = None

    def connect(self):
        """连接MQTT Broker"""
        try:
            self.client = mqtt.Client(
            client_id="sensor-simulator",
            protocol=mqtt.MQTTv311,
            callback_api_version=mqtt.CallbackAPIVersion.VERSION1
        )
            self.client.connect(self.broker_host, self.broker_port, 60)
            self.client.loop_start()
            print(f"✓ 已连接 MQTT Broker: {self.broker_host}:{self.broker_port}")
            return True
        except Exception as e:
            print(f"✗ 连接失败: {e}")
            return False

    def publish(self, topic: str, data: dict):
        """发布消息"""
        if self.client:
            payload = json.dumps(data, ensure_ascii=False)
            self.client.publish(topic, payload, qos=1)

    def disconnect(self):
        """断开连接"""
        if self.client:
            self.client.loop_stop()
            self.client.disconnect()


# ============================================================
# 主运行逻辑
# ============================================================
def run_simulator(
    broker_host: str = "localhost",
    broker_port: int = 1883,
    interval: int = 5,
    scenario: str = "normal",
    num_farms: int = 3,
    max_ticks: Optional[int] = None,
):
    """运行模拟器"""

    # 选择养殖场
    farms = DEFAULT_FARMS[:num_farms]
    total_sensors = sum(len(f["barns"]) for f in farms)

    # 创建模拟器和发布器
    simulator = SensorSimulator(farms, scenario, interval)
    publisher = MQTTPublisher(broker_host, broker_port)

    # 打印配置信息
    print("=" * 60)
    print("农牧AI系统 — 传感器数据模拟器")
    print("=" * 60)
    print(f"MQTT Broker:  {broker_host}:{broker_port}")
    print(f"推送间隔:     {interval} 秒")
    print(f"运行场景:     {simulator.scenario['name']} — {simulator.scenario['description']}")
    print(f"养殖场数量:   {len(farms)}")
    print(f"传感器总数:   {total_sensors}")
    print(f"最大轮次:     {max_ticks or '无限'}")
    print("=" * 60)

    for farm in farms:
        print(f"  • {farm['farm_id']} ({farm['name']}) — {len(farm['barns'])} 圈舍")
    print()

    # 连接MQTT
    if not publisher.connect():
        print("无法连接MQTT Broker，请确认Mosquitto已启动：")
        print("  brew services start mosquitto")
        return

    # 主循环
    tick = 0
    try:
        while max_ticks is None or tick < max_ticks:
            readings = simulator.generate_all()

            for reading in readings:
                topic = f"nongmu/sensors/{reading['farm_id']}/{reading['barn_id']}/environment"
                publisher.publish(topic, reading)

            tick += 1
            now = datetime.now().strftime("%H:%M:%S")
            print(f"[{now}] 第 {tick} 轮 — 发送 {len(readings)} 条数据")

            # 打印样本数据
            if readings:
                sample = readings[0]["metrics"]
                print(f"  样本: 温度={sample['temp_in_c']}°C  "
                      f"湿度={sample['rh_in_pct']}%  "
                      f"氨气={sample['ammonia_ppm']}ppm  "
                      f"热应激={sample['heat_index_proxy']}")

            time.sleep(interval)

    except KeyboardInterrupt:
        print("\n\n模拟器已停止")
    finally:
        publisher.disconnect()


# ============================================================
# 命令行入口
# ============================================================
def main():
    parser = argparse.ArgumentParser(
        description="农牧AI系统传感器数据模拟器",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
场景说明：
  normal    正常运行（默认）
  summer    夏季高温高湿
  winter    冬季低温干燥
  alert     触发告警测试
  gradual   渐变异常（参数逐渐恶化）

示例：
  python sensor_simulator.py --scenario summer --interval 10
  python sensor_simulator.py --scenario alert --max-ticks 5
  python sensor_simulator.py --farms 1 --interval 3
        """
    )
    parser.add_argument("--broker", default="localhost", help="MQTT Broker地址 (默认: localhost)")
    parser.add_argument("--port", type=int, default=1883, help="MQTT Broker端口 (默认: 1883)")
    parser.add_argument("--interval", type=int, default=5, help="推送间隔秒数 (默认: 5)")
    parser.add_argument("--scenario", choices=SCENARIOS.keys(), default="normal",
                        help="运行场景 (默认: normal)")
    parser.add_argument("--farms", type=int, default=3, help="养殖场数量 (默认: 3, 最多: 3)")
    parser.add_argument("--max-ticks", type=int, default=None, help="最大运行轮次 (默认: 无限)")

    args = parser.parse_args()

    run_simulator(
        broker_host=args.broker,
        broker_port=args.port,
        interval=args.interval,
        scenario=args.scenario,
        num_farms=min(args.farms, 3),
        max_ticks=args.max_ticks,
    )


if __name__ == "__main__":
    main()
