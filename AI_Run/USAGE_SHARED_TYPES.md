# AI Run 使用共享类型定义

## 配置 Python Path

在 AI Run 项目中引用 `useit_shared` 包：

### 方法 1：代码中动态添加（推荐开发环境）

```python
import sys
from pathlib import Path

# 添加 Useit-New 根目录到 Python path
USEIT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(USEIT_ROOT))

# 现在可以导入共享包
from useit_shared import CUARequestType, ExcelSnapshotParams
```

### 方法 2：环境变量（推荐生产环境）

```bash
# 设置 PYTHONPATH
export PYTHONPATH="${PYTHONPATH}:/path/to/Useit-New"

# 或者在 Windows
set PYTHONPATH=%PYTHONPATH%;D:\develop\Useit-New
```

---

## 使用示例

### 1. 发送 Excel Snapshot 请求（类型安全）

```python
import sys
from pathlib import Path

# 添加共享包到 path
USEIT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(USEIT_ROOT))

from useit_shared import CUARequestType, ExcelSnapshotParams


async def excel_analysis_node(state: dict, cua_id: str) -> AsyncGenerator:
    """Excel 分析节点 - 使用共享类型定义"""

    # 1. 生成请求 ID
    request_id = f"req_excel_{uuid.uuid4().hex[:8]}"

    # 2. 创建 Future
    future = request_manager.create_request(request_id)

    # 3. 使用枚举和类型定义（类型安全）
    yield {
        "type": "cua_request",
        "cuaId": cua_id,
        "requestId": request_id,
        "requestType": CUARequestType.EXCEL_SNAPSHOT,  # ✅ 使用枚举，避免拼写错误
        "params": {
            "file_path": "C:\\Reports\\sales_data.xlsx",
            "application": "excel",
            "snapshot_type": "full",
            "specific_sheet": "Sheet1",  # ← 会被映射到 sheet_name
            "include_formulas": True,
            "include_charts": True,
            "max_rows": 800
        },
        "timeout": 60
    }

    # 4. 等待数据
    try:
        excel_data = await request_manager.wait_for_response(request_id, timeout=60)

        # 5. 使用数据
        yield {
            "type": "cua_update",
            "cuaId": cua_id,
            "content": f"Excel 数据获取成功：{len(excel_data.get('sheets', []))} 个 sheets"
        }

    except asyncio.TimeoutError:
        yield {
            "type": "error",
            "cuaId": cua_id,
            "content": "Excel 数据获取超时"
        }
```

### 2. 验证 Request Type

```python
from useit_shared import validate_request_type, get_supported_request_types

# 检查是否支持
if validate_request_type("excel_snapshot"):
    print("✅ 支持 excel_snapshot")

# 获取所有支持的类型
supported = get_supported_request_types()
print(f"支持的类型: {supported}")
# 输出: ['excel_snapshot', 'excel_sheet_names', 'excel_sheet_summary']
```

### 3. IDE 自动补全

使用枚举可以获得 IDE 自动补全：

```python
from useit_shared import CUARequestType

# IDE 会自动提示可用的值
request_type = CUARequestType.EXCEL_SNAPSHOT  # ← IDE 自动补全
# 可选值:
# - EXCEL_SNAPSHOT
# - EXCEL_SHEET_NAMES
# - EXCEL_SHEET_SUMMARY
```

---

## 优势

1. **类型安全**：使用枚举避免拼写错误
2. **IDE 支持**：自动补全和类型检查
3. **单一数据源**：修改 `useit_shared` 后，两端自动同步
4. **编译时检查**：如果使用了不支持的类型，立即发现错误

---

## 添加新的 Request Type

### 步骤 1：修改共享包

编辑 `useit_shared/cua_types.py`：

```python
class CUARequestType(str, Enum):
    # 现有类型
    EXCEL_SNAPSHOT = "excel_snapshot"

    # 新增类型
    WORD_CONTEXT = "word_context"  # ← 新增


class WordContextParams(TypedDict):
    """Word Context 参数定义"""
    file_path: str
    include_comments: bool


def _map_word_context_params(params: dict) -> dict:
    """Word Context 参数映射"""
    return {
        "file_path": params.get("file_path"),
        "include_comments": params.get("include_comments", False)
    }


REQUEST_TYPE_MAPPING[CUARequestType.WORD_CONTEXT] = {
    "controller": "word",
    "action": "get_context",
    "params_mapper": _map_word_context_params
}
```

### 步骤 2：AI Run 立即可用

```python
from useit_shared import CUARequestType

# 立即可以使用新类型（无需修改 AI Run 代码）
yield {
    "type": "cua_request",
    "requestType": CUARequestType.WORD_CONTEXT,  # ✅ 新类型
    "params": {"file_path": "report.docx"}
}
```

### 步骤 3：Local Engine 自动支持

Local Engine 自动识别新类型（因为引用同一份 `REQUEST_TYPE_MAPPING`）。

---

## 注意事项

### 开发模式 vs 生产模式

**开发模式**（本地）：
```python
# 在代码中添加 sys.path
sys.path.insert(0, str(USEIT_ROOT))
```

**生产模式**（部署）：
```bash
# 设置环境变量
export PYTHONPATH="/path/to/Useit-New:$PYTHONPATH"
```

或者在启动脚本中：
```bash
#!/bin/bash
export PYTHONPATH="/path/to/Useit-New:$PYTHONPATH"
python -m useit_ai_run.app_async_langchain
```
