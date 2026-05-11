# Local Engine 架构设计 v2

> 基于现有代码结构的渐进式改进方案

## 1. 设计目标

### 1.1 核心目标

1. **复用现有代码**：充分利用 `controllers/` 下已有实现
2. **统一接口**：标准化 controller 的实现方式
3. **易于扩展**：添加新功能（Excel、Word、CAD）更简单
4. **保持简单**：不过度设计，够用就好

### 1.2 非目标（暂不实现）

- ❌ COM 对象池（Local Engine 单客户端，不需要）
- ❌ 并发控制（通常只有一个前端连接）
- ❌ 复杂的中间件系统
- ❌ 熔断、限流等微服务特性

## 2. 分层架构（简化版）

```
┌─────────────────────────────────────────────────────────────────┐
│                     Layer 1: API Layer                          │
│                    (FastAPI Routes)                             │
│  - 统一路由：POST /api/execute/{controller_name}                 │
│  - 参数验证（Pydantic）                                          │
├─────────────────────────────────────────────────────────────────┤
│                  Layer 2: Controller Layer                      │
│                 (业务逻辑处理器)                                  │
│  - ExcelController: 获取数据、执行代码                            │
│  - ComputerUseController: 截图、键鼠操作（复用现有）              │
│  - AutoCADController: CAD 操作                                  │
│  - 所有 Controller 继承 BaseController                           │
├─────────────────────────────────────────────────────────────────┤
│                  Layer 3: Service Layer                         │
│                (共享服务，可选)                                   │
│  - ExcelService: Excel COM 操作                                 │
│  - ExecutionService: PowerShell 执行                            │
│  - 复用现有 controllers 中的工具函数                              │
├─────────────────────────────────────────────────────────────────┤
│                  Layer 4: Utils (简化)                          │
│  - logger.py: 简单的日志工具                                     │
│  - validator.py: 参数验证                                        │
└─────────────────────────────────────────────────────────────────┘
```

## 3. 核心接口定义

### 3.1 BaseController（基础控制器）

```python
# core/base_controller.py

from abc import ABC, abstractmethod
from typing import Any, Dict, List
from pydantic import BaseModel
import logging

logger = logging.getLogger(__name__)


class ControllerRequest(BaseModel):
    """统一请求格式"""
    action: str                    # 动作名称（如 "get_snapshot", "execute_code"）
    params: Dict[str, Any] = {}    # 请求参数


class ControllerResponse(BaseModel):
    """统一响应格式"""
    success: bool                  # 是否成功
    data: Dict[str, Any] = {}      # 响应数据
    error: str = ""                # 错误信息


class BaseController(ABC):
    """
    Controller 基类

    所有 controller 必须继承此类并实现核心方法
    """

    def __init__(self):
        """初始化"""
        self.name = self.__class__.__name__
        self.logger = logging.getLogger(self.name)

    @abstractmethod
    def get_supported_actions(self) -> List[str]:
        """
        返回支持的动作列表

        例如：["get_snapshot", "execute_code", "get_sheet_names"]
        """
        pass

    @abstractmethod
    async def handle_action(
        self,
        action: str,
        params: Dict[str, Any]
    ) -> ControllerResponse:
        """
        处理动作请求

        Args:
            action: 动作名称
            params: 参数字典

        Returns:
            ControllerResponse: 统一响应
        """
        pass

    # === 可选方法 ===

    def validate_action(self, action: str) -> None:
        """验证动作是否支持"""
        if action not in self.get_supported_actions():
            raise ValueError(
                f"Unsupported action: {action}. "
                f"Supported: {self.get_supported_actions()}"
            )

    async def initialize(self) -> None:
        """初始化（可选重写）"""
        pass

    async def cleanup(self) -> None:
        """清理资源（可选重写）"""
        pass
```

### 3.2 ControllerRegistry（控制器注册表）

