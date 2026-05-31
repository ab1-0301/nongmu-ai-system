#!/usr/bin/env python3
"""Meta-Agent 演示脚本"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'demo_app'))
from agents.meta_agent import MetaAgent

ma = MetaAgent()

# Step 1: 场景提取
print("=" * 60)
print("Step 1: 场景提取")
print("=" * 60)
fp = ma._tool_registry.execute('extract_scene', {'dataset': 'pig'})
if 'error' in fp:
    print(f"ERROR: {fp['error']}")
    exit(1)
print(f"畜种: {fp['livestock']}")
print(f"季节: {fp['season']}")
print(f"温度: {fp['temp_avg']}°C")
print(f"氨气: {fp['ammonia_avg']}ppm, 趋势: {fp['ammonia_trend']}")
print(f"风险等级: {fp['risk_profile']}")

# Step 2: 场景匹配
print()
print("=" * 60)
print("Step 2: 场景匹配")
print("=" * 60)
match = ma._tool_registry.execute('match_scene', {'dataset': 'pig'})
print(f"状态: {match['status']}, 方法: {match['method']}")

# Step 3: DeepSeek 生成工作流
print()
print("=" * 60)
print("Step 3: DeepSeek 生成工作流...")
print("=" * 60)
gen = ma._tool_registry.execute('generate_workflow', {
    'dataset': 'pig',
    'alert_type': 'ammonia',
})
if 'error' in gen:
    print(f"生成失败: {gen['error']}")
    if 'raw' in gen:
        print(f"Raw响应 ({gen.get('raw_len', '?')}字):")
        print(gen['raw'][:600])
    exit(1)

print(f"✅ 工作流已生成!")
print(f"ID: {gen['workflow_id']}")
print(f"文件: {gen['file']}")

# Step 4: 查看生成的模板
tpl_path = os.path.join('workflow_templates', gen['file'])
if os.path.exists(tpl_path):
    with open(tpl_path) as f:
        tpl = json.load(f)
    print(f"\n📝 模板详情:")
    print(f"名称: {tpl.get('name')}")
    print(f"描述: {tpl.get('description', '')[:100]}")
    print(f"节点数: {len(tpl.get('nodes', []))}, 边数: {len(tpl.get('edges', []))}")
    for node in tpl.get('nodes', []):
        print(f"  [{node['type']:12s}] {node.get('label', node['id'])}")

# Step 5: 评估
print()
print("=" * 60)
print("Step 4: 运行评估")
print("=" * 60)
eval_result = ma._tool_registry.execute('evaluate_workflow', {
    'workflow_id': gen['workflow_id'],
    'dataset': 'pig',
})
print(f"得分: {eval_result['score']}, 评级: {eval_result['grade']}")
print(f"任务数: {eval_result['total_tasks']}, 闭环率: {eval_result['close_rate']}%")

# Step 6: 场景库
print()
print("=" * 60)
print("Step 5: 场景库")
print("=" * 60)
scenes = ma._tool_registry.execute('list_scenes', {})
for s in scenes.get('scenes', []):
    print(f"  {s['scene_id'][:30]:30s} → {s['workflow_id']:30s} (评分:{s['score']})")

print()
print("=" * 60)
print("🎉 进化循环完成!")
print("=" * 60)
