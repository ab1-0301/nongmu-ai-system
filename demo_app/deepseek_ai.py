#!/usr/bin/env python3
"""农牧AI — DeepSeek API 集成模块（V2：可解释化改造）

V2 改造内容：
  1. Prompt 模板外置为 YAML（prompts/ 目录）
  2. 每次 AI 调用记录完整日志（ai_call_log 表）
  3. AI 输出质量自动校验（required_sections / min_length / forbidden_patterns）
  4. 支持 Prompt 版本管理
"""

import json
import os
import re
import sqlite3
import time
import urllib.request
import urllib.error
from datetime import datetime
from typing import Any, Optional

# ── 项目根目录 ──
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROMPTS_DIR = os.path.join(PROJECT_ROOT, "prompts")
DB_PATH = os.path.join(PROJECT_ROOT, "data", "agri_ai.db")

# ══════════════════════════════════════════════════════════
# 一、API 配置
# ══════════════════════════════════════════════════════════

_config: Optional[dict] = None


def _load_deepseek_config() -> dict:
    """从 Hermes 配置读取 API 信息"""
    config_path = os.path.expanduser("~/.hermes/config.yaml")
    api_key = os.environ.get("DEEPSEEK_API_KEY", "")
    base_url = "https://api.deepseek.com"
    model = "deepseek-chat"

    if os.path.exists(config_path):
        with open(config_path, encoding="utf-8") as f:
            content = f.read()
        m = re.search(r'base_url:\s*https://api\.deepseek\.com\s*\n\s*api_key:\s*(\S+)', content)
        if m:
            api_key = m.group(1)
            mm = re.search(r'base_url:\s*https://api\.deepseek\.com[\s\S]*?model:\s*(\S+)', content)
            if mm:
                model = mm.group(1)

    return {"api_key": api_key, "base_url": base_url, "model": model}


def get_config() -> dict:
    global _config
    if _config is None:
        _config = _load_deepseek_config()
    return _config


# ══════════════════════════════════════════════════════════
# 二、Prompt 模板管理
# ══════════════════════════════════════════════════════════

_template_cache: dict[str, dict] = {}


def load_prompt(prompt_id: str) -> dict:
    """加载 YAML Prompt 模板（带缓存）"""
    if prompt_id in _template_cache:
        return _template_cache[prompt_id]

    path = os.path.join(PROMPTS_DIR, f"{prompt_id}.yaml")
    if not os.path.exists(path):
        raise FileNotFoundError(f"Prompt 模板不存在: {path}")

    # 简易 YAML 解析（避免引入 pyyaml 依赖）
    template = _parse_yaml(path)
    _template_cache[prompt_id] = template
    return template


def _parse_yaml(path: str) -> dict:
    """简易 YAML 解析器（支持本项目的模板格式）"""
    result = {}
    with open(path, encoding="utf-8") as f:
        content = f.read()

    for line in content.split("\n"):
        line = line.rstrip()
        if not line or line.startswith("#"):
            continue

        # 顶级 key: value
        m = re.match(r'^(\w[\w_]*):\s*"?(.+?)"?\s*$', line)
        if m:
            result[m.group(1)] = m.group(2)
            continue

        # 数字
        m = re.match(r'^(\w[\w_]*):\s*([\d.]+)\s*$', line)
        if m:
            val = m.group(2)
            result[m.group(1)] = float(val) if "." in val else int(val)
            continue

    # 多行字段（system / user_template / output_schema）
    for field in ["system", "user_template"]:
        m = re.search(rf'{field}:\s*\|?\s*\n((?:\s+.*\n?)+)', content)
        if m:
            lines = m.group(1).split("\n")
            result[field] = "\n".join(l.strip() for l in lines if l.strip())

    # output_schema 解析
    schema = {}
    in_schema = False
    for line in content.split("\n"):
        if line.strip().startswith("output_schema:"):
            in_schema = True
            continue
        if in_schema:
            if line and not line.startswith(" ") and not line.startswith("\t"):
                in_schema = False
                continue
            stripped = line.strip()
            if stripped.startswith("required_sections:"):
                schema["required_sections"] = []
            elif stripped.startswith("- ") and "required_sections" in schema:
                schema["required_sections"].append(stripped[2:].strip().strip('"'))
            elif stripped.startswith("min_length:"):
                schema["min_length"] = int(stripped.split(":")[1].strip())
            elif stripped.startswith("forbidden_patterns:"):
                schema["forbidden_patterns"] = []
            elif stripped.startswith("- ") and "forbidden_patterns" in schema:
                schema["forbidden_patterns"].append(stripped[2:].strip().strip('"'))

    if schema:
        result["output_schema"] = schema

    return result


