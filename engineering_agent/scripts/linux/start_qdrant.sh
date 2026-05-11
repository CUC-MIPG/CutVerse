#!/bin/bash

# Qdrant 服务启动脚本
# 注意：Qdrant 二进制文件是 Windows 版本，此脚本仅在 Windows/PowerShell 或本地 Linux 安装时使用

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
RAG_DIR="$PROJECT_ROOT/rag"

echo "=========================================="
echo "🗄️  Starting Qdrant Server"
echo "=========================================="
echo "Project Root: $PROJECT_ROOT"
echo "RAG Dir: $RAG_DIR"

cd "$RAG_DIR"

# 检查是否在 WSL 中
if grep -qi microsoft /proc/version 2>/dev/null; then
    echo ""
    echo "⚠️  检测到 WSL 环境"
    echo "   Qdrant 二进制文件是 Windows 版本，请在 Windows PowerShell 中运行："
    echo ""
    echo "   cd E:\\Workspace\\autocad_agent\\rag"
    echo "   python start_qdrant.py"
    echo ""
    echo "   或者使用 Docker 运行 Qdrant："
    echo "   docker run -p 6333:6333 -p 6334:6334 qdrant/qdrant"
    echo ""
    exit 1
fi

# 检查 Python 是否可用
if ! command -v python3 &> /dev/null; then
    echo "❌ Error: python3 not found."
    exit 1
fi

# 加载 .env 文件
if [ -f "$RAG_DIR/.env" ]; then
    echo "📄 Loading .env file..."
    export $(grep -v '^#' "$RAG_DIR/.env" | xargs)
fi

# 启动 Qdrant
python3 start_qdrant.py

