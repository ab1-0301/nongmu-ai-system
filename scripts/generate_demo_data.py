#!/usr/bin/env python3
"""生成demo测试数据 — 用于录制视频

生成内容：
1. 正常传感器数据（10轮）
2. 告警传感器数据（5轮）
3. 知识库验证
4. 用户反馈数据
"""

import json
import time
import random
import requests
from datetime import datetime, timedelta

BASE_URL = "http://localhost:8097"

def publish_sensor_data(farm_id, barn_id, metrics):
    """发布传感器数据到MQTT"""
    import paho.mqtt.publish as publish
    
    data = {
        "timestamp": datetime.now().isoformat(),
        "farm_id": farm_id,
        "barn_id": barn_id,
        "metrics": metrics
    }
    
    topic = f"nongmu/sensors/{farm_id}/{barn_id}/environment"
    publish.single(topic, json.dumps(data), hostname="localhost")
    return data

def generate_normal_data():
    """生成正常数据"""
    farms = [
        {"farm_id": "FARM-001", "barns": ["BARN-001", "BARN-002", "BARN-003"]},
        {"farm_id": "FARM-002", "barns": ["BARN-001", "BARN-002"]},
        {"farm_id": "FARM-003", "barns": ["BARN-001", "BARN-002", "BARN-003"]},
    ]
    
    print("=" * 60)
    print("生成正常传感器数据...")
    print("=" * 60)
    
    for round_num in range(1, 11):
        print(f"\n第 {round_num}/10 轮:")
        for farm in farms:
            for barn_id in farm["barns"]:
                metrics = {
                    "temp_in_c": round(random.uniform(18, 28), 1),
                    "rh_in_pct": round(random.uniform(45, 70), 1),
                    "ammonia_ppm": round(random.uniform(5, 12), 1),
                    "heat_index_proxy": round(random.uniform(2, 4), 1)
                }
                publish_sensor_data(farm["farm_id"], barn_id, metrics)
                print(f"  {farm['farm_id']}/{barn_id}: 温度={metrics['temp_in_c']}°C, 湿度={metrics['rh_in_pct']}%, 氨气={metrics['ammonia_ppm']}ppm")
        time.sleep(1)
    
    print("\n✓ 正常数据生成完成")

def generate_alert_data():
    """生成告警数据"""
    farms = [
        {"farm_id": "FARM-001", "barns": ["BARN-001", "BARN-002", "BARN-003"]},
        {"farm_id": "FARM-002", "barns": ["BARN-001", "BARN-002"]},
        {"farm_id": "FARM-003", "barns": ["BARN-001", "BARN-002", "BARN-003"]},
    ]
    
    print("\n" + "=" * 60)
    print("生成告警传感器数据...")
    print("=" * 60)
    
    for round_num in range(1, 6):
        print(f"\n第 {round_num}/5 轮:")
        for farm in farms:
            for barn_id in farm["barns"]:
                metrics = {
                    "temp_in_c": round(random.uniform(35, 42), 1),
                    "rh_in_pct": round(random.uniform(80, 95), 1),
                    "ammonia_ppm": round(random.uniform(20, 35), 1),
                    "heat_index_proxy": round(random.uniform(5, 7), 1)
                }
                publish_sensor_data(farm["farm_id"], barn_id, metrics)
                print(f"  {farm['farm_id']}/{barn_id}: 温度={metrics['temp_in_c']}°C, 湿度={metrics['rh_in_pct']}%, 氨气={metrics['ammonia_ppm']}ppm")
        time.sleep(1)
    
    print("\n✓ 告警数据生成完成")

def run_validation():
    """运行知识库验证"""
    print("\n" + "=" * 60)
    print("运行知识库验证...")
    print("=" * 60)
    
    try:
        response = requests.post(f"{BASE_URL}/api/validation/run")
        if response.status_code == 200:
            result = response.json()
            print(f"\n验证结果:")
            print(f"  整体准确率: {result.get('overall_accuracy', 0)}%")
            print(f"  总样本数: {result.get('total_samples', 0)}")
            
            for metric, data in result.get('metrics', {}).items():
                if 'error' not in data:
                    print(f"\n  {metric}:")
                    print(f"    准确率: {data.get('accuracy_rate', 0)}%")
                    print(f"    阈值: {data.get('threshold', 0)}")
                    print(f"    样本数: {data.get('total_samples', 0)}")
        else:
            print(f"验证失败: {response.status_code}")
    except Exception as e:
        print(f"验证异常: {e}")

