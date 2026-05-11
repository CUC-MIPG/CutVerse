# Local Engine 插件化架构设计

## 1. 架构概览

### 1.1 设计目标

1. **高扩展性**：新增功能（Excel、CAD、Word 等）只需添加插件，无需修改核心代码
2. **低耦合**：插件之间独立，互不影响
3. **标准化**：统一的接口、统一的数据格式、统一的错误处理
4. **可观测性**：完整的日志、监控、追踪
5. **高性能**：异步处理、连接池、缓存机制
6. **易测试**：每个插件可独立测试

### 1.2 参考工业界标准

| 设计模式 | 参考实现 | 应用场景 |
|---------|---------|---------|
| **Plugin Architecture** | VSCode Extensions, Webpack Plugins | 插件注册和发现 |
| **Handler Pattern** | Express.js Middleware, Spring MVC | 请求处理链 |
| **Command Pattern** | Redux Actions, Git Commands | 封装请求为对象 |
| **Factory Pattern** | Spring Bean Factory | 创建处理器实例 |
| **Dependency Injection** | Spring Framework, NestJS | 服务依赖管理 |
| **Circuit Breaker** | Netflix Hystrix | 故障隔离 |
| **Object Pool** | Database Connection Pool | 资源复用 |

### 1.3 分层架构

```
┌─────────────────────────────────────────────────────────────────┐
│                     Layer 1: API Layer                          │
│                    (FastAPI Routes)                             │
│  - 接收 HTTP 请求                                                │
│  - 参数验证（Pydantic）                                          │
│  - 认证/授权（可选）                                             │
├─────────────────────────────────────────────────────────────────┤
│                  Layer 2: Dispatcher Layer                      │
│                   (Command Dispatcher)                          │
│  - 路由到正确的插件                                              │
│  - 请求预处理（日志、追踪）                                       │
│  - 中间件处理（超时、重试）                                       │
├─────────────────────────────────────────────────────────────────┤
│                  Layer 3: Plugin Layer                          │
│                  (Business Handlers)                            │
│  - Excel Plugin: 获取数据、执行代码                              │
│  - CAD Plugin: 图层操作、数据导出                                │
│  - Word Plugin: 文档处理                                         │
│  - 每个插件独立实现                                              │
├─────────────────────────────────────────────────────────────────┤
│                  Layer 4: Service Layer                         │
│                (Shared Services)                                │
│  - ExcelService: COM 对象管理、连接池                            │
│  - FileService: 文件操作、路径验证                               │
│  - ExecutionService: PowerShell/VBScript 执行                   │
├─────────────────────────────────────────────────────────────────┤
│                  Layer 5: Infrastructure Layer                  │
│                (Utilities & Libraries)                          │
│  - Logging: 结构化日志                                           │
│  - Monitoring: 性能指标                                          │
│  - Serialization: JSON/Pickle                                   │
│  - Validation: 数据验证                                          │
└─────────────────────────────────────────────────────────────────┘
```

## 2. 核心接口定义

### 2.1 插件基类（Plugin Base Class）

所有插件必须继承此基类，确保统一的接口。