```python
# core/controller_registry.py

from typing import Dict, Optional
from .base_controller import BaseController
import logging

logger = logging.getLogger(__name__)


class ControllerRegistry:
    """
    Controller 注册表（单例）

    负责：
    1. 注册和管理所有 controller
    2. 路由请求到正确的 controller
    """

    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._controllers: Dict[str, BaseController] = {}
        return cls._instance

    def register(self, name: str, controller: BaseController) -> None:
        """
        注册 controller

        Args:
            name: controller 名称（如 "excel", "computer_use"）
            controller: controller 实例
        """
        if name in self._controllers:
            raise ValueError(f"Controller '{name}' already registered")

        self._controllers[name] = controller
        logger.info(f"[Registry] Registered controller: {name}")

    def get(self, name: str) -> Optional[BaseController]:
        """获取 controller"""
        return self._controllers.get(name)

    def list_all(self) -> Dict[str, BaseController]:
        """列出所有 controller"""
        return self._controllers.copy()

    async def initialize_all(self) -> None:
        """初始化所有 controller"""
        for name, controller in self._controllers.items():
            try:
                await controller.initialize()
                logger.info(f"[Registry] Initialized controller: {name}")
            except Exception as e:
                logger.error(f"[Registry] Failed to initialize {name}: {e}")

    async def cleanup_all(self) -> None:
        """清理所有 controller"""
        for name, controller in self._controllers.items():
            try:
                await controller.cleanup()
                logger.info(f"[Registry] Cleaned up controller: {name}")
            except Exception as e:
                logger.error(f"[Registry] Error cleaning up {name}: {e}")
```

## 4. 复用现有代码：Computer Use Controller

### 4.1 包装现有实现

```python
# controllers/computer_use/controller.py

from core.base_controller import BaseController, ControllerRequest, ControllerResponse
from typing import Dict, Any, List
import asyncio

# 导入现有实现
from .api import (
    take_screenshot,
    get_screen_info,
    # ... 其他现有函数
)


class ComputerUseController(BaseController):
    """
    计算机使用控制器

    复用现有的 computer_use 实现
    """

    def get_supported_actions(self) -> List[str]:
        return [
            "screenshot",
            "screen_info",
            "click",
            "type",
            "key"
        ]

    async def handle_action(
        self,
        action: str,
        params: Dict[str, Any]
    ) -> ControllerResponse:
        """处理动作"""
        self.validate_action(action)

        try:
            # 路由到具体方法
            if action == "screenshot":
                result = await self._handle_screenshot(params)
            elif action == "screen_info":
                result = await self._handle_screen_info(params)
            elif action == "click":
                result = await self._handle_click(params)
            # ... 其他动作

            return ControllerResponse(
                success=True,
                data=result
            )

        except Exception as e:
            self.logger.error(f"Error handling {action}: {e}")
            return ControllerResponse(
                success=False,
                error=str(e)
            )

    # === 包装现有实现 ===

    async def _handle_screenshot(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """包装现有的截图函数"""
        # 复用现有代码
        result = await take_screenshot()
        return {"screenshot": result}

    async def _handle_screen_info(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """包装现有的屏幕信息函数"""
        result = await get_screen_info()
        return result

    async def _handle_click(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """鼠标点击"""
        # 调用现有实现或直接实现
        x = params.get("x")
        y = params.get("y")
        # ... 实现点击逻辑
        return {"success": True}
```

## 5. Excel Controller 实现

### 5.1 简化版（无对象池）

