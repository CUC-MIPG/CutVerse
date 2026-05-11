# TeachModePlanner LangChain 统一化迁移方案

## 1. 项目概览

**目标**：将 `teachmode_planner.py` 完全替换为 `teachmode_planner_langchain.py`，实现统一的 LangChain 架构。

**现状分析**：
- ✅ **LangChain 版本已完整实现**：`teachmode_planner_langchain.py` 已经具备完整功能
- ✅ **流式传输支持**：支持 `plan_streaming()` 异步流式方法
- ✅ **向后兼容**：提供 `plan()` 同步/异步方法
- ✅ **工厂模式支持**：`PlannerFactory` 已支持自动切换
- ⚠️ **待移除**：传统版本 `teachmode_planner.py` 需要彻底移除

## 2. 迁移优势

### 技术优势
- **流式传输**：实时显示 AI 思考过程，提升用户体验
- **现代化架构**：基于 LangChain，更好的可维护性
- **统一接口**：一致的异步编程模型
- **性能优化**：更高效的内存和资源管理

### 功能对比

| 功能特性 | teachmode_planner.py | teachmode_planner_langchain.py |
|---------|---------------------|--------------------------------|
| 流式输出 | ❌ 不支持 | ✅ 支持 `plan_streaming()` |
| 异步支持 | ⚠️ 部分支持 | ✅ 完全异步 |
| LangChain集成 | ❌ 无 | ✅ 完整集成 |
| 事件系统 | ❌ 无 | ✅ 丰富的事件类型 |
| 错误处理 | ⚠️ 基础 | ✅ 完善的异常处理 |
| 代码维护性 | ⚠️ 较低 | ✅ 高 |

## 3. 迁移执行计划

### 阶段一：准备阶段 (立即执行)

#### 3.1 修复 PlannerFactory 支持
**问题**：当前 PlannerFactory 不支持 `teachmode_langchain` 类型

**解决方案**：
```python
# 在 planner_factory.py 的 create_planner() 方法中添加：
elif planner_type in ['teachmode_langchain', 'teachmode-langchain', 'langchain']:
    return PlannerFactory.create_teachmode_planner(
        model=model, 
        use_langchain=True,  # 强制使用 LangChain
        **kwargs
    )
```

#### 3.2 更新事件格式标准化
**当前问题**：部分地方仍使用 "role" 而非 "kind" 字段

**解决方案**：
```python
# 确保所有 CUA 事件使用 "kind" 字段
{
    "type": "cua_delta",
    "cuaId": cua_id,
    "reasoning": event.get("content", ""),
    "kind": "planner"  # 使用 kind 而不是 role
}
```

### 阶段二：核心迁移 (1-2天)

#### 3.3 更新配置默认值
**目标**：将 LangChain 设为默认选项

**实现**：
```python
# 在 base_langchain_planner.py 中修改默认配置
class PlannerConfig:
    @staticmethod
    def should_use_langchain() -> bool:
        mode = os.getenv('PLANNER_MODE', 'langchain')  # 改为默认 langchain
        return mode.lower() in ['langchain', 'true', '1', 'on']
```

#### 3.4 更新 useit_loop_async_langchain.py
**当前问题**：仍尝试使用 `teachmode_langchain` 类型

**解决方案**：
```python
# 简化为直接使用工厂方法
vlm_gui_planner = PlannerFactory.create_teachmode_planner(
    model=planner_model,
    api_keys=planner_api_keys,
    use_langchain=True,  # 强制使用 LangChain 版本
    streaming=True
)
```

### 阶段三：清理阶段 (1天)

#### 3.5 移除传统版本
**执行步骤**：
1. **备份传统文件**：
   ```bash
   mv teachmode_planner.py teachmode_planner_legacy.py.backup
   ```

2. **更新所有导入**：
   ```python
   # 将所有地方的导入改为统一的工厂方法
   from useit_ai_run.node_handler.functional_nodes.computer_use.gui.planner import PlannerFactory
   planner = PlannerFactory.create_teachmode_planner(model=model, streaming=True)
   ```

3. **移除工厂中的传统分支**：
   ```python
   # 简化 create_teachmode_planner 方法
   @staticmethod
   def create_teachmode_planner(model: str, **kwargs):
       # 直接返回 LangChain 版本，移除 use_langchain 判断
       from useit_ai_run.node_handler.functional_nodes.computer_use.gui.planner.teachmode_planner_langchain import TeachModePlannerLangChain
       return TeachModePlannerLangChain(model=model, **kwargs)
   ```