```python
# local_engine/core/plugin_base.py

from abc import ABC, abstractmethod
from typing import Any, Dict, Optional, List
from pydantic import BaseModel
import asyncio
from enum import Enum

class PluginCapability(str, Enum):
    """插件能力标识"""
    DATA_QUERY = "data_query"      # 查询数据
    CODE_EXECUTION = "code_execution"  # 执行代码
    FILE_OPERATION = "file_operation"  # 文件操作
    SYSTEM_CONTROL = "system_control"  # 系统控制


class PluginMetadata(BaseModel):
    """插件元数据"""
    name: str                      # 插件名称（唯一标识）
    version: str                   # 版本号
    description: str               # 描述
    author: str                    # 作者
    capabilities: List[PluginCapability]  # 支持的能力
    dependencies: List[str] = []   # 依赖的其他插件
    required_services: List[str] = []  # 需要的系统服务（如 Excel.Application）

    # 性能配置
    max_concurrent_requests: int = 5  # 最大并发请求数
    request_timeout: float = 60.0     # 请求超时时间（秒）
    enable_caching: bool = False      # 是否启用缓存


class PluginRequest(BaseModel):
    """标准请求格式"""
    action: str                    # 动作名称（如 "get_snapshot", "execute_code"）
    params: Dict[str, Any] = {}    # 请求参数
    request_id: Optional[str] = None  # 请求ID（用于追踪）
    timeout: Optional[float] = None   # 超时覆盖


class PluginResponse(BaseModel):
    """标准响应格式"""
    status: str                    # "success" | "error"
    data: Optional[Dict[str, Any]] = None  # 响应数据
    error: Optional[str] = None    # 错误信息
    error_code: Optional[str] = None  # 错误代码
    metadata: Dict[str, Any] = {}  # 元数据（执行时间、资源使用等）


class BasePlugin(ABC):
    """
    插件基类

    所有插件必须继承此类并实现核心方法
    """

    def __init__(self):
        """初始化插件"""
        self._metadata: Optional[PluginMetadata] = None
        self._initialized = False
        self._services: Dict[str, Any] = {}  # 注入的服务

    @abstractmethod
    def get_metadata(self) -> PluginMetadata:
        """
        返回插件元数据

        必须实现此方法，定义插件的基本信息
        """
        pass

    @abstractmethod
    async def initialize(self) -> None:
        """
        初始化插件

        在插件首次加载时调用一次
        可用于：
        - 检查依赖
        - 初始化资源（连接池、缓存等）
        - 注册事件监听器
        """
        pass

    @abstractmethod
    async def shutdown(self) -> None:
        """
        关闭插件

        在服务器关闭时调用
        用于清理资源（关闭连接、释放内存等）
        """
        pass

    @abstractmethod
    async def handle_request(self, request: PluginRequest) -> PluginResponse:
        """
        处理请求

        核心业务逻辑入口

        Args:
            request: 标准请求对象

        Returns:
            标准响应对象
        """
        pass

    @abstractmethod
    def get_supported_actions(self) -> List[str]:
        """
        返回插件支持的所有动作

        例如：["get_snapshot", "execute_code", "validate_formula"]
        """
        pass

    # === 辅助方法（可选重写）===

    def validate_request(self, request: PluginRequest) -> None:
        """
        验证请求

        可在子类中重写以添加自定义验证逻辑
        """
        if request.action not in self.get_supported_actions():
            raise ValueError(
                f"Unsupported action: {request.action}. "
                f"Supported: {self.get_supported_actions()}"
            )

    def inject_service(self, service_name: str, service: Any) -> None:
        """注入服务（依赖注入）"""
        self._services[service_name] = service

    def get_service(self, service_name: str) -> Any:
        """获取注入的服务"""
        if service_name not in self._services:
            raise RuntimeError(f"Service '{service_name}' not injected")
        return self._services[service_name]

    async def _execute_with_timeout(
        self,
        coro,
        timeout: Optional[float] = None
    ) -> Any:
        """执行协程，带超时控制"""
        timeout = timeout or self.get_metadata().request_timeout
        return await asyncio.wait_for(coro, timeout=timeout)
```

### 2.2 插件管理器（Plugin Manager）

负责插件的注册、发现、加载和生命周期管理。

