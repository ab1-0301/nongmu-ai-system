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


@router.post("/analyze")
def one_click_analyze(req: AnalyzeRequest):
    """一键场景分析：提取指纹 → 匹配场景 → 执行工作流 → 生成报告"""
    agent = get_agent()
    
    # Step 1: 提取场景指纹
    extract_result = agent._tool_registry.execute("extract_scene", {"dataset": req.dataset})
    if "error" in extract_result:
        return {
            "success": False,
            "step": "extract",
            "error": extract_result["error"],
            "message": "场景指纹提取失败"
        }
    
    # Step 2: 场景匹配
    match_result = agent._tool_registry.execute("match_scene", {"dataset": req.dataset})
    matched_scene = match_result.get("matched") or match_result.get("nearest")
    
    if not matched_scene:
        return {
            "success": False,
            "step": "match",
            "error": "未找到匹配的场景",
            "extract": extract_result,
            "match": match_result,
            "message": "场景匹配失败，请先运行场景进化或手动创建工作流"
        }
    
    workflow_id = matched_scene.get("workflow_id", "")
    if not workflow_id:
        return {
            "success": False,
            "step": "match",
            "error": "匹配的场景未关联工作流",
            "extract": extract_result,
            "match": match_result,
            "message": "场景未绑定工作流"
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
    
    # Step 4: 汇总结果
    return {
        "success": True,
        "step": "complete",
        "extract": {
            "livestock": extract_result.get("fingerprint", {}).get("livestock", ""),
            "season": extract_result.get("fingerprint", {}).get("season", ""),
            "risk_profile": extract_result.get("fingerprint", {}).get("risk_profile", ""),
            "ammonia_avg": extract_result.get("fingerprint", {}).get("ammonia_avg", 0),
            "temp_avg": extract_result.get("fingerprint", {}).get("temp_avg", 0),
        },
        "match": {
            "scene_id": matched_scene.get("scene_id", ""),
            "workflow_id": workflow_id,
            "workflow_name": matched_scene.get("workflow_name", workflow_id),
            "similarity": match_result.get("matched_similarity") or match_result.get("nearest_similarity", 0),
            "match_type": "exact" if match_result.get("matched") else "nearest",
        },
        "run": {
            "total_tasks": run_result.get("total_tasks", 0),
            "closed": run_result.get("closed", 0),
            "close_rate": run_result.get("close_rate", 0),
            "report_path": run_result.get("report_path", ""),
            "run_id": run_result.get("run_id", ""),
        },
        "message": f"分析完成！场景: {matched_scene.get('scene_id', '')} | 工作流: {workflow_id} | 任务: {run_result.get('total_tasks', 0)} 个"
    }
