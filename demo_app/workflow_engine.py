#!/usr/bin/env python3
"""农牧AI 系统 — 可配置工作流编排引擎 (N1)

支持:
- JSON/YAML 工作流模板加载
- 参数化模板 (${parameters.xxx} 引用解析)
- 7 种节点类型: trigger/condition/ai/notification/approval/task/writeback/report
- 条件分支路由
- 执行上下文传递
- 版本注册与发布/回滚
- 端到端运行验证
"""

from __future__ import annotations

import csv
import datetime as dt
import json
import os
import random
import re
from copy import deepcopy
from pathlib import Path
from typing import Any, Optional

# 导入任务中心模块
import sys
_this_dir = os.path.dirname(os.path.abspath(__file__))
if _this_dir not in sys.path:
    sys.path.insert(0, _this_dir)
from task_center import TaskCenter

# ============================================================
# 路径常量
# ============================================================
U300_ROOT = "/Users/sudai/Projects/农牧AI系统"
DATA_DIR = os.path.join(U300_ROOT, "data", "demo_farm")
OUT_DIR = os.path.join(U300_ROOT, "demo_app", "output")
TEMPLATE_DIR = os.path.join(U300_ROOT, "workflow_templates")

# 支持多畜种数据目录
POULTRY_DATA_DIR = os.path.join(U300_ROOT, "data", "demo_poultry")
DATA_SOURCE_MAP = {"pig": DATA_DIR, "poultry": POULTRY_DATA_DIR}

# ============================================================
# 工具函数
# ============================================================

def _safe_mkdir(path: str) -> None:
    os.makedirs(path, exist_ok=True)

def _read_csv_dict(path: str) -> list[dict[str, str]]:
    with open(path, "r", encoding="utf-8") as f:
        return list(csv.DictReader(f))

def _write_json(path: str, payload: Any) -> None:
    _safe_mkdir(os.path.dirname(path))
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)

def _write_csv(path: str, rows: list[dict[str, Any]]) -> None:
    _safe_mkdir(os.path.dirname(path))
    if not rows:
        with open(path, "w", encoding="utf-8", newline="") as f:
            f.write("note\nno_rows\n")
        return
    headers: list[str] = list(dict.fromkeys(k for r in rows for k in r))
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=headers)
        w.writeheader()
        for r in rows:
            w.writerow(r)

def _now_stamp() -> str:
    return dt.datetime.now().strftime("%Y%m%d_%H%M%S_%f")

def _to_float(v: Optional[str], default: float = 0.0) -> float:
    if v is None or v == "":
        return default
    try:
        return float(v)
    except (ValueError, TypeError):
        return default

# ============================================================
# 参数解析器
# ============================================================
_PARAM_RE = re.compile(r"\$\{parameters\.(\w+)\}")

def resolve_params(template: dict, overrides: Optional[dict] = None) -> dict:
    """深拷贝模板并解析所有 ${parameters.xxx} 引用。"""
    t = deepcopy(template)
    params = dict(t.get("parameters", {}))
    if overrides:
        params.update(overrides)
    t["_resolved_params"] = params

    def _resolve(obj: Any) -> Any:
        if isinstance(obj, str):
            m = _PARAM_RE.fullmatch(obj.strip())
            if m:
                key = m.group(1)
                val = params.get(key)
                if val is None:
                    raise ValueError(f"未找到参数: {key}")
                return val
            return _PARAM_RE.sub(lambda m: str(params.get(m.group(1), m.group(0))), obj)
        elif isinstance(obj, dict):
            return {k: _resolve(v) for k, v in obj.items()}
        elif isinstance(obj, list):
            return [_resolve(v) for v in obj]
        return obj

    return _resolve(t)


