"""农牧AI系统 — FastAPI 后端服务"""
import os
import re
import sys
import datetime as dt
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

# 让后端能导入 U 盘上的现有模块
U300 = "/Users/sudai/Projects/农牧AI系统"
DEMO = os.path.join(U300, "demo_app")
REPORT_DIR = os.path.join(DEMO, "output", "reports")
sys.path.insert(0, DEMO)

from app.api import auth, workflows, dashboard, data as data_api, agents_api

app = FastAPI(title="农牧AI智能分析与流程编排系统", version="2.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---- 前端 SPA 静态资源 ----
FRONTEND_DIST = os.path.join(U300, "frontend", "dist")
if os.path.isdir(FRONTEND_DIST):
    app.mount("/assets", StaticFiles(directory=os.path.join(FRONTEND_DIST, "assets")), name="assets")

app.include_router(auth.router, prefix="/api/auth", tags=["认证"])
app.include_router(workflows.router, prefix="/api/workflows", tags=["工作流"])
app.include_router(dashboard.router, prefix="/api/dashboard", tags=["看板"])
app.include_router(data_api.router, prefix="/api/data", tags=["数据"])
app.include_router(agents_api.router, prefix="/api/agents", tags=["进化Agent"])


# ── 健康检查 ──
@app.get("/api/health")
def health():
    return {"status": "ok", "version": "2.0.0", "timestamp": dt.datetime.now().isoformat()}


# ── 静态看板文件 ──
REPORT_NAME_RE = re.compile(r"^dashboard_\d{8}_\d{6}(?:_\d{6})?\.html$")


def _resolve_report_path(filename: str) -> Path:
    if not REPORT_NAME_RE.fullmatch(filename):
        raise HTTPException(404)

    report_dir = Path(REPORT_DIR).resolve()
    target = (report_dir / filename).resolve()
    if target.parent != report_dir or not target.is_file():
        raise HTTPException(404)
    return target


@app.get("/api/reports/latest")
def serve_latest_report():
    report_dir = Path(REPORT_DIR)
    latest = sorted(report_dir.glob("dashboard_*.html"), reverse=True)
    for candidate in latest:
        if REPORT_NAME_RE.fullmatch(candidate.name) and candidate.is_file():
            return RedirectResponse(url=f"/api/reports/{candidate.name}", status_code=307)
    raise HTTPException(404)


@app.get("/api/reports/{filename}")
def serve_report(filename: str):
    path = _resolve_report_path(filename)
    return FileResponse(path, media_type="text/html")


@app.get("/{full_path:path}")
async def serve_frontend(full_path: str):
    from fastapi.responses import FileResponse
    index_path = os.path.join(FRONTEND_DIST, "index.html")
    if os.path.exists(index_path):
        return FileResponse(index_path)
    raise HTTPException(404)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=8080, reload=True)
