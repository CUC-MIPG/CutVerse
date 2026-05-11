# 快速开始：添加新 Controller

> 3 步添加新功能，无需修改核心代码

## 1. 快速概览

### 添加新 Controller 的步骤

```
1️⃣ 创建 Controller 类（继承 BaseController）
2️⃣ 在 main.py 中注册 Controller
3️⃣ 测试
```

### 预计时间

- **简单 Controller**（如文件操作）：~30 分钟
- **中等复杂度**（如 Word 操作）：~1-2 小时
- **复杂 Controller**（如 Excel、AutoCAD）：~3-4 小时

## 2. 示例：添加 Word Controller

### 步骤 1：创建 Controller 文件

```bash
local_engine/controllers/word/
├── __init__.py
└── controller.py      # Controller 实现
```

```bash
cd local_engine/controllers
mkdir word
touch word/__init__.py word/controller.py
```

### 步骤 2：实现 Controller 类

```python
# controllers/word/controller.py

from typing import Dict, Any, List
import asyncio
import logging
import win32com.client
import pythoncom

from core import BaseController, ControllerResponse

logger = logging.getLogger(__name__)


class WordController(BaseController):
    """
    Word Controller

    支持的操作：
    1. get_content - 读取 Word 文档内容
    2. get_structure - 提取文档结构（标题、段落、表格）
    3. search_text - 搜索文本
    4. get_metadata - 获取文档元数据
    """

    def get_supported_actions(self) -> List[str]:
        """返回支持的操作列表"""
        return [
            "get_content",      # 获取文档内容
            "get_structure",    # 获取文档结构
            "search_text",      # 搜索文本
            "get_metadata"      # 获取文档元数据
        ]

    async def initialize(self) -> None:
        """初始化 Controller - 检查 Word 是否可用"""
        try:
            pythoncom.CoInitialize()
            word = win32com.client.Dispatch("Word.Application")
            version = word.Version
            word.Quit()
            pythoncom.CoUninitialize()
            logger.info(f"[WordController] Word {version} is available")
        except Exception as e:
            logger.error(f"[WordController] Word not available: {e}")
            raise RuntimeError("Microsoft Word is not installed")

        await super().initialize()

    async def handle_action(
        self, action: str, params: Dict[str, Any]
    ) -> ControllerResponse:
        """处理操作请求"""
        self.validate_action(action)

        try:
            # 路由到对应的处理方法
            if action == "get_content":
                data = await self._get_content(params)
            elif action == "get_structure":
                data = await self._get_structure(params)
            elif action == "search_text":
                data = await self._search_text(params)
            elif action == "get_metadata":
                data = await self._get_metadata(params)
            else:
                return ControllerResponse.error_response(
                    f"Unknown action: {action}"
                )

            return ControllerResponse.success_response(data)

        except ValueError as e:
            return ControllerResponse.error_response(f"Invalid parameter: {str(e)}")
        except Exception as e:
            logger.error(f"Error in {action}: {e}", exc_info=True)
            return ControllerResponse.error_response(f"Internal error: {str(e)}")

    # ========== 业务处理方法 ==========

    async def _get_content(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """
        获取 Word 文档内容

        Required params:
            - file_path: Word 文件路径

        Returns:
            {
                "file_path": "...",
                "text": "完整文本内容",
                "paragraphs": ["段落1", "段落2", ...],
                "word_count": 1500
            }
        """
        # 验证必需参数
        self.validate_params(params, ["file_path"])
        file_path = params["file_path"]

        # 在线程池中执行 COM 操作以避免阻塞
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, self._read_word_sync, file_path)

    def _read_word_sync(self, file_path: str) -> Dict[str, Any]:
        """同步读取 Word 文档（在线程池中运行）"""
        pythoncom.CoInitialize()
        try:
            word = win32com.client.Dispatch("Word.Application")
            word.Visible = False

            doc = word.Documents.Open(file_path, ReadOnly=True)

            # 读取内容
            text = doc.Content.Text
            paragraphs = [p.Range.Text for p in doc.Paragraphs]
            word_count = doc.ComputeStatistics(0)  # wdStatisticWords

            # 关闭
            doc.Close(SaveChanges=False)
            word.Quit()

            return {
                "file_path": file_path,
                "text": text,
                "paragraphs": paragraphs,
                "word_count": word_count
            }
        finally:
            pythoncom.CoUninitialize()

    async def _get_structure(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """获取文档结构（标题、表格等）"""
        self.validate_params(params, ["file_path"])
        file_path = params["file_path"]

        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, self._read_structure_sync, file_path)

    async def _search_text(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """搜索文本"""
        self.validate_params(params, ["file_path", "search_text"])
        file_path = params["file_path"]
        search_text = params["search_text"]

        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, self._search_sync, file_path, search_text)

    async def _get_metadata(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """获取文档元数据"""
        self.validate_params(params, ["file_path"])
        file_path = params["file_path"]

        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, self._get_metadata_sync, file_path)

    # ========== 同步方法（在线程池中运行）==========

    def _read_structure_sync(self, file_path: str) -> Dict[str, Any]:
        """同步读取文档结构"""
        pythoncom.CoInitialize()
        try:
            word = win32com.client.Dispatch("Word.Application")
            word.Visible = False
            doc = word.Documents.Open(file_path, ReadOnly=True)

            structure = {
                "file_path": file_path,
                "headings": [],
                "tables": []
            }

            # 提取标题
            for para in doc.Paragraphs:
                style = para.Style.NameLocal
                if "标题" in style or "Heading" in style:
                    structure["headings"].append({
                        "text": para.Range.Text.strip()
                    })

            # 提取表格
            for idx, table in enumerate(doc.Tables, 1):
                structure["tables"].append({
                    "index": idx,
                    "rows": table.Rows.Count,
                    "columns": table.Columns.Count
                })

            doc.Close(SaveChanges=False)
            word.Quit()
            return structure
        finally:
            pythoncom.CoUninitialize()

    def _search_sync(self, file_path: str, search_text: str) -> Dict[str, Any]:
        """同步搜索文本"""
        # 实现省略，模式与上面相同
        return {"file_path": file_path, "search_text": search_text, "found": False}

    def _get_metadata_sync(self, file_path: str) -> Dict[str, Any]:
        """同步获取元数据"""
        # 实现省略，模式与上面相同
        return {"file_path": file_path, "author": "", "title": ""}
```

