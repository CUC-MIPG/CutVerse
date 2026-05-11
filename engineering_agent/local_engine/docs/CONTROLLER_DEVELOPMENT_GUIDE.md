# Controller 开发指南

本文档指导如何为 Local Engine 添加新的 Controller（如 Word、AutoCAD、Photoshop 等）。

基于 Word Controller 的实际开发经验编写，适用于**无 Session 管理**的 COM 自动化场景。

## 目录

1. [开发流程概览](#开发流程概览)
2. [Step 1: 明确需求](#step-1-明确需求)
3. [Step 2: 设计 API](#step-2-设计-api)
4. [Step 3: 实现 Controller](#step-3-实现-controller)
5. [Step 4: 实现 API 端点](#step-4-实现-api-端点)
6. [Step 5: 注册路由](#step-5-注册路由)
7. [Step 6: 编写测试](#step-6-编写测试)
8. [开发注意事项](#开发注意事项)
9. [完整示例：Word Controller](#完整示例word-controller)
10. [Checklist](#checklist)

---

## 开发流程概览

```
1. 明确需求
   ├── 目标应用（MS Word? WPS?）
   ├── 连接方式（COM? API?）
   ├── 是否需要 Session 管理
   └── 用户协作模式

2. 设计 API
   ├── 核心端点（status, open, close, snapshot, step）
   ├── 请求/响应格式
   └── 快照内容设计

3. 实现 Controller
   ├── controllers/{name}/__init__.py
   └── controllers/{name}/controller.py

4. 实现 API 端点
   └── api/v1/{name}.py

5. 注册路由
   └── api/v1/router.py

6. 编写测试
   └── tests/api/{name}/test_api.py
```

---

## Step 1: 明确需求

在开始编码前，先回答以下问题：

### 1.1 目标应用

| 问题 | Word Controller 的答案 |
|------|------------------------|
| 目标应用是什么？ | Microsoft Word（不是 WPS） |
| 使用什么连接方式？ | Windows COM |
| 应用是否已打开？ | 是，连接到用户已打开的 Word |

### 1.2 是否需要 Session 管理？

| 场景 | 是否需要 Session | 原因 |
|------|------------------|------|
| Word/Excel 文档操作 | ❌ 不需要 | 每次通过 COM 重新连接，简单可靠 |
| Browser 多标签页 | ✅ 需要 | 需要保持浏览器连接状态 |
| 数据库连接 | ✅ 需要 | 连接池管理 |

**Word Controller 选择**：不需要 Session，每次 API 调用独立建立 COM 连接。

### 1.3 用户协作模式

```
用户操作 Word ←→ AI 通过 API 操作 Word
         ↓
    同一个文档实例
```

关键点：
- 用户和 AI 操作同一个已打开的文档
- AI 执行操作后，用户能立即看到变化
- 需要激活窗口、取消最小化

---

## Step 2: 设计 API

### 2.1 核心端点

对于 Office 类应用，推荐以下端点设计：

| 端点 | 方法 | 描述 |
|------|------|------|
| `/status` | GET | 检查应用状态 |
| `/open` | POST | 打开文档 |
| `/close` | POST | 关闭文档 |
| `/snapshot` | POST | 获取文档快照（内容 + 截图） |
| `/step` | POST | 执行代码并返回快照 |

### 2.2 统一响应格式

```json
// 成功
{
    "success": true,
    "data": { ... }
}

// 失败
{
    "success": false,
    "error": "错误信息"
}
```

### 2.3 `/step` 接口设计（核心）

这是 AI Agent 的主要接口：

```json
// 请求
{
    "code": "PowerShell 或 Python 代码",
    "language": "PowerShell",
    "timeout": 120,
    "return_screenshot": true,
    "current_page_only": true
}

// 响应
{
    "success": true,
    "data": {
        "execution": {
            "success": true,
            "output": "代码输出",
            "error": null,
            "return_code": 0
        },
        "snapshot": {
            "document_info": { ... },
            "content": { ... },
            "screenshot": "base64..."
        }
    }
}
```

### 2.4 快照内容设计

快照应包含足够信息让 AI 理解文档状态：

```json
{
    "document_info": {
        "name": "文档.docx",
        "path": "C:/...",
        "saved": false,
        "current_page": 3,      // 当前页码
        "page_count": 7,
        "word_count": 2204
    },
    "content": {
        "text": "全文内容...",           // 完整文本（AI 理解上下文）
        "paragraphs": [...],              // 当前页段落（含样式）
        "tables": [...],
        "current_page": 3,
        "total_pages": 7
    },
    "screenshot": "base64..."
}
```

**设计原则**：
- `text`：返回全文（AI 需要完整上下文）
- `paragraphs`：只返回当前页（减少数据量，含丰富样式信息）
- `document_info`：包含当前页码（AI 知道在哪里）

---

## Step 3: 实现 Controller

### 3.1 文件结构

```
controllers/
└── word/
    ├── __init__.py
    └── controller.py
```

### 3.2 `__init__.py`

```python
"""
Word Controller
"""

from .controller import WordController

__all__ = ["WordController"]
```

### 3.3 `controller.py` 核心结构

```python
"""
Word Controller for Local Engine

通过 COM 连接到已打开的 Microsoft Word，支持用户和 AI 协作编辑。
"""

from typing import Dict, Any, Optional
from pathlib import Path
import asyncio
import logging

logger = logging.getLogger(__name__)


class WordController:
    """
    Word Controller - Microsoft Word 自动化控制器
    
    每次操作独立建立 COM 连接，无需 Session 管理。
    """
    
    def __init__(self):
        pass
    
    # ==================== 公共方法 ====================
    
    async def get_status(self) -> Dict[str, Any]:
        """检查 Word 是否运行"""
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(None, self._get_status_sync)
    
    async def open_document(self, file_path: str, read_only: bool = False) -> Dict[str, Any]:
        """打开文档"""
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(None, self._open_document_sync, file_path, read_only)
    
    async def close_document(self, save: bool = False) -> Dict[str, Any]:
        """关闭文档"""
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(None, self._close_document_sync, save)
    
    async def get_snapshot(self, include_content: bool = True, include_screenshot: bool = True, current_page_only: bool = False) -> Dict[str, Any]:
        """获取文档快照"""
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(None, self._get_snapshot_sync, include_content, include_screenshot, current_page_only)
    
    async def step(self, code: str, language: str = "PowerShell", timeout: int = 120, return_screenshot: bool = True, current_page_only: bool = True) -> Dict[str, Any]:
        """执行代码并返回快照"""
        loop = asyncio.get_running_loop()
        
        # 1. 激活窗口（让用户看到操作）
        await loop.run_in_executor(None, self._activate_window_sync)
        
        # 2. 执行代码
        execution_result = await loop.run_in_executor(None, self._execute_code_sync, code, language, timeout)
        
        # 3. 获取快照
        snapshot = await loop.run_in_executor(None, self._get_snapshot_sync, True, return_screenshot, None, current_page_only)
        
        return {
            "execution": execution_result,
            "snapshot": snapshot
        }
    
    # ==================== 私有方法 - COM 操作 ====================
    
    def _get_status_sync(self) -> Dict[str, Any]:
        """同步获取状态"""
        import pythoncom
        import win32com.client
        
        pythoncom.CoInitialize()
        try:
            app = win32com.client.GetActiveObject("Word.Application")
            has_document = app.Documents.Count > 0
            
            document_info = None
            if has_document:
                doc = app.ActiveDocument
                document_info = self._extract_document_info(app, doc)
            
            return {
                "running": True,
                "has_document": has_document,
                "document_info": document_info
            }
        except Exception as e:
            logger.info(f"Word not running: {e}")
            return {
                "running": False,
                "has_document": False,
                "document_info": None
            }
        finally:
            pythoncom.CoUninitialize()
    
    def _open_document_sync(self, file_path: str, read_only: bool = False) -> Dict[str, Any]:
        """同步打开文档"""
        import pythoncom
        import win32com.client
        
        path = Path(file_path)
        if not path.exists():
            return {"success": False, "error": f"File not found: {file_path}"}
        
        pythoncom.CoInitialize()
        try:
            # 尝试连接已运行的 Word，否则创建新实例
            try:
                app = win32com.client.GetActiveObject("Word.Application")
            except Exception:
                app = win32com.client.Dispatch("Word.Application")
            
            app.Visible = True
            doc = app.Documents.Open(str(path.absolute()), False, read_only)
            app.Activate()
            
            return {
                "success": True,
                "document_info": self._extract_document_info(app, doc)
            }
        except Exception as e:
            return {"success": False, "error": str(e)}
        finally:
            pythoncom.CoUninitialize()
    
    def _close_document_sync(self, save: bool = False) -> Dict[str, Any]:
        """同步关闭文档"""
        import pythoncom
        import win32com.client
        
        pythoncom.CoInitialize()
        try:
            app = win32com.client.GetActiveObject("Word.Application")
            
            if app.Documents.Count == 0:
                return {"success": False, "error": "No document is open"}
            
            doc = app.ActiveDocument
            doc_name = doc.Name
            
            # wdDoNotSaveChanges = 0, wdSaveChanges = -1
            doc.Close(-1 if save else 0)
            
            return {"success": True, "closed_document": doc_name}
        except Exception as e:
            return {"success": False, "error": str(e)}
        finally:
            pythoncom.CoUninitialize()
    
    def _activate_window_sync(self) -> None:
        """激活窗口（取消最小化、置于前台）"""
        import pythoncom
        import win32com.client
        
        pythoncom.CoInitialize()
        try:
            app = win32com.client.GetActiveObject("Word.Application")
            app.Visible = True
            
            # wdWindowStateMinimize = 2, wdWindowStateNormal = 0
            if app.ActiveWindow.WindowState == 2:
                app.ActiveWindow.WindowState = 0
            
            app.Activate()
        except Exception as e:
            logger.warning(f"Failed to activate window: {e}")
        finally:
            pythoncom.CoUninitialize()
    
    def _execute_code_sync(self, code: str, language: str, timeout: int) -> Dict[str, Any]:
        """同步执行代码"""
        import subprocess
        import tempfile
        
        try:
            # 创建临时文件
            suffix = ".ps1" if language.lower() == "powershell" else ".py"
            encoding = 'utf-8-sig' if language.lower() == "powershell" else 'utf-8'
            
            with tempfile.NamedTemporaryFile(mode='w', suffix=suffix, delete=False, encoding=encoding) as f:
                f.write(code)
                code_file = f.name
            
            # 执行代码
            if language.lower() == "powershell":
                cmd = ["powershell", "-ExecutionPolicy", "Bypass", "-File", code_file]
            else:
                cmd = ["python", code_file]
            
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, encoding='utf-8', errors='replace')
            
            return {
                "success": result.returncode == 0,
                "output": result.stdout,
                "error": result.stderr if result.returncode != 0 else None,
                "return_code": result.returncode
            }
        except subprocess.TimeoutExpired:
            return {"success": False, "error": f"Timeout after {timeout}s", "return_code": -1}
        except Exception as e:
            return {"success": False, "error": str(e), "return_code": -1}
        finally:
            try:
                Path(code_file).unlink()
            except:
                pass
    
    def _extract_document_info(self, app, doc) -> Dict[str, Any]:
        """提取文档信息"""
        try:
            page_count = doc.ComputeStatistics(2)  # wdStatisticPages
            word_count = doc.ComputeStatistics(0)  # wdStatisticWords
            current_page = app.Selection.Information(3)  # wdActiveEndPageNumber
        except:
            page_count = word_count = current_page = -1
        
        return {
            "name": doc.Name,
            "path": doc.FullName if doc.Path else None,
            "saved": doc.Saved,
            "current_page": current_page,
            "page_count": page_count,
            "word_count": word_count
        }
```

---

## Step 4: 实现 API 端点

### 4.1 创建 `api/v1/word.py`

```python
"""
Word API 端点 - Microsoft Word 自动化

主要端点:
- GET  /api/v1/word/status     获取 Word 状态
- POST /api/v1/word/open       打开文档
- POST /api/v1/word/close      关闭文档
- POST /api/v1/word/snapshot   获取文档快照
- POST /api/v1/word/step       执行代码并返回快照
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from typing import Dict, Any, Optional
import logging

from controllers.word.controller import WordController

logger = logging.getLogger(__name__)
router = APIRouter()

# 全局 Controller 实例
_controller: Optional[WordController] = None


def _get_controller() -> WordController:
    global _controller
    if _controller is None:
        _controller = WordController()
    return _controller


# ==================== 请求模型 ====================

class OpenDocumentRequest(BaseModel):
    file_path: str = Field(..., description="文档路径")
    read_only: bool = Field(default=False, description="是否只读打开")


class CloseDocumentRequest(BaseModel):
    save: bool = Field(default=False, description="是否保存")


class SnapshotRequest(BaseModel):
    include_content: bool = Field(default=True)
    include_screenshot: bool = Field(default=True)
    current_page_only: bool = Field(default=True, description="只返回当前页内容")


class StepRequest(BaseModel):
    code: str = Field(..., description="要执行的代码")
    language: str = Field(default="PowerShell")
    timeout: int = Field(default=120)
    return_screenshot: bool = Field(default=True)
    current_page_only: bool = Field(default=True, description="快照只返回当前页")


# ==================== API 端点 ====================

@router.get("/status")
async def get_status() -> Dict[str, Any]:
    """获取 Word 状态"""
    controller = _get_controller()
    status = await controller.get_status()
    return {"success": True, "data": status}


@router.post("/open")
async def open_document(request: OpenDocumentRequest) -> Dict[str, Any]:
    """打开文档"""
    controller = _get_controller()
    result = await controller.open_document(request.file_path, request.read_only)
    
    if result.get("success"):
        return {"success": True, "data": {"document_info": result["document_info"]}}
    raise HTTPException(status_code=400, detail=result.get("error"))


@router.post("/close")
async def close_document(request: CloseDocumentRequest = None) -> Dict[str, Any]:
    """关闭文档"""
    if request is None:
        request = CloseDocumentRequest()
    
    controller = _get_controller()
    result = await controller.close_document(request.save)
    
    if result.get("success"):
        return {"success": True, "data": {"closed_document": result["closed_document"]}}
    raise HTTPException(status_code=400, detail=result.get("error"))


@router.post("/snapshot")
async def get_snapshot(request: SnapshotRequest = None) -> Dict[str, Any]:
    """获取文档快照"""
    if request is None:
        request = SnapshotRequest()
    
    controller = _get_controller()
    snapshot = await controller.get_snapshot(
        include_content=request.include_content,
        include_screenshot=request.include_screenshot,
        current_page_only=request.current_page_only
    )
    return {"success": True, "data": snapshot}


@router.post("/step")
async def step(request: StepRequest) -> Dict[str, Any]:
    """执行代码并返回快照（AI Agent 主入口）"""
    controller = _get_controller()
    result = await controller.step(
        code=request.code,
        language=request.language,
        timeout=request.timeout,
        return_screenshot=request.return_screenshot,
        current_page_only=request.current_page_only
    )
    
    success = result["execution"]["success"]
    return {
        "success": success,
        "data": result,
        "error": result["execution"]["error"] if not success else None
    }
```

---

## Step 5: 注册路由

修改 `api/v1/router.py`：

```python
from fastapi import APIRouter

from .system import router as system_router
from .excel import router as excel_router
from .computer import router as computer_router
from .browser import router as browser_router
from .word import router as word_router  # 👈 新增

router = APIRouter(prefix="/api/v1", tags=["API v1"])

router.include_router(system_router, tags=["System"])
router.include_router(excel_router, prefix="/excel", tags=["Excel"])
router.include_router(computer_router, prefix="/computer", tags=["Computer"])
router.include_router(browser_router, prefix="/browser", tags=["Browser"])
router.include_router(word_router, prefix="/word", tags=["Word"])  # 👈 新增
```

---

## Step 6: 编写测试

### 6.1 测试文件结构

```
tests/api/word/
├── __init__.py
├── test_api.py
└── output/           # 测试输出（自动生成）
    └── {timestamp}/
        ├── 01_status/
        ├── 02_snapshot/
        └── ...
```

### 6.2 测试脚本核心功能

```python
# tests/api/word/test_api.py

import requests
import base64
import json
from pathlib import Path
from datetime import datetime

BASE_URL = "http://localhost:8324"
API_PREFIX = "/api/v1/word"

# 默认测试文档
DEFAULT_TEST_DOC = Path.home() / "Desktop" / "测试文档.docx"

SESSION = requests.Session()
SESSION.trust_env = False


def api_get(endpoint: str):
    return SESSION.get(f"{BASE_URL}{API_PREFIX}{endpoint}").json()


def api_post(endpoint: str, data: dict = None):
    return SESSION.post(f"{BASE_URL}{API_PREFIX}{endpoint}", json=data or {}).json()


def open_document(doc_path: Path = None):
    """通过 API 打开文档"""
    path = doc_path or DEFAULT_TEST_DOC
    result = api_post("/open", {"file_path": str(path)})
    return result.get("success", False)


def close_document(save: bool = False):
    """通过 API 关闭文档"""
    result = api_post("/close", {"save": save})
    return result.get("success", False)


def test_status():
    """测试状态接口"""
    result = api_get("/status")
    print(f"Status: {result}")
    return result.get("success")


def test_snapshot():
    """测试快照接口"""
    result = api_post("/snapshot", {
        "include_content": True,
        "include_screenshot": True,
        "current_page_only": True
    })
    
    if result.get("success"):
        data = result["data"]
        print(f"Document: {data.get('document_info', {}).get('name')}")
        print(f"Page: {data.get('content', {}).get('current_page')}")
    
    return result.get("success")


def test_step():
    """测试执行代码"""
    code = '''
$word = [Runtime.InteropServices.Marshal]::GetActiveObject("Word.Application")
$doc = $word.ActiveDocument
$doc.Content.InsertAfter("`n测试文本")
Write-Host "Done"
'''
    
    result = api_post("/step", {
        "code": code,
        "language": "PowerShell",
        "return_screenshot": True
    })
    
    if result.get("success"):
        print("Code executed successfully")
    else:
        print(f"Error: {result.get('error')}")
    
    return result.get("success")


def run_demo():
    """运行完整演示"""
    print("=== Word API Demo ===")
    
    # 1. 打开文档
    print("\n[1] Opening document...")
    if not open_document():
        print("Failed to open document")
        return
    
    # 2. 获取状态
    print("\n[2] Getting status...")
    test_status()
    
    # 3. 获取快照
    print("\n[3] Getting snapshot...")
    test_snapshot()
    
    # 4. 执行代码
    print("\n[4] Executing code...")
    test_step()
    
    print("\n=== Demo Complete ===")


if __name__ == "__main__":
    run_demo()
```

---

## 开发注意事项

### 1. COM 操作必须在同一线程初始化

```python
def _sync_com_operation(self):
    import pythoncom
    import win32com.client
    
    pythoncom.CoInitialize()  # 必须！
    try:
        app = win32com.client.GetActiveObject("Word.Application")
        # ... 操作
    finally:
        pythoncom.CoUninitialize()  # 必须！
```

### 2. 使用 `asyncio.get_running_loop()` 而非 `get_event_loop()`

```python
# ✅ 正确
loop = asyncio.get_running_loop()
result = await loop.run_in_executor(None, self._sync_operation)

# ❌ 已废弃
loop = asyncio.get_event_loop()
```

### 3. PowerShell 抑制 COM 对象输出

COM 方法调用会返回对象，PowerShell 会自动打印，导致输出混乱：

```powershell
# ❌ 会输出大量对象信息
$word.Selection.GoTo(1, 1, 3)

# ✅ 使用 $null = 抑制输出
$null = $word.Selection.GoTo(1, 1, 3)
```

### 4. PowerShell 文件编码

Windows PowerShell 默认使用 UTF-16，需要 UTF-8 with BOM：

```python
# PowerShell 脚本使用 UTF-8 with BOM
encoding = 'utf-8-sig' if language.lower() == "powershell" else 'utf-8'
```

### 5. 激活窗口让用户看到操作

```python
def _activate_window_sync(self):
    app.Visible = True
    
    # 取消最小化
    if app.ActiveWindow.WindowState == 2:  # wdWindowStateMinimize
        app.ActiveWindow.WindowState = 0   # wdWindowStateNormal
    
    app.Activate()
```

### 6. 快照设计：全文 + 当前页样式

```python
return {
    "text": doc.Content.Text,  # 全文（AI 理解上下文）
    "paragraphs": [...],       # 当前页段落（含样式，减少数据量）
    "current_page": 3,
    "total_pages": 7
}
```

### 7. 测试数据落盘

每次测试保存：
- `request.json` - 请求参数
- `response.json` - 响应数据（不含 base64）
- `screenshot.png` - 截图
- `content.json` - 文档内容
- `code.ps1` - 执行的代码

---

## 完整示例：Word Controller

参考实际代码：
- Controller: `controllers/word/controller.py`
- API: `api/v1/word.py`
- 测试: `tests/api/word/test_api.py`

### API 端点汇总

| 端点 | 方法 | 描述 |
|------|------|------|
| `/api/v1/word/status` | GET | 获取 Word 状态 |
| `/api/v1/word/open` | POST | 打开文档 |
| `/api/v1/word/close` | POST | 关闭文档 |
| `/api/v1/word/snapshot` | POST | 获取快照 |
| `/api/v1/word/step` | POST | 执行代码（AI 主入口） |

---

## Checklist

添加新 Controller 时的检查清单：

### 需求阶段
- [ ] 明确目标应用（MS Office? WPS?）
- [ ] 确定连接方式（COM? API?）
- [ ] 确定是否需要 Session 管理
- [ ] 设计用户协作模式

### 实现阶段
- [ ] 创建 `controllers/{name}/` 目录
- [ ] 实现 `__init__.py`
- [ ] 实现 `controller.py`
  - [ ] `get_status()` - 状态检查
  - [ ] `open_document()` - 打开文档
  - [ ] `close_document()` - 关闭文档
  - [ ] `get_snapshot()` - 获取快照
  - [ ] `step()` - 执行代码
  - [ ] `_activate_window_sync()` - 激活窗口
- [ ] 创建 `api/v1/{name}.py`
  - [ ] 定义请求模型（Pydantic）
  - [ ] 实现 API 端点
- [ ] 在 `api/v1/router.py` 注册路由

### 测试阶段
- [ ] 创建 `tests/api/{name}/test_api.py`
- [ ] 实现自动打开/关闭文档
- [ ] 实现数据落盘（request, response, screenshot）
- [ ] 测试所有端点

### 注意事项
- [ ] COM 操作使用 `pythoncom.CoInitialize/CoUninitialize`
- [ ] 使用 `asyncio.get_running_loop()`
- [ ] PowerShell 使用 `$null =` 抑制输出
- [ ] PowerShell 文件使用 UTF-8 with BOM
- [ ] 执行操作前激活窗口

---

## 参考

- [Word Controller](../controllers/word/controller.py) - 完整实现
- [Word API](../api/v1/word.py) - API 端点
- [Word Test](../tests/api/word/test_api.py) - 测试脚本
