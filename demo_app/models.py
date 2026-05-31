#!/usr/bin/env python3
"""农牧AI — 轻量统计模型模块 (N7)

提供:
- Z-score 异常检测（滑动窗口）
- 移动平均趋势预测
- 规则+统计双模式，可切换
- 模型评估摘要输出
"""

from __future__ import annotations

import math
from typing import Any, Optional


def zscore_anomaly(
    values: list[float],
    window: int = 7,
    threshold: float = 2.0,
) -> list[dict[str, Any]]:
    """Z-score 异常检测（滑动窗口）。

    对每个值，用前 window 个值计算均值和标准差，判断当前值是否异常。

    Args:
        values: 时间序列值
        window: 滑动窗口大小（默认7）
        threshold: Z-score 阈值（默认2.0，即约95%置信区间）

    Returns:
        [{index, value, zscore, mean, std, is_anomaly}, ...]
    """
    results = []
    for i, v in enumerate(values):
        if i < window:
            results.append({
                "index": i, "value": v, "zscore": 0.0,
                "mean": 0.0, "std": 0.0, "is_anomaly": False,
            })
            continue

        window_vals = values[i - window:i]
        mean = sum(window_vals) / len(window_vals)
        variance = sum((x - mean) ** 2 for x in window_vals) / len(window_vals)
        std = math.sqrt(variance) if variance > 0 else 1e-6

        z = (v - mean) / std
        is_anomaly = abs(z) > threshold

        results.append({
            "index": i,
            "value": round(v, 2),
            "zscore": round(z, 3),
            "mean": round(mean, 2),
            "std": round(std, 2),
            "is_anomaly": is_anomaly,
        })

    return results


def moving_average_forecast(
    values: list[float],
    window: int = 7,
    horizon: int = 1,
) -> list[dict[str, Any]]:
    """移动平均 + 趋势外推预测。

    Args:
        values: 时间序列值
        window: 移动平均窗口
        horizon: 预测步数（默认1步=下一天）

    Returns:
        [{index, value, ma, trend, forecast}, ...]
    """
    results = []
    for i in range(len(values)):
        if i < window:
            results.append({
                "index": i, "value": values[i],
                "ma": 0.0, "trend": 0.0, "forecast": 0.0,
            })
            continue

        window_vals = values[i - window:i]
        ma = sum(window_vals) / len(window_vals)

        # 简单趋势：用最近两段MA的差值
        if i >= window * 2:
            prev_window = values[i - window * 2:i - window]
            prev_ma = sum(prev_window) / len(prev_window)
            trend = ma - prev_ma
        else:
            trend = 0.0

        forecast = ma + trend * horizon

        results.append({
            "index": i,
            "value": round(values[i], 2),
            "ma": round(ma, 2),
            "trend": round(trend, 3),
            "forecast": round(forecast, 2),
        })

    return results


def deviation_detector(
    values: list[float],
    window: int = 7,
    deviation_pct: float = 20.0,
) -> list[dict[str, Any]]:
    """偏离检测：当前值偏离移动平均超过指定百分比。

    Args:
        values: 时间序列值
        window: 移动平均窗口
        deviation_pct: 偏离百分比阈值（默认20%）

    Returns:
        [{index, value, ma, deviation_pct, is_deviated}, ...]
    """
    results = []
    for i, v in enumerate(values):
        if i < window:
            results.append({
                "index": i, "value": v,
                "ma": 0.0, "deviation_pct": 0.0, "is_deviated": False,
            })
            continue

        window_vals = values[i - window:i]
        ma = sum(window_vals) / len(window_vals)

        if ma == 0:
            dev = 0.0
        else:
            dev = abs(v - ma) / ma * 100

        is_deviated = dev > deviation_pct

        results.append({
            "index": i,
            "value": round(v, 2),
            "ma": round(ma, 2),
            "deviation_pct": round(dev, 1),
            "is_deviated": is_deviated,
        })

    return results


def model_summary(results: list[dict], method: str) -> dict:
    """生成模型评估摘要"""
    if not results:
        return {"method": method, "samples": 0}

    anomalies = [r for r in results if r.get("is_anomaly") or r.get("is_deviated")]
    return {
        "method": method,
        "samples": len(results),
        "anomalies_detected": len(anomalies),
        "anomaly_rate": round(len(anomalies) / max(len(results), 1) * 100, 1),
        "latest_anomaly": anomalies[-1] if anomalies else None,
    }


# ============================================================
# Demo
# ============================================================

