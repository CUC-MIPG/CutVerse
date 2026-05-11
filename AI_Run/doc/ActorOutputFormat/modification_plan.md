# Action Space 修改方案

## 问题分析

您提到更换了执行CUA操作的软件，导致需要的输入格式发生变化。通过分析代码发现：

1. **原action_space.txt**：只有简单的文本描述
2. **新CUA格式**：需要具体的JSON action结构，包含type和具体参数
3. **当前转换机制**：在`teachmode_actor_async.py`中使用`airun_to_cua_format`转换器

## 修改方案

### 1. 更新action_space.txt

**原文件位置**：`AI_Run/useit_ai_run/gui_agent/prompt_templates/templates/actor_cua_openai/action_space.txt`

**修改内容**：从简单描述改为详细的JSON格式说明，包括：
- 每个action的完整JSON格式
- 必需和可选参数说明
- 参数类型和取值范围

### 2. 格式对比

| Action Type | 原格式 | 新格式 |
|------------|--------|--------|
| click | "Click at specified coordinates." | `{"type": "click", "button": "left", "x": 100, "y": 200}` |
| double_click | "Double-click at specified coordinates." | `{"type": "double_click", "button": "left", "x": 150, "y": 250}` |
| move | "Move the mouse to specific coordinates." | `{"type": "move", "x": 500, "y": 300}` |
| type | "Type text." | `{"type": "type", "text": "Hello World"}` |
| keypress | "Press key combinations." | `{"type": "keypress", "keys": ["ctrl", "c"]}` |
| scroll | "Scroll content at specific coordinates." | `{"type": "scroll", "scroll_x": 0, "scroll_y": -100, "x": 500, "y": 500}` |
| drag | "Drag the mouse between specific coordinates." | `{"type": "drag", "button": "left", "path": [[100,100], [200,200]]}` |
| wait | "Wait for a short period." | `{"type": "wait", "seconds": 1.0}` |

### 3. 实施步骤

1. **备份原文件**
   ```bash
   cp AI_Run/useit_ai_run/gui_agent/prompt_templates/templates/actor_cua_openai/action_space.txt AI_Run/useit_ai_run/gui_agent/prompt_templates/templates/actor_cua_openai/action_space.txt.bak
   ```

2. **替换action_space.txt内容**
   使用`updated_action_space.txt`的内容替换原文件

3. **测试验证**
   - 运行Actor测试确保新格式正常工作
   - 检查`airun_to_cua_format`转换器是否兼容
   - 验证所有action类型都能正确解析

### 4. 兼容性考虑

- 确保`TeachmodeActorAsync`中的`airun_to_cua_format`转换器能处理新格式
- 检查`useit_loop_async_langchain.py`中的action处理逻辑
- 验证下游组件能正确解析新的action格式

### 5. 风险和注意事项

1. **向后兼容性**：确保现有工作流不会因格式变更而中断
2. **转换器适配**：可能需要更新`action_format_converter.py`
3. **测试覆盖**：全面测试所有action类型在新格式下的表现
4. **文档更新**：更新相关文档和示例

## 推荐执行顺序

1. 备份原action_space.txt文件
2. 应用新的action_space.txt内容
3. 运行单元测试验证基本功能
4. 进行集成测试确保端到端流程正常
5. 更新相关文档和示例代码

这个方案确保了action_space能够输出正确的CUA格式，同时保持了与现有系统的兼容性。