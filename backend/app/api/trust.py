"""信任建设API — AI建议、置信度、预测回溯"""

from fastapi import APIRouter, HTTPException, Query
from typing import Optional
from ..core import trust_builder

router = APIRouter()


@router.get("/status")
def trust_status():
    """获取信任建设状态"""
    return {
        "status": "ok",
        "overall": trust_builder.get_overall_accuracy(),
    }


@router.get("/suggestions")
def get_suggestions(
    farm_id: Optional[str] = Query(default=None),
    status: Optional[str] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
):
    """查询AI建议"""
    data = trust_builder.get_suggestions(
        farm_id=farm_id,
        status=status,
        limit=limit,
    )
    return {"count": len(data), "data": data}


@router.post("/suggestions/{suggestion_id}/update")
def update_suggestion(
    suggestion_id: int,
    status: str = Query(...),
    user_action: Optional[str] = Query(default=None),
):
    """更新建议状态"""
    trust_builder.update_suggestion_status(
        suggestion_id=suggestion_id,
        status=status,
        user_action=user_action,
    )
    return {"status": "updated", "id": suggestion_id}


@router.get("/accuracy")
def get_accuracy_stats(metric: Optional[str] = Query(default=None)):
    """获取准确率统计"""
    stats = trust_builder.get_accuracy_stats(metric=metric)
    overall = trust_builder.get_overall_accuracy()
    return {
        "overall": overall,
        "by_metric": stats,
    }


@router.get("/predictions")
def get_predictions(
    farm_id: Optional[str] = Query(default=None),
    verified_only: bool = Query(default=False),
    limit: int = Query(default=100, ge=1, le=500),
):
    """获取预测记录"""
    data = trust_builder.get_predictions(
        farm_id=farm_id,
        verified_only=verified_only,
        limit=limit,
    )
    return {"count": len(data), "data": data}


@router.post("/predictions/verify")
def verify_prediction(
    prediction_id: int = Query(...),
    actual_value: float = Query(...),
    actual_direction: str = Query(...),
):
    """验证预测结果"""
    trust_builder.verify_prediction(
        prediction_id=prediction_id,
        actual_value=actual_value,
        actual_direction=actual_direction,
    )
    return {"status": "verified", "id": prediction_id}