def render_template(template_str: str, variables: dict) -> str:
    """渲染 {{variable}} 模板"""
    result = template_str
    for key, val in variables.items():
        result = result.replace("{{" + key + "}}", str(val))
    return result


# ══════════════════════════════════════════════════════════
# 三、AI 调用日志
# ══════════════════════════════════════════════════════════

def _ensure_log_table():
    """确保 ai_call_log 表存在"""
    try:
        conn = sqlite3.connect(DB_PATH)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS ai_call_log (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                prompt_id     TEXT NOT NULL,
                prompt_ver    TEXT NOT NULL,
                scene_id      TEXT,
                run_id        TEXT,
                input_json    TEXT,
                raw_prompt    TEXT,
                system_prompt TEXT,
                raw_response  TEXT,
                tokens_in     INTEGER,
                tokens_out    INTEGER,
                latency_ms    INTEGER,
                quality_score REAL,
                quality_issues TEXT,
                model         TEXT,
                temperature   REAL,
                created_at    TEXT DEFAULT (datetime('now','localtime'))
            )
        """)
        conn.commit()
        conn.close()
    except Exception:
        pass  # 数据库不存在时跳过


def log_ai_call(
    prompt_id: str,
    prompt_ver: str,
    raw_prompt: str,
    raw_response: str,
    system_prompt: str = "",
    scene_id: str = "",
    run_id: str = "",
    input_json: str = "",
    tokens_in: int = 0,
    tokens_out: int = 0,
    latency_ms: int = 0,
    quality_score: float = 1.0,
    quality_issues: str = "[]",
    model: str = "",
    temperature: float = 0.3,
):
    """写入 AI 调用日志"""
    try:
        _ensure_log_table()
        conn = sqlite3.connect(DB_PATH)
        conn.execute(
            """INSERT INTO ai_call_log
               (prompt_id, prompt_ver, scene_id, run_id, input_json,
                raw_prompt, system_prompt, raw_response,
                tokens_in, tokens_out, latency_ms,
                quality_score, quality_issues, model, temperature)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (prompt_id, prompt_ver, scene_id, run_id, input_json,
             raw_prompt, system_prompt, raw_response,
             tokens_in, tokens_out, latency_ms,
             quality_score, quality_issues, model, temperature),
        )
        conn.commit()
        conn.close()
    except Exception as e:
        print(f"[WARN] AI 日志写入失败: {e}")


# ══════════════════════════════════════════════════════════
# 四、AI 输出质量校验
# ══════════════════════════════════════════════════════════

def validate_ai_output(response: str, schema: dict) -> dict:
    """校验 AI 输出质量

    返回: {"score": 0.0~1.0, "issues": ["问题1", "问题2"]}
    """
    issues: list[str] = []
    score = 1.0

    # 1. 最小长度
    min_len = schema.get("min_length", 50)
    if len(response) < min_len:
        issues.append(f"输出过短（{len(response)}字，要求≥{min_len}字）")
        score -= 0.3

    # 2. 必须包含的章节
    for section in schema.get("required_sections", []):
        if section not in response:
            issues.append(f"缺少章节：{section}")
            score -= 0.2

    # 3. 禁止出现的模式
    for pattern in schema.get("forbidden_patterns", []):
        if pattern in response:
            issues.append(f"出现禁止内容：{pattern}")
            score -= 0.3

    # 4. 空回复
    if not response.strip():
        issues.append("AI 返回为空")
        score = 0.0

    return {"score": max(0.0, round(score, 2)), "issues": issues}


# ══════════════════════════════════════════════════════════
# 五、底层 API 调用
# ══════════════════════════════════════════════════════════

def chat(prompt: str, system: str = "", temperature: float = 0.3, max_tokens: int = 500) -> dict:
    """调用 DeepSeek Chat API

    返回: {"content": str, "tokens_in": int, "tokens_out": int, "latency_ms": int}
    """
    cfg = get_config()
    if not cfg["api_key"]:
        return {"content": "[错误: 未找到 API Key]", "tokens_in": 0, "tokens_out": 0, "latency_ms": 0}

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

    req = urllib.request.Request(
        url, data=body,
        headers={"Authorization": f"Bearer {cfg['api_key']}", "Content-Type": "application/json"},
    )

    t0 = time.time()
    try:
        resp = urllib.request.urlopen(req, timeout=30)
        latency = int((time.time() - t0) * 1000)
        data = json.loads(resp.read())
        content = data["choices"][0]["message"]["content"]
        usage = data.get("usage", {})
        return {
            "content": content.strip(),
            "tokens_in": usage.get("prompt_tokens", 0),
            "tokens_out": usage.get("completion_tokens", 0),
            "latency_ms": latency,
        }
    except urllib.error.HTTPError as e:
        return {"content": f"[API错误 {e.code}: {e.reason}]", "tokens_in": 0, "tokens_out": 0, "latency_ms": 0}
    except Exception as e:
        return {"content": f"[调用失败: {e}]", "tokens_in": 0, "tokens_out": 0, "latency_ms": 0}


