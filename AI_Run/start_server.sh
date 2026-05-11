#!/bin/bash
#
# UseIt Agent 服务启动脚本
#
# 用法:
#   ./start_server.sh              # 使用默认端口 8001
#   ./start_server.sh 8002         # 使用指定端口 8002
#   PORT=8003 ./start_server.sh    # 通过环境变量指定端口
#

# 获取脚本所在目录
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# 端口优先级: 命令行参数 > 环境变量 > 默认值
if [ -n "$1" ]; then
    PORT=$1
elif [ -z "$PORT" ]; then
    PORT=8001
fi

echo "=============================================="
echo "  UseIt Agent Server"
echo "=============================================="
echo "  Port: $PORT"
echo "  Working Directory: $SCRIPT_DIR"
echo "=============================================="

# 加载 .env 文件（如果存在）
if [ -f ".env" ]; then
    echo "Loading .env file..."
    set -a
    source .env
    set +a
fi

# 激活虚拟环境（如果存在）
if [ -d ".venv" ]; then
    echo "Activating virtual environment..."
    source .venv/bin/activate
fi

# 启动服务
echo "Starting server on port $PORT..."
export PORT=$PORT
python app_async_langchain.py
