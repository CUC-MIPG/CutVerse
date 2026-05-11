#!/bin/bash

# ==========================================
#      Starting Demo Parser Services
# ==========================================

# Get project root directory
PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
DEMO_PARSER_DIR="$PROJECT_ROOT/demo_parser/demo_parser_services"
LOG_DIR="$DEMO_PARSER_DIR/logs"

echo "=========================================="
echo "     Starting Demo Parser Services"
echo "=========================================="
echo ""
echo "Project Root: $PROJECT_ROOT"
echo "Demo Parser:  $DEMO_PARSER_DIR"
echo ""

# 保存代理设置（供需要访问外部 API 的服务使用，如 Gemini API）
SAVED_HTTP_PROXY="${HTTP_PROXY:-${http_proxy:-}}"
SAVED_HTTPS_PROXY="${HTTPS_PROXY:-${https_proxy:-}}"

# 设置 NO_PROXY 让本地服务间通信和 CDN 下载不走代理
# 包含：localhost、AWS CloudFront CDN、AWS S3
export NO_PROXY="localhost,127.0.0.1,0.0.0.0,.cloudfront.net,.amazonaws.com"
export no_proxy="localhost,127.0.0.1,0.0.0.0,.cloudfront.net,.amazonaws.com"

# 如果有代理设置，保留它们（用于访问外部 API 如 Google Gemini）
if [ -n "$SAVED_HTTPS_PROXY" ]; then
    export HTTPS_PROXY="$SAVED_HTTPS_PROXY"
    export https_proxy="$SAVED_HTTPS_PROXY"
    export HTTP_PROXY="${SAVED_HTTP_PROXY:-$SAVED_HTTPS_PROXY}"
    export http_proxy="${SAVED_HTTP_PROXY:-$SAVED_HTTPS_PROXY}"
    # gRPC 代理（用于 Google API）
    export grpc_proxy="$SAVED_HTTPS_PROXY"
    export GRPC_PROXY="$SAVED_HTTPS_PROXY"
    echo "Proxy configured: $SAVED_HTTPS_PROXY (NO_PROXY for localhost)"
else
    echo "No proxy configured (direct connection)"
fi

# Create logs directory
mkdir -p "$LOG_DIR"

# Check if Python is available
if ! command -v python3 &> /dev/null; then
    echo "Error: python3 not found."
    exit 1
fi

# Check if uvicorn is available
if ! python3 -c "import uvicorn" &> /dev/null; then
    echo "Warning: uvicorn not found. Installing..."
    pip install uvicorn
fi

cd "$DEMO_PARSER_DIR"

# Load .env file if exists (for OPENAI_API_KEY and other environment variables)
# Note: Use sed to remove Windows CRLF line endings before sourcing
load_env_file() {
    local env_file="$1"
    if [ -f "$env_file" ]; then
        echo "Loading environment variables from $env_file..."
        # Remove carriage returns (Windows line endings) and export variables
        set -a
        eval "$(sed 's/\r$//' "$env_file" | grep -v '^#' | grep -v '^$')"
        set +a
        return 0
    fi
    return 1
}

load_env_file "$DEMO_PARSER_DIR/.env" || load_env_file "$PROJECT_ROOT/.env" || echo "No .env file found"

# Set PYTHONPATH - include parent directory so 'demo_parser_services' can be imported as a package
DEMO_PARSER_PARENT="$(dirname "$DEMO_PARSER_DIR")"
export PYTHONPATH="$DEMO_PARSER_PARENT:$DEMO_PARSER_DIR:$PYTHONPATH"

echo "Service Ports:"
echo "  - UI Element Service:        http://localhost:18002"
echo "  - Trace Service:             http://localhost:18005"
echo "  - Action Caption Service:    http://localhost:18007"
echo "  - Orchestrator Service:      http://localhost:18008 (Main)"
echo "  - Trace Hierarchy Service:   http://localhost:18009"
echo ""

# Function to start a service
start_service() {
    local name="$1"
    local module="$2"
    local port="$3"
    local logfile="${LOG_DIR}/${name}.log"
    
    echo "▶️  Starting ${name} (port ${port}) -> ${logfile}"
    
    # Kill any existing process on this port
    if lsof -i:${port} > /dev/null 2>&1; then
        echo "   Stopping existing process on port ${port}..."
        kill -9 $(lsof -ti:${port}) 2>/dev/null
        sleep 0.5
    fi
    
    # Start service in background
    PYTHONUNBUFFERED=1 python3 -m uvicorn ${module}:app --host 0.0.0.0 --port ${port} >> "${logfile}" 2>&1 &
    
    sleep 0.5
}

# Start all services
# 注: video_service 已改为本地库 (shared/utils/video/)
start_service "ui_element_service"      "services.ui_element_service.app"       18002
start_service "trace_service"           "services.trace_service.app"            18005
start_service "action_caption_service"  "services.action_caption_service.app"   18007
start_service "orchestrator_service"    "services.orchestrator_service.app"     18008
start_service "trace_hierarchy_service" "services.trace_hierarchy_service.app"  18009

echo ""
echo "✅ All services started in background."
echo ""
echo "⏳ Waiting for services to initialize..."
sleep 3

# Check health of key services
echo ""
echo "🔍 Checking service health..."

check_health() {
    local name="$1"
    local url="$2"
    if curl -s "$url" > /dev/null 2>&1; then
        echo "  ✓ $name"
    else
        echo "  ✗ $name (may still be starting, check logs)"
    fi
}

check_health "Orchestrator Service (18008)" "http://localhost:18008/health"
check_health "Trace Hierarchy Service (18009)" "http://localhost:18009/health"

echo ""
echo "=========================================="
echo "Demo Parser Services Started!"
echo ""
echo "Logs directory: ${LOG_DIR}"
echo ""
echo "View logs:"
echo "  tail -f ${LOG_DIR}/orchestrator_service.log"
echo ""
echo "Test health:"
echo "  curl http://localhost:18008/health"
echo ""
echo "Stop all services:"
echo "  bash scripts/linux/stop_demo_parser.sh"
echo "=========================================="
