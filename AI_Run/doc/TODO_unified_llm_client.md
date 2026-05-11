# TODO: 统一 LLM 客户端架构

## 问题背景

当前项目中存在两套 LLM 调用方式：

### GUI Handler
- 使用 `VLMClient` (基于 `UnifiedClient`)
- 位置: `gui_v2/utils/llm_client.py`
- 特点:
  - ✅ 支持多模型 (Gemini/Claude/OpenAI)
  - ✅ 有完整的日志功能 (`_log_request`, `_log_response`)
  - ✅ 支持多模态 (图文混合)
  - ❌ 不支持 tool calling

### Tool Use Handler
- 直接使用 LangChain `ChatOpenAI`
- 位置: `tool_use/core/planner_only/planner.py`
- 特点:
  - ✅ 支持 tool calling (通过 `bind_tools`)
  - ❌ 只支持 OpenAI
  - ❌ 日志功能是临时添加的

## 目标

统一两套架构，让所有 Handler 使用同一个 LLM 客户端。

## 方案

### 扩展 UnifiedClient 支持 Tool Calling

1. **在 `UnifiedClient` 中添加 tool calling 支持**
   ```python
   class UnifiedClient:
       def bind_tools(self, tools: List[BaseTool]) -> "UnifiedClient":
           """绑定工具到客户端"""
           ...
       
       async def invoke_with_tools(self, messages, tools) -> AIMessage:
           """调用 LLM 并支持 tool calling"""
           ...
   ```

2. **支持不同模型的 tool calling 格式**
   - OpenAI: 原生 function calling
   - Gemini: Google AI tool calling
   - Claude: Anthropic tool use

3. **统一日志格式**
   - 所有 LLM 调用都通过 `UnifiedClient`
   - 自动记录 request/response

### 迁移步骤

1. [ ] 扩展 `UnifiedClient` 支持 tool calling
2. [ ] 在 `VLMClient` 中暴露 tool calling 接口
3. [ ] 迁移 `ToolUsePlanner` 使用 `VLMClient`
4. [ ] 删除临时的日志代码
5. [ ] 测试多模型 tool calling

## 优先级

**中等** - 当前临时方案可以工作，但长期需要统一。

## 相关文件

- `useit_ai_run/llm_utils/unified_client.py` - 统一客户端
- `useit_ai_run/node_handler/functional_nodes/computer_use/gui_v2/utils/llm_client.py` - GUI 的 VLMClient
- `useit_ai_run/node_handler/functional_nodes/tool_use/core/planner_only/planner.py` - Tool Use Planner

## 创建时间

2026-01-31
