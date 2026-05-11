# Excel Controller 实现指南

> 基于简化架构的 Excel 控制器实现

## 1. 快速开始

### 1.1 目标

实现 Excel 控制器，支持：
1. 获取 Excel 文件快照（响应 Backend 的 cua_request）
2. 执行 PowerShell 代码（操作 Excel）

### 1.2 核心文件

```
controllers/excel/
├── __init__.py
└── controller.py          # Excel 控制器实现
```

## 2. 完整实现

### 2.1 Excel Controller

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

    支持的动作：
    - get_snapshot: 获取 Excel 文件快照
    - execute_code: 执行 PowerShell 代码
    - get_sheet_names: 获取工作表名称列表
    """

    def get_supported_actions(self) -> List[str]:
        """返回支持的动作"""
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
        """
        处理动作请求

        Args:
            action: 动作名称
            params: 参数字典

        Returns:
            ControllerResponse
        """
        # 验证动作
        self.validate_action(action)

        try:
            # 路由到具体方法
            if action == "get_snapshot":
                data = await self._get_snapshot(params)
            elif action == "execute_code":
                data = await self._execute_code(params)
            elif action == "get_sheet_names":
                data = await self._get_sheet_names(params)
            else:
                raise ValueError(f"Unknown action: {action}")

            return ControllerResponse(
                success=True,
                data=data
            )

        except Exception as e:
            self.logger.error(f"Error handling {action}: {e}", exc_info=True)
            return ControllerResponse(
                success=False,
                error=str(e)
            )

    # ========== 业务方法 ==========

    async def _get_snapshot(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """
        获取 Excel 文件快照

        参数:
            file_path: str - Excel 文件路径（必需）
            sheet_name: str - 工作表名称（可选，None 表示所有工作表）
            max_rows: int - 最大行数限制（可选）
            include_formulas: bool - 是否包含公式（可选，默认 True）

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
        max_rows = params.get("max_rows")
        include_formulas = params.get("include_formulas", True)

        # 在线程池执行 COM 操作（避免阻塞）
        loop = asyncio.get_event_loop()
        result = await loop.run_in_executor(
            None,
            self._read_excel_sync,
            file_path,
            sheet_name,
            max_rows,
            include_formulas
        )

        return result

    def _read_excel_sync(
        self,
        file_path: str,
        sheet_name: str,
        max_rows: int,
        include_formulas: bool
    ) -> Dict[str, Any]:
        """
        同步读取 Excel（COM 操作）

        注意：必须在单独线程中执行
        """
        import win32com.client
        import pythoncom

        # COM 初始化（每个线程都需要）
        pythoncom.CoInitialize()

        try:
            # 创建 Excel 实例
            excel = win32com.client.Dispatch("Excel.Application")
            excel.Visible = False
            excel.DisplayAlerts = False

            # 打开工作簿
            workbook = excel.Workbooks.Open(file_path, ReadOnly=True)

            snapshot = {
                "file_path": file_path,
                "workbook_name": workbook.Name,
                "sheets": []
            }

            # 确定要读取的工作表
            if sheet_name:
                sheets_to_read = [workbook.Sheets(sheet_name)]
            else:
                sheets_to_read = list(workbook.Sheets)

            # 读取每个工作表
            for sheet in sheets_to_read:
                sheet_data = self._read_sheet(sheet, max_rows, include_formulas)
                snapshot["sheets"].append(sheet_data)

            # 关闭工作簿
            workbook.Close(SaveChanges=False)
            excel.Quit()

            return snapshot

        finally:
            # COM 清理
            pythoncom.CoUninitialize()

    def _read_sheet(
        self,
        sheet,
        max_rows: int,
        include_formulas: bool
    ) -> Dict[str, Any]:
        """读取单个工作表数据"""
        used_range = sheet.UsedRange

        # 获取维度
        rows_count = used_range.Rows.Count
        cols_count = used_range.Columns.Count

        # 应用行数限制
        if max_rows and rows_count > max_rows:
            rows_count = max_rows

        # 读取值
        values = []
        for row_idx in range(1, rows_count + 1):
            row_data = []
            for col_idx in range(1, cols_count + 1):
                cell = sheet.Cells(row_idx, col_idx)
                row_data.append(cell.Value)
            values.append(row_data)

        # 读取公式（可选）
        formulas = None
        if include_formulas:
            formulas = []
            for row_idx in range(1, rows_count + 1):
                row_formulas = []
                for col_idx in range(1, cols_count + 1):
                    cell = sheet.Cells(row_idx, col_idx)
                    formula = cell.Formula if cell.HasFormula else None
                    row_formulas.append(formula)
                formulas.append(row_formulas)

        sheet_data = {
            "name": sheet.Name,
            "dimensions": {
                "rows": rows_count,
                "cols": cols_count
            },
            "values": values
        }

        if formulas is not None:
            sheet_data["formulas"] = formulas

        return sheet_data

    async def _execute_code(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """
        执行 PowerShell 代码

        参数:
            code: str - PowerShell 代码（必需）
            timeout: int - 超时时间（秒，可选，默认 30）

        返回:
            {
                "success": true,
                "output": "...",
                "error": null,
                "exit_code": 0
            }
        """
        code = params.get("code")
        if not code:
            raise ValueError("code is required")

        timeout = params.get("timeout", 30)

        # 创建 PowerShell 进程
        process = await asyncio.create_subprocess_exec(
            "powershell.exe",
            "-NoProfile",
            "-NonInteractive",
            "-Command",
            code,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE
        )

        # 等待执行完成（带超时）
        try:
            stdout, stderr = await asyncio.wait_for(
                process.communicate(),
                timeout=timeout
            )
        except asyncio.TimeoutError:
            # 超时，杀死进程
            process.kill()
            await process.wait()
            raise TimeoutError(f"PowerShell execution timed out after {timeout}s")

        # 解析输出
        output = stdout.decode('utf-8', errors='ignore')
        error_output = stderr.decode('utf-8', errors='ignore')

        return {
            "success": process.returncode == 0,
            "output": output,
            "error": error_output if process.returncode != 0 else None,
            "exit_code": process.returncode
        }

    async def _get_sheet_names(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """
        获取工作表名称列表

        参数:
            file_path: str - Excel 文件路径（必需）

        返回:
            {
                "file_path": "...",
                "sheet_names": ["Sheet1", "Sheet2", ...]
            }
        """
        file_path = params.get("file_path")
        if not file_path:
            raise ValueError("file_path is required")

        # 在线程池执行
        loop = asyncio.get_event_loop()

        def _get_names_sync():
            import win32com.client
            import pythoncom

            pythoncom.CoInitialize()
            try:
                excel = win32com.client.Dispatch("Excel.Application")
                excel.Visible = False
                excel.DisplayAlerts = False

                workbook = excel.Workbooks.Open(file_path, ReadOnly=True)
                names = [sheet.Name for sheet in workbook.Sheets]

                workbook.Close(SaveChanges=False)
                excel.Quit()

                return names
            finally:
                pythoncom.CoUninitialize()

        sheet_names = await loop.run_in_executor(None, _get_names_sync)

        return {
            "file_path": file_path,
            "sheet_names": sheet_names
        }
```

## 3. 注册和使用

### 3.1 在 main.py 中注册

```python
# main.py

from controllers.excel.controller import ExcelController

@app.on_event("startup")
async def startup():
    registry = ControllerRegistry()

    # 注册 Excel controller
    registry.register("excel", ExcelController())

    await registry.initialize_all()
```

### 3.2 API 调用示例

**获取 Excel 快照**：

```bash
curl -X POST http://localhost:8324/api/execute/excel \
  -H "Content-Type: application/json" \
  -d '{
    "action": "get_snapshot",
    "params": {
      "file_path": "D:\\销售数据.xlsx",
      "sheet_name": "Sheet1",
      "max_rows": 800
    }
  }'
```

**响应**：
```json
{
  "success": true,
  "data": {
    "file_path": "D:\\销售数据.xlsx",
    "workbook_name": "销售数据.xlsx",
    "sheets": [
      {
        "name": "Sheet1",
        "dimensions": {"rows": 100, "cols": 10},
        "values": [
          ["产品", "数量", "单价", "总价"],
          ["产品A", 10, 100, 1000],
          ...
        ],
        "formulas": [
          [null, null, null, null],
          [null, null, null, "=B2*C2"],
          ...
        ]
      }
    ]
  }
}
```

**执行 PowerShell 代码**：

```bash
curl -X POST http://localhost:8324/api/execute/excel \
  -H "Content-Type: application/json" \
  -d '{
    "action": "execute_code",
    "params": {
      "code": "$excel = New-Object -ComObject Excel.Application; Write-Output \"Excel version: $($excel.Version)\"; $excel.Quit()",
      "timeout": 30
    }
  }'
