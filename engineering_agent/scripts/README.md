# Scripts

This directory contains utility scripts for the AutoCAD Agent project.

## Configuration Checker

### `check_demo_config.py`

Verifies that your Workflow Demo Creation feature is properly configured.

#### Usage

```bash
# From project root
python scripts/check_demo_config.py

# Or on Windows
python scripts\check_demo_config.py
```

#### What it checks

1. **File Structure**
   - Frontend and backend directories
   - Configuration files (.env and examples)

2. **Configuration Values**
   - Frontend environment variables (VITE_API_URL, etc.)
   - Backend environment variables (BACKEND_PORT, DEMO_PARSER_URL, etc.)

3. **Service Connectivity**
   - Backend API accessibility
   - Demo Parser service status

#### Example Output

```
============================================================
Workflow Demo Creation - Configuration Checker
============================================================

📁 Project Structure
------------------------------------------------------------
✅ Frontend directory: E:\Workspace\autocad_agent\frontend
✅ Frontend .env_example: E:\Workspace\autocad_agent\frontend\.env_example
✅ Frontend .env (required): E:\Workspace\autocad_agent\frontend\.env

✅ Backend directory: E:\Workspace\autocad_agent\backend
✅ Backend env.example: E:\Workspace\autocad_agent\backend\env.example
✅ Backend .env (required): E:\Workspace\autocad_agent\backend\.env

⚙️  Configuration Values
------------------------------------------------------------
✅ Frontend VITE_API_URL: http://localhost:8001
✅ Frontend VITE_LOCAL_ENGINE_URL: http://localhost:8324
✅ Frontend VITE_SUPABASE_URL: https://xxx.supabase.co

✅ Backend BACKEND_PORT: 8001
✅ Backend DEMO_PARSER_URL: http://ec2-xxx.compute.amazonaws.com:7777
✅ Backend S3_BUCKET_NAME: useit.storage

🔌 Service Connectivity
------------------------------------------------------------
✅ Backend API (http://localhost:8001): Status 200
❌ Demo Parser (http://ec2-xxx.compute.amazonaws.com:7777): Connection refused
```

#### Common Issues

**Issue**: `❌ Frontend .env (required): Not found`

**Solution**: Copy the example file
```bash
cp frontend/.env_example frontend/.env
# Edit frontend/.env with your values
```

**Issue**: `❌ Backend API: Connection refused`

**Solution**: Start the backend service
```bash
cd backend
python -m uvicorn app.main:app --reload --port 8001
```

**Issue**: `❌ Demo Parser: Connection refused`

**Solution**: This is usually OK - the Demo Parser is an external service. The workflow creation will fall back to creating a basic workflow if the service is unavailable.

#### Requirements

```bash
pip install requests
```

## Demo Parser Scripts

### Windows

#### `start_demo_parser.bat`
Starts all Demo Parser microservices in separate windows.

```batch
scripts\start_demo_parser.bat
```

#### `stop_demo_parser.bat`
Stops all Demo Parser services by killing processes on their ports.

```batch
scripts\stop_demo_parser.bat
```

### Linux

#### `linux/start_demo_parser.sh`
Starts all Demo Parser microservices in background with logging.

```bash
bash scripts/linux/start_demo_parser.sh
```

#### `linux/stop_demo_parser.sh`
Stops all Demo Parser services.

```bash
bash scripts/linux/stop_demo_parser.sh
```

### Service Ports

| Service | Port | Description |
|---------|------|-------------|
| Video Service | 18001 | Video processing |
| Icon Matcher Service | 18002 | Icon matching |
| Action Detection Service | 18004 | Action detection |
| Trace Service | 18005 | Trace management |
| LLM Service | 18006 | LLM integration |
| Action Caption Service | 18007 | Action captioning |
| **Orchestrator Service** | **18008** | **Main entry point** |
| Trace Hierarchy Service | 18009 | Trace hierarchy generation |

### Health Check

```bash
# Check orchestrator health
curl http://localhost:18008/health

# Check all services (Linux)
for port in 18001 18002 18004 18005 18006 18007 18008 18009; do
    echo -n "Port $port: "
    curl -s http://localhost:$port/health > /dev/null 2>&1 && echo "OK" || echo "Not running"
done
```

## See Also

- [Workflow Demo Troubleshooting Guide](../docs/WORKFLOW_DEMO_TROUBLESHOOTING.md)
- [Demo Parser Port Configuration](../demo_parser/demo_parser_services/PORT_CONFIGURATION.md)
- [Frontend .env_example](../frontend/.env_example)
- [Backend env.example](../backend/env.example)


