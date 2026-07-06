"""Meta-Agent API — 场景自适应进化接口"""
import json
import os
import sys
import time

U300 = os.environ.get("NONGMU_ROOT", "/Users/sudai/projects/农牧AI系统")
sys.path.insert(0, U300)
sys.path.insert(0, os.path.join(U300, "demo_app"))

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional

from agents.meta_agent import MetaAgent, SCENE_DB_PATH
from ..core import knowledge_base, trust_builder

# 路径常量
TEMPLATE_DIR = os.path.join(U300, "workflow_templates")

router = APIRouter()

# 全局单例
_agent: Optional[MetaAgent] = None


def get_agent() -> MetaAgent:
    global _agent
    if _agent is None:
        _agent = MetaAgent()
    return _agent


# ── 请求模型 ──

class EvolutionRequest(BaseModel):
    dataset: str = "pig"           # pig / pig_multi / poultry
    alert_type: str = "ammonia"    # ammonia / heat_stress / feeding


class GenerateRequest(BaseModel):
    dataset: str = "pig"
    alert_type: str = "ammonia"


class MutateRequest(BaseModel):
    dataset: str = "pig"
    base_workflow_id: str


class EvaluateRequest(BaseModel):
    workflow_id: str
    dataset: str = "pig"


# ── API 端点 ──

@router.get("/status")
def agent_status():
    """获取 Meta-Agent 状态"""
    agent = get_agent()
    return {
        "name": agent.name,
        "tools": agent.list_tools(),
        "scenes_count": len(agent.scene_db.list_all(100)),
        "evolution_count": len(agent.evolution_history),
    }


@router.post("/scene/extract")
def extract_scene(req: EvolutionRequest):
    """提取场景指纹"""
    agent = get_agent()
    result = agent._tool_registry.execute("extract_scene", {"dataset": req.dataset})
    if "error" in result:
        raise HTTPException(400, result["error"])
    return result


@router.post("/scene/match")
def match_scene(req: EvolutionRequest):
    """场景匹配"""
    agent = get_agent()
    result = agent._tool_registry.execute("match_scene", {"dataset": req.dataset})
    return result


@router.get("/scenes")
def list_scenes():
    """查看场景库"""
    agent = get_agent()
    return agent._tool_registry.execute("list_scenes", {})


@router.post("/generate")
def generate_workflow(req: GenerateRequest):
    """DeepSeek 生成新工作流"""
    agent = get_agent()
    result = agent._tool_registry.execute("generate_workflow", {
        "dataset": req.dataset,
        "alert_type": req.alert_type,
    })
    if "error" in result:
        raise HTTPException(400, result["error"])
    return result


@router.post("/mutate")
def mutate_workflow(req: MutateRequest):
    """基于现有模板变异"""
    agent = get_agent()
    result = agent._tool_registry.execute("mutate_workflow", {
        "dataset": req.dataset,
        "base_workflow_id": req.base_workflow_id,
    })
    if "error" in result:
        raise HTTPException(400, result["error"])
    return result


@router.post("/evaluate")
def evaluate_workflow(req: EvaluateRequest):
    """运行评估工作流"""
    agent = get_agent()
    result = agent._tool_registry.execute("evaluate_workflow", {
        "workflow_id": req.workflow_id,
        "dataset": req.dataset,
    })
    if "error" in result:
        raise HTTPException(400, result["error"])
    return result


@router.post("/evolve")
def run_evolution(req: EvolutionRequest):
    """一键进化循环：提取→匹配→生成→评估→入库"""
    agent = get_agent()
    result = agent._tool_registry.execute("run_evolution", {
        "dataset": req.dataset,
        "alert_type": req.alert_type,
    })
    if "error" in result:
        raise HTTPException(400, result["error"])
    return result


@router.get("/history")
def evolution_history(limit: int = 10):
    """进化历史"""
    agent = get_agent()
    return {
        "total": len(agent.evolution_history),
        "history": agent.evolution_history[-limit:],
    }


@router.post("/drift-check")
def detect_drift(req: EvolutionRequest):
    """场景漂移检测 + 生成优化提案"""
    agent = get_agent()
    result = agent._tool_registry.execute("detect_drift", {"dataset": req.dataset})
    if "error" in result:
        raise HTTPException(400, result["error"])
    return result


@router.get("/optimizations/pending")
def pending_optimizations():
    """待审批的优化提案"""
    agent = get_agent()
    return {
        "total": len(agent.scene_db.get_pending_optimizations()),
        "items": agent.scene_db.get_pending_optimizations(),
    }


