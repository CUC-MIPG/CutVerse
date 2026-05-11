FROM python:3.11-slim

# 设置工作目录
WORKDIR /app

# 先拷贝依赖文件（利用缓存加速后续构建）
COPY requirements.txt .

# 安装依赖
RUN pip install --no-cache-dir -r requirements.txt

# 拷贝全部源代码
COPY . .

# 暴露 App Runner 要求的端口
EXPOSE 8080

# 启动命令（假设你的 FastAPI app 在 app/main.py）
CMD ["python3", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8080"]
