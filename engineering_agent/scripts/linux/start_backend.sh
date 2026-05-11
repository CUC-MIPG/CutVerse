#!/bin/bash
# 获取项目根目录（假设脚本位于 scripts/linux/ 下）
PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
BACKEND_DIR="$PROJECT_ROOT/backend"
echo "=========================================="
echo "Starting Cloud Backend Service (Linux)"
echo "=========================================="
echo "Project Root: $PROJECT_ROOT"
echo "Backend Dir:  $BACKEND_DIR"
cd "$BACKEND_DIR"
# 检查 Python 是否可用
if ! command -v python3 &> /dev/null; then
    echo "Error: python3 not found."
    exit 1
fi
# 设置 PYTHONPATH 确保能导入 app 模块
export PYTHONPATH=$PYTHONPATH:$BACKEND_DIR

# 加载 .env 文件（如果存在）
if [ -f "$BACKEND_DIR/.env" ]; then
    echo "Loading .env from $BACKEND_DIR/.env"
    set -a
    source "$BACKEND_DIR/.env"
    set +a
fi

# 启动服务
echo "Listening on: http://${BACKEND_HOST:-0.0.0.0}:${BACKEND_PORT:-8325}"
echo "AI_Run URL: ${AI_RUN_URL:-not set}"
# 使用 python3 -m 运行，与 Windows 脚本保持一致
python3 -m app.main
