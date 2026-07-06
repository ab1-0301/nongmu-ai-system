"""知识库API — 场景指纹、聚类、规则查询"""

from fastapi import APIRouter, HTTPException, Query
from typing import Optional
from ..core import knowledge_base

router = APIRouter()


@router.get("/status")
def knowledge_status():
    """获取知识库状态"""
    return {
        "status": "ok",
        "stats": knowledge_base.get_stats(),
    }


@router.get("/fingerprints")
def get_fingerprints(
    farm_id: Optional[str] = Query(default=None),
    barn_id: Optional[str] = Query(default=None),
    cluster_id: Optional[int] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
):
    """查询场景指纹"""
    data = knowledge_base.get_fingerprints(
        farm_id=farm_id,
        barn_id=barn_id,
        cluster_id=cluster_id,
        limit=limit,
    )
    return {"count": len(data), "data": data}


@router.get("/clusters")
def get_clusters():
    """获取聚类中心"""
    data = knowledge_base.get_clusters()
    return {"count": len(data), "data": data}


@router.post("/clusters/run")
def run_clustering(n_clusters: int = Query(default=5, ge=2, le=20)):
    """运行聚类算法"""
    result = knowledge_base.run_clustering(n_clusters=n_clusters)
    return result


@router.get("/rules")
def get_rules(farm_id: Optional[str] = Query(default=None)):
    """获取生成的规则"""
    data = knowledge_base.get_rules(farm_id=farm_id)
    return {"count": len(data), "data": data}


@router.post("/rules/generate")
def generate_rules(farm_id: Optional[str] = Query(default=None)):
    """自动生成规则"""
    rules = knowledge_base.generate_rules(farm_id=farm_id)
    return {
        "generated": len(rules),
        "rules": rules,
    }