@router.get("/optimizations/history")
def optimization_history(limit: int = 50):
    """优化历史"""
    agent = get_agent()
    return {
        "total": len(agent.scene_db.get_optimization_history(limit)),
        "items": agent.scene_db.get_optimization_history(limit),
    }


@router.post("/optimizations/{opt_id}/approve")
def approve_optimization(opt_id: str):
    """批准优化提案"""
    agent = get_agent()
    opt = agent.scene_db.decide_optimization(opt_id, "accept")
    if not opt:
        raise HTTPException(404, "优化提案不存在")
    
    # 如果批准，生成新工作流并评估
    suggested_wf = None
    eval_result = None
    try:
        gen_result = agent._tool_registry.execute("mutate_workflow", {
            "dataset": opt.get("dataset", "pig"),
            "base_workflow_id": opt.get("old_workflow_id", ""),
        })
        if "error" not in gen_result:
            suggested_wf = gen_result.get("workflow_id", "")
            # 更新 suggested_workflow_id
            with __import__('sqlite3').connect(agent.scene_db.db_path) as conn:
                conn.execute(
                    "UPDATE optimization_history SET suggested_workflow_id = ? WHERE opt_id = ?",
                    (suggested_wf, opt_id),
                )
            # 评估
            eval_result = agent._tool_registry.execute("evaluate_workflow", {
                "workflow_id": suggested_wf,
                "dataset": opt.get("dataset", "pig"),
            })
            if "error" not in eval_result:
                with __import__('sqlite3').connect(agent.scene_db.db_path) as conn:
                    conn.execute(
                        "UPDATE optimization_history SET result_score = ? WHERE opt_id = ?",
                        (eval_result.get("score", 0), opt_id),
                    )
    except Exception:
        pass
    
    return {
        "status": "approved", "opt_id": opt_id,
        "workflow_id": suggested_wf, "evaluation": eval_result,
    }


@router.post("/optimizations/{opt_id}/reject")
def reject_optimization(opt_id: str):
    """拒绝优化提案"""
    agent = get_agent()
    opt = agent.scene_db.decide_optimization(opt_id, "reject")
    if not opt:
        raise HTTPException(404, "优化提案不存在")
    return {"status": "rejected", "opt_id": opt_id}


@router.get("/optimizations/{opt_id}/compare")
def compare_optimization(opt_id: str):
    """获取优化提案的对比详情（用于流程编辑器对比视图）
    
    返回: 
    - optimization: 优化提案详情（含 changes diff）
    - current_workflow: 当前工作流模板（nodes + edges）
    - affected_nodes: 被漂移变化影响的节点类型列表
    """
    agent = get_agent()
    
    # 获取优化记录
    history = agent.scene_db.get_optimization_history(limit=500)
    opt = None
    for item in history:
        if item.get("opt_id") == opt_id:
            opt = item
            break
    
    if not opt:
        raise HTTPException(404, f"优化提案不存在: {opt_id}")
    
    # 解析 changes JSON
    changes = []
    try:
        changes = json.loads(opt.get("changes", "[]"))
    except (json.JSONDecodeError, TypeError):
        pass
    
    # 加载当前工作流模板
    old_wf_id = opt.get("old_workflow_id", "")
    current_workflow = None
    if old_wf_id:
        wf_path = os.path.join(TEMPLATE_DIR, f"{old_wf_id}.json")
        if not os.path.exists(wf_path):
            # 尝试不带扩展名
            for fname in os.listdir(TEMPLATE_DIR):
                if fname.endswith(".json") and fname.startswith(old_wf_id):
                    wf_path = os.path.join(TEMPLATE_DIR, fname)
                    break
        
        if os.path.exists(wf_path):
            try:
                with open(wf_path, "r", encoding="utf-8") as f:
                    current_workflow = json.load(f)
            except Exception:
                pass
    
    # 分析哪些节点类型受漂移影响
    affected_node_types = _analyze_affected_nodes(changes)
    
    return {
        "optimization": {
            "opt_id": opt.get("opt_id"),
            "dataset": opt.get("dataset"),
            "status": opt.get("status"),
            "drift_summary": opt.get("drift_summary"),
            "changes": changes,
            "estimated_effect": opt.get("estimated_effect"),
            "old_workflow_id": old_wf_id,
            "suggested_workflow_id": opt.get("suggested_workflow_id", ""),
            "created_at": opt.get("created_at"),
            "user_decision": opt.get("user_decision"),
        },
        "current_workflow": current_workflow,
        "affected_node_types": affected_node_types,
    }


