#!/usr/bin/env python3
"""验证 AG2 + DeepSeek 兼容性"""
import asyncio
import os, re, json

# 读取 DeepSeek API 配置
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

print(f"Model: {model}")
print(f"API Key: {api_key[:12]}...")

async def main():
    from autogen.beta import Agent
    from autogen.beta.config import OpenAIConfig

    config = OpenAIConfig(
        model=model,
        api_key=api_key,
        base_url=base_url,
    )

    agent = Agent(
        "nongmu_agent",
        prompt="你是农牧AI助手。用中文回复，简洁。",
        config=config,
    )

    print("\n--- 测试: 简单对话 ---")
    reply = await agent.ask("用一句话介绍你自己")
    print(f"结果: {reply.body}")

    print("\n--- 测试: 数据分析 ---")
    reply2 = await agent.ask("分析以下猪舍数据: 温度28°C, 湿度80%, 氨气15ppm。给出风险评估。")
    print(f"结果: {reply2.body}")

    print("\n✅ AG2 + DeepSeek 兼容性验证通过!")

asyncio.run(main())
