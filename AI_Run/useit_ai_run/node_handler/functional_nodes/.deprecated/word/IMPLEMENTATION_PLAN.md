# Word 自动化节点实现方案

## 概述

模仿 Excel 节点的架构，实现一个能够根据用户 prompt 修改 Word 文档的自动化节点。

## 整体架构

```
┌─────────────────────────────────────────────────────────────────┐
│                          用户输入                                 │
│  "修改 C:\doc.docx 中的标题为红色，添加页脚"                       │
└────────────────┬────────────────────────────────────────────────┘
                 │
                 ▼
┌─────────────────────────────────────────────────────────────────┐
│              阶段 1: 参数规划 (AI)                                │
│  - 解析文档路径: C:\doc.docx                                      │
│  - 确定是否需要读取文档内容                                        │
│  - 输出: file_path, need_content                                 │
└────────────────┬────────────────────────────────────────────────┘
                 │
                 ▼
┌─────────────────────────────────────────────────────────────────┐
│         阶段 2: 数据请求 (cua_request → Client)                   │
│  - 发送 cua_request 到客户端                                      │
│  - 客户端调用 WordController.get_snapshot()                       │
│  - 返回文档结构: paragraphs, tables, sections, styles             │
└────────────────┬────────────────────────────────────────────────┘
                 │
                 ▼
┌─────────────────────────────────────────────────────────────────┐
│           阶段 3: 代码生成 (AI Planning)                          │
│  - InstructionParser: 解析用户意图                                │
│  - COMCodeGenerator: 生成 PowerShell/Python 代码                 │
│  - 使用 Word COM API                                             │
│  - 输出: generated_code (PS1 脚本)                                │
└────────────────┬────────────────────────────────────────────────┘
                 │
                 ▼
┌─────────────────────────────────────────────────────────────────┐
│       阶段 4: 代码执行 (tool_call → Client)                       │
│  - 发送 tool_call 到客户端                                        │
│  - 客户端调用 WordController.execute_code()                       │
│  - 执行 PowerShell 脚本修改 Word 文档                             │
│  - 返回执行结果                                                   │
└────────────────┬────────────────────────────────────────────────┘
                 │
                 ▼
┌─────────────────────────────────────────────────────────────────┐
│                    完成 & 返回结果                                │
└─────────────────────────────────────────────────────────────────┘
```

## 文件结构

```
word/
├── __init__.py                  # 模块导出
├── handler.py                   # WordCUAHandler 主处理器 (类似 excel/handler.py)
├── main.py                      # Planning 入口 (类似 excel/main.py)
├── context.py                   # Word 文档数据结构 (DocumentSnapshot, ParagraphSnapshot)
├── instruction_parser.py        # 指令解析器 (复用 excel 逻辑)
├── com_code_generator.py        # Word COM 代码生成器
├── core/
│   ├── __init__.py
│   └── llm/                     # LLM 调用模块 (复用 excel/core/llm)
│       ├── run_llm.py
│       └── load_api_key.py
└── templates/
    ├── analysis_template.md     # 意图分析模板
    └── codegen_template.md      # Word COM 代码生成模板
```

## 核心组件设计

### 1. context.py - 文档快照数据结构

```python
from dataclasses import dataclass
from typing import List, Optional, Dict, Any

@dataclass
class ParagraphSnapshot:
    """段落快照"""
    index: int                    # 段落索引 (从 1 开始)
    text: str                     # 段落文本
    style: str                    # 样式名称 (如 "Heading 1", "Normal")
    alignment: str                # 对齐方式 ("Left", "Center", "Right")
    font_name: Optional[str]      # 字体名称
    font_size: Optional[float]    # 字体大小
    is_bold: bool = False
    is_italic: bool = False
    color: Optional[str] = None   # RGB 颜色 (如 "255,0,0")

@dataclass
class TableSnapshot:
    """表格快照"""
    index: int                    # 表格索引
    rows: int                     # 行数
    cols: int                     # 列数
    data: List[List[str]]         # 单元格数据 (二维数组)

@dataclass
class SectionSnapshot:
    """节快照"""
    index: int
    header_text: str              # 页眉文本
    footer_text: str              # 页脚文本
    page_orientation: str         # "Portrait" / "Landscape"

@dataclass
class DocumentSnapshot:
    """Word 文档快照"""
    file_path: str                # 文档路径
    total_pages: int              # 总页数
    total_words: int              # 总字数
    paragraphs: List[ParagraphSnapshot]
    tables: List[TableSnapshot]
    sections: List[SectionSnapshot]
    available_styles: List[str]   # 可用样式列表
```

