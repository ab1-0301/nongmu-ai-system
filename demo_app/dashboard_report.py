#!/usr/bin/env python3
"""农牧AI 系统 — 交互式看板报告生成器。"""

from __future__ import annotations

import datetime as dt
import html
import json
import os
from collections import Counter
from pathlib import Path
from typing import Any, Optional

U300_ROOT = "/Users/sudai/Projects/农牧AI系统"
OUT_DIR = os.path.join(U300_ROOT, "demo_app", "output", "reports")

STATUS_LABELS = {
    "OPEN": "待处理",
    "IN_PROGRESS": "处理中",
    "CLOSED": "已关闭",
}

SEVERITY_LABELS = {
    "HIGH": "高风险",
    "MEDIUM": "一般风险",
    "LOW": "低风险",
}

ALERT_LABELS = {
    "AMMONIA_HIGH": "氨气过高",
    "HEAT_STRESS": "热应激",
    "PIG_HEAT_STRESS": "猪舍热应激",
    "POULTRY_AMMONIA": "家禽舍氨气异常",
    "POULTRY_MORTALITY": "家禽死亡率异常",
    "MORTALITY": "死亡率异常",
    "MORTALITY_HIGH": "死亡率异常",
    "EGG_DROP": "产蛋下降",
    "FEED_LOW": "采食量偏低",
    "WATER_LOW": "饮水异常",
}


def _escape_text(value: Any) -> str:
    return html.escape("" if value is None else str(value), quote=True)


def _safe_json_for_script(payload: Any) -> str:
    return (
        json.dumps(payload, ensure_ascii=False)
        .replace("</", "<\\/")
        .replace("<!--", "<\\!--")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )


def _escape_js_single_quoted_text(value: str) -> str:
    return (
        value
        .replace("\\", "\\\\")
        .replace("'", "\\'")
        .replace("\r", "\\r")
        .replace("\n", "\\n")
    )


def _parse_iso(value: Any) -> Optional[dt.datetime]:
    if not value:
        return None
    try:
        return dt.datetime.fromisoformat(str(value))
    except ValueError:
        return None


def _label_status(value: str) -> str:
    return STATUS_LABELS.get(value, value or "-")


def _label_severity(value: str) -> str:
    return SEVERITY_LABELS.get(value, value or "-")


def _label_alert_type(value: str) -> str:
    if not value:
        return "未识别问题"
    if value in ALERT_LABELS:
        return ALERT_LABELS[value]
    parts = [part for part in value.split("_") if part]
    if not parts:
        return value
    translated = [ALERT_LABELS.get(part, part.title()) for part in parts]
    return " / ".join(translated)


def _parse_source_data(raw: Any) -> dict[str, Any]:
    if isinstance(raw, dict):
        return raw
    if isinstance(raw, str) and raw.strip():
        try:
            parsed = json.loads(raw)
            return parsed if isinstance(parsed, dict) else {}
        except json.JSONDecodeError:
            return {}
    return {}


def _normalize_task_stats(task_data: Any, tasks: list[dict]) -> dict[str, Any]:
    status_counter = Counter(task.get("status") or "OPEN" for task in tasks)
    severity_counter = Counter(task.get("severity") or "MEDIUM" for task in tasks)
    alert_counter = Counter(task.get("alert_type") or "UNKNOWN" for task in tasks)

    durations = []
    for task in tasks:
        created_at = _parse_iso(task.get("created_at"))
        closed_at = _parse_iso(task.get("closed_at"))
        if created_at and closed_at and closed_at >= created_at:
            durations.append((closed_at - created_at).total_seconds() / 60)

    fallback = {
        "total": len(tasks),
        "by_status": dict(status_counter),
        "by_severity": dict(severity_counter),
        "by_alert_type": dict(alert_counter),
        "close_rate": round(status_counter.get("CLOSED", 0) / max(len(tasks), 1) * 100, 1),
        "avg_disposition_minutes": round(sum(durations) / len(durations), 1) if durations else 0.0,
    }

    if not isinstance(task_data, dict):
        return fallback

    total = task_data.get("total")
    by_status = task_data.get("by_status")
    by_severity = task_data.get("by_severity")
    by_alert_type = task_data.get("by_alert_type")
    close_rate = task_data.get("close_rate")
    avg_disposition = task_data.get("avg_disposition_minutes")

    return {
        "total": total if isinstance(total, int) else fallback["total"],
        "by_status": by_status if isinstance(by_status, dict) else fallback["by_status"],
        "by_severity": by_severity if isinstance(by_severity, dict) else fallback["by_severity"],
        "by_alert_type": by_alert_type if isinstance(by_alert_type, dict) else fallback["by_alert_type"],
        "close_rate": close_rate if isinstance(close_rate, (int, float)) else fallback["close_rate"],
        "avg_disposition_minutes": (
            avg_disposition if isinstance(avg_disposition, (int, float)) else fallback["avg_disposition_minutes"]
        ),
    }