def validate_workflow(template: dict) -> list[str]:
    """验证模板结构, 返回错误列表(空=通过)。"""
    errors = []
    required = ["workflow_id", "version", "name", "nodes", "edges"]
    for field in required:
        if field not in template:
            errors.append(f"缺少必需字段: {field}")
    if "nodes" in template:
        node_ids = set()
        valid_types = {"trigger","condition","ai","notification","approval","task","writeback","report"}
        for i, node in enumerate(template["nodes"]):
            nid = node.get("id")
            if not nid:
                errors.append(f"节点 {i}: 缺少 id")
            elif nid in node_ids:
                errors.append(f"节点 id 重复: {nid}")
            else:
                node_ids.add(nid)
            if node.get("type") not in valid_types:
                errors.append(f"节点 {nid}: 无效类型 '{node.get('type')}'")
    if "edges" in template:
        all_ids = {n["id"] for n in template.get("nodes", [])}
        for i, edge in enumerate(template["edges"]):
            f, t = edge.get("from"), edge.get("to")
            if f and f not in all_ids:
                errors.append(f"边 {i}: from '{f}' 不存在")
            if t and t not in all_ids:
                errors.append(f"边 {i}: to '{t}' 不存在")
    return errors

# ============================================================
# 执行上下文
# ============================================================
class WorkflowContext:
    def __init__(self, run_id: str, template: dict):
        self.run_id = run_id
        self.template = template
        self.data: dict[str, Any] = {}
        self.logs: list[str] = []
        self.outputs: dict[str, dict] = {}
        self.executed_nodes: list[str] = []
        self.branch_results: dict[str, dict] = {}

    def log(self, msg: str):
        self.logs.append(f"[{_now_stamp()}] {msg}")

    def set(self, key: str, value: Any):
        self.data[key] = value

    def get(self, key: str) -> Any:
        return self.data.get(key)