### 2. handler.py - WordCUAHandler

```python
class WordCUAHandler:
    """Word CUA 事件流处理器 (模仿 ExcelCUAHandler)"""

    async def word_cua_node_inference_streaming(
        self,
        flow_processor,
        active_node_id: str,
        current_node_dict: Dict[str, Any],
        current_node_state: Dict[str, Any],
        current_node_type: str,
        task_id: str,
        query: str,
        **kwargs
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """
        Word CUA 节点推理流程

        四个阶段:
        1. 参数规划: 解析文档路径
        2. 数据请求: 获取文档快照 (cua_request)
        3. 代码生成: 生成 Word COM 脚本
        4. 代码执行: 发送到客户端执行 (tool_call)
        """

        # 阶段 1: 参数规划
        async for event in self._handle_parameter_planning_phase(...):
            yield event

        # 阶段 2: 数据请求 (cua_request)
        async for event in self._handle_data_request_phase(...):
            yield event

        # 阶段 3: 代码生成
        planning_result = await plan_word_document(...)

        # 阶段 4: 代码执行 (tool_call)
        yield {
            "type": "tool_call",
            "content": {
                "action": {
                    "type": "word_execute_code",
                    "payload": {
                        "generated_code": planning_result.generated_code,
                        "language": "PowerShell",
                        "file_path": document_snapshot.file_path
                    }
                }
            }
        }
```

### 3. main.py - Planning 入口

```python
@dataclass
class PlanningRequest:
    document_snapshot: DocumentSnapshot
    user_instruction: str
    language: str = "PowerShell"
    llm_model: str = "gpt-5.1"

@dataclass
class PlanningResult:
    success: bool
    language: str
    operation_intent: Optional[Dict[str, Any]]
    generated_code: Optional[str]
    warnings: List[str]
    token_usage: Dict[str, int]
    error: Optional[str] = None

def plan_word_document(
    request: PlanningRequest,
    api_keys: Optional[dict] = None
) -> PlanningResult:
    """
    生成 Word 自动化脚本

    流程:
    1. 使用 InstructionParser 解析用户意图
    2. 使用 COMCodeGenerator 生成 Word COM 代码
    """
    parser = InstructionParser()
    operation_intent = parser.parse_instruction(
        user_instruction=request.user_instruction,
        document_context=_build_document_context(request.document_snapshot),
        llm_model=request.llm_model,
        api_keys=api_keys
    )

    generator = WordCOMCodeGenerator()
    generated_code = generator.generate_com_code(
        operation_intent=operation_intent,
        file_path=request.document_snapshot.file_path,
        language=request.language,
        llm_model=request.llm_model,
        api_keys=api_keys
    )

    return PlanningResult(...)
```

### 4. com_code_generator.py - Word COM 代码生成

```python
class WordCOMCodeGenerator:
    """Word COM 代码生成器"""

    def generate_com_code(
        self,
        operation_intent: Dict[str, Any],
        file_path: str,
        language: str = "PowerShell",
        llm_model: str = "gpt-5.1",
        api_keys: Optional[dict] = None
    ) -> str:
        """
        生成 Word COM 代码

        支持的操作类型:
        - set_text_format: 设置文本格式 (字体、颜色、加粗)
        - modify_style: 修改样式
        - add_content: 添加内容 (段落、表格)
        - set_header_footer: 设置页眉页脚
        - find_replace: 查找替换
        """

        # 构建 prompt
        prompt = self._build_codegen_prompt(
            operation_intent=operation_intent,
            file_path=file_path,
            language=language
        )

        # 调用 LLM
        system_prompt = """You are a Word COM automation expert.
        Generate PowerShell code using Word.Application COM object.

        Common Word COM patterns:
        - $word = New-Object -ComObject Word.Application
        - $doc = $word.Documents.Open("path")
        - $doc.Paragraphs(1).Range.Font.Bold = $true
        - $doc.Sections(1).Headers(1).Range.Text = "Header"
        - $doc.Close()
        - $word.Quit()
        """

        response_text, token_usage = run_llm(...)

        # 提取代码
        code = self._extract_code(response_text, language)

        return code
```

