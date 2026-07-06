"""验证API — 知识库验证、用户反馈"""

from fastapi import APIRouter, HTTPException, Query
from typing import Optional
from ..core import validation

router = APIRouter()


@router.get("/status")
def validation_status():
    """获取验证模块状态"""
    return {
        "status": "ok",
        "stats": validation.get_overall_stats(),
    }


@router.post("/run")
def run_validation(
    metric: Optional[str] = Query(default=None, description="指标名称，不传则验证所有"),
    farm_id: Optional[str] = Query(default=None),
):
    """运行知识库验证"""
    if metric:
        result = validation.validate_rules_with_historical_data(
            metric=metric,
            farm_id=farm_id,
        )
    else:
        result = validation.run_full_validation(farm_id=farm_id)

    if "error" in result:
        raise HTTPException(400, result["error"])

    return result


@router.get("/history")
def get_validation_history(
    limit: int = Query(default=20, ge=1, le=100),
):
    """获取验证历史"""
    data = validation.get_validation_history(limit=limit)
    return {"count": len(data), "data": data}


@router.post("/deviation")
def analyze_deviation(
    metric: str = Query(...),
    farm_id: Optional[str] = Query(default=None),
):
    """分析预测偏差"""
    result = validation.analyze_deviation(metric=metric, farm_id=farm_id)

    if "error" in result:
        raise HTTPException(400, result["error"])

    return result


@router.get("/deviation/history")
def get_deviation_history(
    limit: int = Query(default=20, ge=1, le=100),
):
    """获取偏差分析历史"""
    data = validation.get_deviation_history(limit=limit)
    return {"count": len(data), "data": data}


# ============================================================
# 用户反馈API
# ============================================================

@router.post("/feedback")
def submit_feedback(
    user_id: str = Query(...),
    feedback_type: str = Query(...),
    suggestion_id: Optional[int] = Query(default=None),
    rating: Optional[int] = Query(default=None, ge=1, le=5),
    comment: Optional[str] = Query(default=None),
    improvement_suggestion: Optional[str] = Query(default=None),
):
    """提交用户反馈"""
    feedback_id = validation.submit_feedback(
        user_id=user_id,
        feedback_type=feedback_type,
        suggestion_id=suggestion_id,
        rating=rating,
        comment=comment,
        improvement_suggestion=improvement_suggestion,
    )

    return {"status": "submitted", "feedback_id": feedback_id}


@router.get("/feedback/stats")
def get_feedback_stats():
    """获取反馈统计"""
    return validation.get_feedback_stats()


@router.get("/feedback/suggestion/{suggestion_id}")
def get_suggestion_feedback(suggestion_id: int):
    """获取特定建议的反馈"""
    return validation.get_suggestion_feedback_stats(suggestion_id)
