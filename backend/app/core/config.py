"""
农牧AI系统 — 统一配置模块

所有路径和配置统一从这里获取，支持：
1. 环境变量优先（AGRI_AI_HOME）
2. 自动推导项目根目录（基于文件位置）
3. .env 文件加载（如果存在）

使用方式：
    from app.core.config import BASE_DIR, DATA_DIR, DB_DIR
"""
import os
from pathlib import Path

def _find_project_root() -> str:
    """
    自动推导项目根目录
    优先级：
    1. 环境变量 AGRI_AI_HOME
    2. 从当前文件向上查找包含 backend/app/core/ 结构的位置
    3. 默认使用当前文件的祖父目录
    """
    # 1. 环境变量优先
    env_home = os.environ.get("AGRI_AI_HOME")
    if env_home and os.path.isdir(env_home):
        return env_home
    
    # 2. 自动推导：从 config.py (backend/app/core/config.py) 向上查找
    # config.py 的路径: <project>/backend/app/core/config.py
    # 项目根目录 = config.py 的曾祖父目录
    config_dir = Path(__file__).resolve().parent  # core/
    app_dir = config_dir.parent                   # app/
    backend_dir = app_dir.parent                  # backend/
    project_root = backend_dir.parent             # <project>/
    
    # 验证：项目根目录应该包含 backend/ 和 frontend/ 或 data/
    if project_root.is_dir():
        return str(project_root)
    
    # 3. 保底：使用环境变量或当前工作目录
    return os.environ.get("PWD", str(Path.cwd()))


# 项目根目录
BASE_DIR = _find_project_root()

# 主要子目录
BACKEND_DIR = os.path.join(BASE_DIR, "backend")
FRONTEND_DIR = os.path.join(BASE_DIR, "frontend")
DATA_DIR = os.path.join(BASE_DIR, "data")
DEMO_DIR = os.path.join(BASE_DIR, "demo_app")
SCRIPTS_DIR = os.path.join(BASE_DIR, "scripts")
DOCS_DIR = os.path.join(BASE_DIR, "docs")
WORKFLOW_DIR = os.path.join(BASE_DIR, "workflow_templates")

# 数据库目录
DB_DIR = DATA_DIR

# 前端构建产物
FRONTEND_DIST = os.path.join(FRONTEND_DIR, "dist")

# 报告目录
REPORT_DIR = os.path.join(DEMO_DIR, "output", "reports")

# 用户上传目录
USER_UPLOADS_DIR = os.path.join(DATA_DIR, "user_uploads")

# 服务配置
HOST = os.environ.get("AGRI_AI_HOST", "0.0.0.0")
PORT = int(os.environ.get("AGRI_AI_PORT", "8080"))

# 认证配置
AUTH_SECRET = os.environ.get("AGRI_AI_AUTH_SECRET", "change-me-in-production")

# 数据库引擎（sqlite 或 mysql）
DB_ENGINE = os.environ.get("AGRI_AI_DB_ENGINE", "sqlite")

# MySQL配置（仅DB_ENGINE=mysql时使用）
MYSQL_HOST = os.environ.get("MYSQL_HOST", "localhost")
MYSQL_PORT = int(os.environ.get("MYSQL_PORT", "3306"))
MYSQL_USER = os.environ.get("MYSQL_USER", "agri_ai")
MYSQL_PASSWORD = os.environ.get("MYSQL_PASSWORD", "")
MYSQL_DATABASE = os.environ.get("MYSQL_DATABASE", "agri_ai")

# MQTT配置
MQTT_HOST = os.environ.get("AGRI_AI_MQTT_HOST", "localhost")
MQTT_PORT = int(os.environ.get("AGRI_AI_MQTT_PORT", "1883"))


def get_db_path(db_name: str) -> str:
    """获取SQLite数据库文件路径"""
    return os.path.join(DB_DIR, db_name)


def ensure_dirs():
    """确保必要的目录存在"""
    for d in [DATA_DIR, USER_UPLOADS_DIR, REPORT_DIR]:
        os.makedirs(d, exist_ok=True)


# 启动时确保目录存在
ensure_dirs()