# ══════════════════════════════════════════════════════════
# 六、场景分析函数（V2：模板化 + 日志 + 校验）
# ══════════════════════════════════════════════════════════

def _run_analysis(prompt_id: str, variables: dict, scene_id: str = "", run_id: str = "") -> dict:
    """通用分析执行流程

    1. 加载 Prompt 模板
    2. 渲染用户 Prompt
    3. 调用 AI（带计时）
    4. 质量校验
    5. 写日志
    6. 返回结果
    """
    # 1. 加载模板
    template = load_prompt(prompt_id)

    # 2. 渲染
    user_prompt = render_template(template["user_template"], variables)
    system_prompt = template.get("system", "")

    # 3. 调用
    result = chat(
        user_prompt,
        system=system_prompt,
        temperature=template.get("temperature", 0.3),
        max_tokens=template.get("max_tokens", 300),
    )

    # 4. 质量校验
    schema = template.get("output_schema", {})
    quality = validate_ai_output(result["content"], schema)

    # 5. 写日志
    log_ai_call(
        prompt_id=prompt_id,
        prompt_ver=template.get("version", "unknown"),
        raw_prompt=user_prompt,
        raw_response=result["content"],
        system_prompt=system_prompt,
        scene_id=scene_id,
        run_id=run_id,
        input_json=json.dumps(variables, ensure_ascii=False),
        tokens_in=result["tokens_in"],
        tokens_out=result["tokens_out"],
        latency_ms=result["latency_ms"],
        quality_score=quality["score"],
        quality_issues=json.dumps(quality["issues"], ensure_ascii=False),
        model=template.get("model", "deepseek-chat"),
        temperature=template.get("temperature", 0.3),
    )

    return {
        "content": result["content"],
        "quality_score": quality["score"],
        "quality_issues": quality["issues"],
        "tokens_in": result["tokens_in"],
        "tokens_out": result["tokens_out"],
        "latency_ms": result["latency_ms"],
        "prompt_id": prompt_id,
        "prompt_ver": template.get("version", "unknown"),
    }


def analyze_ammonia(values: list[float], thresholds: dict, run_id: str = "") -> dict:
    """氨气异常分析（V2）"""
    recent = values[-14:] if len(values) >= 14 else values
    avg = sum(recent) / len(recent)
    max_v = max(recent)
    min_v = min(recent)
    over = sum(1 for v in recent if v >= thresholds.get("medium", 12))

    result = _run_analysis("ammonia_analysis", {
        "window": len(recent),
        "avg": f"{avg:.1f}",
        "max": f"{max_v:.1f}",
        "min": f"{min_v:.1f}",
        "over_days": over,
        "threshold_medium": thresholds.get("medium", 12),
        "threshold_high": thresholds.get("high", 14),
    }, scene_id="pig_ammonia", run_id=run_id)

    return {
        "method": "deepseek",
        "avg": round(avg, 1),
        "max": round(max_v, 1),
        "min": round(min_v, 1),
        "over_days": over,
        "advice": result["content"],
        "quality_score": result["quality_score"],
        "quality_issues": result["quality_issues"],
        "tokens_in": result["tokens_in"],
        "tokens_out": result["tokens_out"],
        "latency_ms": result["latency_ms"],
        "prompt_id": result["prompt_id"],
        "prompt_ver": result["prompt_ver"],
    }


def analyze_heat_stress(values: list[float], thresholds: dict, run_id: str = "") -> dict:
    """热应激分析（V2）"""
    recent = values[-14:] if len(values) >= 14 else values
    avg = sum(recent) / len(recent)
    max_v = max(recent)
    min_v = min(recent)
    over = sum(1 for v in recent if v >= thresholds.get("medium", 8.5))

    result = _run_analysis("heat_stress_analysis", {
        "window": len(recent),
        "avg": f"{avg:.1f}",
        "max": f"{max_v:.1f}",
        "min": f"{min_v:.1f}",
        "over_days": over,
        "threshold_medium": thresholds.get("medium", 8.5),
    }, scene_id="pig_heat_stress", run_id=run_id)

    return {
        "method": "deepseek",
        "avg": round(avg, 1),
        "max": round(max_v, 1),
        "min": round(min_v, 1),
        "over_days": over,
        "advice": result["content"],
        "quality_score": result["quality_score"],
        "quality_issues": result["quality_issues"],
        "tokens_in": result["tokens_in"],
        "tokens_out": result["tokens_out"],
        "latency_ms": result["latency_ms"],
        "prompt_id": result["prompt_id"],
        "prompt_ver": result["prompt_ver"],
    }