```python
# controllers/excel/controller.py

from core.base_controller import BaseController, ControllerResponse
from typing import Dict, Any, List
import asyncio
import logging

logger = logging.getLogger(__name__)


class ExcelController(BaseController):
    """
    Excel 控制器

    功能：
    1. 获取 Excel 文件快照
    2. 执行 PowerShell 代码
    """

    def get_supported_actions(self) -> List[str]:
        return [
            "get_snapshot",
            "execute_code",
            "get_sheet_names"
        ]

    async def handle_action(
        self,
        action: str,
        params: Dict[str, Any]
    ) -> ControllerResponse:
        """处理动作"""
        self.validate_action(action)

        try:
            if action == "get_snapshot":
                data = await self._get_snapshot(params)
            elif action == "execute_code":
                data = await self._execute_code(params)
            elif action == "get_sheet_names":
                data = await self._get_sheet_names(params)

            return ControllerResponse(success=True, data=data)

        except Exception as e:
            self.logger.error(f"Error: {e}")
            return ControllerResponse(success=False, error=str(e))

    # === 业务方法 ===

    async def _get_snapshot(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """
        获取 Excel 快照

        参数:
            file_path: str
            sheet_name: str (可选)
            max_rows: int (可选)
        """
        file_path = params.get("file_path")
        sheet_name = params.get("sheet_name")
        max_rows = params.get("max_rows")

        if not file_path:
            raise ValueError("file_path is required")

        # 在线程池执行 COM 操作
        loop = asyncio.get_event_loop()
        result = await loop.run_in_executor(
            None,
            self._read_excel_sync,
            file_path,
            sheet_name,
            max_rows
        )

        return result

    def _read_excel_sync(
        self,
        file_path: str,
        sheet_name: str,
        max_rows: int
    ) -> Dict[str, Any]:
        """同步读取 Excel（COM 操作）"""
        import win32com.client
        import pythoncom

        pythoncom.CoInitialize()
        try:
            excel = win32com.client.Dispatch("Excel.Application")
            excel.Visible = False
            excel.DisplayAlerts = False

            workbook = excel.Workbooks.Open(file_path, ReadOnly=True)

            snapshot = {
                "file_path": file_path,
                "sheets": []
            }

            # 确定要读取的工作表
            if sheet_name:
                sheets = [workbook.Sheets(sheet_name)]
            else:
                sheets = list(workbook.Sheets)

            # 读取数据
            for sheet in sheets:
                sheet_data = self._read_sheet(sheet, max_rows)
                snapshot["sheets"].append(sheet_data)

            workbook.Close(SaveChanges=False)
            excel.Quit()

            return snapshot

        finally:
            pythoncom.CoUninitialize()

    def _read_sheet(self, sheet, max_rows: int) -> Dict[str, Any]:
        """读取单个工作表"""
        used_range = sheet.UsedRange
        rows_count = used_range.Rows.Count
        cols_count = used_range.Columns.Count

        # 应用行数限制
        if max_rows and rows_count > max_rows:
            rows_count = max_rows

        # 读取数据
        values = []
        for row_idx in range(1, rows_count + 1):
            row_data = []
            for col_idx in range(1, cols_count + 1):
                cell = sheet.Cells(row_idx, col_idx)
                row_data.append(cell.Value)
            values.append(row_data)

        # 读取公式
        formulas = []
        for row_idx in range(1, rows_count + 1):
            row_formulas = []
            for col_idx in range(1, cols_count + 1):
                cell = sheet.Cells(row_idx, col_idx)
                formula = cell.Formula if cell.HasFormula else None
                row_formulas.append(formula)
            formulas.append(row_formulas)

        return {
            "name": sheet.Name,
            "dimensions": {"rows": rows_count, "cols": cols_count},
            "values": values,
            "formulas": formulas
        }

    async def _execute_code(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """
        执行 PowerShell 代码

        参数:
            code: str
            timeout: int (可选，默认 30)
        """
        code = params.get("code")
        timeout = params.get("timeout", 30)

        if not code:
            raise ValueError("code is required")

        # 执行 PowerShell
        process = await asyncio.create_subprocess_exec(
            "powershell.exe",
            "-NoProfile",
            "-NonInteractive",
            "-Command",
            code,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE
        )

        try:
            stdout, stderr = await asyncio.wait_for(
                process.communicate(),
                timeout=timeout
            )
        except asyncio.TimeoutError:
            process.kill()
            await process.wait()
            raise TimeoutError(f"Execution timed out after {timeout}s")

        return {
            "success": process.returncode == 0,
            "output": stdout.decode('utf-8', errors='ignore'),
            "error": stderr.decode('utf-8', errors='ignore') if process.returncode != 0 else None,
            "exit_code": process.returncode
        }

    async def _get_sheet_names(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """获取工作表名称列表"""
        file_path = params.get("file_path")
        if not file_path:
            raise ValueError("file_path is required")

        loop = asyncio.get_event_loop()

        def _get_names():
            import win32com.client
            import pythoncom

            pythoncom.CoInitialize()
            try:
                excel = win32com.client.Dispatch("Excel.Application")
                excel.Visible = False
                workbook = excel.Workbooks.Open(file_path, ReadOnly=True)
                names = [sheet.Name for sheet in workbook.Sheets]
                workbook.Close(SaveChanges=False)
                excel.Quit()
                return names
            finally:
                pythoncom.CoUninitialize()

        sheet_names = await loop.run_in_executor(None, _get_names)

        return {
            "file_path": file_path,
            "sheet_names": sheet_names
        }
```

