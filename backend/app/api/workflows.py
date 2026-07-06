"""工作流管理 API"""
import os, sys, json, datetime as dt

from app.core.config import BASE_DIR as U300
DEMO = os.path.join(U300, "demo_app")
TEMPLATE_DIR = os.path.join(U300, "workflow_templates")
sys.path.insert(0, DEMO)

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from pydantic import BaseModel
from typing import Optional
from workflow_engine import WorkflowEngine, update_registry
from app.core.auth import require_roles

router = APIRouter()


def _iter_templates() -> list[tuple[str, dict]]:
    templates = []
    for fname in sorted(os.listdir(TEMPLATE_DIR)):
        if fname.startswith("._") or not fname.endswith(".json") or fname in ("schema.json", "registry.json"):
            continue
        fpath = os.path.join(TEMPLATE_DIR, fname)
        with open(fpath, "r", encoding="utf-8") as f:
            data = json.load(f)
        templates.append((fname, data))
    return templates


def _is_published(template: dict) -> bool:
    return template.get("publish_status") == "published" or bool(template.get("published"))


def _template_summary(fname: str, template: dict) -> dict:
    return {
        "workflow_id": template.get("workflow_id"),
        "version": template.get("version", "1.0.0"),
        "name": template.get("name", fname.replace(".json", "")),
        "category": template.get("category"),
        "file": fname,
        "published": _is_published(template),
        "publish_status": template.get("publish_status", "draft"),
        "description": template.get("description", ""),
        "livestock": template.get("livestock", "pig"),
    }


class WorkflowRunRequest(BaseModel):
    workflow_id: str
    params: Optional[dict] = None


@router.get("/")
def list_workflows():
    """列出所有工作流，已发布的排在前面"""
    items = [_template_summary(fname, data) for fname, data in _iter_templates()]
    return sorted(items, key=lambda item: (not item["published"], item["workflow_id"] or ""))


@router.get("/registry")
def get_registry():
    """获取注册表"""
    reg_path = os.path.join(TEMPLATE_DIR, "registry.json")
    if os.path.exists(reg_path):
        with open(reg_path, "r") as f:
            return json.load(f)
    return {"error": "registry not found"}


@router.post("/registry/refresh")
def refresh_registry(_: dict = Depends(require_roles("admin", "operator"))):
    """刷新注册表"""
    return update_registry()


@router.get("/{workflow_id}")
def get_workflow(workflow_id: str):
    """获取单个工作流模板详情"""
    for _, data in _iter_templates():
        if data.get("workflow_id") == workflow_id:
            return data
    raise HTTPException(404, f"Workflow not found: {workflow_id}")


@router.post("/{workflow_id}/run")
def run_workflow(
    workflow_id: str,
    req: Optional[WorkflowRunRequest] = None,
    _: dict = Depends(require_roles("admin", "operator")),
):
    """运行指定工作流"""
    engine = WorkflowEngine()
    try:
        engine.load_by_id(workflow_id, req.params if req else None)
    except Exception as e:
        raise HTTPException(404, str(e))
    result = engine.run()
    return result


@router.post("/")
async def upload_workflow(
    file: UploadFile = File(...),
    _: dict = Depends(require_roles("admin", "operator")),
):
    """上传JSON模板创建新工作流"""
    content = await file.read()
    data = json.loads(content)
    wf_id = data.get("workflow_id", file.filename.replace(".json", ""))
    fname = wf_id + ".json"
    fpath = os.path.join(TEMPLATE_DIR, fname)
    with open(fpath, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    update_registry()
    return {"workflow_id": wf_id, "file": fname, "status": "created"}


@router.delete("/{workflow_id}")
def delete_workflow(workflow_id: str, _: dict = Depends(require_roles("admin", "operator"))):
    """删除工作流模板"""
    for fname, data in _iter_templates():
        if data.get("workflow_id") == workflow_id:
            fpath = os.path.join(TEMPLATE_DIR, fname)
            os.remove(fpath)
            update_registry()
            return {"deleted": workflow_id}
    raise HTTPException(404, f"Workflow not found: {workflow_id}")


@router.post("/create")
def create_workflow_from_payload(data: dict, _: dict = Depends(require_roles("admin", "operator"))):
    """创建新工作流"""
    import uuid
    workflow_id = data.get("workflow_id") or f"wf_{uuid.uuid4().hex[:8]}"
    
    template = {
        "workflow_id": workflow_id,
        "version": data.get("version", "1.0.0"),
        "name": data.get("name", "新工作流"),
        "description": data.get("description", ""),
        "livestock": data.get("livestock", "pig"),
        "category": data.get("category", "custom"),
        "parameters": data.get("parameters", {}),
        "nodes": data.get("nodes", []),
        "edges": data.get("edges", []),
        "publish_status": "draft",
        "created_at": dt.datetime.now().isoformat(),
    }
    
    fname = workflow_id + ".json"
    fpath = os.path.join(TEMPLATE_DIR, fname)
    
    if os.path.exists(fpath):
        raise HTTPException(409, f"工作流已存在: {workflow_id}")
    
    with open(fpath, "w", encoding="utf-8") as f:
        json.dump(template, f, ensure_ascii=False, indent=2)
    
    update_registry()
    return template


@router.put("/{workflow_id}")
def update_workflow(workflow_id: str, data: dict, _: dict = Depends(require_roles("admin", "operator"))):
    """更新现有工作流模板"""
    for fname, existing in _iter_templates():
        if existing.get("workflow_id") != workflow_id:
            continue

        publish_status = data.get("publish_status")
        if publish_status is None and "published" in data:
            publish_status = "published" if data["published"] else "draft"

        updated = {
            **existing,
            **data,
            "workflow_id": workflow_id,
            "publish_status": publish_status or existing.get("publish_status", "draft"),
            "updated_at": dt.datetime.now().isoformat(),
        }

        fpath = os.path.join(TEMPLATE_DIR, fname)
        with open(fpath, "w", encoding="utf-8") as f:
            json.dump(updated, f, ensure_ascii=False, indent=2)

        update_registry()
        return updated

    raise HTTPException(404, f"Workflow not found: {workflow_id}")


@router.post("/run-all")
def run_all_workflows(_: dict = Depends(require_roles("admin", "operator"))):
    """一键运行所有已发布工作流"""
    engine = WorkflowEngine()
    workflows = engine._list_published()
    results = {}
    for wf in workflows:
        wf_id = wf["workflow_id"]
        try:
            engine.load_by_id(wf_id)
            result = engine.run()
            results[wf_id] = {"name": wf.get("name", wf_id), **result}
        except Exception as e:
            results[wf_id] = {"name": wf.get("name", wf_id), "error": str(e)}

    total_tasks = sum(r.get("total_tasks", 0) for r in results.values())
    total_closed = sum(r.get("closed", 0) for r in results.values())
    return {
        "workflows": results,
        "summary": {
            "total_workflows": len(workflows),
            "total_tasks": total_tasks,
            "total_closed": total_closed,
            "close_rate": round(total_closed / max(total_tasks, 1) * 100, 1),
        }
    }