```python
# local_engine/core/plugin_manager.py

from typing import Dict, List, Optional, Type
import logging
from pathlib import Path
import importlib
import inspect

logger = logging.getLogger(__name__)


class PluginManager:
    """
    插件管理器（单例模式）

    职责：
    1. 插件注册和发现
    2. 插件生命周期管理
    3. 依赖注入
    4. 健康检查
    """

    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(PluginManager, cls).__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        if self._initialized:
            return

        self._plugins: Dict[str, BasePlugin] = {}
        self._services: Dict[str, Any] = {}
        self._initialized = True

        logger.info("[PluginManager] Initialized")

    def register_plugin(self, plugin_class: Type[BasePlugin]) -> None:
        """
        注册插件

        Args:
            plugin_class: 插件类（必须继承 BasePlugin）
        """
        if not issubclass(plugin_class, BasePlugin):
            raise TypeError(f"{plugin_class} must inherit from BasePlugin")

        # 实例化插件
        plugin = plugin_class()
        metadata = plugin.get_metadata()

        # 检查名称冲突
        if metadata.name in self._plugins:
            raise ValueError(f"Plugin '{metadata.name}' already registered")

        # 检查依赖
        for dep in metadata.dependencies:
            if dep not in self._plugins:
                raise RuntimeError(
                    f"Plugin '{metadata.name}' depends on '{dep}', "
                    "but it's not registered yet"
                )

        # 注册插件
        self._plugins[metadata.name] = plugin

        logger.info(
            f"[PluginManager] Registered plugin: {metadata.name} "
            f"v{metadata.version} (capabilities: {metadata.capabilities})"
        )

    def register_service(self, service_name: str, service: Any) -> None:
        """注册全局服务"""
        self._services[service_name] = service
        logger.info(f"[PluginManager] Registered service: {service_name}")

    async def initialize_all(self) -> None:
        """初始化所有已注册的插件"""
        for name, plugin in self._plugins.items():
            try:
                # 注入服务
                metadata = plugin.get_metadata()
                for service_name in metadata.required_services:
                    if service_name in self._services:
                        plugin.inject_service(service_name, self._services[service_name])

                # 初始化
                await plugin.initialize()
                logger.info(f"[PluginManager] Initialized plugin: {name}")

            except Exception as e:
                logger.error(f"[PluginManager] Failed to initialize {name}: {e}")
                raise

    async def shutdown_all(self) -> None:
        """关闭所有插件"""
        for name, plugin in self._plugins.items():
            try:
                await plugin.shutdown()
                logger.info(f"[PluginManager] Shutdown plugin: {name}")
            except Exception as e:
                logger.error(f"[PluginManager] Error shutting down {name}: {e}")

    def get_plugin(self, plugin_name: str) -> Optional[BasePlugin]:
        """获取插件实例"""
        return self._plugins.get(plugin_name)

    def list_plugins(self) -> List[PluginMetadata]:
        """列出所有插件的元数据"""
        return [plugin.get_metadata() for plugin in self._plugins.values()]

    def auto_discover_plugins(self, plugins_dir: str = "plugins") -> None:
        """
        自动发现插件

        扫描 plugins/ 目录，自动加载所有插件
        """
        plugins_path = Path(__file__).parent.parent / plugins_dir

        if not plugins_path.exists():
            logger.warning(f"Plugins directory not found: {plugins_path}")
            return

        for plugin_file in plugins_path.glob("*/plugin.py"):
            try:
                # 动态导入
                module_path = f"{plugins_dir}.{plugin_file.parent.name}.plugin"
                module = importlib.import_module(module_path)

                # 查找 Plugin 类
                for name, obj in inspect.getmembers(module, inspect.isclass):
                    if issubclass(obj, BasePlugin) and obj != BasePlugin:
                        self.register_plugin(obj)
                        break

            except Exception as e:
                logger.error(f"Failed to load plugin from {plugin_file}: {e}")
```

## 3. Excel 插件实现示例

### 3.1 插件实现