def _build_priority_tasks(tasks: list[dict]) -> str:
    pending = [task for task in tasks if task.get("status") != "CLOSED"][:3]
    if not pending:
        return '<div class="empty-state">本次任务已经全部闭环，可以直接查看处置回写和执行日志。</div>'

    cards = []
    for task in pending:
        source = _parse_source_data(task.get("source_data"))
        trigger_field = _escape_text(source.get("trigger_field", ""))
        trigger_value = _escape_text(source.get("trigger_value", ""))
        threshold = _escape_text(source.get("threshold", ""))
        trigger_text = "触发原因：请点开任务清单查看详细上下文。"
        if trigger_field and trigger_value:
            trigger_text = f"触发原因：{trigger_field} = {trigger_value}"
            if threshold:
                trigger_text += f"（阈值 {threshold}）"

        cards.append(
            '<div class="priority-item">'
            f'<div class="priority-head"><span class="priority-title">{_escape_text(task.get("title") or _label_alert_type(task.get("alert_type", "")))}</span>'
            f'<span class="priority-badge">{_escape_text(_label_status(task.get("status", "")))}</span></div>'
            f'<div class="priority-meta">农场 {_escape_text(task.get("farm_id") or "-")} · 圈舍 {_escape_text(task.get("barn_id") or "-")} · 负责人 {_escape_text(task.get("assignee") or "-")}</div>'
            f'<div class="priority-desc">{_escape_text(task.get("suggestion") or "请尽快到现场核查并完成闭环。")}</div>'
            f'<div class="priority-trigger">{trigger_text}</div>'
            "</div>"
        )
    return "".join(cards)


def _build_executive_summary(
    tasks: list[dict],
    total_tasks: int,
    closed: int,
    in_progress: int,
    open_count: int,
    high_count: int,
    close_rate: float,
    by_alert_type: dict[str, int],
) -> dict[str, Any]:
    pending_count = open_count + in_progress
    farm_count = len({task.get("farm_id") for task in tasks if task.get("farm_id")})
    barn_count = len({task.get("barn_id") for task in tasks if task.get("barn_id")})
    main_alert_key, main_alert_count = max(by_alert_type.items(), key=lambda item: item[1], default=("UNKNOWN", 0))
    main_alert = _label_alert_type(main_alert_key)

    if total_tasks == 0:
        risk_class = "neutral"
        risk_label = "无异常"
        summary = "本次没有生成处置任务，当前未发现需要人工跟进的问题。"
        reason = "可继续观察后续数据，确认采集链路是否正常。"
        next_action = "暂时无需处置，建议继续按计划巡检。"
    elif pending_count == 0:
        risk_class = "good"
        risk_label = "已闭环"
        summary = "本次问题已经处理完成，当前没有遗留待办。"
        reason = f"共生成 {total_tasks} 个任务，已全部关闭，主要问题是 {main_alert}。"
        next_action = "查看处置回写和执行日志，确认处理动作符合预期。"
    elif close_rate >= 80:
        risk_class = "watch"
        risk_label = "基本可控"
        summary = f"大部分问题已处理，但还有 {pending_count} 个任务需要继续跟进。"
        reason = f"本次共 {total_tasks} 个任务，已关闭 {closed} 个，主要问题是 {main_alert}。"
        next_action = "优先处理剩余未闭环任务，确认现场执行人与关闭结果。"
    elif high_count > 0:
        risk_class = "warn"
        risk_label = "需要优先处理"
        summary = f"当前仍有 {pending_count} 个任务未闭环，且高风险问题占比较高。"
        reason = f"本次主要问题是 {main_alert}，高风险任务 {high_count} 个，当前闭环率 {close_rate}%。"
        next_action = "先看下方“优先跟进任务”，逐条核查高风险圈舍。"
    else:
        risk_class = "watch"
        risk_label = "继续跟进"
        summary = f"仍有 {pending_count} 个任务处理中或待处理，需要继续推进。"
        reason = f"本次主要问题是 {main_alert}，当前闭环率 {close_rate}%。"
        next_action = "优先核查未闭环任务的负责人、处置措施和现场状态。"

    return {
        "risk_class": risk_class,
        "risk_label": risk_label,
        "summary": summary,
        "reason": reason,
        "next_action": next_action,
        "pending_count": pending_count,
        "farm_count": farm_count,
        "barn_count": barn_count,
        "main_alert": f"{main_alert}（{main_alert_count} 次）" if main_alert_count else main_alert,
    }