## 6. 统一 API 路由

### 6.1 简化的路由定义

```python
# api/routes.py

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Dict, Any
from core.controller_registry import ControllerRegistry
from core.base_controller import ControllerRequest
import logging

logger = logging.getLogger(__name__)
router = APIRouter()


class ExecuteRequest(BaseModel):
    """执行请求"""
    action: str
    params: Dict[str, Any] = {}


@router.post("/api/execute/{controller_name}")
async def execute_action(
    controller_name: str,
    request: ExecuteRequest
):
    """
    统一执行端点

    示例：
        POST /api/execute/excel
        {
            "action": "get_snapshot",
            "params": {
                "file_path": "D:\\data.xlsx",
                "sheet_name": "Sheet1"
            }
        }
    """
    registry = ControllerRegistry()

    # 获取 controller
    controller = registry.get(controller_name)
    if not controller:
        raise HTTPException(404, f"Controller '{controller_name}' not found")

    # 执行动作
    try:
        response = await controller.handle_action(
            action=request.action,
            params=request.params
        )

        if response.success:
            return {
                "success": True,
                "data": response.data
            }
        else:
            return {
                "success": False,
                "error": response.error
            }

    except Exception as e:
        logger.error(f"Error executing {controller_name}.{request.action}: {e}")
        return {
            "success": False,
            "error": str(e)
        }


@router.get("/api/controllers")
async def list_controllers():
    """列出所有 controller"""
    registry = ControllerRegistry()
    controllers = registry.list_all()

    return {
        "controllers": [
            {
                "name": name,
                "actions": controller.get_supported_actions()
            }
            for name, controller in controllers.items()
        ]
    }
```

## 7. 应用入口

### 7.1 main.py

```python
# main.py

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from core.controller_registry import ControllerRegistry
from controllers.excel.controller import ExcelController
from controllers.computer_use.controller import ComputerUseController
from api.routes import router
import uvicorn
import logging

# 简单的日志配置
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

app = FastAPI(title="Local Engine")

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
async def startup():
    """应用启动"""
    registry = ControllerRegistry()

    # 注册 controllers
    registry.register("excel", ExcelController())
    registry.register("computer_use", ComputerUseController())
    # registry.register("autocad", AutoCADController())  # 按需添加

    # 初始化
    await registry.initialize_all()


@app.on_event("shutdown")
async def shutdown():
    """应用关闭"""
    registry = ControllerRegistry()
    await registry.cleanup_all()


# 注册路由
app.include_router(router)


@app.get("/health")
async def health():
    return {"status": "ok", "service": "local_engine"}


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8324)
```

## 8. 目录结构