def _create_fallback_workflow(extract_result: dict, dataset: str) -> str:
    """DeepSeek 不可用时，创建一个最小化的线形工作流"""
    import json, os, time
    
    livestock = extract_result.get("livestock", "pig")
    season = extract_result.get("season", "summer")
    wf_id = f"ammonia-{season}-{livestock}-v1"
    
    template = {
        "workflow_id": wf_id,
        "version": "1.0.0",
        "name": f"{livestock}-{season}-自动生成",
        "publish_status": "published",
        "livestock": livestock,
        "category": "ammonia",
        "nodes": [
            {"id": "t1", "type": "trigger", "label": "氨气触发", "x": 0, "y": 0, 
             "config": {"source": "environment_readings", "field": "ammonia_ppm", "comparison": "gte", "threshold": 10}},
            {"id": "c1", "type": "condition", "label": "严重度分级", "x": 0, "y": 0,
             "config": {"field": "ammonia_ppm", "branches": {"HIGH": {"comparison": "gte", "value": 14}, "MEDIUM": {"default": True}}}},
            {"id": "a1", "type": "ai", "label": "AI分析", "x": 0, "y": 0,
             "config": {"model_type": "deepseek", "alert_type": "ammonia", "output_context_key": "ai_advice"}},
            {"id": "t2", "type": "task", "label": "创建任务", "x": 0, "y": 0,
             "config": {"severity": "HIGH", "assignee": "运维人员", "output_context_key": "tasks"}},
            {"id": "r1", "type": "report", "label": "生成报告", "x": 0, "y": 0,
             "config": {"format": "dashboard", "output_dir": "output/reports/"}},
        ],
        "edges": [
            {"from": "t1", "to": "c1"},
            {"from": "c1", "to": "a1", "condition": "HIGH"},
            {"from": "c1", "to": "t2", "condition": "MEDIUM"},
            {"from": "a1", "to": "t2"},
            {"from": "t2", "to": "r1"},
        ],
    }
    
    # Save to workflow_templates
    from app.api.agents_api import TEMPLATE_DIR
    fname = f"{wf_id}.json"
    fpath = os.path.join(TEMPLATE_DIR, fname)
    with open(fpath, "w", encoding="utf-8") as f:
        json.dump(template, f, ensure_ascii=False, indent=2)
    
    return wf_id

def _analyze_affected_nodes(changes: list[dict]) -> list[str]:
    """分析漂移变化影响的节点类型
    
    规则:
    - 氨气相关变化 → trigger, condition, ai
    - 温度/湿度变化 → trigger, condition
    - 趋势/风险等级变化 → notification, approval
    """
    affected = set()
    
    for c in changes:
        field = c.get("field", "")
        if "氨气" in field:
            affected.update(["trigger", "condition", "ai", "notification"])
        elif "温度" in field or "湿度" in field or "热应激" in field:
            affected.update(["trigger", "condition"])
        elif "趋势" in field or "风险" in field:
            affected.update(["notification", "approval", "task"])
    
    return sorted(affected) if affected else ["trigger", "condition"]  # 默认


# ── 一键场景分析 ──

class AnalyzeRequest(BaseModel):
    dataset: str = "pig"
    file_path: str = ""


