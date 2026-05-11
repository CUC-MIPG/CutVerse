# 使用轻量级 Python 镜像
FROM python:3.11-slim

# 设置容器工作目录（推荐还是用 /app，避免根目录污染）
WORKDIR /app

# 先拷贝依赖文件（利用缓存加速后续构建）
COPY requirements.txt .

# 安装依赖
RUN pip install --no-cache-dir -r requirements.txt

# 拷贝全部源代码（根目录的所有文件）
COPY . .

# 暴露 App Runner 要求的端口
EXPOSE 8080

# 启动命令：直接运行根目录下的 app.py
# 假设 app.py 里定义的是 app = FastAPI()
CMD ["python3", "-m", "uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8080"]