```

**响应**：
```json
{
  "success": true,
  "data": {
    "success": true,
    "output": "Excel version: 16.0\n",
    "error": null,
    "exit_code": 0
  }
}
```

## 4. Backend 集成

### 4.1 Backend Executor 调用

```python
# backend/executor.py

async def _handle_cua_request(self, request_event, interaction_manager):
    """处理 cua_request 事件"""
    request_id = request_event.get("requestId")
    request_type = request_event.get("requestType")  # "excel_snapshot"
    params = request_event.get("params", {})

    try:
        # 1. 调用 Local Engine
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{self.local_engine_url}/api/execute/excel",
                json={
                    "action": "get_snapshot",  # 从 request_type 映射
                    "params": params
                },
                timeout=60.0
            )
            response.raise_for_status()
            result = response.json()

        # 2. 验证结果
        if not result["success"]:
            raise Exception(result.get("error", "Unknown error"))

        # 3. 发送给 AI Run
        await self._send_data_to_ai_run(request_id, result["data"])

        logger.info(f"[Executor] cua_request {request_id} completed successfully")

    except Exception as e:
        logger.error(f"[Executor] cua_request {request_id} failed: {e}")
        await self._send_error_to_ai_run(request_id, str(e))
```

### 4.2 请求类型映射

```python
# backend/executor.py