```python
# local_engine/plugins/excel/plugin.py

from core.plugin_base import (
    BasePlugin,
    PluginMetadata,
    PluginCapability,
    PluginRequest,
    PluginResponse
)
from typing import List, Dict, Any
import logging

logger = logging.getLogger(__name__)


class ExcelPlugin(BasePlugin):
    """
    Excel 插件

    功能：
    1. 获取 Excel 文件快照（工作表、单元格、公式）
    2. 执行 PowerShell 代码操作 Excel
    3. 验证 Excel 公式
    """

    def __init__(self):
        super().__init__()
        self._excel_service = None
        self._execution_service = None

    def get_metadata(self) -> PluginMetadata:
        return PluginMetadata(
            name="excel",
            version="1.0.0",
            description="Excel 文件操作插件",
            author="Engineering Agent Team",
            capabilities=[
                PluginCapability.DATA_QUERY,
                PluginCapability.CODE_EXECUTION
            ],
            required_services=["excel_service", "execution_service"],
            max_concurrent_requests=3,  # Excel COM 限制
            request_timeout=60.0,
            enable_caching=True
        )

    async def initialize(self) -> None:
        """初始化插件"""
        # 获取注入的服务
        self._excel_service = self.get_service("excel_service")
        self._execution_service = self.get_service("execution_service")

        # 检查 Excel 是否可用
        if not self._excel_service.is_excel_available():
            raise RuntimeError("Microsoft Excel is not installed")

        logger.info("[ExcelPlugin] Initialized successfully")

    async def shutdown(self) -> None:
        """关闭插件"""
        # 关闭所有 Excel 实例
        if self._excel_service:
            await self._excel_service.close_all()

        logger.info("[ExcelPlugin] Shutdown successfully")

    def get_supported_actions(self) -> List[str]:
        return [
            "get_snapshot",
            "execute_code",
            "validate_formula",
            "get_sheet_names",
            "get_cell_value"
        ]

    async def handle_request(self, request: PluginRequest) -> PluginResponse:
        """处理请求"""
        # 验证请求
        self.validate_request(request)

        # 路由到具体处理方法
        action_handlers = {
            "get_snapshot": self._handle_get_snapshot,
            "execute_code": self._handle_execute_code,
            "validate_formula": self._handle_validate_formula,
            "get_sheet_names": self._handle_get_sheet_names,
            "get_cell_value": self._handle_get_cell_value,
        }

        handler = action_handlers[request.action]

        try:
            # 执行（带超时）
            data = await self._execute_with_timeout(
                handler(request.params),
                timeout=request.timeout
            )

            return PluginResponse(
                status="success",
                data=data,
                metadata={
                    "action": request.action,
                    "request_id": request.request_id
                }
            )

        except Exception as e:
            logger.error(f"[ExcelPlugin] Error handling {request.action}: {e}")
            return PluginResponse(
                status="error",
                error=str(e),
                error_code="EXCEL_ERROR",
                metadata={
                    "action": request.action,
                    "request_id": request.request_id
                }
            )

    # === 具体业务处理方法 ===

    async def _handle_get_snapshot(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """
        获取 Excel 文件快照

        参数:
            file_path: str - Excel 文件路径
            sheet_name: str (可选) - 指定工作表
            snapshot_type: str - "full" | "partial" | "formulas_only"
            include_formulas: bool - 是否包含公式
            max_rows: int (可选) - 最大行数限制

        返回:
            {
                "file_path": "...",
                "sheets": [
                    {
                        "name": "Sheet1",
                        "dimensions": {"rows": 100, "cols": 10},
                        "values": [[...]],
                        "formulas": [[...]]
                    }
                ]
            }
        """
        file_path = params.get("file_path")
        if not file_path:
            raise ValueError("file_path is required")

        sheet_name = params.get("sheet_name")
        snapshot_type = params.get("snapshot_type", "full")
        include_formulas = params.get("include_formulas", True)
        max_rows = params.get("max_rows")

        # 调用 Excel 服务
        snapshot = await self._excel_service.get_snapshot(
            file_path=file_path,
            sheet_name=sheet_name,
            snapshot_type=snapshot_type,
            include_formulas=include_formulas,
            max_rows=max_rows
        )

        return snapshot

    async def _handle_execute_code(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """
        执行 PowerShell 代码

        参数:
            code: str - PowerShell 代码
            file_path: str (可选) - 目标 Excel 文件
            timeout: int - 执行超时（秒）

        返回:
            {
                "success": true,
                "output": "...",
                "error": null,
                "execution_time": 2.5
            }
        """
        code = params.get("code")
        if not code:
            raise ValueError("code is required")

        timeout = params.get("timeout", 30)

        # 调用执行服务
        result = await self._execution_service.execute_powershell(
            code=code,
            timeout=timeout
        )

        return result

    async def _handle_validate_formula(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """验证 Excel 公式"""
        formula = params.get("formula")
        if not formula:
            raise ValueError("formula is required")

        is_valid = await self._excel_service.validate_formula(formula)

        return {
            "formula": formula,
            "is_valid": is_valid
        }

    async def _handle_get_sheet_names(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """获取工作表名称列表"""
        file_path = params.get("file_path")
        if not file_path:
            raise ValueError("file_path is required")

        sheet_names = await self._excel_service.get_sheet_names(file_path)

        return {
            "file_path": file_path,
            "sheet_names": sheet_names
        }

    async def _handle_get_cell_value(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """获取单元格值"""
        file_path = params.get("file_path")
        sheet_name = params.get("sheet_name")
        cell_address = params.get("cell_address")

        if not all([file_path, sheet_name, cell_address]):
            raise ValueError("file_path, sheet_name, and cell_address are required")

        value = await self._excel_service.get_cell_value(
            file_path, sheet_name, cell_address
        )

        return {
            "file_path": file_path,
            "sheet_name": sheet_name,
            "cell_address": cell_address,
            "value": value
        }
```