def analyze_poultry_ammonia(
    ammonia_values: list[float], co2_avg: float, light_hours: float,
    thresholds: dict, run_id: str = ""
) -> dict:
    """家禽氨气异常分析（V2）"""
    recent = ammonia_values[-14:] if len(ammonia_values) >= 14 else ammonia_values
    avg_nh3 = sum(recent) / len(recent)
    max_nh3 = max(recent)
    over = sum(1 for v in recent if v >= thresholds.get("medium", 15))

    result = _run_analysis("poultry_ammonia_analysis", {
        "window": len(recent),
        "avg_ammonia": f"{avg_nh3:.1f}",
        "max_ammonia": f"{max_nh3:.1f}",
        "avg_co2": f"{co2_avg:.0f}",
        "light_hours": f"{light_hours:.1f}",
        "over_days": over,
        "threshold": thresholds.get("medium", 15),
    }, scene_id="poultry_ammonia", run_id=run_id)

    return {
        "method": "deepseek",
        "avg": round(avg_nh3, 1),
        "max": round(max_nh3, 1),
        "over_days": over,
        "advice": result["content"],
        "quality_score": result["quality_score"],
        "quality_issues": result["quality_issues"],
        "prompt_id": result["prompt_id"],
        "prompt_ver": result["prompt_ver"],
    }