### 步骤 3：在 main.py 中注册 Controller

```python
# main.py

@app.on_event("startup")
async def startup_event():
    """Initialize controllers on startup"""
    logger.info("=== Local Engine Starting ===")

    # ... 现有的 Excel controller 注册 ...

    # 注册 Word Controller
    try:
        from controllers.word.controller import WordController
        word_controller = WordController()
        controller_registry.register("word", word_controller)
        logger.info("✓ Registered Word controller")
    except Exception as e:
        logger.error(f"✗ Failed to register Word controller: {e}", exc_info=True)

    # 初始化所有 controllers
    await controller_registry.initialize_all()

    logger.info(f"=== Local Engine Started - Controllers: {controller_registry.list_controllers()} ===")
```

完成！现在 Word Controller 已经可以使用了。

### 步骤 4：测试 Controller

**1. 启动 Local Engine**

```bash
cd d:\develop\Useit-New\engineering_agent\local_engine
python main.py
```

**2. 测试健康检查**

```bash
curl http://127.0.0.1:8324/health
```

预期输出：
```json
{
    "status": "ok",
    "service": "local_engine",
    "version": "2.0.0",
    "controllers": ["excel", "word"]
}
```

**3. 列出所有 Controllers**

```bash
curl http://127.0.0.1:8324/api/controllers
```

预期输出：
```json
{
    "excel": ["get_snapshot", "get_sheet_names", "get_sheet_summary"],
    "word": ["get_content", "get_structure", "search_text", "get_metadata"]
}
```

**4. 测试 Word Controller**

```bash
curl -X POST http://127.0.0.1:8324/api/execute/word \
  -H "Content-Type: application/json" \
  -d '{
    "action": "get_content",
    "params": {
      "file_path": "D:\\test.docx"
    }
  }'
```