def feeding_optimizer(
    feed_kg: list[float],
    water_l: list[float],
    egg_production: Optional[list[int]] = None,
    mortality: Optional[list[float]] = None,
    heat_index: Optional[list[float]] = None,
    window: int = 7,
) -> dict[str, Any]:
    """饲喂优化建议模型。

    基于历史采食量、饮水量、产蛋/死亡率、热应激指数，
    给出调整建议（增减幅度、替代方案）。

    Args:
        feed_kg: 日采食量序列
        water_l: 日饮水量序列
        egg_production: 日产蛋量序列（可选，家禽用）
        mortality: 日死亡率序列（可选，家禽用）
        heat_index: 热应激指数序列（可选）
        window: 分析窗口

    Returns:
        {avg_feed, avg_water, feed_water_ratio, recommendation, adjustments}
    """
    if len(feed_kg) < window:
        return {"error": "数据不足", "samples": len(feed_kg)}

    recent_feed = feed_kg[-window:]
    recent_water = water_l[-window:] if len(water_l) >= window else water_l
    avg_feed = sum(recent_feed) / len(recent_feed)
    avg_water = sum(recent_water) / len(recent_water)
    fw_ratio = avg_water / avg_feed if avg_feed > 0 else 0

    adjustments = []
    recommendation = "正常"

    # 采食量趋势
    if len(feed_kg) >= window * 2:
        prev_feed = sum(feed_kg[-window*2:-window]) / window
        trend_pct = (avg_feed - prev_feed) / prev_feed * 100 if prev_feed > 0 else 0
        if trend_pct < -10:
            adjustments.append({"type": "feed_drop", "change_pct": round(trend_pct, 1),
                                "suggestion": "采食量下降超10%，检查饲料品质、适口性、疾病因素"})
            recommendation = "需关注"
        elif trend_pct > 15:
            adjustments.append({"type": "feed_spike", "change_pct": round(trend_pct, 1),
                                "suggestion": "采食量异常升高，检查是否浪费、配方能量不足"})

    # 料水比异常
    if fw_ratio < 1.5:
        adjustments.append({"type": "low_water", "ratio": round(fw_ratio, 1),
                            "suggestion": "饮水量偏低，检查饮水器、水压、水温"})
        recommendation = "需关注"
    elif fw_ratio > 3.5:
        adjustments.append({"type": "high_water", "ratio": round(fw_ratio, 1),
                            "suggestion": "饮水量偏高，检查是否漏水、热应激"})

    # 热应激对采食的关联
    if heat_index and len(heat_index) >= window:
        recent_hi = heat_index[-window:]
        avg_hi = sum(recent_hi) / len(recent_hi)
        hi_threshold = 30 if egg_production else 35  # 家禽/猪不同阈值
        if avg_hi > hi_threshold:
            penalty = (avg_hi - hi_threshold) * 8
            adjustments.append({"type": "heat_stress_feed_penalty",
                                "heat_index_avg": round(avg_hi, 1),
                                "estimated_feed_loss_kg": round(penalty, 2),
                                "suggestion": f"热应激导致采食下降，建议调整饲喂时间至凌晨/傍晚，增加能量密度"})
            recommendation = "需调整"

    # 产蛋联动分析（家禽）
    if egg_production and len(egg_production) >= window:
        recent_eggs = egg_production[-window:]
        avg_eggs = sum(recent_eggs) / len(recent_eggs)
        if len(egg_production) >= window * 2:
            prev_eggs = sum(egg_production[-window*2:-window]) / window
            egg_trend = (avg_eggs - prev_eggs) / prev_eggs * 100 if prev_eggs > 0 else 0
            if egg_trend < -5:
                fcr = avg_feed * 1000 / avg_eggs if avg_eggs > 0 else 0
                adjustments.append({"type": "egg_drop_with_feed",
                                    "egg_change_pct": round(egg_trend, 1),
                                    "feed_per_egg_g": round(fcr, 1),
                                    "suggestion": "产蛋下降伴随采食变化，检查饲料营养、光照、疾病"})
                recommendation = "需调查"

    # 死亡率联动
    if mortality and len(mortality) >= window:
        avg_mort = sum(mortality[-window:]) / len(mortality[-window:])
        if avg_mort > 2:
            adjustments.append({"type": "mortality_alert",
                                "avg_daily_mortality": round(avg_mort, 1),
                                "suggestion": "死亡率偏高，立即排查疾病和生物安全"})
            recommendation = "紧急"

    return {
        "method": "feeding_optimizer",
        "window": window,
        "avg_feed_kg": round(avg_feed, 2),
        "avg_water_l": round(avg_water, 2),
        "feed_water_ratio": round(fw_ratio, 2),
        "recommendation": recommendation,
        "adjustments": adjustments,
    }


if __name__ == "__main__":
    # 模拟30天氨气数据（含异常）
    import random
    random.seed(42)
    ammonia = [random.gauss(10, 2) for _ in range(25)]
    ammonia.extend([18.5, 22.3, 5.2, 19.8, 8.1])  # 注入异常

    print("=== Z-score 异常检测 ===")
    z_results = zscore_anomaly(ammonia, window=7, threshold=2.0)
    for r in z_results:
        if r["is_anomaly"]:
            print(f"  Day {r['index']:2d}: value={r['value']:.1f} z={r['zscore']:.2f} *** ANOMALY ***")
    print(f"  摘要: {model_summary(z_results, 'zscore')}")

    print("\n=== 移动平均预测 ===")
    ma_results = moving_average_forecast(ammonia, window=7, horizon=1)
    for r in ma_results[-5:]:
        print(f"  Day {r['index']:2d}: value={r['value']:.1f} ma={r['ma']:.1f} forecast={r['forecast']:.1f}")

    print("\n=== 偏离检测 ===")
    d_results = deviation_detector(ammonia, window=7, deviation_pct=20)
    for r in d_results:
        if r["is_deviated"]:
            print(f"  Day {r['index']:2d}: value={r['value']:.1f} ma={r['ma']:.1f} deviation={r['deviation_pct']:.1f}% *** DEVIATED ***")
    print(f"  摘要: {model_summary(d_results, 'deviation')}")