@router.post("/analyze")
def one_click_analyze(req: AnalyzeRequest):
    """一键场景分析：提取指纹 → 匹配场景 → 执行工作流 → 生成报告"""
    agent = get_agent()
    
    # Step 1: 提取场景指纹（优先使用上传的文件）
    file_path = req.file_path
    if file_path and not os.path.exists(file_path):
        # 尝试在 data/ 目录下解析相对路径
        alt_path = os.path.join(U300, file_path)
        if os.path.exists(alt_path):
            file_path = alt_path
    if file_path and os.path.exists(file_path):
        extract_result = agent._tool_registry.execute("extract_scene_from_file", {"file_path": file_path})
    else:
        # 尝试从 user_uploads/latest 读取
        user_env = os.path.join(U300, "data", "user_uploads", "latest", "environment_readings.csv")
        if os.path.exists(user_env):
            extract_result = agent._tool_registry.execute("extract_scene_from_file", {"file_path": user_env})
        else:
            extract_result = agent._tool_registry.execute("extract_scene", {"dataset": req.dataset})
    
    if "error" in extract_result:
        return {
            "success": False,
            "step": "extract",
            "error": extract_result["error"],
            "message": "场景指纹提取失败"
        }
    

    # 联动: 存入知识库供智能中心使用
    try:
        _fp = {**extract_result, "farm_id": extract_result.get("farm_id","unknown"), "barn_id": extract_result.get("barn_id","unknown"), "timestamp": extract_result.get("extracted_at",""), "temp_in_c": extract_result.get("temp_avg",0), "rh_in_pct": extract_result.get("humidity_avg",0), "ammonia_ppm": extract_result.get("ammonia_avg",0), "heat_index_proxy": extract_result.get("heat_index_avg",0), "temp_mean": extract_result.get("temp_avg",0), "temp_std": extract_result.get("temp_std",0), "rh_mean": extract_result.get("humidity_avg",0), "rh_std": extract_result.get("humidity_std",0), "ammonia_mean": extract_result.get("ammonia_avg",0), "ammonia_std": extract_result.get("ammonia_std",0), "temp_trend": "stable", "ammonia_trend": extract_result.get("ammonia_trend","stable")}
        knowledge_base.save_fingerprint(_fp)
    except Exception:
        pass

    # 联动: 验证历史预测（自动回溯）
    try:
        _farm = extract_result.get("farm_id", "unknown")
        _barn = extract_result.get("barn_id", "unknown")
        _current_ammonia = extract_result.get("ammonia_avg", 0)
        _current_trend = extract_result.get("ammonia_trend", "stable")
        _pending = trust_builder.get_predictions(farm_id=_farm, verified_only=False, limit=50)
        for _p in _pending:
            if _p.get("is_correct") is None and _p.get("metric") == "ammonia_ppm":
                trust_builder.verify_prediction(_p["id"], _current_ammonia, _current_trend)
    except Exception:
        pass

    match_result = agent._tool_registry.execute("match_scene", {"dataset": req.dataset})
    match_status = match_result.get("status", "")
    
    workflow_id = ""
    match_type = "none"
    scene_id = ""
    similarity = 0.0
    
    if match_status == "matched" or match_status == "neighbor_found":
        # 精确或邻近匹配 — 直接用返回的 workflow_id
        workflow_id = match_result.get("workflow_id", "")
        scene_id = match_result.get("scene_id", "")
        similarity = match_result.get("similarity", 0)
        match_type = "exact" if match_status == "matched" else "nearest"
    elif match_status == "new_scene":
        # 全新场景 — 自动调用 DeepSeek 从零生成工作流
        try:
            gen_result = agent._tool_registry.execute("generate_workflow", {
                "dataset": extract_result.get("livestock", req.dataset),
                "alert_type": "ammonia",
            })
            if "error" not in gen_result and gen_result.get("workflow_id"):
                workflow_id = gen_result.get("workflow_id", "")
                scene_id = gen_result.get("scene_id", "")
                match_type = "generated"
                match_result["generated"] = True
        except Exception:
            pass
        
        # 兜底：DeepSeek 不可用时，创建最小化默认工作流
        if not workflow_id:
            workflow_id = _create_fallback_workflow(extract_result, req.dataset)
            if workflow_id:
                match_type = "fallback"
                match_result["fallback"] = True
    
    if not workflow_id:
        return {
            "success": False,
            "step": "match",
            "error": "未找到匹配场景且自动生成失败",
            "extract": extract_result,
            "match": match_result,
            "message": "场景匹配失败，请先在 Agent 进化面板中运行「场景进化」来创建初始工作流"
        }
    
    # Step 3: 执行工作流
    from workflow_engine import WorkflowEngine
    engine = WorkflowEngine()
    try:
        engine.load_by_id(workflow_id)
        run_result = engine.run()
    except Exception as e:
        return {
            "success": False,
            "step": "run",
            "error": str(e),
            "extract": extract_result,
            "match": match_result,
            "workflow_id": workflow_id,
            "message": f"工作流执行失败: {e}"
        }
    # 联动: 记录预测到信任建设
    try:
        trust_builder.record_prediction(extract_result.get("farm_id","unknown"), extract_result.get("barn_id","unknown"), "ammonia_ppm", extract_result.get("ammonia_avg",0), extract_result.get("ammonia_trend","stable"))
    except Exception:
        pass
    
    # Step 4: 汇总结果
    return {
        "success": True,
        "step": "complete",
        "extract": {
            "livestock": extract_result.get("livestock", ""),
            "season": extract_result.get("season", ""),
            "risk_profile": extract_result.get("risk_profile", ""),
            "ammonia_avg": extract_result.get("ammonia_avg", 0),
            "temp_avg": extract_result.get("temp_avg", 0),
        },
        "match": {
            "scene_id": scene_id,
            "workflow_id": workflow_id,
            "workflow_name": match_result.get("workflow_name", workflow_id),
            "similarity": similarity,
            "match_type": match_type,
        },
        "run": {
            "total_tasks": run_result.get("total_tasks", 0),
            "closed": run_result.get("closed", 0),
            "close_rate": run_result.get("close_rate", 0),
            "report_path": run_result.get("report_path", ""),
            "run_id": run_result.get("run_id", ""),
        },
        "message": f"分析完成！场景: {scene_id} | 工作流: {workflow_id} | 任务: {run_result.get('total_tasks', 0)} 个"
    }