```
local_engine/
├── .doc/                          # 文档
│   ├── LOCAL_ENGINE_ARCHITECTURE_V2.md
│   └── EXCEL_CONTROLLER_GUIDE.md
│
├── core/                          # 核心框架（简化）
│   ├── __init__.py
│   ├── base_controller.py         # 基础控制器
│   └── controller_registry.py     # 注册表
│
├── controllers/                   # 控制器（业务逻辑）
│   ├── __init__.py
│   │
│   ├── computer_use/              # ✅ 复用现有实现
│   │   ├── api.py                 # 现有代码
│   │   └── controller.py          # 新增：包装器
│   │
│   ├── excel/                     # Excel 控制器
│   │   ├── __init__.py
│   │   └── controller.py
│   │
│   └── autocad/                   # AutoCAD 控制器（按需）
│       ├── __init__.py
│       └── controller.py
│
├── api/                           # API 层
│   ├── __init__.py
│   └── routes.py                  # 统一路由
│
├── utils/                         # 工具（简化）
│   ├── __init__.py
│   └── logger.py                  # 简单日志
│
├── main.py                        # 应用入口
├── requirements.txt
└── README.md
```

## 9. 与 Backend 集成

### 9.1 Backend 调用方式

```python
# backend/executor.py

async def _handle_cua_request(self, request_event, interaction_manager):
    """处理 cua_request"""
    request_id = request_event.get("requestId")
    request_type = request_event.get("requestType")  # "excel_snapshot"
    params = request_event.get("params", {})

    try:
        # 调用 Local Engine 统一接口
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{self.local_engine_url}/api/execute/excel",  # ← 统一格式
                json={
                    "action": "get_snapshot",  # 从 request_type 映射
                    "params": params
                },
                timeout=60.0
            )
            response.raise_for_status()
            result = response.json()

        # 发送给 AI Run
        if result["success"]:
            await self._send_data_to_ai_run(request_id, result["data"])
        else:
            raise Exception(result.get("error", "Unknown error"))

    except Exception as e:
        await self._send_error_to_ai_run(request_id, str(e))
```

## 10. 优势总结

### 10.1 相比原有实现

| 特性 | 原有实现 | 新架构 |
|-----|---------|-------|
| **统一接口** | ❌ 每个功能不同接口 | ✅ 所有继承 BaseController |
| **代码复用** | ❌ 每个功能独立实现 | ✅ 复用现有 computer_use |
| **扩展性** | ❌ 手动修改 routes.py | ✅ 注册即可 |
| **生命周期** | ❌ 无 | ✅ initialize/cleanup |
| **错误处理** | ❌ 各自实现 | ✅ 统一格式 |

### 10.2 相比过度设计版本

| 特性 | 过度设计 | 简化版 |
|-----|---------|-------|
| **对象池** | ✅ ExcelCOMPool | ❌ 不需要（单客户端） |
| **并发控制** | ✅ 信号量/限流 | ❌ 不需要 |
| **复杂日志** | ✅ 结构化日志系统 | ✅ 简单 logging |
| **中间件** | ✅ 完整中间件系统 | ❌ 不需要 |
| **代码量** | ~1500 行 | ~500 行 |

## 11. 实施建议

### 11.1 渐进式迁移（推荐）

**第 1 步**（1 天）：
- ✅ 创建 `core/base_controller.py`
- ✅ 创建 `core/controller_registry.py`
- ✅ 创建 `api/routes.py`

**第 2 步**（半天）：
- ✅ 包装现有 `computer_use` 为 controller
- ✅ 测试验证

**第 3 步**（1 天）：
- ✅ 实现 `ExcelController`
- ✅ 与 Backend 集成测试

**第 4 步**（按需）：
- ✅ 添加其他 controller（AutoCAD、Word）

### 11.2 代码量估算

- 核心框架：~200 行
- Excel Controller：~250 行
- API 路由：~50 行
- 总计：~500 行

**开发时间**：2-3 天

## 12. 总结

### 核心改进

1. ✅ **统一接口**：BaseController 标准化实现方式
2. ✅ **复用代码**：充分利用现有 controllers
3. ✅ **简单够用**：不过度设计，保持实用
4. ✅ **易于扩展**：添加新功能只需实现 controller

### 适合场景

- ✅ Local Engine（单客户端）
- ✅ 快速迭代
- ✅ 中小规模项目

### 不适合场景

- ❌ 高并发多客户端（需要对象池）
- ❌ 微服务架构（需要完整中间件）
- ❌ 大规模企业应用（需要更多企业级特性）