def generate_dashboard(
    run_id: str,
    workflow_name: str,
    workflow_version: str,
    task_data: dict,
    tasks: list[dict],
    state_history: list[dict],
    execution_log: list[str],
    env_rows: list[dict],
    ai_advice: Optional[dict] = None,
    output_path: Optional[str] = None,
) -> str:
    """生成交互式看板 HTML 报告。"""

    stats = _normalize_task_stats(task_data, tasks)
    total_tasks = stats["total"]
    by_status = stats["by_status"]
    by_severity = stats["by_severity"]
    by_alert_type = stats["by_alert_type"]
    close_rate = stats["close_rate"]
    closed = by_status.get("CLOSED", 0)
    in_progress = by_status.get("IN_PROGRESS", 0)
    open_count = by_status.get("OPEN", 0)
    high_count = by_severity.get("HIGH", 0)
    medium_count = by_severity.get("MEDIUM", 0)
    avg_time = stats.get("avg_disposition_minutes", 0)
    summary = _build_executive_summary(
        tasks=tasks,
        total_tasks=total_tasks,
        closed=closed,
        in_progress=in_progress,
        open_count=open_count,
        high_count=high_count,
        close_rate=close_rate,
        by_alert_type=by_alert_type,
    )

    tasks_json = _escape_js_single_quoted_text(_safe_json_for_script(tasks))
    state_json = _escape_js_single_quoted_text(_safe_json_for_script(state_history))
    env_json = _escape_js_single_quoted_text(_safe_json_for_script(env_rows or [{"说明": "本次报告未关联环境数据"}]))
    log_text = _escape_text("\n".join(execution_log))
    now_str = dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    pie_colors = {"CLOSED": "#2f855a", "IN_PROGRESS": "#dd6b20", "OPEN": "#e53e3e"}
    pie_total = sum(by_status.values()) or 1
    pie_parts = []
    cum = 0
    for status in ["CLOSED", "IN_PROGRESS", "OPEN"]:
        pct = by_status.get(status, 0) / pie_total * 100
        if pct > 0:
            pie_parts.append(f"{pie_colors[status]} {cum}deg {cum + pct * 3.6}deg")
            cum += pct * 3.6
    pie_gradient = ", ".join(pie_parts) if pie_parts else "#e2e8f0 0deg 360deg"

    pie_legend = "".join(
        '<div class="pie-item">'
        f'<div class="pie-dot" style="background:{pie_colors[status]}"></div>'
        f'<span>{_escape_text(_label_status(status))}</span>'
        f'<span class="pie-count">{by_status.get(status, 0)}</span>'
        "</div>"
        for status in ["CLOSED", "IN_PROGRESS", "OPEN"]
    )

    bar_colors = ["#1a6b5b", "#dd6b20", "#c53030", "#2b6cb0", "#805ad5", "#3182ce"]

    def make_bar(dist: dict[str, int], labeler) -> str:
        max_val = max(dist.values()) if dist else 1
        bars = []
        for index, (label, val) in enumerate(dist.items()):
            height = max(val / max_val * 160, 8)
            bars.append(
                '<div class="bar">'
                f'<div class="bar-val">{val}</div>'
                f'<div class="bar-fill" style="height:{height}px;background:{bar_colors[index % len(bar_colors)]}"></div>'
                f'<div class="bar-label">{_escape_text(labeler(label))}</div>'
                "</div>"
            )
        return "".join(bars)

    severity_bars = make_bar(by_severity, _label_severity)
    type_bars = make_bar(by_alert_type, _label_alert_type)

    ai_html = ""
    if ai_advice and ai_advice.get("advice"):
        ai_html = (
            '<div class="ai-card"><strong>AI 提醒</strong>'
            f'<div>{_escape_text(ai_advice.get("advice", ""))}</div></div>'
        )

    env_record_count = len(env_rows)
    template_path = os.path.join(os.path.dirname(__file__), "dashboard_template.html")
    if os.path.exists(template_path) and os.path.getsize(template_path) > 100:
        doc = Path(template_path).read_text(encoding="utf-8")
    else:
        doc = _get_default_template()

    text_replacements = {
        "{{WORKFLOW_NAME}}": workflow_name,
        "{{WORKFLOW_VERSION}}": workflow_version,
        "{{RUN_ID}}": run_id,
        "{{NOW}}": now_str,
        "{{EXEC_SUMMARY}}": summary["summary"],
        "{{EXEC_REASON}}": summary["reason"],
        "{{RISK_CLASS}}": summary["risk_class"],
        "{{RISK_LABEL}}": summary["risk_label"],
        "{{NEXT_ACTION}}": summary["next_action"],
        "{{PENDING_TASKS}}": str(summary["pending_count"]),
        "{{FARM_COUNT}}": str(summary["farm_count"]),
        "{{BARN_COUNT}}": str(summary["barn_count"]),
        "{{MAIN_ALERT}}": summary["main_alert"],
        "{{ENV_COUNT}}": str(env_record_count),
        "{{TOTAL_TASKS}}": str(total_tasks),
        "{{HIGH_COUNT}}": str(high_count),
        "{{MEDIUM_COUNT}}": str(medium_count),
        "{{CLOSE_RATE}}": str(close_rate),
        "{{CLOSED}}": str(closed),
        "{{IN_PROGRESS}}": str(in_progress),
        "{{OPEN_COUNT}}": str(open_count),
        "{{AVG_TIME}}": str(avg_time),
        "{{STATE_COUNT}}": str(len(state_history)),
        "{{LOG_TEXT}}": log_text,
    }
    html_replacements = {
        "{{AI_HTML}}": ai_html,
        "{{PIE_GRADIENT}}": pie_gradient,
        "{{PIE_LEGEND}}": pie_legend,
        "{{SEVERITY_BARS}}": severity_bars,
        "{{TYPE_BARS}}": type_bars,
        "{{PRIORITY_TASKS}}": _build_priority_tasks(tasks),
        "{{TASKS_JSON}}": tasks_json,
        "{{STATE_JSON}}": state_json,
        "{{ENV_JSON}}": env_json,
    }

    for key, val in text_replacements.items():
        doc = doc.replace(key, _escape_text(val))
    for key, val in html_replacements.items():
        doc = doc.replace(key, val)

    if output_path is None:
        output_path = os.path.join(OUT_DIR, f"dashboard_{run_id}.html")
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    Path(output_path).write_text(doc, encoding="utf-8")
    return output_path


