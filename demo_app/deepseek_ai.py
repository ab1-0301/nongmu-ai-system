#!/usr/bin/env python3
"""农牧AI — DeepSeek API 集成模块

替换天璇2.0 MaaS，用 DeepSeek 做 AI 分析。
从 ~/.hermes/config.yaml 自动读取 API Key。
"""

import json
import os
import re
import urllib.request
import urllib.error
from typing import Any, Optional

# ── 读取配置 ──
def _load_deepseek_config() -> dict:
    """从 Hermes 配置读取 API 信息"""
    config_path = os.path.expanduser("~/.hermes/config.yaml")
    api_key = os.environ.get("DEEPSEEK_API_KEY", "")
    base_url = "https://api.deepseek.com"
    model = "deepseek-chat"

    if os.path.exists(config_path):
        with open(config_path, encoding="utf-8") as f:
            content = f.read()

        # 优先找 custom_providers 中 base_url 是 api.deepseek.com 的
        m = re.search(r'base_url:\s*https://api\.deepseek\.com\s*\n\s*api_key:\s*(\S+)', content)
        if m:
            api_key = m.group(1)
            base_url = "https://api.deepseek.com"
            # 找 model
            mm = re.search(r'base_url:\s*https://api\.deepseek\.com[\s\S]*?model:\s*(\S+)', content)
            if mm:
                model = mm.group(1)

    return {"api_key": api_key, "base_url": base_url, "model": model}


_config = None

def get_config():
    global _config
    if _config is None:
        _config = _load_deepseek_config()
    return _config


def chat(prompt: str, system: str = "", temperature: float = 0.3, max_tokens: int = 500) -> str:
    """调用 DeepSeek Chat API"""
    cfg = get_config()
    if not cfg["api_key"]:
        return "[错误: 未找到 API Key]"

    url = f"{cfg['base_url']}/chat/completions"
    model = cfg.get("model", "deepseek-chat")
    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})

    body = json.dumps({
        "model": model,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }).encode()

    req = urllib.request.Request(url, data=body,
        headers={"Authorization": f"Bearer {cfg['api_key']}", "Content-Type": "application/json"})

    try:
        resp = urllib.request.urlopen(req, timeout=30)
        data = json.loads(resp.read())
        return data["choices"][0]["message"]["content"]
    except urllib.error.HTTPError as e:
        return f"[API错误 {e.code}: {e.reason}]"
    except Exception as e:
        return f"[调用失败: {e}]"


# ── 养殖场景专用 Prompt ──

def analyze_ammonia(values: list[float], thresholds: dict) -> dict:
    """氨气异常分析"""
    recent = values[-14:] if len(values) >= 14 else values
    avg = sum(recent) / len(recent)
    max_v = max(recent)
    min_v = min(recent)
    over = sum(1 for v in recent if v >= thresholds.get("medium", 12))

    system = "你是农牧养殖AI助手，精通猪舍环境管理。用简洁中文回复，给出可执行建议。"
    prompt = f"""分析以下猪舍氨气数据（最近14天）：
- 平均值: {avg:.1f} ppm
- 最大值: {max_v:.1f} ppm
- 最小值: {min_v:.1f} ppm
- 超标天数: {over}/14 天（阈值≥{thresholds.get('medium',12)}ppm）
- 阈值: MEDIUM={thresholds.get('medium',12)}ppm, HIGH={thresholds.get('high',14)}ppm

请给出：
1. 氨气浓度评估（正常/偏高/严重）
2. 可能原因（2-3条）
3. 处置建议（2-3条，可操作）"""

    response = chat(prompt, system, temperature=0.2, max_tokens=300)
    return {
        "method": "deepseek",
        "avg": round(avg, 1),
        "max": round(max_v, 1),
        "over_days": over,
        "advice": response.strip(),
    }


def analyze_heat_stress(values: list[float], thresholds: dict) -> dict:
    """热应激分析"""
    recent = values[-14:] if len(values) >= 14 else values
    avg = sum(recent) / len(recent)
    max_v = max(recent)
    over = sum(1 for v in recent if v >= thresholds.get("medium", 8.5))

    system = "你是农牧养殖AI助手，精通猪舍热应激管理。用简洁中文回复。"
    prompt = f"""分析以下热应激指数数据（最近14天）：
- 平均值: {avg:.1f}
- 最大值: {max_v:.1f}
- 超标天数: {over}/14 天（阈值≥{thresholds.get('medium',8.5)}）

请给出：
1. 热应激风险评估（正常/注意/危险）
2. 降温措施建议（2-3条）
3. 饲喂调整建议（1-2条）"""

    response = chat(prompt, system, temperature=0.2, max_tokens=250)
    return {
        "method": "deepseek",
        "avg": round(avg, 1),
        "max": round(max_v, 1),
        "over_days": over,
        "advice": response.strip(),
    }


# ── Demo ──
if __name__ == "__main__":
    print("=== DeepSeek 连接测试 ===")
    cfg = get_config()
    print(f"Base URL: {cfg['base_url']}")
    print(f"API Key: {cfg['api_key'][:10]}...")

    resp = chat("请用一句话介绍你自己", max_tokens=50)
    print(f"\n响应: {resp}")

    print("\n=== 氨气分析测试 ===")
    test_values = [9.5, 10.2, 11.8, 13.5, 15.2, 14.1, 12.3, 11.0, 10.5, 9.8, 8.9, 12.1, 14.8, 16.2]
    result = analyze_ammonia(test_values, {"medium": 12, "high": 14})
    print(json.dumps(result, ensure_ascii=False, indent=2))