# ============================================================
# 节点执行器
# ============================================================
class NodeExecutor:
    def __init__(self, ctx: WorkflowContext):
        self.ctx = ctx

    def execute(self, node: dict) -> dict:
        node_type = node["type"]
        config = node.get("config", {})
        node_id = node["id"]
        executors = {
            "trigger": self._exec_trigger,
            "condition": self._exec_condition,
            "ai": self._exec_ai,
            "notification": self._exec_notification,
            "approval": self._exec_approval,
            "task": self._exec_task,
            "writeback": self._exec_writeback,
            "report": self._exec_report,
        }
        fn = executors.get(node_type)
        if fn is None:
            raise ValueError(f"未知节点类型: {node_type}")
        self.ctx.log(f"节点 [{node_id}] ({node_type})")
        result = fn(node_id, config)
        self.ctx.outputs[node_id] = result
        self.ctx.executed_nodes.append(node_id)
        return result

    def _exec_trigger(self, node_id: str, config: dict) -> dict:
        source = config.get("source", "environment_readings")

        # 支持多场多圈舍: 可配置 farm_id / barn_id / livestock 筛选
        farm_filter = config.get("farm_id")
        barn_filter = config.get("barn_id")
        livestock = config.get("livestock", "pig")
        data_dir = DATA_SOURCE_MAP.get(livestock, DATA_DIR)

        # 数据来源路径: 优先多场, 回退单场, 再回退家禽
        multi_path = os.path.join(U300_ROOT, "data", "demo_farm_multi", "environment_readings_daily.csv")
        single_path = os.path.join(data_dir, "environment_readings_daily.csv")
        poultry_path = os.path.join(POULTRY_DATA_DIR, "environment_readings_daily.csv")

        if source == "environment_readings":
            if os.path.exists(multi_path) and livestock == "pig":
                path = multi_path
            elif os.path.exists(poultry_path) and livestock == "poultry":
                path = poultry_path
            else:
                path = single_path
        elif source == "feeding":
            if livestock == "poultry" and os.path.exists(os.path.join(POULTRY_DATA_DIR, "feeding_daily.csv")):
                path = os.path.join(POULTRY_DATA_DIR, "feeding_daily.csv")
            else:
                path = os.path.join(data_dir, "feeding_daily.csv")
        elif source == "alerts_csv":
            path = os.path.join(data_dir, "alerts_daily.csv")
        else:
            path = single_path

        # 支持多字段触发规则 (fields + rules, OR 逻辑)
        fields_config = config.get("fields")
        rules_list = config.get("rules")
        if fields_config and rules_list:
            # 多字段 OR 触发模式
            pass  # handled below
        else:
            # 单字段触发模式(兼容旧模板)
            field = config.get("field")
            comparison = config.get("comparison", "gte")

        rows = _read_csv_dict(path)

        # farm/barn 筛选
        if farm_filter:
            rows = [r for r in rows if r.get("farm_id") == farm_filter]
        if barn_filter:
            rows = [r for r in rows if r.get("barn_id") == barn_filter]

        # 保存全部行到上下文
        self.ctx.set("environment_rows", rows)

        # 多字段 OR 触发 vs 单字段触发
        if fields_config and rules_list:
            # OR 逻辑: 任一字段满足规则即触发
            logic = config.get("logic", "OR")
            threshold_val = 0
            third_field_val = None
            filtered = []
            for r in rows:
                matched = False
                for rule in rules_list:
                    fld = rule.get("field")
                    cmp = rule.get("comparison", "gte")
                    thr = float(rule.get("threshold", 0))
                    raw = r.get(fld, "")
                    if raw == "" or raw is None:
                        continue
                    val = _to_float(raw)
                    ok = (cmp == "gte" and val >= thr) or (cmp == "gt" and val > thr) or (cmp == "lt" and val < thr) or (cmp == "eq" and val == thr)
                    if ok:
                        matched = True
                        threshold_val = thr
                        third_field_val = fld
                        break
                if matched:
                    item = dict(r)
                    item["_trigger_field"] = third_field_val or fields_config[0]
                    item["_trigger_value"] = _to_float(r.get(third_field_val or fields_config[0], 0))
                    item["_threshold"] = threshold_val
                    filtered.append(item)
        else:
            field = config.get("field", "")
            comparison = config.get("comparison", "gte")
            threshold = float(config.get("threshold", 0))

            valid_rows = []
            skipped_missing = 0
            for r in rows:
                raw = r.get(field, "")
                if raw == "" or raw is None:
                    skipped_missing += 1
                    continue
                valid_rows.append(r)
            if skipped_missing > 0:
                self.ctx.log(f"  ⚠️ 跳过 {skipped_missing} 条缺失记录 (字段={field})")

            filtered = []
            for r in valid_rows:
                val = _to_float(r.get(field))
                ok = (comparison == "gte" and val >= threshold) or (comparison == "gt" and val > threshold) or (comparison == "lt" and val < threshold) or (comparison == "eq" and val == threshold)
                if ok:
                    item = dict(r)
                    item["_trigger_field"] = field
                    item["_trigger_value"] = val
                    item["_threshold"] = threshold
                    filtered.append(item)
        output_key = config.get("output_context_key", "alerts")
        self.ctx.set(output_key, filtered)
        trigger_threshold = threshold if "threshold" in dir() else "OR规则"
        self.ctx.log(f"  触发 → {len(filtered)} 条 (阈值={trigger_threshold})")
        return {"count": len(filtered)}

    def _exec_condition(self, node_id: str, config: dict) -> dict:
        alerts = self.ctx.get("alerts") or []
        field = config.get("field")
        branches: dict = config.get("branches", {})
        branch_results = {}
        all_branch_alerts = {bk: [] for bk in branches}
        for alert in alerts:
            val = _to_float(alert.get(field))
            matched = False
            for bk, rule in branches.items():
                if rule.get("default"):
                    all_branch_alerts[bk].append(alert)
                    matched = True
                    break
                op = rule.get("comparison", "gte")
                bv = float(rule.get("value", 0))
                if (op == "gte" and val >= bv) or (op == "gt" and val > bv):
                    all_branch_alerts[bk].append(alert)
                    matched = True
                    break
            if not matched:
                for bk, br in branches.items():
                    if br.get("default"):
                        all_branch_alerts[bk].append(alert)
                        break
        for bk, alist in all_branch_alerts.items():
            branch_results[bk] = alist
            self.ctx.set(f"alerts_{bk}", alist)
            self.ctx.log(f"  分支 [{bk}]: {len(alist)} 条")
        self.ctx.branch_results[node_id] = branch_results
        return {"branches": {k: len(v) for k, v in branch_results.items()}}

    def _exec_ai(self, node_id: str, config: dict) -> dict:
        model_type = config.get("model_type", "rule")
        rules: dict = config.get("rules", {})
        current_branch = self.ctx.data.get("_current_branch", "MEDIUM")
        output_key = config.get("output_context_key", "ai_advice")

        if model_type == "deepseek":
            # DeepSeek AI 模式
            from deepseek_ai import analyze_ammonia, analyze_heat_stress

            env_rows = self.ctx.get("environment_rows") or []
            field = config.get("field", "ammonia_ppm")
            thresholds = {
                "medium": float(config.get("threshold_medium", 12)),
                "high": float(config.get("threshold_high", 14)),
            }

            values = []
            for r in env_rows:
                v = r.get(field)
                if v and v != "":
                    try:
                        values.append(float(v))
                    except (ValueError, TypeError):
                        pass

            if not values or len(values) < 3:
                self.ctx.log("  AI [deepseek] → 数据不足，回退规则模式")
                advice = rules.get(current_branch, rules.get("MEDIUM", "无可用建议"))
                self.ctx.set(output_key, {"branch": current_branch, "advice": advice, "model_type": "rule_fallback"})
                return {"advice": advice, "branch": current_branch, "model_type": "rule_fallback"}

            alert_type = config.get("alert_type", "ammonia")
            if alert_type == "heat_stress":
                result = analyze_heat_stress(values, thresholds)
            else:
                result = analyze_ammonia(values, thresholds)

            self.ctx.log(f"  AI [deepseek] → {result['method']} | 均值={result['avg']} | 超标={result.get('over_days','?')}天")
            self.ctx.set(output_key, {
                "branch": current_branch,
                "advice": result["advice"],
                "model_type": "deepseek",
                "method": result["method"],
                "avg": result["avg"],
                "max": result["max"],
                "over_days": result.get("over_days", 0),
            })
            return {"model_type": "deepseek", "method": result["method"], "advice_preview": result["advice"][:100]}

        elif model_type == "statistical":
            # 统计模型模式
            from models import zscore_anomaly, deviation_detector, model_summary

            # 从alerts获取数值列表
            alerts = self.ctx.get("alerts") or []
            field = config.get("field", "ammonia_ppm")

            # 从环境数据提取时间序列
            env_rows = self.ctx.get("environment_rows") or []
            if not env_rows:
                # fallback: try reading from context
                env_rows = []
            values = []
            for r in env_rows:
                v = r.get(field)
                if v and v != "":
                    try:
                        values.append(float(v))
                    except (ValueError, TypeError):
                        pass

            # 如果无数据则fallback到规则
            if not values or len(values) < 7:
                self.ctx.log(f"  AI [statistical] → 数据不足({len(values)}点)，回退到规则模式")
                advice = rules.get(current_branch, rules.get("MEDIUM", "无可用建议"))
                self.ctx.set(output_key, {"branch": current_branch, "advice": advice, "model_type": "rule_fallback"})
                return {"advice": advice, "branch": current_branch, "model_type": "rule_fallback"}

            method = config.get("statistical_method", "zscore")
            window = int(config.get("window", 7))
            threshold = float(config.get("statistical_threshold", 2.0))

            if method == "deviation":
                results = deviation_detector(values, window=window, deviation_pct=threshold)
            else:
                results = zscore_anomaly(values, window=window, threshold=threshold)

            summary = model_summary(results, method)
            latest = results[-1] if results else {}

            self.ctx.log(
                f"  AI [statistical/{method}] → {summary['anomalies_detected']}/{summary['samples']} "
                f"异常({summary['anomaly_rate']}%) | 最新: z={latest.get('zscore', 'N/A')}"
            )

            self.ctx.set(output_key, {
                "branch": current_branch,
                "advice": f"统计模型({method})检测到 {summary['anomaly_rate']}% 异常率，请关注",
                "model_type": "statistical",
                "method": method,
                "summary": summary,
                "latest": latest,
            })
            return {"model_type": "statistical", "method": method, "summary": summary}

        # 规则模式（原有逻辑）
        advice = rules.get(current_branch, rules.get("MEDIUM", "无可用建议"))
        self.ctx.set(output_key, {"branch": current_branch, "advice": advice, "model_type": "rule"})
        self.ctx.log(f"  AI建议 [rule/{current_branch}]: {advice[:50]}...")
        return {"advice": advice, "branch": current_branch, "model_type": "rule"}

    def _exec_notification(self, node_id: str, config: dict) -> dict:
        msg_tmpl = config.get("message_template", "通知")
        alerts = self.ctx.get("alerts_HIGH") or self.ctx.get("alerts") or []
        tasks = self.ctx.get("tasks") or []
        msg = msg_tmpl
        if alerts:
            a = alerts[0]
            msg = msg.replace("{value}", str(a.get("_trigger_value", "?")))
            msg = msg.replace("{barn_id}", str(a.get("barn_id", "?")))
        msg = msg.replace("{task_ids}", ", ".join([t.get("task_id","") for t in tasks[:5]]))
        self.ctx.log(f"  🔔 通知: {msg[:80]}...")
        return {"message": msg}

    def _exec_approval(self, node_id: str, config: dict) -> dict:
        self.ctx.log("  审批 → 自动通过 (Demo)")
        return {"approved": True}

    def _exec_task(self, node_id: str, config: dict) -> dict:
        """任务节点: 通过 TaskCenter 创建增强任务(含状态机+时间戳)"""
        assignee = config.get("assignee", "值班人员")
        title_tmpl = config.get("title_template", "处置任务")
        suggestion = config.get("suggestion", "")
        severity_from_branch = config.get("severity_from_branch", False)
        current_branch = self.ctx.data.get("_current_branch", "MEDIUM")
        alerts_key = f"alerts_{current_branch}" if current_branch else "alerts"
        alerts = self.ctx.get(alerts_key) or self.ctx.get("alerts") or []

        tc = self.ctx.get("task_center")
        if tc is None:
            raise RuntimeError("TaskCenter 未初始化, 请先在工作流中注入 task_center")

        created = 0
        for alert in alerts:
            severity = current_branch if severity_from_branch else config.get("severity", "MEDIUM")
            tc.create_task(
                date=alert.get("date", ""),
                farm_id=alert.get("farm_id", ""),
                barn_id=alert.get("barn_id", ""),
                alert_type=alert.get("alert_type", "AMMONIA_HIGH"),
                severity=severity,
                title=f"{title_tmpl}（{severity}）",
                assignee=assignee,
                suggestion=suggestion,
                source_data={
                    "trigger_field": alert.get("_trigger_field", ""),
                    "trigger_value": alert.get("_trigger_value", ""),
                    "threshold": alert.get("_threshold", ""),
                },
            )
            created += 1

        self.ctx.log(f"  任务 +{created} (共 {len(tc)} 个) [TaskCenter增强模型]")
        return {"created": created, "total": len(tc)}

    def _exec_writeback(self, node_id: str, config: dict) -> dict:
        """回写节点: 通过 TaskCenter 模拟完整处置(OPEN→IN_PROGRESS→CLOSED)"""
        close_rate = float(config.get("close_rate", 0.9))
        actions = config.get("actions", ["已处理"])

        tc = self.ctx.get("task_center")
        if tc is None:
            raise RuntimeError("TaskCenter 未初始化")

        stats = tc.simulate_disposition(close_rate=close_rate, actions=actions)
        self.ctx.log(
            f"  回写 {stats['total']} 条 → "
            f"处理中 {stats['in_progress']}, 已关闭 {stats['closed']}"
            f" (闭环率: {round(stats['closed']/max(stats['total'],1)*100,1)}%)"
        )

        # 保存流转日志到上下文
        self.ctx.set("state_history", tc.state_history_all())
        return stats

    def _exec_report(self, node_id: str, config: dict) -> dict:
        """报告节点: 使用 N3 交互式看板生成器"""
        title = config.get("title", "农牧AI 处置报告")
        output_dir = config.get("output_dir", "output/reports/")

        tc = self.ctx.get("task_center")
        ai_advice = self.ctx.get("ai_advice") or {}
        env_path = os.path.join(DATA_DIR, "environment_readings_daily.csv")
        # N4: 优先使用多场数据
        multi_env = os.path.join(U300_ROOT, "data", "demo_farm_multi", "environment_readings_daily.csv")
        if os.path.exists(multi_env):
            env_path = multi_env
        env_rows = _read_csv_dict(env_path) if os.path.exists(env_path) else []
        run_id = self.ctx.run_id

        # N3 看板: 调用新的 dashboard_report 模块
        from dashboard_report import generate_dashboard

        report_path = generate_dashboard(
            run_id=run_id,
            workflow_name=self.ctx.template.get("name", "工作流"),
            workflow_version=self.ctx.template.get("version", "1.0.0"),
            task_data=tc.stats(),
            tasks=[t.to_dict() for t in tc.get_all()],
            state_history=tc.state_history_all(),
            execution_log=self.ctx.logs,
            env_rows=env_rows,
            ai_advice=ai_advice if ai_advice else None,
        )

        self.ctx.log(f"  报告 → {report_path}")
        return {"report_path": report_path, "format": "dashboard"}

