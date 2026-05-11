# Local Engine 打包注意事项

> 本文档记录 Local Engine 打包的关键注意事项和最佳实践。

## 1. 环境准备

### 1.1 Python 版本要求

**必须使用 Python 3.12 或更高版本**

```bash
# 验证 Python 版本
python --version
# 输出应为 Python 3.12.x 或更高
```

**原因：**
- Nuitka 对 Python 3.12+ 的支持更成熟
- 项目代码使用了 3.12+ 的语法特性（如 `str | None` 类型注解）
- 避免与旧版本 Python 的兼容性问题

### 1.2 纯净虚拟环境

**强烈建议使用独立的、纯净的虚拟环境进行打包**

```bash
# 创建纯净的打包环境
python -m venv build_env

# 激活环境 (Windows)
.\build_env\Scripts\activate

# 激活环境 (Linux/Mac)
source build_env/bin/activate
```

**为什么需要纯净环境？**

| 问题 | 描述 |
|------|------|
| 依赖污染 | 开发环境可能安装了大量不必要的包，会被 Nuitka 一并打包 |
| 版本冲突 | 混乱的依赖可能导致打包后运行时错误 |
| 体积膨胀 | 不必要的包会显著增加最终打包体积 |
| 调试困难 | 环境不一致导致的问题难以排查 |

### 1.3 依赖安装

在纯净环境中安装**最小必要依赖**：

```bash
# 1. 安装打包工具
pip install nuitka

# 2. 安装项目依赖
pip install -r requirements.txt
```

**当前 requirements.txt 依赖：**
```
fastapi
uvicorn
pydantic
pywin32
pyinstaller
cua-agent
cua-computer
cua-computer-server
mss
pyautogui
openpyxl
```

### 1.4 C 编译器 (Nuitka 必需)

Nuitka 需要 C 编译器将 Python 代码编译为原生代码。

**推荐：Visual Studio Build Tools (MSVC)**

1. 下载：https://visualstudio.microsoft.com/visual-cpp-build-tools/
2. 安装时选择 **"C++ build tools"** 工作负载
3. 确保包含 **Windows 10/11 SDK**

**备选：MinGW64**
- 下载：https://www.mingw-w64.org/
- 安装后添加 `bin` 目录到 PATH

**验证编译器：**
```bash
# MSVC
where.exe cl.exe

# MinGW
gcc --version
```

---

## 2. Standalone 模式（不使用 OneFile）

### 2.1 为什么选择 Standalone 而非 OneFile？

| 特性 | Standalone | OneFile |
|------|-----------|---------|
| 输出形式 | `.dist` 目录（包含 exe 和所有依赖） | 单个 `.exe` 文件 |
| 启动速度 | ✅ 快速启动 | ❌ 每次启动需解压到临时目录 |
| 文件管理 | 多个文件 | 单个文件 |
| 调试便利 | ✅ 可以检查依赖是否完整 | ❌ 难以排查缺失依赖 |
| 更新维护 | ✅ 可单独更新配置文件 | ❌ 需重新打包整个程序 |
| 杀毒误报 | 较少 | 较多（因为自解压行为） |

### 2.2 Standalone 模式的配置

在 `build_scripts/nuitka_builder.py` 中使用 `--standalone` 参数：

```python
cmd = [
    sys.executable, '-m', 'nuitka',
    '--standalone',  # ✅ 使用 standalone 模式
    # 不要使用 '--onefile'
    ...
]
```

### 2.3 输出目录结构

打包后的 standalone 输出结构：

```
dist/
├── local_engine/
│   └── main.dist/
│       ├── local_engine.exe     # 主程序
│       ├── python312.dll        # Python 运行时
│       ├── libssl-3.dll         # OpenSSL
│       ├── libcrypto-3.dll      # OpenSSL
│       ├── config/              # 配置文件
│       │   └── api_keys.json
│       └── *.dll / *.pyd        # 其他依赖
│
└── computer_server/
    └── computer_server_entry.dist/
        ├── computer_server.exe
        └── ...
```

---

## 3. 打包方案详解

### 3.1 两个服务

| 服务 | 入口文件 | 输出文件 | 端口 |
|------|---------|---------|------|
| Local Engine | `main.py` | `local_engine.exe` | 8324 |
| Computer Server | `computer_server_entry.py` | `computer_server.exe` | 8080 |

### 3.2 打包命令

```bash
# 打包所有服务
python build_nuitka.py

# 只打包 Local Engine
python build_nuitka.py --local

# 只打包 Computer Server
python build_nuitka.py --computer

# 指定 MSVC 版本（如遇编译器检测问题）
python build_nuitka.py --msvc=latest

# 打包并部署到 frontend
python build_nuitka.py --deploy

# 清理构建目录
python build_nuitka.py --clean
```

### 3.3 关键 Nuitka 参数说明