def _get_default_template() -> str:
    return """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{{WORKFLOW_NAME}}</title>
<style>
body{font-family:-apple-system,'PingFang SC','Microsoft YaHei',sans-serif;background:#f5f7fa;color:#1f2937;margin:0;padding:24px}
.wrap{max-width:960px;margin:0 auto}
.card{background:#fff;border-radius:16px;padding:20px;box-shadow:0 8px 24px rgba(15,23,42,.06);margin-bottom:16px}
.meta{color:#64748b;font-size:13px;margin-top:8px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:12px}
.kpi{background:#f8fafc;border-radius:12px;padding:16px}
.kpi .v{font-size:28px;font-weight:800}
.kpi .l{font-size:12px;color:#64748b;margin-top:6px}
.priority-item{border:1px solid #e2e8f0;border-radius:12px;padding:12px;margin-top:10px}
pre{white-space:pre-wrap;font-size:12px;line-height:1.7}
</style>
</head>
<body>
<div class="wrap">
  <div class="card">
    <h1>{{WORKFLOW_NAME}}</h1>
    <div class="meta">版本 {{WORKFLOW_VERSION}} | 运行 ID: {{RUN_ID}} | 生成时间: {{NOW}}</div>
    <p style="font-size:20px;font-weight:700;margin-top:16px">{{EXEC_SUMMARY}}</p>
    <p style="color:#475569;line-height:1.7;margin-top:8px">{{EXEC_REASON}}</p>
    <p style="margin-top:12px"><strong>下一步：</strong>{{NEXT_ACTION}}</p>
  </div>
  <div class="card">
    <div class="grid">
      <div class="kpi"><div class="v">{{TOTAL_TASKS}}</div><div class="l">生成任务数</div></div>
      <div class="kpi"><div class="v">{{CLOSE_RATE}}%</div><div class="l">闭环完成率</div></div>
      <div class="kpi"><div class="v">{{PENDING_TASKS}}</div><div class="l">未闭环任务</div></div>
      <div class="kpi"><div class="v">{{MAIN_ALERT}}</div><div class="l">最主要的问题</div></div>
    </div>
  </div>
  <div class="card">
    <h3>优先跟进任务</h3>
    {{PRIORITY_TASKS}}
  </div>
  <div class="card">
    <h3>执行日志</h3>
    <pre>{{LOG_TEXT}}</pre>
  </div>
</div>
</body>
</html>"""


if __name__ == "__main__":
    import sys

    if len(sys.argv) < 2:
        print("用法: python3 dashboard_report.py <tasks_json_path> [workflow_name]")
        sys.exit(1)

    with open(sys.argv[1], "r", encoding="utf-8") as f:
        data = json.load(f)

    path = generate_dashboard(
        run_id=data.get("workflow_run_id", "demo"),
        workflow_name=sys.argv[2] if len(sys.argv) > 2 else "Demo报告",
        workflow_version="1.0.0",
        task_data=data.get("stats", {}),
        tasks=data.get("tasks", []),
        state_history=[h for t in data.get("tasks", []) for h in t.get("state_history", [])],
        execution_log=["演示模式"],
        env_rows=[],
    )
    print("✅ 看板已生成:", path)