# ============================================================
# 工作流引擎
# ============================================================
class WorkflowEngine:
    def __init__(self):
        self.ctx: Optional[WorkflowContext] = None
        self.template: Optional[dict] = None

    def _list_published(self) -> list[dict]:
        """列出所有已发布的工作流"""
        workflows = []
        registry_path = os.path.join(TEMPLATE_DIR, "registry.json")
        if os.path.exists(registry_path):
            with open(registry_path, "r", encoding="utf-8") as f:
                registry = json.load(f)
            for entry in registry.get("workflows", []):
                if entry.get("published"):
                    workflows.append(entry)
        if not workflows:
            # Fallback: scan template dir
            for fname in os.listdir(TEMPLATE_DIR):
                if fname.startswith("._"):
                    continue
                if fname.endswith(".json") and fname not in ("schema.json", "registry.json"):
                    path = os.path.join(TEMPLATE_DIR, fname)
                    try:
                        with open(path, "r") as f:
                            t = json.load(f)
                        workflows.append({
                            "workflow_id": t.get("workflow_id"),
                            "name": t.get("name"),
                            "version": t.get("version"),
                            "file": fname,
                            "published": t.get("publish_status") == "published",
                        })
                    except Exception:
                        continue
        return workflows

    def load_template(self, template_path: str, param_overrides: Optional[dict] = None) -> dict:
        with open(template_path, "r", encoding="utf-8") as f:
            raw = json.load(f)
        errors = validate_workflow(raw)
        if errors:
            raise ValueError("模板验证失败:\n" + "\n".join(f"  - {e}" for e in errors))
        self.template = resolve_params(raw, param_overrides)
        return self.template

    def load_by_id(self, workflow_id: str, param_overrides: Optional[dict] = None) -> dict:
        registry_path = os.path.join(TEMPLATE_DIR, "registry.json")
        if os.path.exists(registry_path):
            with open(registry_path, "r", encoding="utf-8") as f:
                registry = json.load(f)
            for entry in registry.get("workflows", []):
                if entry["workflow_id"] == workflow_id and entry.get("published"):
                    path = os.path.join(TEMPLATE_DIR, entry["file"])
                    if os.path.exists(path):
                        return self.load_template(path, param_overrides)
        for fname in os.listdir(TEMPLATE_DIR):
            if fname.startswith("._"):
                continue
            if fname.endswith(".json") and fname not in ("schema.json", "registry.json"):
                path = os.path.join(TEMPLATE_DIR, fname)
                try:
                    with open(path, "r") as f:
                        t = json.load(f)
                    if t.get("workflow_id") == workflow_id:
                        return self.load_template(path, param_overrides)
                except Exception:
                    continue
        raise FileNotFoundError(f"未找到工作流: {workflow_id}")

    def _get_next_nodes(self, node_id: str, edges: list[dict]) -> list[tuple[str, Optional[str]]]:
        return [(e["to"], e.get("condition")) for e in edges if e["from"] == node_id]

    def run(self) -> dict:
        if self.template is None:
            raise RuntimeError("请先 load_template() 或 load_by_id()")
        run_id = _now_stamp()
        started_at = dt.datetime.now().isoformat(timespec="seconds")
        self.ctx = WorkflowContext(run_id, self.template)

        # 初始化 N2 TaskCenter (增强任务模型, 状态机, 流转日志)
        task_center = TaskCenter(run_id)
        self.ctx.set("task_center", task_center)

        executor = NodeExecutor(self.ctx)
        nodes = {n["id"]: n for n in self.template["nodes"]}
        edges = self.template.get("edges", [])
        self.ctx.log(f"启动: {self.template['name']} v{self.template['version']}")

        start_id = None
        for n in self.template["nodes"]:
            if n["type"] == "trigger":
                start_id = n["id"]
                break
        if start_id is None:
            raise ValueError("工作流中没有 trigger 节点")

        visited = set()
        queue = [(start_id, None)]

        while queue:
            node_id, branch_ctx = queue.pop(0)
            if node_id in visited:
                continue
            node = nodes.get(node_id)
            if node is None:
                visited.add(node_id)
                continue
            if branch_ctx:
                self.ctx.data["_current_branch"] = branch_ctx
            executor.execute(node)
            visited.add(node_id)
            next_nodes = self._get_next_nodes(node_id, edges)
            if node["type"] == "condition":
                branch_results = self.ctx.branch_results.get(node_id, {})
                for bk in branch_results:
                    for target, cond in next_nodes:
                        if cond is None or cond == bk:
                            queue.append((target, bk))
            else:
                for target, cond in next_nodes:
                    queue.append((target, cond or self.ctx.data.get("_current_branch")))

        return self._write_outputs(run_id, started_at)

    def _write_outputs(self, run_id: str, started_at: str) -> dict:
        """通过 TaskCenter 导出增强任务数据 + 流转日志"""
        tc = self.ctx.get("task_center")
        # 若工作流没有回写节点，自动模拟闭环处置（默认90%闭环率）
        _node_types = {n["id"]: n["type"] for n in self.template.get("nodes", [])}
        _has_writeback = any(_node_types.get(nid) == "writeback" for nid in self.ctx.executed_nodes)
        if not _has_writeback and len(tc) > 0:
            tc.simulate_disposition(close_rate=0.9)
        tasks_out = tc.export_csv()
        feedback_out = tc.export_csv(
            os.path.join(OUT_DIR, "feedback_" + run_id + ".csv")
        )
        state_log = tc.export_state_log()
        json_out = tc.export_json()

        # 构建反馈 CSV (从 Task 对象提取关键字段)
        all_tasks = tc.get_all()
        import csv as _csv
        fb_rows = []
        for t in all_tasks:
            fb_rows.append({
                "task_id": t.task_id, "date": t.date, "farm_id": t.farm_id,
                "barn_id": t.barn_id, "alert_type": t.alert_type,
                "severity": t.severity, "status": t.status, "result": t.result,
                "action_taken": t.action_taken, "operator": t.operator,
                "created_at": t.created_at, "closed_at": t.closed_at,
            })
        _safe_mkdir(os.path.dirname(feedback_out))
        with open(feedback_out, "w", encoding="utf-8", newline="") as f:
            w = _csv.DictWriter(f, fieldnames=list(fb_rows[0].keys()) if fb_rows else ["note"])
            w.writeheader()
            for r in fb_rows:
                w.writerow(r)

        run_meta_out = os.path.join(OUT_DIR, "reports", f"run_{run_id}.json")
        log_out = os.path.join(OUT_DIR, "reports", f"workflow_log_{run_id}.txt")

        _write_json(run_meta_out, {
            "run_id": run_id,
            "workflow_id": self.template.get("workflow_id"),
            "workflow_name": self.template.get("name"),
            "version": self.template.get("version"),
            "executed_nodes": self.ctx.executed_nodes,
            "task_center_stats": tc.stats(),
            "counts": {"tasks": len(tc), "state_transitions": len(tc.state_history_all())},
            "status": "completed",
            "started_at": started_at,
            "finished_at": dt.datetime.now().isoformat(timespec="seconds"),
        })
        Path(log_out).write_text("\n".join(self.ctx.logs), encoding="utf-8")

        stats = tc.stats()
        print(f"\n✅ 工作流执行完成: {run_id}")
        print(f"   任务总数: {stats['total']} | 待处理: {stats['by_status'].get('OPEN',0)} | 处理中: {stats['by_status'].get('IN_PROGRESS',0)} | 已关闭: {stats['by_status'].get('CLOSED',0)}")
        print(f"   闭环率: {stats['close_rate']}%")
        print(f"   任务表: {tasks_out}")
        print(f"   回写表: {feedback_out}")
        print(f"   流转日志: {state_log}")
        print(f"   任务JSON: {json_out}")
        print(f"   日志: {log_out}")

        return {
            "run_id": run_id,
            "workflow_id": self.template.get("workflow_id"),
            "total_tasks": stats["total"],
            "closed": stats["by_status"].get("CLOSED", 0),
            "close_rate": stats["close_rate"],
            "state_transitions": len(tc.state_history_all()),
        }