#### 3.6 文件重命名
**最终结构**：
```
gui_agent/planner/
├── teachmode_planner.py          # 重命名自 teachmode_planner_langchain.py
├── base_langchain_planner.py     # 保持不变  
├── planner_factory.py            # 简化的工厂
└── legacy/                       # 备份目录
    └── teachmode_planner_legacy.py.backup
```

## 4. 实现细节

### 4.1 确保兼容性
```python
# 在新的 teachmode_planner.py 中保持所有方法签名兼容
class TeachModePlanner(BaseLangChainPlanner):  # 重命名类
    def __init__(self, model: str, streaming: bool = True, **kwargs):
        super().__init__(model=model, streaming=streaming, **kwargs)
    
    # 保持现有的 plan() 和 plan_streaming() 方法
    async def plan(self, ...): ...
    async def plan_streaming(self, ...): ...
```

### 4.2 更新测试文件
```python
# 更新所有测试文件中的导入
from useit_ai_run.node_handler.functional_nodes.computer_use.gui.planner import PlannerFactory

# 或者直接导入
from useit_ai_run.node_handler.functional_nodes.computer_use.gui.planner.teachmode_planner import TeachModePlanner
```

## 5. 风险评估与缓解

### 5.1 风险识别
- **兼容性风险**：现有代码可能依赖传统版本的特定行为
- **性能风险**：LangChain 版本的性能特征可能不同
- **集成风险**：与其他组件的集成可能出现问题

### 5.2 缓解策略
- **渐进式迁移**：先修复 PlannerFactory，确保可以正常使用
- **并行测试**：在迁移过程中保持传统版本的备份
- **回滚机制**：准备快速回滚到传统版本的方案

## 6. 验证计划

### 6.1 功能测试
```python
# 测试脚本示例
async def test_langchain_migration():
    planner = PlannerFactory.create_teachmode_planner(
        model="gpt-4o-mini",
        streaming=True
    )
    
    # 测试流式规划
    async for event in planner.plan_streaming(...):
        assert event.get("type") in ["status", "reasoning_delta", "plan_complete"]
        if "kind" in event:
            assert event["kind"] in ["planner", "actor"]
    
    # 测试同步规划
    result = await planner.plan(...)
    assert "next_action" in result
```

### 6.2 性能测试
- **延迟测试**：比较响应时间
- **内存测试**：监控内存使用
- **并发测试**：验证多并发场景

## 7. 时间线

| 阶段 | 任务 | 预计时间 | 责任人 |
|-----|------|---------|--------|
| 准备 | 修复 PlannerFactory | 2小时 | 开发者 |
| 准备 | 标准化事件格式 | 1小时 | 开发者 |
| 迁移 | 更新配置默认值 | 1小时 | 开发者 |
| 迁移 | 更新调用代码 | 3小时 | 开发者 |
| 清理 | 移除传统版本 | 2小时 | 开发者 |
| 清理 | 重命名和整理 | 1小时 | 开发者 |
| 验证 | 功能和性能测试 | 4小时 | 测试团队 |

**总计**：约 2 个工作日

## 8. 推荐执行顺序

1. **立即执行**：修复 PlannerFactory 的 `teachmode_langchain` 支持
2. **第一天**：完成准备阶段的所有任务
3. **第二天**：执行核心迁移和清理
4. **第三天**：全面测试和验证

## 9. 成功指标

- ✅ 所有现有功能正常工作
- ✅ 流式传输功能正常
- ✅ 性能指标满足要求
- ✅ 代码库清洁，无冗余文件
- ✅ 文档更新完成

## 10. 后续优化

### 10.1 进一步的 LangChain 集成
- 扩展其他 Planner 的 LangChain 版本
- 统一整个项目的异步架构
- 实现更先进的流式处理特性

### 10.2 监控和优化
- 实施性能监控
- 收集用户反馈
- 持续优化流式传输体验

---

## 总结

这个迁移方案将彻底将项目迁移到现代化的 LangChain 架构，提供更好的用户体验和更可维护的代码库。通过渐进式的方法和充分的测试，我们可以确保迁移的成功和系统的稳定性。