## 4. 目录结构

```
local_engine/
├── .doc/                                    # 📚 文档
│   └── LOCAL_ENGINE_PLUGIN_ARCHITECTURE.md  # 本设计文档
│
├── core/                                    # 🏗️ 核心框架
│   ├── __init__.py
│   ├── plugin_base.py                       # 插件基类
│   ├── plugin_manager.py                    # 插件管理器
│   ├── dispatcher.py                        # 请求分发器
│   ├── middleware.py                        # 中间件（日志、追踪、超时）
│   └── exceptions.py                        # 自定义异常
│
├── services/                                # 🔧 共享服务层
│   ├── __init__.py
│   ├── excel_service.py                     # Excel COM 服务
│   ├── execution_service.py                 # 代码执行服务
│   ├── file_service.py                      # 文件操作服务
│   └── cache_service.py                     # 缓存服务
│
├── plugins/                                 # 🔌 插件目录
│   ├── __init__.py
│   │
│   ├── excel/                               # Excel 插件
│   │   ├── __init__.py
│   │   ├── plugin.py                        # 插件实现
│   │   ├── config.py                        # 配置
│   │   └── utils.py                         # 工具函数
│   │
│   ├── autocad/                             # AutoCAD 插件
│   │   ├── __init__.py
│   │   ├── plugin.py
│   │   ├── config.py
│   │   └── utils.py
│   │
│   ├── word/                                # Word 插件
│   │   ├── __init__.py
│   │   ├── plugin.py
│   │   ├── config.py
│   │   └── utils.py
│   │
│   └── computer_use/                        # 计算机使用插件
│       ├── __init__.py
│       ├── plugin.py
│       └── actions/
│           ├── screenshot.py
│           ├── keyboard.py
│           └── mouse.py
│
├── api/                                     # 🌐 API 层
│   ├── __init__.py
│   ├── routes.py                            # 路由定义
│   ├── schemas.py                           # Pydantic 模型
│   └── dependencies.py                      # FastAPI 依赖
│
├── utils/                                   # 🛠️ 工具函数
│   ├── __init__.py
│   ├── logger.py                            # 日志工具
│   ├── validator.py                         # 验证工具
│   └── serializer.py                        # 序列化工具
│
├── config/                                  # ⚙️ 配置
│   ├── __init__.py
│   ├── settings.py                          # 全局配置
│   └── plugins.yaml                         # 插件配置
│
├── tests/                                   # 🧪 测试
│   ├── __init__.py
│   ├── test_excel_plugin.py
│   ├── test_autocad_plugin.py
│   └── test_plugin_manager.py
│
├── main.py                                  # 🚀 应用入口
├── requirements.txt                         # 📦 依赖
└── README.md                                # 📖 说明文档
```

## 5. 完整使用流程

### 5.1 请求流程图

```
┌─────────────┐
│   Backend   │
│  Executor   │
└──────┬──────┘
       │ HTTP POST /api/plugins/excel/execute
       │ {
       │   "action": "get_snapshot",
       │   "params": {"file_path": "D:\\data.xlsx"}
       │ }
       ↓
┌──────────────────────────────────────────┐
│  Layer 1: API Layer (FastAPI)           │
│  - 参数验证（Pydantic）                   │
│  - 提取 plugin_name 和 request           │
└──────────────┬───────────────────────────┘
               ↓
┌──────────────────────────────────────────┐
│  Layer 2: Dispatcher                     │
│  - 查找插件：plugin_manager.get("excel") │
│  - 中间件：日志、追踪、超时               │
└──────────────┬───────────────────────────┘
               ↓
┌──────────────────────────────────────────┐
│  Layer 3: Excel Plugin                   │
│  - validate_request()                    │
│  - handle_request()                      │
│    ├─ 路由到 _handle_get_snapshot()      │
│    └─ 调用 excel_service                 │
└──────────────┬───────────────────────────┘
               ↓
┌──────────────────────────────────────────┐
│  Layer 4: Excel Service                  │
│  - 获取 COM 对象（对象池）                │
│  - 打开 Excel 文件                        │
│  - 读取数据                               │
│  - 返回快照                               │
└──────────────┬───────────────────────────┘
               ↓
       返回响应给 Backend
       {
         "status": "success",
         "data": {
           "file_path": "...",
           "sheets": [...]
         }
       }
```