## 客户端部分 (Local Engine)

### 文件位置

```
engineering_agent/local_engine/controllers/word/
├── controller.py              # WordController
└── word_reader.py             # Word 文档读取工具
```

### WordController 实现

```python
from local_engine_core import BaseController, ControllerResponse

class WordController(BaseController):
    """Word 控制器"""

    def get_supported_actions(self) -> List[str]:
        return ["get_snapshot", "execute_code"]

    async def _get_snapshot(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """
        获取 Word 文档快照

        Required params:
        - file_path: 文档路径 (或 "ACTIVE_DOCUMENT")

        Optional params:
        - include_tables: 是否包含表格 (default: True)
        - include_styles: 是否包含样式信息 (default: True)
        - max_paragraphs: 最大段落数 (default: None)

        Returns:
        DocumentSnapshot as dict
        """

        # 处理 ACTIVE_DOCUMENT
        if file_path == "ACTIVE_DOCUMENT":
            file_path = self._get_active_word_path()

        # 使用 python-docx 读取 Word 文档
        loop = asyncio.get_event_loop()
        result = await loop.run_in_executor(
            None,
            self._read_word_sync,
            file_path,
            include_tables,
            include_styles,
            max_paragraphs
        )

        return result

    def _read_word_sync(self, file_path: str, ...) -> Dict[str, Any]:
        """同步读取 Word 文档"""
        from docx import Document

        doc = Document(file_path)

        # 提取段落
        paragraphs = []
        for i, para in enumerate(doc.paragraphs, start=1):
            paragraphs.append({
                "index": i,
                "text": para.text,
                "style": para.style.name,
                "alignment": str(para.alignment),
                "font_name": para.runs[0].font.name if para.runs else None,
                "font_size": para.runs[0].font.size.pt if para.runs and para.runs[0].font.size else None,
                "is_bold": para.runs[0].bold if para.runs else False,
                "is_italic": para.runs[0].italic if para.runs else False
            })

        # 提取表格
        tables = []
        for i, table in enumerate(doc.tables, start=1):
            data = []
            for row in table.rows:
                data.append([cell.text for cell in row.cells])
            tables.append({
                "index": i,
                "rows": len(table.rows),
                "cols": len(table.columns),
                "data": data
            })

        # 提取节信息
        sections = []
        for i, section in enumerate(doc.sections, start=1):
            sections.append({
                "index": i,
                "header_text": section.header.paragraphs[0].text if section.header.paragraphs else "",
                "footer_text": section.footer.paragraphs[0].text if section.footer.paragraphs else "",
                "page_orientation": "Landscape" if section.orientation == 1 else "Portrait"
            })

        return {
            "file_path": file_path,
            "total_pages": len(doc.sections),  # 近似值
            "total_words": sum(len(p.text.split()) for p in doc.paragraphs),
            "paragraphs": paragraphs,
            "tables": tables,
            "sections": sections,
            "available_styles": [s.name for s in doc.styles]
        }

    async def _execute_code(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """
        执行 Word 自动化代码

        Required params:
        - code: PowerShell/Python 代码
        - file_path: Word 文档路径

        Optional params:
        - language: "PowerShell" 或 "Python"
        - timeout: 超时时间 (秒)
        """

        # 与 ExcelController._execute_code 相同的逻辑
        # 创建临时文件 -> 执行 PowerShell/Python -> 返回结果
        ...
```

## Word COM API 常用操作

### PowerShell 示例

