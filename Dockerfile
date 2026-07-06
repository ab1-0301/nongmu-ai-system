# ============================================
# 农牧AI系统 - 多阶段构建 Dockerfile
# 适用: Sealos / Kubernetes / 单机部署
# ============================================

# ---- Stage 1: 构建前端 ----
FROM node:20-alpine AS frontend-builder
WORKDIR /src
COPY frontend/package.json frontend/package-lock.json* ./
RUN npm install --frozen-lockfile 2>/dev/null || npm install
COPY frontend/ ./
RUN npx vite build

# ---- Stage 2: 运行时 ----
FROM python:3.11-slim
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

# 项目根目录（config.py 会自动向上查找）
ENV AGRI_AI_HOME=/app

WORKDIR /app/backend

# PYTHONPATH 确保可以找到 app 模块和项目根
ENV PYTHONPATH=/app/backend:/app

# 安装系统依赖
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    && rm -rf /var/lib/apt/lists/*

# 安装 Python 依赖
COPY backend/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt

# 复制后端代码
COPY backend/ /app/backend/

# 复制前端构建产物
COPY --from=frontend-builder /src/dist/ /app/frontend/dist/

# 复制运行时数据
COPY workflow_templates/ /app/workflow_templates/
COPY demo_app/ /app/demo_app/
COPY data/ /app/data/

# 确保数据目录和报告目录存在
RUN mkdir -p /app/data/user_uploads /app/demo_app/output/reports

# 健康检查
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD curl -f http://localhost:8080/api/health || exit 1

EXPOSE 8080

# 使用环境变量配置，默认 SQLite
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8080"]