### 5.2 代码示例

**应用启动**：

```python
# main.py

from fastapi import FastAPI
from core.plugin_manager import PluginManager
from services.excel_service import ExcelService
from services.execution_service import ExecutionService
from plugins.excel.plugin import ExcelPlugin
from api.routes import router

app = FastAPI()

@app.on_event("startup")
async def startup():
    # 1. 创建插件管理器
    manager = PluginManager()

    # 2. 注册服务
    manager.register_service("excel_service", ExcelService())
    manager.register_service("execution_service", ExecutionService())

    # 3. 注册插件
    manager.register_plugin(ExcelPlugin)
    # manager.auto_discover_plugins()  # 或自动发现

    # 4. 初始化所有插件
    await manager.initialize_all()

@app.on_event("shutdown")
async def shutdown():
    manager = PluginManager()
    await manager.shutdown_all()

app.include_router(router, prefix="/api")
```

**API 路由**：

```python
# api/routes.py

from fastapi import APIRouter, HTTPException
from core.plugin_manager import PluginManager
from core.plugin_base import PluginRequest, PluginResponse

router = APIRouter()

@router.post("/plugins/{plugin_name}/execute")
async def execute_plugin_action(
    plugin_name: str,
    request: PluginRequest
) -> PluginResponse:
    """
    执行插件动作

    路径：POST /api/plugins/excel/execute
    """
    manager = PluginManager()

    # 获取插件
    plugin = manager.get_plugin(plugin_name)
    if not plugin:
        raise HTTPException(404, f"Plugin '{plugin_name}' not found")

    # 执行请求
    response = await plugin.handle_request(request)

    return response

@router.get("/plugins")
async def list_plugins():
    """列出所有插件"""
    manager = PluginManager()
    return {
        "plugins": [
            metadata.dict() for metadata in manager.list_plugins()
        ]
    }
```

## 6. 优势总结

### 6.1 扩展性

✅ **添加新插件无需修改核心代码**
- 只需继承 `BasePlugin`
- 实现标准接口
- 放入 `plugins/` 目录

✅ **插件间独立**
- 互不干扰
- 独立部署
- 独立测试

### 6.2 可维护性

✅ **统一的接口和数据格式**
- PluginRequest / PluginResponse
- 标准化错误处理

✅ **清晰的职责分离**
- API Layer → Dispatcher → Plugin → Service

### 6.3 性能

✅ **异步处理**
- 所有 IO 操作异步化
- 高并发支持

✅ **资源池化**
- COM 对象池
- 连接池

✅ **缓存机制**
- 可配置缓存
- 减少重复计算

### 6.4 可观测性

✅ **完整的日志**
- 结构化日志
- 请求追踪

✅ **性能监控**
- 执行时间
- 资源使用

### 6.5 工业级特性

✅ **参考大公司实践**
- VSCode 插件架构
- Spring 依赖注入
- Express 中间件模式

✅ **企业级功能**
- 错误隔离
- 熔断机制
- 优雅关闭

## 7. 下一步实现计划

1. ✅ **设计文档**（本文档）
2. 🔄 **核心框架实现**
   - plugin_base.py
   - plugin_manager.py
   - dispatcher.py
3. 🔄 **Excel 插件实现**
   - ExcelPlugin
   - ExcelService
4. 🔄 **API 层实现**
   - routes.py
   - schemas.py
5. 🔄 **测试和文档**
   - 单元测试
   - 集成测试
   - API 文档
