#!/usr/bin/env python3
"""AG2 多Agent 演示"""
import sys, os
sys.path.insert(0, '/Users/sudai/projects/农牧AI系统')

from ag2_port.nongmu_agents import build_agents, extract_scene_fingerprint, detect_scene_drift, list_scenes

# 模式1: 直接工具调用演示 (已完全验证)
print("=" * 60)
print("🐄 农牧AI · AG2 多Agent 场景进化系统")
print("=" * 60)

print("\n📊 Agent 1 (SceneDetector): 场景提取")
fp = extract_scene_fingerprint("pig")
print(f"  畜种: {fp['livestock']}, 季节: {fp['season']}")
print(f"  温度: {fp['temp_avg']}°C, 氨气: {fp['ammonia_avg']}ppm")
print(f"  趋势: {fp['ammonia_trend']}, 风险: {fp['risk_profile']}")

print("\n🔍 Agent 1 (SceneDetector): 漂移检测")
drift = detect_scene_drift("pig")
print(f"  状态: {drift['status']}")

print("\n📚 Agent 1 (SceneDetector): 场景库")
scenes = list_scenes()
for s in scenes['scenes'][:3]:
    print(f"  {s['scene_id'][:30]} → {s['workflow_id']} (⭐{s['score']})")

# 模式2: GroupChat 多Agent协作
print("\n" + "=" * 60)
print("🤖 GroupChat 多Agent协作模式")
print("=" * 60)

user_proxy, manager, *others = build_agents(interactive=False)

result = user_proxy.initiate_chat(
    manager,
    message="分析 pig 数据集的氨气情况，提取场景指纹后给出风险评估。",
    clear_history=True,
    max_turns=4,
)

print("\n✅ AG2 多Agent系统演示完成!")