def _map_request_type_to_action(self, request_type: str) -> str:
    """映射 cua_request 类型到 Local Engine 动作"""
    mapping = {
        "excel_snapshot": "get_snapshot",
        "excel_execute": "execute_code",
        "excel_sheets": "get_sheet_names",
    }
    return mapping.get(request_type, request_type)
```

## 5. 完整数据流

```
AI Run (发起 cua_request)
    ↓ SSE
    {
      "type": "cua_request",
      "requestId": "req_excel_abc123",
      "requestType": "excel_snapshot",
      "params": {
        "file_path": "D:\\销售数据.xlsx",
        "sheet_name": "Sheet1",
        "max_rows": 800
      }
    }

Backend Executor (_handle_cua_request)
    ↓ HTTP POST /api/execute/excel
    {
      "action": "get_snapshot",
      "params": {
        "file_path": "D:\\销售数据.xlsx",
        "sheet_name": "Sheet1",
        "max_rows": 800
      }
    }

Local Engine (ExcelController)
    ↓ 在线程池执行 COM 操作
    ↓ 打开 Excel
    ↓ 读取 Sheet1 数据
    ↓ 关闭 Excel
    ↓ 返回快照

    {
      "success": true,
      "data": {
        "file_path": "D:\\销售数据.xlsx",
        "sheets": [...]
      }
    }

Backend Executor
    ↓ HTTP POST /ai-run/request-response/req_excel_abc123
    {
      "data": {"file_path": "...", "sheets": [...]},
      "error": null
    }

AI Run (解除阻塞)
    ↓ 继续处理 Excel 数据
```

## 6. 测试

### 6.1 单元测试

```python
# tests/test_excel_controller.py

import pytest
from controllers.excel.controller import ExcelController


@pytest.fixture
def excel_controller():
    """创建 Excel controller 实例"""
    return ExcelController()


