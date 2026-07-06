"""渐进式验证API — 牧原模式：小范围试点→扩大→全面推广"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import List, Optional
import json
from app.core.verification_engine import VerificationEngine

router = APIRouter()


# ── 请求模型 ──

class CreatePlanRequest(BaseModel):
    workflow_old: str
    workflow_new: str
    pilot_scenarios: List[str]
    observation_days: int = 7
    rollback_threshold_close_rate: float = 5.0
    rollback_threshold_false_positive: int = 3


class RecordResultRequest(BaseModel):
    scenario_id: str
    close_rate: float
    false_positive: int
    total_tasks: int
    closed_tasks: int


class ExpandRequest(BaseModel):
    expand_scenarios: List[str]


class RollbackRequest(BaseModel):
    reason: str = ""


# ── API端点 ──

@router.post("/create")
def create_plan(req: CreatePlanRequest):
    """创建验证计划"""
    engine = VerificationEngine()
    plan = engine.create_plan(
        workflow_old=req.workflow_old,
        workflow_new=req.workflow_new,
        pilot_scenarios=req.pilot_scenarios,
        observation_days=req.observation_days,
        rollback_threshold_close_rate=req.rollback_threshold_close_rate,
        rollback_threshold_false_positive=req.rollback_threshold_false_positive
    )
    return {
        "plan_id": plan.plan_id,
        "stage": plan.stage,
        "status": plan.status,
        "message": f"验证计划已创建，试点场景: {plan.pilot_scenarios}"
    }


@router.post("/{plan_id}/start")
def start_plan(plan_id: str):
    """开始验证计划"""
    engine = VerificationEngine()
    result = engine.start_plan(plan_id)
    if "error" in result:
        raise HTTPException(400, result["error"])
    return result


@router.post("/{plan_id}/record")
def record_result(plan_id: str, req: RecordResultRequest):
    """记录验证结果"""
    engine = VerificationEngine()
    result = engine.record_result(
        plan_id=plan_id,
        scenario_id=req.scenario_id,
        close_rate=req.close_rate,
        false_positive=req.false_positive,
        total_tasks=req.total_tasks,
        closed_tasks=req.closed_tasks
    )
    if "error" in result:
        raise HTTPException(400, result["error"])
    return result


@router.get("/{plan_id}/check")
def check_rollback(plan_id: str):
    """检查是否需要回滚"""
    engine = VerificationEngine()
    result = engine.check_rollback(plan_id)
    if "error" in result:
        raise HTTPException(400, result["error"])
    return result


@router.post("/{plan_id}/rollback")
def rollback(plan_id: str, req: RollbackRequest):
    """回滚到旧版本"""
    engine = VerificationEngine()
    result = engine.rollback(plan_id, req.reason)
    if "error" in result:
        raise HTTPException(400, result["error"])
    return result


@router.post("/{plan_id}/expand")
def expand(plan_id: str, req: ExpandRequest):
    """扩大验证范围"""
    engine = VerificationEngine()
    result = engine.expand(plan_id, req.expand_scenarios)
    if "error" in result:
        raise HTTPException(400, result["error"])
    return result


@router.post("/{plan_id}/full-rollout")
def full_rollout(plan_id: str):
    """全面推广"""
    engine = VerificationEngine()
    result = engine.full_rollout(plan_id)
    if "error" in result:
        raise HTTPException(400, result["error"])
    return result


@router.get("/{plan_id}")
def get_plan(plan_id: str):
    """获取验证计划详情"""
    engine = VerificationEngine()
    result = engine.get_plan(plan_id)
    if not result:
        raise HTTPException(404, "验证计划不存在")
    return result


@router.get("/")
def list_plans(status: Optional[str] = None):
    """列出验证计划"""
    engine = VerificationEngine()
    plans = engine.list_plans(status)
    # 解析JSON字段
    for plan in plans:
        for field in ['pilot_scenarios', 'expand_scenarios']:
            if isinstance(plan.get(field), str):
                try:
                    plan[field] = json.loads(plan[field])
                except Exception:
                    plan[field] = []
    return {
        "total": len(plans),
        "plans": plans
    }
