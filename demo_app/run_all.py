#!/usr/bin/env python3
"""农牧AI Demo — 一键运行全部工作流并生成汇总看板

用法:
  python3 run_all.py              # 运行所有已发布工作流
  python3 run_all.py --list       # 列出可用工作流
  python3 run_all.py --single <id> # 运行单个工作流
"""

from __future__ import annotations

import json
import os
import sys
import datetime as dt
from pathlib import Path

# 确保当前目录在 sys.path 中，以便导入模块
_this_dir = os.path.dirname(os.path.abspath(__file__))
if _this_dir not in sys.path:
    sys.path.insert(0, _this_dir)

from workflow_engine import WorkflowEngine
from dashboard_report import generate_dashboard

U300_ROOT = "/Users/sudai/Projects/农牧AI系统"
OUT_DIR = os.path.join(U300_ROOT, "demo_app", "output")
REPORT_DIR = os.path.join(OUT_DIR, "reports")


def run_all_workflows() -> dict:
    """运行所有已发布工作流，返回汇总结果"""
    engine = WorkflowEngine()

    # 获取所有已发布工作流
    workflows = engine._list_published()
    if not workflows:
        print("❌ 没有找到已发布的工作流")
        return {}

    results = {}
    print(f"\n{'='*60}")
    print(f"🚀 农牧AI Demo — 全部工作流运行")
    print(f"{'='*60}\n")

    for wf in workflows:
        wf_id = wf["workflow_id"]
        name = wf["name"]
        print(f"\n▶ 运行: {name} ({wf_id})")
        print(f"  {'-'*40}")
        try:
            engine.load_by_id(wf_id)
            result = engine.run()
            results[wf_id] = {
                "name": name,
                "version": wf.get("version", "?"),
                **result,
            }
        except Exception as e:
            print(f"  ❌ 失败: {e}")
            results[wf_id] = {"name": name, "error": str(e)}

    # 汇总
    print(f"\n{'='*60}")
    print(f"📊 汇总")
    print(f"{'='*60}")
    total_tasks = sum(r.get("total_tasks", 0) for r in results.values())
    total_closed = sum(r.get("closed", 0) for r in results.values())
    for wf_id, r in results.items():
        if "error" in r:
            print(f"  ❌ {r['name']}: {r['error']}")
        else:
            print(f"  ✅ {r['name']}: {r['total_tasks']} 任务, {r['close_rate']}% 闭环率")

    if total_tasks > 0:
        rate = round(total_closed / total_tasks * 100, 1)
        print(f"\n  📈 总计: {total_tasks} 任务, {total_closed} 已关闭 ({rate}%)")

    return results


def generate_summary_report(results: dict) -> str:
    """生成汇总看板 HTML"""
    now_str = dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    run_id = dt.datetime.now().strftime("%Y%m%d_%H%M%S")

    total_tasks = sum(r.get("total_tasks", 0) for r in results.values())
    total_closed = sum(r.get("closed", 0) for r in results.values())
    total_transitions = sum(r.get("state_transitions", 0) for r in results.values())

    wf_cards = ""
    colors = ["#2b6cb0", "#38a169", "#dd6b20", "#805ad5", "#e53e3e"]
    for i, (wf_id, r) in enumerate(results.items()):
        color = colors[i % len(colors)]
        if "error" in r:
            wf_cards += f"""
            <div class="wf-card error" style="border-left-color:{color}">
              <div class="wf-name">❌ {r['name']}</div>
              <div class="wf-error">{r['error']}</div>
            </div>"""
        else:
            wf_cards += f"""
            <div class="wf-card" style="border-left-color:{color}">
              <div class="wf-name">✅ {r['name']}</div>
              <div class="wf-stats">
                <span>📋 {r['total_tasks']} 任务</span>
                <span>✅ {r.get('closed', 0)} 已关闭</span>
                <span>📊 {r.get('close_rate', 0)}% 闭环率</span>
                <span>🔄 {r.get('state_transitions', 0)} 次流转</span>
              </div>
            </div>"""

    html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>农牧AI · 全部工作流汇总</title>