```powershell
# 1. 打开 Word 应用
$word = New-Object -ComObject Word.Application
$word.Visible = $false

# 2. 打开文档
$doc = $word.Documents.Open("C:\path\to\doc.docx")

# 3. 修改段落格式
$doc.Paragraphs(1).Range.Font.Name = "Arial"
$doc.Paragraphs(1).Range.Font.Size = 14
$doc.Paragraphs(1).Range.Font.Bold = $true
$doc.Paragraphs(1).Range.Font.Color = 255  # Red

# 4. 查找替换
$findText = "old text"
$replaceText = "new text"
$doc.Content.Find.Execute($findText, $false, $true, $false, $false, $false, $true, 1, $false, $replaceText, 2)

# 5. 设置页眉页脚
$doc.Sections(1).Headers(1).Range.Text = "My Header"
$doc.Sections(1).Footers(1).Range.Text = "Page "
$doc.Sections(1).Footers(1).Range.Fields.Add($doc.Sections(1).Footers(1).Range, 33)  # wdFieldPage

# 6. 添加段落
$doc.Content.InsertAfter("`nNew paragraph")

# 7. 操作表格
$table = $doc.Tables(1)
$table.Cell(1, 1).Range.Text = "New value"

# 8. 保存并关闭
$doc.Save()
$doc.Close()
$word.Quit()
```

## 提示词模板

### templates/analysis_template.md

```markdown
# Word 文档操作意图分析

你是一个 Word 自动化专家。根据文档内容和用户指令，分析操作意图。

## 文档内容

{document_content}

## 用户指令

{user_instruction}

## 任务

分析用户意图，输出结构化 JSON：

```json
{
  "intent": "操作意图描述",
  "operations": [
    {
      "type": "操作类型",
      "target": "目标描述",
      "target_elements": "段落/表格索引",
      "params": {...},
      "description": "详细说明"
    }
  ],
  "constraints": ["约束条件"],
  "execution_order": "sequential | parallel"
}
```

### 操作类型

- set_text_format: 设置文本格式
- modify_style: 修改样式
- add_content: 添加内容
- set_header_footer: 设置页眉页脚
- find_replace: 查找替换
- insert_table: 插入表格
- modify_table: 修改表格
```

### templates/codegen_template.md

```markdown
# Word COM 代码生成

根据操作意图生成 PowerShell 代码。

## 文档路径
{file_path}

## 操作意图
{operation_intent}

## 要求

生成完整的 PowerShell 脚本：

1. 使用 Word.Application COM 对象
2. 打开文档、修改、保存、关闭
3. 包含错误处理
4. 代码必须是纯英文（变量、注释、字符串）
5. 确保文档路径正确

## 模板

```powershell
# Initialize Word
$word = New-Object -ComObject Word.Application
$word.Visible = $false

try {
    # Open document
    $doc = $word.Documents.Open("{file_path}")

    # Your operations here

    # Save and close
    $doc.Save()
    $doc.Close()
    Write-Output "Operation completed successfully"
} catch {
    Write-Error "Error: $_"
} finally {
    $word.Quit()
    [System.Runtime.Interopservices.Marshal]::ReleaseComObject($word) | Out-Null
}
```
```

## 数据流示例

### 用户输入
```
修改 C:\report.docx 的所有一级标题为红色加粗，字号 16
```

### 阶段 1: 参数规划输出
```python
{
    "file_path": "C:\\report.docx",
    "need_content": True
}
```

### 阶段 2: cua_request
```json
{
    "type": "cua_request",
    "requestType": "word_snapshot",
    "params": {
        "file_path": "C:\\report.docx",
        "include_tables": true,
        "include_styles": true
    }
}
```

### 阶段 2: 客户端返回
```python
{
    "file_path": "C:\\report.docx",
    "total_pages": 5,
    "total_words": 1234,
    "paragraphs": [
        {
            "index": 1,
            "text": "Introduction",
            "style": "Heading 1",
            "alignment": "Left",
            "font_name": "Calibri",
            "font_size": 14.0,
            "is_bold": True,
            "is_italic": False
        },
        ...
    ],
    "tables": [...],
    "sections": [...],
    "available_styles": ["Normal", "Heading 1", "Heading 2", ...]
}
```

### 阶段 3: 操作意图
```json
{
    "intent": "将所有一级标题设置为红色、加粗、字号16",
    "operations": [
        {
            "type": "set_text_format",
            "target": "所有 Heading 1 样式的段落",
            "target_elements": "paragraphs with style='Heading 1'",
            "params": {
                "font_color": "255,0,0",
                "font_bold": true,
                "font_size": 16
            },
            "description": "遍历所有段落，找到样式为 Heading 1 的，修改格式"
        }
    ],
    "constraints": ["只修改格式，不改变内容"],
    "execution_order": "sequential"
}
```

### 阶段 3: 生成的代码
```powershell
# Initialize Word
$word = New-Object -ComObject Word.Application
$word.Visible = $false