@pytest.mark.asyncio
async def test_get_snapshot(excel_controller):
    """测试获取快照"""
    response = await excel_controller.handle_action(
        action="get_snapshot",
        params={
            "file_path": "D:\\test_data.xlsx",
            "sheet_name": "Sheet1",
            "max_rows": 100
        }
    )

    assert response.success is True
    assert "sheets" in response.data
    assert len(response.data["sheets"]) > 0


@pytest.mark.asyncio
async def test_execute_code(excel_controller):
    """测试执行代码"""
    code = """
    $excel = New-Object -ComObject Excel.Application
    Write-Output "Excel version: $($excel.Version)"
    $excel.Quit()
    """

    response = await excel_controller.handle_action(
        action="execute_code",
        params={"code": code, "timeout": 30}
    )

    assert response.success is True
    assert response.data["success"] is True
    assert "Excel version" in response.data["output"]
```

### 6.2 集成测试

```python
# tests/test_integration.py

import pytest
from httpx import AsyncClient
from main import app


@pytest.mark.asyncio
async def test_execute_endpoint():
    """测试统一执行端点"""
    async with AsyncClient(app=app, base_url="http://test") as client:
        response = await client.post(
            "/api/execute/excel",
            json={
                "action": "get_snapshot",
                "params": {
                    "file_path": "D:\\test_data.xlsx",
                    "sheet_name": "Sheet1"
                }
            }
        )

        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert "sheets" in data["data"]
```

## 7. 常见问题

### 7.1 COM 初始化错误

**问题**：`CoInitialize has not been called`

**解决**：确保在线程池执行器中调用 `pythoncom.CoInitialize()`

```python
def _read_excel_sync(self, ...):
    pythoncom.CoInitialize()  # ← 必须
    try:
        # ... COM 操作
    finally:
        pythoncom.CoUninitialize()  # ← 必须
```

### 7.2 Excel 文件被占用

**问题**：`The file is already open`

**解决**：使用 `ReadOnly=True` 打开

```python
workbook = excel.Workbooks.Open(file_path, ReadOnly=True)  # ← ReadOnly
```

### 7.3 超时处理

**问题**：PowerShell 执行时间过长

**解决**：设置合理的超时时间

```python
try:
    stdout, stderr = await asyncio.wait_for(
        process.communicate(),
        timeout=30  # ← 超时时间
    )
except asyncio.TimeoutError:
    process.kill()
    raise TimeoutError("Execution timed out")
```

## 8. 性能建议

### 8.1 减少读取的数据量

```python
# ✅ 好：限制行数
await controller.handle_action("get_snapshot", {
    "file_path": "large.xlsx",
    "max_rows": 1000  # 只读前 1000 行
})

# ❌ 差：读取整个文件
await controller.handle_action("get_snapshot", {
    "file_path": "large.xlsx"  # 可能有 100 万行
})
```

### 8.2 关闭公式读取（可选）

```python
# 如果不需要公式，可以关闭
await controller.handle_action("get_snapshot", {
    "file_path": "data.xlsx",
    "include_formulas": False  # 节省时间
})
```

### 8.3 只读取特定工作表

```python
# ✅ 好：只读一个工作表
await controller.handle_action("get_snapshot", {
    "file_path": "data.xlsx",
    "sheet_name": "Sheet1"  # 只读 Sheet1
})

# ❌ 差：读取所有工作表
await controller.handle_action("get_snapshot", {
    "file_path": "data.xlsx"  # 读取所有工作表
})
```

## 9. 总结

### 核心特点

1. ✅ **简单**：无对象池，直接创建/销毁 COM 对象
2. ✅ **够用**：满足 Local Engine 单客户端场景
3. ✅ **标准**：继承 BaseController，统一接口
4. ✅ **异步**：COM 操作在线程池执行，不阻塞

### 适用场景

- ✅ 单客户端 Local Engine
- ✅ 中等规模 Excel 文件（< 10MB）
- ✅ 低频请求（不是高并发）

### 不适用场景

- ❌ 高并发多客户端（需要对象池）
- ❌ 超大 Excel 文件（> 100MB）
- ❌ 高频请求（需要缓存）
