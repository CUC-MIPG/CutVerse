# UseIt Local Engine - 打包与部署指南

## 概述

本目录包含两个需要打包的服务：

1. **Local Engine** (`local_engine.exe`)
   - 端口: 8324
   - 功能: Excel 控制、AutoCAD 控制、CUA 请求路由

2. **Computer Server** (`computer_server.exe`)
   - 端口: 8080
   - 功能: 桌面自动化 (鼠标、键盘、截图)

## 打包方式对比

| 方式 | 反编译保护 | 打包速度 | 启动速度 | 推荐度 |
|------|-----------|---------|---------|--------|
| **Nuitka** | ✅ 很强 | ⚠️ 慢 (10-30分钟) | ✅ 快 | ⭐⭐⭐⭐⭐ |
| **PyInstaller** | ❌ 几乎无 | ✅ 快 (1-3分钟) | ⚠️ 较慢 | ⭐⭐⭐ |

## 环境准备

### 1. Python 依赖

```bash
# 安装打包工具
pip install nuitka pyinstaller

# 安装项目依赖
pip install -r requirements.txt
```

### 2. C 编译器 (Nuitka 必需)

**方式 1: Visual Studio Build Tools (推荐)**
1. 下载: https://visualstudio.microsoft.com/visual-cpp-build-tools/
2. 安装时选择 "C++ build tools"
3. 确保安装了 Windows 10 SDK

**方式 2: MinGW64**
1. 下载: https://www.mingw-w64.org/
2. 安装并添加到 PATH

### 3. NSSM (可选，用于 Windows 服务)

下载: https://nssm.cc/download

## 打包命令

### 使用 Nuitka (推荐)

```bash
# 打包所有服务
python build_nuitka.py

# 如果你已经安装了 MSVC，但脚本仍提示找不到编译器：
# 显式指定 MSVC 版本（示例：14.5），或使用 latest 自动选择
python build_nuitka.py --msvc=14.5
# 或
python build_nuitka.py --msvc=latest

# 只打包 Local Engine
python build_nuitka.py --local

# 只打包 Computer Server
python build_nuitka.py --computer

# 清理构建目录
python build_nuitka.py --clean
```

### 使用 PyInstaller (备选)

```bash
# 使用 PyInstaller 打包
python build_nuitka.py --pyinstaller

# 或者直接使用 spec 文件
pyinstaller --clean --noconfirm local_engine.spec
pyinstaller --clean --noconfirm computer_server.spec
```

## 输出结构

打包完成后，在 `release/` 目录下生成：

```
release/useit_services_v1.0.0_nuitka/
├── local_engine.exe        # Local Engine 主程序
├── computer_server.exe     # Computer Server 主程序
├── config/
│   ├── api_keys.json       # API 密钥配置
│   └── api_keys.example.json
├── logs/                   # 日志目录
├── version.json            # 版本信息
├── start_services.bat      # 启动脚本
├── stop_services.bat       # 停止脚本
├── check_status.bat        # 状态检查脚本
└── README.md               # 使用说明
```

## 部署到 VM

### 方式 1: 手动部署

1. 将 `release/useit_services_v*.zip` 复制到 VM
2. 解压到 `C:\UseIt\`
3. 运行 `start_services.bat`

### 方式 2: 通过 Electron 自动部署

Electron 会通过 PowerShell Direct 自动：
1. 复制服务包到 VM
2. 解压并配置
3. 注册为 Windows 服务
4. 自动启动

## Windows 服务管理

### 使用 service_wrapper.py

```bash
# 安装服务 (使用 NSSM)
python service_wrapper.py install --nssm

# 启动服务
python service_wrapper.py start

# 停止服务
python service_wrapper.py stop

# 查看状态
python service_wrapper.py status

# 卸载服务
python service_wrapper.py uninstall
```

### 使用 NSSM 直接管理

```bash
# 安装服务
nssm install UseItLocalEngine "C:\UseIt\local_engine.exe"
nssm set UseItLocalEngine AppDirectory "C:\UseIt"
nssm set UseItLocalEngine AppStdout "C:\UseIt\logs\local_engine.log"
nssm set UseItLocalEngine Start SERVICE_AUTO_START

# 启动服务
nssm start UseItLocalEngine

# 停止服务
nssm stop UseItLocalEngine

# 查看状态
nssm status UseItLocalEngine

# 卸载服务
nssm remove UseItLocalEngine confirm
```

## 配置文件

### config/api_keys.json

```json
{
    "openai_api_key": "sk-your-api-key-here",
    "anthropic_api_key": ""
}
```

### 环境变量

| 变量 | 默认值 | 说明 |
|------|--------|------|
| `LOCAL_ENGINE_HOST` | 127.0.0.1 | Local Engine 监听地址 |
| `LOCAL_ENGINE_PORT` | 8324 | Local Engine 端口 |
| `CUA_SERVER_HOST` | 127.0.0.1 | Computer Server 监听地址 |
| `CUA_SERVER_PORT` | 8080 | Computer Server 端口 |
| `LOG_LEVEL` | INFO | 日志级别 |
| `LOG_DIR` | ./logs | 日志目录 |

## 健康检查

```bash
# Local Engine
curl http://127.0.0.1:8324/health

# Computer Server (如果有 health 端点)
curl http://127.0.0.1:8080/health
```

## 故障排查

### 1. 服务无法启动

- 检查端口是否被占用: `netstat -ano | findstr :8324`
- 检查日志文件: `logs/local_engine.log`
- 检查 Windows 事件查看器

### 2. Nuitka 编译失败

- 确保安装了 C 编译器
- 尝试使用 `--mingw64` 参数
- 检查 Python 版本兼容性

### 3. 依赖缺失

- 运行 `pip install -r requirements.txt`
- 检查 `cua-computer-server` 是否正确安装

## 更新流程

1. 停止服务: `python service_wrapper.py stop`
2. 备份旧版本
3. 替换新的 exe 文件
4. 启动服务: `python service_wrapper.py start`
5. 验证健康: `curl http://127.0.0.1:8324/health`

## 文件清单

| 文件 | 说明 |
|------|------|
| `build_nuitka.py` | 主打包脚本 |
| `local_engine.spec` | PyInstaller 配置 (Local Engine) |
| `computer_server.spec` | PyInstaller 配置 (Computer Server) |
| `computer_server_entry.py` | Computer Server 入口 |
| `logging_config.py` | 日志配置模块 |
| `service_wrapper.py` | Windows 服务管理 |
| `main.py` | Local Engine 入口 |

## 版本历史

- v1.0.0: 初始版本