try {
    # Open document
    $doc = $word.Documents.Open("C:\report.docx")

    # Process all paragraphs
    foreach ($para in $doc.Paragraphs) {
        if ($para.Style.NameLocal -eq "Heading 1") {
            $para.Range.Font.Name = "Calibri"
            $para.Range.Font.Size = 16
            $para.Range.Font.Bold = $true
            $para.Range.Font.Color = 255  # Red (RGB: 255,0,0)
        }
    }

    # Save and close
    $doc.Save()
    $doc.Close()
    Write-Output "All Heading 1 paragraphs formatted successfully"
} catch {
    Write-Error "Error: $_"
} finally {
    $word.Quit()
    [System.Runtime.Interopservices.Marshal]::ReleaseComObject($word) | Out-Null
}
```

### 阶段 4: tool_call
```json
{
    "type": "tool_call",
    "content": {
        "action": {
            "type": "word_execute_code",
            "payload": {
                "generated_code": "...",
                "language": "PowerShell",
                "file_path": "C:\\report.docx"
            }
        }
    }
}
```

### 阶段 4: 执行结果
```python
{
    "success": True,
    "output": "All Heading 1 paragraphs formatted successfully\n",
    "error": None,
    "return_code": 0
}
```

## 实现优先级

### Phase 1: 基础框架 (第 1 周)
- [x] 创建目录结构
- [ ] 实现 context.py (DocumentSnapshot)
- [ ] 实现基础的 handler.py
- [ ] 实现 main.py (plan_word_document)

### Phase 2: 核心功能 (第 2 周)
- [ ] 实现 instruction_parser.py (复用 Excel 模板)
- [ ] 实现 com_code_generator.py
- [ ] 编写提示词模板 (analysis_template.md, codegen_template.md)

### Phase 3: 客户端集成 (第 3 周)
- [ ] 实现 WordController (engineering_agent 侧)
- [ ] 实现 word_reader.py (基于 python-docx)
- [ ] 测试 cua_request 数据流

### Phase 4: 测试与优化 (第 4 周)
- [ ] 端到端测试
- [ ] 错误处理优化
- [ ] 文档补全

## 技术依赖

### Server 端 (AI_Run)
- Python 3.8+
- 已有的 LLM 调用模块 (excel/core/llm)

### Client 端 (Local Engine)
- python-docx: 读取 Word 文档结构
- PowerShell 5.1+: 执行 COM 脚本
- Word COM API (Microsoft.Office.Interop.Word)

## 注意事项

1. **编码问题**: PowerShell 脚本使用 UTF-8 with BOM 编码
2. **安全性**:
   - 验证文件路径合法性
   - 禁止执行危险操作 (删除文件、系统命令等)
3. **错误处理**:
   - COM 对象释放 (finally 块)
   - 超时处理 (默认 120 秒)
4. **兼容性**:
   - 优先使用 python-docx 读取 (.docx 格式)
   - COM 执行支持 .doc 和 .docx

## 参考资料

- Excel 节点实现: `/useit_ai_run/node_handler/functional_nodes/computer_use/excel/`
- Word COM API: https://learn.microsoft.com/en-us/office/vba/api/overview/word
- python-docx: https://python-docx.readthedocs.io/