# ── 跨数据集对比 ──

class CompareRequest(BaseModel):
    file_a: str = ""
    file_b: str = ""


def _diff_fingerprints(fp_a: dict, fp_b: dict) -> list[dict]:
    """对比两个场景指纹的数值差异"""
    numeric_fields = [
        ("temp_avg", "温度均值(°C)"),
        ("humidity_avg", "湿度均值(%)"),
        ("ammonia_avg", "氨气均值(ppm)"),
        ("ammonia_max", "氨气最大值(ppm)"),
        ("heat_index_avg", "热应激指数"),
        ("feed_avg", "饲喂均值(kg)"),
        ("water_avg", "饮水均值(L)"),
    ]
    categorical_fields = [
        ("livestock", "畜种"),
        ("season", "季节"),
        ("ammonia_trend", "氨气趋势"),
        ("risk_profile", "风险等级"),
    ]
    
    changes = []
    
    for key, label in numeric_fields:
        va = float(fp_a.get(key, 0) or 0)
        vb = float(fp_b.get(key, 0) or 0)
        if va == 0 and vb == 0:
            continue
        if va == 0:
            va = vb
        change_pct = abs(vb - va) / max(abs(va), 0.01) * 100
        direction = "↑" if vb > va else "↓" if vb < va else "→"
        changes.append({
            "field": label,
            "key": key,
            "file_a": round(va, 2),
            "file_b": round(vb, 2),
            "change_pct": round(change_pct, 1),
            "direction": direction,
            "significant": change_pct > 10,
        })
    
    for key, label in categorical_fields:
        va = fp_a.get(key, "")
        vb = fp_b.get(key, "")
        if va and vb and va != vb:
            changes.append({
                "field": label,
                "key": key,
                "file_a": va,
                "file_b": vb,
                "change_pct": 100,
                "direction": "→",
                "significant": True,
            })
    
    return changes


@router.post("/compare")
def compare_datasets(req: CompareRequest):
    """对比两份数据集：提取指纹 → 逐字段 diff
    
    支持:
    - 两个预设数据集 (file_a="pig", file_b="pig_multi")
    - 两个上传文件路径
    - 一个预设 + 一个上传
    """
    agent = get_agent()
    
    # 解析文件路径 or 数据集名称
    def resolve_source(source: str) -> tuple[dict, str]:
        """返回 (fingerprint_dict, label)"""
        if os.path.exists(source):
            result = agent._tool_registry.execute("extract_scene_from_file", {"file_path": source})
        elif source in ("pig", "pig_multi", "poultry"):
            result = agent._tool_registry.execute("extract_scene", {"dataset": source})
        else:
            # 尝试作为 user_uploads 下的文件名
            alt_path = os.path.join(U300, "data", "uploads", source)
            if os.path.exists(alt_path):
                result = agent._tool_registry.execute("extract_scene_from_file", {"file_path": alt_path})
            else:
                raise HTTPException(400, f"无法解析数据源: {source}")
        if "error" in result:
            raise HTTPException(400, f"提取失败 ({source}): {result['error']}")
        return result, source.split("/")[-1].replace(".csv", "")
    
    fp_a, label_a = resolve_source(req.file_a)
    fp_b, label_b = resolve_source(req.file_b)
    
    changes = _diff_fingerprints(fp_a, fp_b)
    significant = [c for c in changes if c.get("significant")]
    
    return {
        "file_a": label_a,
        "file_b": label_b,
        "livestock_a": fp_a.get("livestock", ""),
        "livestock_b": fp_b.get("livestock", ""),
        "num_changes": len(changes),
        "num_significant": len(significant),
        "summary": f"共{len(changes)}项差异，其中{len(significant)}项显著变化",
        "changes": changes,
    }