def generate_feedback():
    """生成用户反馈"""
    print("\n" + "=" * 60)
    print("生成用户反馈数据...")
    print("=" * 60)
    
    feedbacks = [
        {"user_id": "farmer_001", "feedback_type": "suggestion_rating", "rating": 5, "comment": "系统运行稳定，告警及时"},
        {"user_id": "farmer_002", "feedback_type": "suggestion_rating", "rating": 4, "comment": "界面友好，操作简单"},
        {"user_id": "farmer_003", "feedback_type": "suggestion_rating", "rating": 5, "comment": "帮助我们及时发现氨气超标"},
        {"user_id": "operator_001", "feedback_type": "system_feedback", "rating": 4, "comment": "建议增加移动端推送"},
        {"user_id": "operator_002", "feedback_type": "system_feedback", "rating": 5, "comment": "场景分析准确，节省时间"},
        {"user_id": "admin_001", "feedback_type": "improvement", "rating": 4, "improvement_suggestion": "建议增加历史数据导出功能"},
        {"user_id": "admin_002", "feedback_type": "improvement", "rating": 5, "improvement_suggestion": "建议支持自定义告警阈值"},
    ]
    
    for i, feedback in enumerate(feedbacks, 1):
        try:
            params = {
                "user_id": feedback["user_id"],
                "feedback_type": feedback["feedback_type"],
                "rating": feedback["rating"],
            }
            if "comment" in feedback:
                params["comment"] = feedback["comment"]
            if "improvement_suggestion" in feedback:
                params["improvement_suggestion"] = feedback["improvement_suggestion"]
            
            response = requests.post(f"{BASE_URL}/api/validation/feedback", params=params)
            if response.status_code == 200:
                print(f"  {i}. {feedback['user_id']}: {feedback['rating']}星 - {feedback.get('comment', feedback.get('improvement_suggestion', ''))}")
            else:
                print(f"  {i}. 提交失败: {response.status_code}")
        except Exception as e:
            print(f"  {i}. 异常: {e}")
    
    print("\n✓ 用户反馈生成完成")

def generate_knowledge_data():
    """生成知识库数据"""
    print("\n" + "=" * 60)
    print("生成知识库数据...")
    print("=" * 60)
    
    # 运行聚类
    try:
        response = requests.post(f"{BASE_URL}/api/knowledge/clusters/run?n_clusters=3")
        if response.status_code == 200:
            result = response.json()
            print(f"  聚类完成: {result.get('clusters', 0)} 个聚类")
        else:
            print(f"  聚类失败: {response.status_code}")
    except Exception as e:
        print(f"  聚类异常: {e}")
    
    # 生成规则
    try:
        response = requests.post(f"{BASE_URL}/api/knowledge/rules/generate")
        if response.status_code == 200:
            result = response.json()
            print(f"  规则生成: {result.get('generated', 0)} 条规则")
        else:
            print(f"  规则生成失败: {response.status_code}")
    except Exception as e:
        print(f"  规则生成异常: {e}")

def main():
    print("=" * 60)
    print("农牧AI系统 — Demo测试数据生成器")
    print("=" * 60)
    print(f"目标服务器: {BASE_URL}")
    print(f"开始时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    # 检查服务器是否可用
    try:
        response = requests.get(f"{BASE_URL}/api/health")
        if response.status_code != 200:
            print("错误: 服务器不可用，请先启动后端服务")
            return
        print("✓ 服务器连接正常")
    except Exception as e:
        print(f"错误: 无法连接服务器 - {e}")
        return
    
    # 生成各类数据
    generate_normal_data()
    time.sleep(2)
    
    generate_alert_data()
    time.sleep(2)
    
    run_validation()
    time.sleep(1)
    
    generate_knowledge_data()
    time.sleep(1)
    
    generate_feedback()
    
    print("\n" + "=" * 60)
    print("所有测试数据生成完成！")
    print("=" * 60)
    print(f"完成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("\n现在可以录制demo视频了！")

if __name__ == "__main__":
    main()