预期输出：
```json
{
    "success": true,
    "data": {
        "file_path": "D:\\test.docx",
        "text": "文档内容...",
        "paragraphs": ["段落1", "段落2"],
        "word_count": 100
    },
    "error": null,
    "message": null
}
```

## 3. Controller 模板

### 最简 Controller 实现

```python
# controllers/my_controller/controller.py

from typing import List, Dict, Any
from core import BaseController, ControllerResponse


class MyController(BaseController):
    """你的 Controller 描述"""

    def get_supported_actions(self) -> List[str]:
        """返回支持的操作列表"""
        return ["my_action"]

    async def handle_action(
        self, action: str, params: Dict[str, Any]
    ) -> ControllerResponse:
        """处理操作请求"""
        self.validate_action(action)

        try:
            # 你的业务逻辑
            if action == "my_action":
                data = await self._do_something(params)

            return ControllerResponse.success_response(data)

        except Exception as e:
            return ControllerResponse.error_response(str(e))

    async def _do_something(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """具体业务逻辑"""
        self.validate_params(params, ["required_param"])
        return {"result": "success"}
```

### 可选：自定义初始化和清理

```python
class MyController(BaseController):
    # ... 上面的代码 ...

    async def initialize(self) -> None:
        """可选：初始化逻辑"""
        # 检查依赖、建立连接等
        await super().initialize()

    async def cleanup(self) -> None:
        """可选：清理逻辑"""
        # 关闭连接、释放资源等
        await super().cleanup()
```

## 4. 常见 Controller 类型

### 类型 1：数据查询 Controller

**示例**：Excel、Word、PDF Reader

**特点**：
- 只读操作
- 返回结构化数据
- COM 操作需在线程池中执行

**关键模式**：
```python
async def _get_data(self, params: Dict[str, Any]) -> Dict[str, Any]:
    self.validate_params(params, ["file_path"])
    file_path = params["file_path"]

    # 在线程池中执行 COM 操作
    loop = asyncio.get_event_loop()
    return await loop.run_in_executor(None, self._read_sync, file_path)

def _read_sync(self, file_path: str) -> Dict[str, Any]:
    # COM 初始化
    pythoncom.CoInitialize()
    try:
        # 读取数据
        data = self._read_file(file_path)
        return data
    finally:
        pythoncom.CoUninitialize()
```

### 类型 2：代码执行 Controller

**示例**：PowerShell Executor、Python Executor

**特点**：
- 执行用户代码
- 需要超时控制
- 需要安全验证

**关键模式**：
```python
async def _execute_code(self, params: Dict[str, Any]) -> Dict[str, Any]:
    self.validate_params(params, ["code"])
    code = params["code"]
    timeout = params.get("timeout", 30)

    # 在线程池中执行子进程
    loop = asyncio.get_event_loop()
    return await loop.run_in_executor(
        None, self._execute_in_subprocess, code, timeout
    )
```

### 类型 3：系统控制 Controller

**示例**：Screenshot、Keyboard、Mouse

**特点**：
- 与操作系统交互
- 快速执行
- 可能需要特殊权限

**关键模式**：
```python
async def _screenshot(self, params: Dict[str, Any]) -> Dict[str, Any]:
    # 使用 PIL 或其他库截图
    from PIL import ImageGrab

    loop = asyncio.get_event_loop()
    screenshot = await loop.run_in_executor(None, ImageGrab.grab)

    return {
        "width": screenshot.width,
        "height": screenshot.height,
        "format": "PNG"
    }
```

## 5. 最佳实践

### ✅ DO

1. **使用异步 IO**
   ```python
   async def handle_request(self, request):
       # 使用 asyncio
       result = await self._async_operation()
   ```

2. **COM 操作在线程池**
   ```python
   loop = asyncio.get_event_loop()
   result = await loop.run_in_executor(None, self._com_operation)
   ```

3. **完善的错误处理**
   ```python
   try:
       result = await operation()
   except SpecificError as e:
       logger.error(f"Specific error: {e}")
       return ControllerResponse.error_response(str(e))
   ```