# ============================================================
# 版本注册
# ============================================================
def update_registry():
    registry = {"version": "1", "updated": _now_stamp(), "workflows": []}
    for fname in sorted(os.listdir(TEMPLATE_DIR)):
        if fname.startswith("._"):
            continue
        if not fname.endswith(".json") or fname in ("schema.json", "registry.json"):
            continue
        path = os.path.join(TEMPLATE_DIR, fname)
        with open(path, "r", encoding="utf-8") as f:
            t = json.load(f)
        registry["workflows"].append({
            "workflow_id": t.get("workflow_id"),
            "version": t.get("version"),
            "name": t.get("name"),
            "category": t.get("category"),
            "file": fname,
            "published": t.get("publish_status") == "published",
        })
    reg_path = os.path.join(TEMPLATE_DIR, "registry.json")
    _write_json(reg_path, registry)
    print(f"Registry 已更新: {reg_path}")
    print(f"  流程: {[w['workflow_id'] for w in registry['workflows']]}")
    return registry

# ============================================================
# CLI
# ============================================================
if __name__ == "__main__":
    import sys
    if len(sys.argv) < 2:
        print("用法:")
        print("  python3 workflow_engine.py run <workflow_id>")
        print("  python3 workflow_engine.py registry")
        print("  python3 workflow_engine.py list")
        sys.exit(0)
    cmd = sys.argv[1]
    if cmd == "run":
        wf_id = sys.argv[2] if len(sys.argv) > 2 else "ammonia-alert-v1"
        engine = WorkflowEngine()
        engine.load_by_id(wf_id)
        result = engine.run()
        print(f"\n结果: {json.dumps(result, ensure_ascii=False, indent=2)}")
    elif cmd == "registry":
        update_registry()
    elif cmd == "list":
        for fname in sorted(os.listdir(TEMPLATE_DIR)):
            if fname.startswith("._"):
                continue
            if fname.endswith(".json") and fname not in ("schema.json", "registry.json"):
                path = os.path.join(TEMPLATE_DIR, fname)
                with open(path, "r") as f:
                    t = json.load(f)
                status = "✅" if t.get("publish_status") == "published" else "📝"
                print(f"  {status} {t['workflow_id']:30s} v{t.get('version','?'):8s} {t.get('name','')}")