def analyze_poultry_mortality(
    mortality_values: list[float], feed_avg: float, water_avg: float,
    run_id: str = ""
) -> dict:
    """家禽死亡率异常分析（V2）"""
    recent = mortality_values[-14:] if len(mortality_values) >= 14 else mortality_values
    avg_m = sum(recent) / len(recent)
    max_m = max(recent)
    anomaly = sum(1 for v in recent if v > avg_m * 1.5)

    # 趋势判断
    if len(recent) >= 3:
        first_half = sum(recent[:len(recent)//2]) / (len(recent)//2)
        second_half = sum(recent[len(recent)//2:]) / (len(recent) - len(recent)//2)
        trend = "上升" if second_half > first_half * 1.2 else ("下降" if second_half < first_half * 0.8 else "稳定")
    else:
        trend = "数据不足"

    result = _run_analysis("poultry_mortality_analysis", {
        "window": len(recent),
        "avg_mortality": f"{avg_m:.1f}",
        "max_mortality": f"{max_m:.0f}",
        "trend": trend,
        "avg_feed": f"{feed_avg:.1f}",
        "avg_water": f"{water_avg:.1f}",
        "anomaly_days": anomaly,
    }, scene_id="poultry_mortality", run_id=run_id)

    return {
        "method": "deepseek",
        "avg": round(avg_m, 1),
        "max": round(max_m, 0),
        "trend": trend,
        "anomaly_days": anomaly,
        "advice": result["content"],
        "quality_score": result["quality_score"],
        "quality_issues": result["quality_issues"],
        "prompt_id": result["prompt_id"],
        "prompt_ver": result["prompt_ver"],
    }


def analyze_poultry_egg_drop(
    egg_values: list[float], weight_avg: float, feed_ratio: float,
    run_id: str = ""
) -> dict:
    """家禽产蛋下降分析（V2）"""
    recent = egg_values[-14:] if len(egg_values) >= 14 else egg_values
    avg_e = sum(recent) / len(recent)
    max_e = max(recent)
    anomaly = sum(1 for v in recent if v < avg_e * 0.85)

    # 变化率
    if len(recent) >= 7:
        first_half = sum(recent[:len(recent)//2]) / (len(recent)//2)
        second_half = sum(recent[len(recent)//2:]) / (len(recent) - len(recent)//2)
        change_pct = f"{((second_half - first_half) / first_half * 100):+.1f}%" if first_half > 0 else "N/A"
        egg_change = "下降" if second_half < first_half * 0.9 else ("上升" if second_half > first_half * 1.1 else "稳定")
    else:
        change_pct = "数据不足"
        egg_change = "数据不足"

    result = _run_analysis("poultry_egg_drop_analysis", {
        "window": len(recent),
        "avg_eggs": f"{avg_e:.0f}",
        "egg_change": egg_change,
        "change_pct": change_pct,
        "avg_weight": f"{weight_avg:.1f}",
        "feed_ratio": f"{feed_ratio:.1f}",
        "anomaly_days": anomaly,
    }, scene_id="poultry_egg_drop", run_id=run_id)

    return {
        "method": "deepseek",
        "avg": round(avg_e, 0),
        "change_pct": change_pct,
        "anomaly_days": anomaly,
        "advice": result["content"],
        "quality_score": result["quality_score"],
        "quality_issues": result["quality_issues"],
        "prompt_id": result["prompt_id"],
        "prompt_ver": result["prompt_ver"],
    }


# ══════════════════════════════════════════════════════════
# 七、兼容层（保留旧接口，调用新函数）
# ══════════════════════════════════════════════════════════

def chat_simple(prompt: str, system: str = "", temperature: float = 0.3, max_tokens: int = 500) -> str:
    """兼容旧接口：返回纯字符串（供 workflow_engine.py 调用）"""
    result = chat(prompt, system, temperature, max_tokens)
    return result["content"]


# ══════════════════════════════════════════════════════════
# 八、查询 AI 调用日志
# ══════════════════════════════════════════════════════════

def get_ai_log(limit: int = 20, scene_id: str = "", min_quality: float = 0.0) -> list[dict]:
    """查询 AI 调用日志"""
    try:
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        query = "SELECT * FROM ai_call_log WHERE quality_score >= ?"
        params: list = [min_quality]
        if scene_id:
            query += " AND scene_id = ?"
            params.append(scene_id)
        query += " ORDER BY id DESC LIMIT ?"
        params.append(limit)
        rows = conn.execute(query, params).fetchall()
        conn.close()
        return [dict(r) for r in rows]
    except Exception:
        return []


def get_ai_stats() -> dict:
    """AI 调用统计"""
    try:
        conn = sqlite3.connect(DB_PATH)
        row = conn.execute("""
            SELECT
                COUNT(*) as total_calls,
                ROUND(AVG(quality_score), 2) as avg_quality,
                ROUND(AVG(latency_ms), 0) as avg_latency,
                SUM(tokens_in) as total_tokens_in,
                SUM(tokens_out) as total_tokens_out
            FROM ai_call_log
        """).fetchone()
        conn.close()
        if row:
            return {
                "total_calls": row[0],
                "avg_quality": row[1] or 0,
                "avg_latency": row[2] or 0,
                "total_tokens_in": row[3] or 0,
                "total_tokens_out": row[4] or 0,
            }
    except Exception:
        pass
    return {"total_calls": 0, "avg_quality": 0, "avg_latency": 0, "total_tokens_in": 0, "total_tokens_out": 0}


# ══════════════════════════════════════════════════════════
# Demo
# ══════════════════════════════════════════════════════════

if __name__ == "__main__":
    print("=== DeepSeek V2 连接测试 ===")
    cfg = get_config()
    print(f"Base URL: {cfg['base_url']}")
    print(f"API Key: {cfg['api_key'][:10]}...")

    # 测试模板加载
    print("\n=== Prompt 模板加载 ===")
    for pid in ["ammonia_analysis", "heat_stress_analysis", "poultry_ammonia_analysis", "poultry_mortality_analysis", "poultry_egg_drop_analysis"]:
        t = load_prompt(pid)
        print(f"  ✅ {pid} v{t.get('version', '?')} — {t.get('name', '?')}")

    # 测试分析
    print("\n=== 氨气分析测试 ===")
    test_values = [9.5, 10.2, 11.8, 13.5, 15.2, 14.1, 12.3, 11.0, 10.5, 9.8, 8.9, 12.1, 14.8, 16.2]
    result = analyze_ammonia(test_values, {"medium": 12, "high": 14})
    print(f"  质量评分: {result['quality_score']}")
    print(f"  质量问题: {result['quality_issues']}")
    print(f"  Token: {result['tokens_in']}→{result['tokens_out']}")
    print(f"  耗时: {result['latency_ms']}ms")
    print(f"  Prompt: {result['prompt_id']} v{result['prompt_ver']}")

    # 测试日志查询
    print("\n=== AI 调用统计 ===")
    stats = get_ai_stats()
    print(f"  总调用: {stats['total_calls']}")
    print(f"  平均质量: {stats['avg_quality']}")
    print(f"  平均耗时: {stats['avg_latency']}ms")