<style>
*{{margin:0;padding:0;box-sizing:border-box}}
body{{font-family:-apple-system,'PingFang SC','Microsoft YaHei',sans-serif;background:#f0f2f5;color:#333;min-height:100vh}}
.header{{background:linear-gradient(135deg,#1a365d,#2b6cb0);color:#fff;padding:32px}}
.header h1{{font-size:28px;margin-bottom:8px}}
.header .meta{{font-size:14px;opacity:.8}}
.content{{max-width:1000px;margin:0 auto;padding:32px 24px}}
.kpi-grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:16px;margin-bottom:32px}}
.kpi-card{{background:#fff;border-radius:12px;padding:20px;box-shadow:0 1px 3px rgba(0,0,0,.06);border-left:4px solid #2b6cb0}}
.kpi-card .kpi-val{{font-size:36px;font-weight:700;color:#1a202c}}
.kpi-card .kpi-label{{font-size:13px;color:#718096;margin-top:4px}}
.section-title{{font-size:18px;color:#1a202c;margin:32px 0 16px 0;padding-bottom:8px;border-bottom:2px solid #e2e8f0}}
.wf-card{{background:#fff;border-radius:12px;padding:20px;box-shadow:0 1px 3px rgba(0,0,0,.06);border-left:5px solid #2b6cb0;margin-bottom:12px}}
.wf-card.error{{background:#fff5f5}}
.wf-card .wf-name{{font-size:15px;font-weight:600;margin-bottom:8px}}
.wf-card .wf-stats{{display:flex;gap:16px;flex-wrap:wrap;font-size:13px;color:#718096}}
.wf-card .wf-stats span{{background:#f7fafc;padding:4px 12px;border-radius:6px}}
.wf-card .wf-error{{color:#c53030;font-size:13px;margin-top:4px}}
.file-list{{background:#fff;border-radius:12px;padding:20px;box-shadow:0 1px 3px rgba(0,0,0,.06)}}
.file-list h3{{font-size:15px;margin-bottom:12px}}
.file-list a{{display:block;padding:6px 0;color:#2b6cb0;text-decoration:none;font-size:13px;border-bottom:1px solid #f7fafc}}
.file-list a:hover{{color:#1a365d;text-decoration:underline}}
.file-list a::before{{content:'📄 '}}
footer{{text-align:center;padding:32px;color:#a0aec0;font-size:12px}}
</style>
</head>
<body>
<div class="header">
  <h1>🐄 农牧AI · 全部工作流运行汇总</h1>
  <div class="meta">运行时间: {now_str} | 运行 ID: {run_id}</div>
</div>
<div class="content">
  <div class="kpi-grid">
    <div class="kpi-card"><div class="kpi-val">{len(results)}</div><div class="kpi-label">工作流</div></div>
    <div class="kpi-card"><div class="kpi-val">{total_tasks}</div><div class="kpi-label">任务总数</div></div>
    <div class="kpi-card" style="border-left-color:#38a169"><div class="kpi-val">{total_closed}</div><div class="kpi-label">已关闭任务</div></div>
    <div class="kpi-card" style="border-left-color:#dd6b20"><div class="kpi-val">{total_transitions}</div><div class="kpi-label">状态流转次数</div></div>
    <div class="kpi-card" style="border-left-color:#805ad5"><div class="kpi-val">{round(total_closed/max(total_tasks,1)*100,1)}%</div><div class="kpi-label">总闭环率</div></div>
  </div>

  <div class="section-title">📋 工作流执行详情</div>
  {wf_cards}

  <div class="section-title">📂 生成的报告文件</div>
  <div class="file-list">
    <h3>本汇总报告</h3>
    <a href="summary_{run_id}.html">summary_{run_id}.html</a>
    <h3 style="margin-top:16px">各工作流看板（在 reports/ 目录）</h3>
    <p style="color:#718096;font-size:13px">每个工作流会生成独立的交互式看板，包含任务列表、回写记录、流转日志、环境数据等。</p>
  </div>
</div>
<footer>农牧AI智能分析与流程编排系统 · Demo 汇总报告 · 自动生成</footer>
</body>
</html>"""

    report_path = os.path.join(REPORT_DIR, f"summary_{run_id}.html")
    os.makedirs(os.path.dirname(report_path), exist_ok=True)
    Path(report_path).write_text(html, encoding="utf-8")
    return report_path


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "--list":
        engine = WorkflowEngine()
        workflows = engine._list_published()
        if not workflows:
            print("没有找到已发布的工作流")
            return
        for wf in workflows:
            print(f"  {wf['workflow_id']:30s} {wf.get('name', '')}")
        return

    if len(sys.argv) > 2 and sys.argv[1] == "--single":
        wf_id = sys.argv[2]
        engine = WorkflowEngine()
        engine.load_by_id(wf_id)
        result = engine.run()
        print(f"\n结果: {json.dumps(result, ensure_ascii=False, indent=2)}")
        return

    # Default: run all
    results = run_all_workflows()
    if results:
        summary_path = generate_summary_report(results)
        print(f"\n✅ 汇总看板: {summary_path}")
        print(f"🔗 双击打开查看全部工作流运行结果")


if __name__ == "__main__":
    main()
