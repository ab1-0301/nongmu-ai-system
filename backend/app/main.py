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
from app.core.config import BASE_DIR as U300
DEMO = os.path.join(U300, "demo_app")
REPORT_DIR = os.path.join(DEMO, "output", "reports")
sys.path.insert(0, DEMO)

from app.api import auth, workflows, dashboard, data as data_api, agents_api, realtime, knowledge, trust, validation, verification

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
app.include_router(realtime.router, prefix="/api/realtime", tags=["实时数据"])


# ── MQTT客户端生命周期管理 ──
from contextlib import asynccontextmanager
from app.core import mqtt_client

@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用启动/关闭时管理MQTT客户端"""
    import logging
    logging.basicConfig(level=logging.INFO)
    logger = logging.getLogger("mqtt_client")

    # 启动MQTT
    try:
        mqtt_client.start_mqtt(broker_host="localhost", broker_port=1883)
        logger.info("MQTT实时数据接收已启动")
    except Exception as e:
        logger.warning(f"MQTT启动失败（非致命）: {e}")

    yield

    # 关闭MQTT
    mqtt_client.stop_mqtt()
    logger.info("MQTT客户端已关闭")

# 重新创建app以使用lifecycle
app = FastAPI(
    title="农牧AI智能分析与流程编排系统",
    version="2.0.0",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 重新注册路由
app.include_router(auth.router, prefix="/api/auth", tags=["认证"])
app.include_router(workflows.router, prefix="/api/workflows", tags=["工作流"])
app.include_router(dashboard.router, prefix="/api/dashboard", tags=["看板"])
app.include_router(data_api.router, prefix="/api/data", tags=["数据"])
app.include_router(agents_api.router, prefix="/api/agents", tags=["进化Agent"])
app.include_router(realtime.router, prefix="/api/realtime", tags=["实时数据"])
app.include_router(knowledge.router, prefix="/api/knowledge", tags=["知识库"])
app.include_router(trust.router, prefix="/api/trust", tags=["信任建设"])
app.include_router(validation.router, prefix="/api/validation", tags=["验证"])
app.include_router(verification.router, prefix="/api/verification", tags=["渐进式验证"])

# 重新挂载前端静态资源
if os.path.isdir(FRONTEND_DIST):
    app.mount("/assets", StaticFiles(directory=os.path.join(FRONTEND_DIST, "assets")), name="assets")

# 静态资源由 catch-all 路由处理（避免 mount 与通配路由冲突）



import traceback
from fastapi import Request
from fastapi.responses import JSONResponse

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    tb = traceback.format_exc()
    import logging; logging.getLogger("app").error("500 on %s: %s", request.url, tb)
    return JSONResponse(status_code=500, content={"detail": str(exc), "traceback": tb})

# ── 健康检查 ──
@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "version": "2.0.0",
        "timestamp": dt.datetime.now().isoformat(),
        "mqtt": mqtt_client.get_stats()
    }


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
    # 先尝试从 dist 目录中找到静态文件
    if full_path:
        static_path = os.path.join(FRONTEND_DIST, full_path)
        if os.path.isfile(static_path):
            return FileResponse(static_path)
    # 找不到则回退到 index.html (SPA 路由)
    index_path = os.path.join(FRONTEND_DIST, "index.html")
    if os.path.exists(index_path):
        return FileResponse(index_path)
    raise HTTPException(404)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=8080, reload=True)
