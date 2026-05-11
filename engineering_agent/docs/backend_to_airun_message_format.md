# Backend 消息格式说明

本文档描述两个方向的消息格式：
1. Backend → AI_Run：请求执行
2. Backend → Frontend：事件转发

---

# 一、Backend 发送给前端的事件

## 1.1 node_start 事件

当 AI_Run 开始处理一个节点时，Backend 会转发 `node_start` 事件给前端。

### 格式

```json
{
  "type": "node_start",
  "nodeId": "1769064570928921",
  "title": "Computer Use",
  "nodeType": "computer-use-word",
  "instruction": "打开C:\\Users\\maybe\\Documents\\...\\设计业务AI应用需求清单交流会会议纪要.docx\n\n把标题变大一号",
  "workflow_name": "ac80ef26-6cf2-4043-bc22-bffd217aad18",
  "workflow_run_id": "2dfc8d24-e044-4341-992f-c29b1c7d3694"
}
```

### 字段说明

| 字段 | 类型 | 说明 |
|------|------|------|
| `type` | string | 事件类型，固定为 "node_start" |
| `nodeId` | string | 节点 ID |
| `title` | string | **节点标题**，如 "Computer Use"、"RAG Search" 等 |
| `nodeType` | string | **节点类型**，如 "computer-use-word"、"computer-use-gui"、"rag" 等 |
| `instruction` | string | **节点指令**，用户在节点上配置的具体任务描述 |
| `workflow_name` | string | 工作流 ID |
| `workflow_run_id` | string | 工作流运行实例 ID |

### 前端显示建议

- **卡片标题**：使用 `title` 字段（如 "Computer Use"）
- **卡片内容/描述**：使用 `instruction` 字段（如 "打开文档并把标题变大一号"）
- **节点图标**：根据 `nodeType` 字段选择（word/excel/gui/rag 等）

⚠️ **注意**：不要使用用户的原始 query 作为显示内容，应该使用 `instruction` 字段。

---

# 二、Backend 发送给 AI_Run 的请求

## 概述

当 Word/Excel 节点执行完成后，Backend 会将执行结果通过 `execution_result` 字段传递给 AI_Run。

## API 端点

```
POST {AI_RUN_URL}/generate_action_stream_langchain
```

## 请求体格式

```json
{
  "query": "用户指令（如：打开文档路径）",
  "task_id": "workflow_run_id",
  "workflow_id": "workflow_id",
  "screenshot": "<当前屏幕截图的 base64 编码>",
  "uia_data": {
    "screen_width": 2194,
    "screen_height": 1234
  },
  "additional_context": "",
  "user_id": "用户ID（可选）",
  "project_id": "项目ID（可选）",
  "chat_id": "聊天ID（可选）",
  "execution_result": {
    // 这是 tool_call 执行后的回调结果
    // 详见下方说明
  }
}
```

## `execution_result` 字段详细说明

当 Word 节点执行 `tool_call`（如 `execute_code`）后，前端会通过 callback 返回执行结果，Backend 会将这个结果作为 `execution_result` 传递给 AI_Run。

### Word 节点的 execution_result 格式

```json
{
  "execution": {
    "success": true,
    "output": "Connected to existing Word instance.\nSuccessfully opened document: C:\\path\\to\\document.docx\n",
    "error": null,
    "return_code": 0
  },
  "snapshot": {
    "document_info": {
      "name": "设计业务AI应用需求清单交流会会议纪要.docx",
      "path": "C:\\Users\\maybe\\Documents\\UseItAgent\\Projects\\New Project 4_c961d9f5\\workspace\\设计业务AI应用需求清单交流会会议纪要.docx",
      "saved": false,
      "current_page": 3,
      "page_count": 3,
      "word_count": 1710,
      "character_count": 1828,
      "paragraph_count": 73
    },
    "content": {
      "text": "文档全文内容...",
      "paragraphs": [
        {
          "index": 57,
          "text": "段落文本内容",
          "style": "Normal",
          "format": {
            "alignment": "left",
            "first_line_indent": -18,
            "left_indent": 36,
            "right_indent": 0,
            "space_before": 0,
            "space_after": 8,
            "line_spacing": 12.95,
            "line_spacing_rule": "multiple",
            "outline_level": 10
          },
          "font": {
            "name": "仿宋",
            "name_ascii": "仿宋",
            "name_far_east": "仿宋",
            "size": 11,
            "bold": false,
            "italic": false,
            "underline": null,
            "color": null
          },
          "position": {
            "start": 1197,
            "end": 1248
          }
        }
        // ... 更多段落
      ],
      "tables": [],
      "current_page": 3,
      "total_pages": 3,
      "page_range": "1197-1881"
    },
    "screenshot": "<Word 窗口截图的 base64 编码，长度约 355900>"
  },
  "status": "success"
}
```

### 字段说明

| 字段 | 类型 | 说明 |
|------|------|------|
| `execution.success` | boolean | 代码执行是否成功 |
| `execution.output` | string | 代码执行的标准输出 |
| `execution.error` | string/null | 错误信息（如果有） |
| `execution.return_code` | int | 进程返回码（0=成功） |
| `snapshot.document_info` | object | 文档基本信息 |
| `snapshot.content` | object | 文档内容（当前页面的段落、表格等） |
| `snapshot.screenshot` | string | Word 窗口截图（base64 编码） |
| `status` | string | 整体状态（"success" 或 "error"） |

## AI_Run 应该如何处理

1. **检查 `execution_result` 是否存在**
   - 如果存在，说明这是一个 tool_call 执行后的继续请求
   - AI_Run 应该根据执行结果判断任务是否完成

2. **判断任务完成条件**
   - 检查 `execution.success` 是否为 `true`
   - 检查 `snapshot.document_info` 确认文档已打开
   - 如果任务是"打开文档"，且文档已成功打开，则节点应该完成

3. **避免重复执行**
   - 如果 `execution_result` 显示任务已完成，不应该再发送相同的 `tool_call`
   - 应该发送 `node_complete` 事件，标记 `is_node_completed: true`

## 当前问题

**AI_Run 收到 `execution_result` 后，没有正确识别任务已完成，而是重新发送了相同的 `tool_call`，导致无限循环。**

### 期望的行为

1. AI_Run 收到 `execution_result`
2. 检查 `execution.success === true`
3. 检查 `snapshot.document_info.name` 确认文档已打开
4. 发送 `node_complete` 事件，`is_node_completed: true`
5. 继续下一个节点或完成工作流

### 实际的行为

1. AI_Run 收到 `execution_result`
2. AI_Run 重新发送相同的 `tool_call`（打开同一个文档）
3. 循环重复...

## 相关代码位置

- Backend 发送请求: `backend/app/services/workflow/ai_run_client.py` 第 159-160 行
- Backend 保存执行结果: `backend/app/services/workflow/executor.py` 第 590 行
- Backend 传递执行结果: `backend/app/services/workflow/executor.py` 第 409 行