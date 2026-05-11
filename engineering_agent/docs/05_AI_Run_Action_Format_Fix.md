# AI_Run Action 格式兼容性修复方案

## 问题描述

AI_Run 返回的 action 格式与 local_engine 期望的格式不匹配，导致客户端执行失败：

### AI_Run 返回格式：
```json
{
  "action": "DOUBLE_CLICK",
  "value": "",
  "position": [100, 700],
  "planner": { ... }
}
```

### Local_Engine 期望格式：
```json
{
  "type": "DOUBLE_CLICK",
  "value": "",
  "position": [100, 700]
}
```

### 错误日志：
```
KeyError: 'type'
```

## 解决方案

有三种修复方案，按推荐优先级排序：

### 方案1: 在 Engineering_Agent 后端转换格式（推荐）

在 `executor.py` 中，当收到 AI_Run 的 action 事件时，转换格式后再发送给前端。

**优点：**
- 不需要修改客户端代码
- 集中处理格式转换
- 向后兼容性好

**实现位置：** `/home/ubuntu/workspace/gxw/useit-new/engineering_agent/backend/app/services/workflow/executor.py`

```python
def _convert_action_format(self, ai_run_action: Dict[str, Any]) -> Dict[str, Any]:
    """
    将 AI_Run 的 action 格式转换为 local_engine 兼容格式
    
    Args:
        ai_run_action: AI_Run 返回的 action
        
    Returns:
        转换后的 action
    """
    if not ai_run_action:
        return {}
    
    # 提取核心 action 信息
    action_data = ai_run_action.get("action", {})
    if isinstance(action_data, dict):
        # AI_Run 有时返回嵌套格式
        converted = {
            "type": action_data.get("action") or action_data.get("type"),
            "value": action_data.get("value", ""),
            "position": action_data.get("position", []),
        }
    else:
        # AI_Run 有时直接在顶层返回 action 字段
        converted = {
            "type": ai_run_action.get("action"),
            "value": ai_run_action.get("value", ""),
            "position": ai_run_action.get("position", []),
        }
    
    # 保留其他可能需要的字段
    for key in ["coordinate", "text", "key", "direction", "pixels"]:
        if key in ai_run_action:
            converted[key] = ai_run_action[key]
    
    return converted
```

### 方案2: 在 AI_Run_Client 中转换格式

在 `ai_run_client.py` 的事件转换器中处理格式转换。

**优点：**
- 在数据接收点就进行转换
- 保持后续处理的一致性

**实现位置：** `/home/ubuntu/workspace/gxw/useit-new/engineering_agent/backend/app/services/workflow/ai_run_client.py`

```python
class CUAEventConverter:
    @staticmethod
    def convert_action_format(action: Dict[str, Any]) -> Dict[str, Any]:
        """转换 action 格式为 local_engine 兼容格式"""
        if not action:
            return {}
        
        return {
            "type": action.get("action") or action.get("type"),
            "value": action.get("value", ""),
            "position": action.get("position", []),
            # 保留其他字段...
        }
    
    @staticmethod
    def convert_to_engineering_format(ai_run_event: Dict[str, Any]) -> Dict[str, Any]:
        # 现有代码...
        
        # 如果事件包含 action，转换格式
        if "action" in ai_run_event.get("content", {}):
            content = ai_run_event["content"]
            if isinstance(content.get("action"), dict):
                content["action"] = CUAEventConverter.convert_action_format(content["action"])
        
        return ai_run_event
```

### 方案3: 修改客户端兼容两种格式

修改 `local_engine/controllers/computer_use/computer_use_controller.py` 支持两种格式。

**优点：**
- 最灵活的解决方案
- 支持多种后端

**缺点：**
- 需要修改客户端代码
- 增加复杂性

## 推荐实现方案

### 第一步：在 executor.py 中添加格式转换

在 `executor.py` 的 action 处理部分添加格式转换：

```python
# 在第 395-404 行的 action 处理逻辑中
if action_data:
    need_wait_for_action = True
    # 转换 action 格式以兼容 local_engine
    converted_action = self._convert_action_format(action_data)
    pending_action = converted_action
    
    # 将planner信息也传递给前端
    if planner_data:
        pending_action["planner"] = planner_data
    break
```

### 第二步：添加格式转换函数

```python
def _convert_action_format(self, ai_run_action: Dict[str, Any]) -> Dict[str, Any]:
    """
    将 AI_Run 的 action 格式转换为 local_engine 兼容格式
    """
    if not ai_run_action:
        return {}
    
    # 处理嵌套的 action 格式
    action_data = ai_run_action.get("action", ai_run_action)
    
    converted = {
        "type": action_data.get("action") or action_data.get("type"),
        "value": action_data.get("value", ""),
        "position": action_data.get("position", [])
    }
    
    # 保留 planner 信息
    if "planner" in ai_run_action:
        converted["planner"] = ai_run_action["planner"]
    
    # 保留其他可能的字段
    for key in ["coordinate", "text", "key", "direction", "pixels"]:
        if key in action_data:
            converted[key] = action_data[key]
    
    return converted
```

### 第三步：更新日志记录

```python
logger.info(f"[AI_Run Executor] 等待前端执行Action: {converted_action.get('type', 'unknown')}")
```

## 测试验证

### 测试用例1：双击动作
**输入：**
```json
{
  "action": "DOUBLE_CLICK", 
  "position": [100, 700],
  "value": ""
}
```

**期望输出：**
```json
{
  "type": "DOUBLE_CLICK",
  "position": [100, 700], 
  "value": ""
}
```

### 测试用例2：输入文本
**输入：**
```json
{
  "action": "TYPE",
  "value": "hello world",
  "position": []
}
```

**期望输出：**
```json
{
  "type": "TYPE",
  "value": "hello world",
  "position": []
}
```

## 部署步骤

1. **修改 executor.py**：添加 `_convert_action_format` 方法
2. **更新 action 处理逻辑**：在 pending_action 设置前进行格式转换
3. **测试验证**：运行完整的 AI_Run 工作流，确认 action 执行成功
4. **监控日志**：确认 action 格式转换正常，无 KeyError

## 后续优化

1. **统一格式定义**：考虑在 AI_Run 和 local_engine 之间定义统一的 action 格式规范
2. **错误处理**：添加格式转换失败时的降级处理
3. **性能优化**：如果格式转换频繁，考虑缓存转换逻辑

## 相关文件

- `/home/ubuntu/workspace/gxw/useit-new/engineering_agent/backend/app/services/workflow/executor.py`
- `/home/ubuntu/workspace/gxw/useit-new/engineering_agent/backend/app/services/workflow/ai_run_client.py`
- 客户端：`/engineering_agent/local_engine/controllers/computer_use/computer_use_controller.py`