4. **添加日志**
   ```python
   logger.info(f"[{self.name}] Processing {action}")
   logger.debug(f"[{self.name}] Params: {params}")
   ```

5. **验证参数**
   ```python
   # 使用内置的验证方法
   self.validate_action(action)
   self.validate_params(params, ["required_param1", "required_param2"])

   # 额外的自定义验证
   if params.get("value", 0) < 0:
       raise ValueError("value must be non-negative")
   ```

### ❌ DON'T

1. **不要阻塞主线程**
   ```python
   # ❌ 错误
   import time
   time.sleep(10)

   # ✅ 正确
   await asyncio.sleep(10)
   ```

2. **不要忘记清理资源**
   ```python
   async def shutdown(self):
       # 关闭所有连接
       await self._close_all()
   ```

3. **不要硬编码路径**
   ```python
   # ❌ 错误
   file_path = "C:\\data.xlsx"

   # ✅ 正确
   file_path = params.get("file_path")
   ```

## 6. 调试技巧

### 启用详细日志

```python
# main.py

import logging

logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
```

### 使用 Postman/cURL 测试

```bash
# 1. 测试健康检查
curl http://127.0.0.1:8324/health

# 2. 列出所有 controllers
curl http://127.0.0.1:8324/api/controllers

# 3. 测试 Word controller
curl -X POST http://127.0.0.1:8324/api/execute/word \
  -H "Content-Type: application/json" \
  -d '{
    "action": "get_content",
    "params": {"file_path": "D:\\test.docx"}
  }'
```

### 使用 Python REPL 测试

```python
import asyncio
from controllers.word.controller import WordController

async def test():
    # 创建并初始化 controller
    controller = WordController()
    await controller.initialize()

    # 测试操作
    params = {"file_path": "D:\\test.docx"}
    response = await controller.handle_action("get_content", params)

    print(f"Success: {response.success}")
    if response.success:
        print(f"Data: {response.data}")
    else:
        print(f"Error: {response.error}")

    # 清理
    await controller.cleanup()

asyncio.run(test())
```

## 7. 总结

### Controller 开发 Checklist

- [ ] 创建 Controller 目录 `controllers/my_controller/`
- [ ] 实现 `controller.py`（继承 BaseController）
- [ ] 实现 2 个必需方法
  - [ ] `get_supported_actions()` - 返回支持的操作列表
  - [ ] `handle_action()` - 处理操作请求
- [ ] （可选）实现初始化和清理方法
  - [ ] `initialize()` - 初始化逻辑
  - [ ] `cleanup()` - 清理逻辑
- [ ] 在 `main.py` 的 `startup_event` 中注册 Controller
- [ ] 测试 Controller
  - [ ] 启动服务器，检查 `/health` 端点
  - [ ] 列出 controllers：`/api/controllers`
  - [ ] 测试操作：`POST /api/execute/{controller_name}`
- [ ] 提交代码

### 核心要点

1. **简单性**：Controller 架构非常简单，只需实现 2 个必需方法
2. **线程池**：COM 操作和阻塞操作使用 `loop.run_in_executor()` 在线程池中执行
3. **统一 API**：所有 controllers 使用统一的 `/api/execute/{controller_name}` 端点
4. **参数验证**：使用内置的 `validate_action()` 和 `validate_params()` 方法
5. **错误处理**：返回 `ControllerResponse.success_response()` 或 `error_response()`

### 参考资源

- [架构设计 V2](./LOCAL_ENGINE_ARCHITECTURE_V2.md)
- [Excel Controller 实现指南](./EXCEL_CONTROLLER_GUIDE.md)
- [实现总结](./IMPLEMENTATION_SUMMARY.md)
- [架构对比](./ARCHITECTURE_COMPARISON.md)

---

🎉 **恭喜！你已经掌握了如何添加新 Controller！**

**下一步**：查看 [IMPLEMENTATION_SUMMARY.md](./IMPLEMENTATION_SUMMARY.md) 了解已实现的 Excel Controller，或开始创建你自己的 Controller！
