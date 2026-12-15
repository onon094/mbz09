# 生产 API 镜像：与根目录 Dockerfile 等价，额外支持国内 PyPI 镜像参数。
# 必须用 3.11：requirements 里的 asyncmy==0.2.9 没有 Python 3.12 的 Linux wheel。
FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    TZ=Asia/Shanghai

WORKDIR /app

# 国内服务器构建时传入 https://mirrors.aliyun.com/pypi/simple/
ARG PIP_INDEX_URL=https://pypi.org/simple

# faiss-cpu / milvus-lite 运行必需的 OpenMP 运行时库
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 ca-certificates && rm -rf /var/lib/apt/lists/*

# 智能助教知识库检索需要 pymilvus + milvus-lite；不安装会导致有课件时问答 502。
COPY requirements.txt requirements-vector.txt ./
RUN pip install --no-cache-dir -r requirements.txt -r requirements-vector.txt -i "$PIP_INDEX_URL"

COPY . .

RUN mkdir -p /app/data /app/uploads && useradd -m -u 10001 appuser && chown -R appuser:appuser /app
USER appuser

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
    CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/api/v1/health').status==200 else 1)"

CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips", "*"]
