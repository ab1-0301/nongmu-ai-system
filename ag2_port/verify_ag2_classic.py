#!/usr/bin/env python3
"""验证 AG2 (classic) + DeepSeek 兼容性"""
import os, re

# 读取 DeepSeek 配置
config_path = os.path.expanduser("~/.hermes/config.yaml")
api_key = os.environ.get("DEEPSEEK_API_KEY", "")
model = "deepseek-chat"
base_url = "https://api.deepseek.com"
if os.path.exists(config_path):
    with open(config_path) as f:
        content = f.read()
    m = re.search(r'base_url:\s*https://api\.deepseek\.com\s*\n\s*api_key:\s*(\S+)', content)
    if m:
        api_key = m.group(1)
    mm = re.search(r'base_url:\s*https://api\.deepseek\.com[\s\S]*?model:\s*(\S+)', content)
    if mm:
        model = mm.group(1)

from autogen import ConversableAgent, LLMConfig

config = LLMConfig(
    model=model,
    api_key=api_key,
    base_url=base_url,
)

print(f"Model: {model}")

# 创建 Agent
agent = ConversableAgent(
    name="nongmu_agent",
    system_message="你是农牧AI助手。用中文回复，简洁。",
    llm_config={"config_list": [{"model": model, "api_key": api_key, "base_url": base_url}]},
    human_input_mode="NEVER",
)

# 测试对话
reply = agent.generate_reply(messages=[{"role": "user", "content": "用一句话介绍你自己"}])
print(f"\n简单对话: {reply if isinstance(reply, str) else reply.get('content', str(reply))[:200]}")

reply2 = agent.generate_reply(messages=[{"role": "user", "content": "猪舍氨气15ppm，温度28°C，湿度80%。给出风险评估（一句话）"}])
print(f"\n农牧分析: {reply2 if isinstance(reply2, str) else reply2.get('content', str(reply2))[:200]}")

print("\n✅ AG2 + DeepSeek 兼容性验证通过!")