```python
cmd = [
    '--standalone',                    # Standalone 模式
    '--assume-yes-for-downloads',      # 自动下载依赖
    '--windows-console-mode=force',    # 保留控制台窗口（便于调试）
    
    # 包含核心业务包
    '--include-package=controllers',
    '--include-package=local_engine_core',
    '--include-package=controller_api',
    
    # Web 框架（必须显式包含所有子模块）
    '--include-package=uvicorn',
    '--include-package=uvicorn.logging',
    '--include-package=uvicorn.loops',
    '--include-package=uvicorn.loops.auto',
    '--include-package=uvicorn.protocols',
    '--include-package=uvicorn.protocols.http',
    '--include-package=uvicorn.protocols.http.auto',
    '--include-package=fastapi',
    '--include-package=starlette',
    '--include-package=pydantic',
    '--include-package=pydantic_core',
    
    # 数据文件
    '--include-data-dir=config=config',           # 配置目录
    '--include-data-files={ssl}={ssl_name}',      # OpenSSL DLLs
    
    # 优化参数
    '--lto=no',   # 关闭链接时优化（加快打包速度）
    '--jobs=12',  # 并行编译任务数
]
```

### 3.4 常见需要显式包含的包

由于 Nuitka 静态分析的限制，以下包需要显式 `--include-package`：

| 类型 | 需要显式包含的原因 |
|------|-------------------|
| **uvicorn 子模块** | 动态导入，如 `uvicorn.loops.auto` |
| **pydantic_core** | pydantic v2 的核心依赖 |
| **win32com/pythoncom** | COM 自动化模块，动态加载 |
| **PIL** | 图像处理，部分模块动态导入 |
| **litellm** | 需要 `--include-package-data=litellm` 包含 JSON 数据文件 |

### 3.5 OpenSSL DLLs 处理

打包脚本会自动检测并包含 OpenSSL DLLs：

```python
def find_openssl_dlls():
    # 在 Python 安装目录中查找 libssl-3.dll 和 libcrypto-3.dll
    # 这些是 HTTPS 请求所必需的
    ...
```

如果打包后遇到 SSL 相关错误，检查：
1. DLLs 是否存在于打包输出目录
2. 版本是否与 Python 版本匹配

---

## 4. 部署流程

### 4.1 创建发布包

打包完成后，运行：

```bash
python build_nuitka.py --deploy
```

这会：
1. 将打包输出复制到 `release/useit_services_v{VERSION}_nuitka/`
2. 创建启动/停止脚本
3. 复制到 `frontend/resources/services/`

### 4.2 发布包结构

```
release/useit_services_v1.0.0_nuitka/
├── local_engine.exe
├── computer_server.exe
├── config/
│   ├── api_keys.json
│   └── api_keys.example.json
├── logs/
├── version.json
├── start_services.bat
├── stop_services.bat
└── README.md
```

---

## 5. 常见问题与排查

### 5.1 编译器未找到

```
[WARN] No C compiler found (required for Nuitka)
```

**解决方案：**
1. 安装 Visual Studio Build Tools
2. 使用 `--msvc=latest` 参数显式指定
3. 或设置环境变量 `NUITKA_MSVC=latest`

### 5.2 打包时间过长

Nuitka 打包通常需要 **10-30 分钟**，这是正常的。

**优化建议：**
- 使用 `--jobs=N` 增加并行任务（N = CPU 核心数）
- 使用 `--lto=no` 关闭链接时优化
- 确保使用 SSD 磁盘

### 5.3 运行时缺少模块

```
ModuleNotFoundError: No module named 'xxx'
```

**解决方案：**
在 `nuitka_builder.py` 中添加：
```python
'--include-package=xxx',
```

### 5.4 运行时缺少数据文件

```
FileNotFoundError: [Errno 2] No such file or directory: 'xxx.json'
```

**解决方案：**
```python
'--include-data-files=path/to/file.json=file.json',
# 或整个目录
'--include-data-dir=data=data',
```

### 5.5 SSL/HTTPS 错误

```
ssl.SSLError: Can't connect to HTTPS URL
```

**解决方案：**
1. 确认 `libssl-3.dll` 和 `libcrypto-3.dll` 在输出目录
2. 检查 certifi 证书是否包含（部署时会自动复制）

---

## 6. 最佳实践清单

- [ ] 使用 Python 3.12+ 纯净虚拟环境
- [ ] 安装最小必要依赖
- [ ] 确认 C 编译器可用
- [ ] 使用 `--standalone` 模式
- [ ] 打包前运行 `--clean` 清理旧构建
- [ ] 打包后测试基本功能
- [ ] 检查输出目录中的 DLLs 是否完整
- [ ] 验证配置文件是否正确包含

---

## 7. 相关文件

| 文件 | 说明 |
|------|------|
| `build_nuitka.py` | 主打包入口脚本 |
| `build_scripts/config.py` | 打包配置（版本号、路径等） |
| `build_scripts/nuitka_builder.py` | Nuitka 打包核心逻辑 |
| `build_scripts/checks.py` | 环境检查函数 |
| `build_scripts/deployer.py` | 部署到 Electron 的逻辑 |
| `build_scripts/release.py` | 创建发布包 |
| `requirements.txt` | 项目依赖 |
| `BUILD_README.md` | 完整的构建与部署指南 |




