# 快乐每一天 · 作业能量站 —— 生产可用镜像
# 构建：docker build -t star-sprout-island .
# 运行：docker run -d -p 8300:8300 -v $(pwd)/data:/data star-sprout-island
FROM python:3.11-slim

# 时区设为上海，日志与「今天」的判断都按国内时间
ENV TZ=Asia/Shanghai \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    STARSPROUT_HOST=0.0.0.0 \
    STARSPROUT_PORT=8300 \
    STARSPROUT_DB=/data/starsprout.sqlite3

WORKDIR /app

# 只装 4 个运行依赖（fastapi + uvicorn + openpyxl + python-multipart），镜像很小
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# 入口脚本：首次启动若没有数据库会自动建库
COPY deploy/docker-entrypoint.sh /usr/local/bin/docker-entrypoint.sh
RUN chmod +x /usr/local/bin/docker-entrypoint.sh \
    && mkdir -p /data

# 数据库放在独立目录，方便挂载到宿主机做备份
VOLUME ["/data"]
EXPOSE 8300

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request;urllib.request.urlopen('http://127.0.0.1:8300/api/health',timeout=3)"

ENTRYPOINT ["/usr/local/bin/docker-entrypoint.sh"]
# --proxy-headers：在 Caddy / Nginx / Cloudflare Tunnel 后面时记录真实访问者 IP
# 注意：SQLite 只适合单进程写入，不要加 --workers
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8300", "--proxy-headers", "--forwarded-allow-ips", "*"]
