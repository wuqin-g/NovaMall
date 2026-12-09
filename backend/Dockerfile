# ============================================================
# NovaMall 后端镜像
#
# 构建：docker compose build api
# 单独构建：docker build -t novamall-api ./backend
# ============================================================
FROM python:3.12-slim

# PYTHONUNBUFFERED: 日志不缓冲，docker logs 实时可见（不加这行你会以为程序卡死了）
# PYTHONDONTWRITEBYTECODE: 不生成 .pyc，避免挂载卷里堆满 __pycache__
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    TZ=UTC

# 国内直连 PyPI 会 SSL 超时，默认走清华镜像。
# 换源：docker build --build-arg PIP_INDEX_URL=https://pypi.org/simple .
ARG PIP_INDEX_URL=https://pypi.tuna.tsinghua.edu.cn/simple

WORKDIR /app

# 编译工具。aiomysql / bcrypt / greenlet / cryptography 在 linux/amd64 上
# 都有预编译 wheel，正常情况下用不到 gcc。留着是为了兜底：
# 万一某个依赖没有对应 Python 3.12 的 wheel，没有它会直接构建失败。
# 镜像体积敏感的话，确认构建日志里没有 "Building wheel for ..." 后可以删掉这层。
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        build-essential \
        curl \
    && rm -rf /var/lib/apt/lists/*

# 先拷依赖清单再装，再拷源码。
# 这样只改业务代码时，Docker 能命中缓存跳过整个 pip install 层。
COPY requirements.txt ./
RUN pip install --upgrade pip -i "$PIP_INDEX_URL" \
    && pip install -r requirements.txt -i "$PIP_INDEX_URL"

COPY . .

# 上传目录（compose 里挂了卷）
RUN mkdir -p /app/uploads/avatars /app/uploads/products

EXPOSE 8000

# 健康检查：/health 由你在 M1 实现
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD curl -fsS http://127.0.0.1:8000/health || exit 1

# 开发期实际命令由 docker-compose.yml 的 command 覆盖（带 --reload）
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
