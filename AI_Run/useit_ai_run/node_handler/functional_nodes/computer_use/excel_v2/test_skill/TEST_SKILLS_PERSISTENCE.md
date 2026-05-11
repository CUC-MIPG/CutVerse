# Skills 持久化功能测试

## 实现完成

已完成 Skills 持久化方案的实现：

### 修改文件

1. ✅ `useit_ai_run/skills/skill_file_reader.py`
   - `read_file()` - 增强格式化输出（带时间戳、分隔线、来源标识）
   - `read_default_reference()` - 增强格式化输出
   - 新增 `accumulated_content_header` 属性
   - 新增 `_get_timestamp()` 方法
   - 新增 `_detect_skill_name()` 方法

2. ✅ `useit_ai_run/node_handler/functional_nodes/computer_use/excel_v2/handler.py`
   - `execute()` - 组装完整 skills_prompt（SKILL.md + 已读文件）
   - `_handle_execution_callback()` - 组装完整 skills_prompt
   - 优化日志输出（显示 SKILL.md 和已读文件的大小）

---

## 核心改进

### 之前

```
skills_prompt: 只有 SKILL.md
attached_files_content: 包含已读的 skill 文件
```

AI 会认为这是两个不相关的部分。

### 现在

```
skills_prompt:
  - SKILL.md
  - Previously Read Skill Resources (2 items)
    - scripts/chart_examples.py
    - Excel COM API Reference

attached_files_content: 只包含用户附加的项目文件
```

AI 会把已读文件当作 Skills 的一部分。

---

## 测试场景

### 场景 1: 首次执行（没有已读文件）

**操作**：运行包含 skill-66666666 的 workflow

**预期 prompt 结构**：
```markdown
# Available Skills

## Skill: Excel Charting

**Base Directory**: `D:\develop\Useit-New\AI_Run\SKILLS\skill-66666666`

This skill provides PowerShell scripts for creating Excel charts...

Available scripts:
- scripts/create_column_chart.ps1
- scripts/create_line_chart.ps1
- scripts/chart_examples.py (detailed examples)
```

**预期日志**：
```
[ExcelNodeHandlerV2] ✓ Skills loaded: skill-66666666
  (SKILL.md content will be added to prompt)
  (Other skill files available for AI to read via read_file tool)
```

---

### 场景 2: 第二次执行（读取了 1 个文件）

**操作**：
1. AI 调用 read_file("scripts/chart_examples.py")
2. 执行代码后，下一轮调用

**预期 prompt 结构**：
```markdown
# Available Skills

## Skill: Excel Charting

**Base Directory**: `D:\develop\Useit-New\AI_Run\SKILLS\skill-66666666`

...

## Previously Read Skill Resources (1 items)

---

### Skill File: scripts/chart_examples.py

**Source**: skill-66666666
**Read at**: 2024-01-15 10:30:22

```
# PowerShell Excel Chart Examples
...
```
```

**预期日志**：
```
[ExcelNodeHandlerV2] ✓ Skills prompt assembled:
  - Skills: skill-66666666
  - SKILL.md: 2500 chars
  - Previously read: 3200 chars (1 files)
```

---

### 场景 3: 第三次执行（读取了 2 个文件）

**操作**：
1. 之前已读 chart_examples.py
2. AI 调用 read_default_reference
3. 执行代码后，下一轮调用

**预期 prompt 结构**：
```markdown
# Available Skills

## Skill: Excel Charting

...

## Previously Read Skill Resources (2 items)

---

### Skill File: scripts/chart_examples.py

**Source**: skill-66666666
**Read at**: 2024-01-15 10:30:22

...

---

### Excel COM API Reference

**Type**: Default Reference (Lazy Loaded)
**Read at**: 2024-01-15 10:32:45

## PowerShell Excel COM Reference

### Opening Excel and Workbooks
...
```

**预期日志**：
```
[ExcelNodeHandlerV2] ✓ Skills prompt assembled:
  - Skills: skill-66666666
  - SKILL.md: 2500 chars
  - Previously read: 8500 chars (2 files)
```

---

## 验证方法

### 方法 1: 检查日志

查找 `useit_ai_run_logs/` 中的日志文件：

```bash
# 搜索 skills prompt 组装日志
grep "Skills prompt assembled" useit_ai_run_logs/*.log

# 查看详细信息
grep -A 3 "Skills prompt assembled" useit_ai_run_logs/*.log
```

**预期输出**：
```
[ExcelNodeHandlerV2] ✓ Skills prompt assembled:
  - Skills: skill-66666666
  - SKILL.md: 2500 chars
  - Previously read: 3200 chars (1 files)
```

### 方法 2: 检查 prompt 文件

查看生成的 prompt 文件：

```bash
# 查找 prompt 文件
ls logs/useit_ai_run_logs/*/node_computer-use-excel_*/step_*/excel_planner_*_request.json

# 搜索 "Previously Read"
grep -i "previously read" logs/.../excel_planner_*_request.json

# 提取 skills 部分并查看大小变化
grep -A 100 "Available Skills" logs/.../excel_planner_*_request.json
```

**预期结果**：
- 第一轮：只有 "# Available Skills" 和 SKILL.md 内容
- 第二轮：有 "## Previously Read Skill Resources (1 items)"
- 第三轮：有 "## Previously Read Skill Resources (2 items)"

### 方法 3: 查看 node_state

检查 handler_result 中的状态：

```python
# 在 handler 中添加调试日志
logger.logger.debug(f"[DEBUG] read_files_list: {reader.read_files_list}")
logger.logger.debug(f"[DEBUG] accumulated_content length: {len(reader.accumulated_content)}")
```

### 方法 4: 端到端测试

创建测试脚本：

```python
# test_skills_persistence_e2e.py

"""
端到端测试：验证 Skills 持久化

测试流程：
1. 首次调用 - 只有 SKILL.md
2. 调用 read_file - 读取 chart_examples.py
3. 再次调用 - 应该看到已读文件追加到 skills_prompt
"""

import asyncio
from pathlib import Path
from useit_ai_run.skills import SkillLoader, SkillFileReader

async def test_skills_persistence():
    print("=" * 60)
    print("Skills Persistence E2E Test")
    print("=" * 60)

    # 1. 加载 skill
    skill = SkillLoader.load_skill(
        skill_name="skill-66666666",
        skill_folder="D:/develop/Useit-New/AI_Run/SKILLS"
    )

    if not skill:
        print("[FAIL] Skill not loaded")
        return

    print(f"[PASS] Skill loaded: {skill.metadata.name}")
    print(f"  Base dir: {skill.base_dir}")
    print()

    # 2. 模拟第一轮（没有已读文件）
    print("Round 1: No previously read files")
    print("-" * 60)

    reader1 = SkillFileReader({"skill-66666666": skill})
    skills_prompt_1 = f"# Available Skills\n\n## Skill: {skill.metadata.name}\n\n{skill.content}"

    if reader1.accumulated_content:
        skills_prompt_1 += reader1.accumulated_content_header + reader1.accumulated_content

    print(f"Skills prompt length: {len(skills_prompt_1)} chars")
    print(f"Read files count: {len(reader1.read_files_list)}")
    print()

    # 3. 模拟读取文件
    print("Action: Read file (chart_examples.py)")
    print("-" * 60)

    result = reader1.read_file("scripts/chart_examples.py")
    if result.success:
        print(f"[PASS] File read successfully")
        print(f"  Cached: {result.is_cached}")
        print(f"  Content length: {len(result.content)} chars")
    else:
        print(f"[FAIL] File read failed: {result.error}")
        return

    # 获取状态（用于持久化）
    state = reader1.get_state()
    print(f"State saved: {list(state.keys())}")
    print()

    # 4. 模拟第二轮（从 node_state 恢复）
    print("Round 2: Restore from state")
    print("-" * 60)

    node_state = {"handler_result": state}
    reader2 = SkillFileReader.from_state(node_state, {"skill-66666666": skill})

    skills_prompt_2 = f"# Available Skills\n\n## Skill: {skill.metadata.name}\n\n{skill.content}"

    if reader2.accumulated_content:
        skills_prompt_2 += reader2.accumulated_content_header + reader2.accumulated_content

    print(f"Skills prompt length: {len(skills_prompt_2)} chars")
    print(f"Read files count: {len(reader2.read_files_list)}")
    print()

    # 5. 验证
    print("Verification")
    print("-" * 60)

    if len(skills_prompt_2) > len(skills_prompt_1):
        print(f"[PASS] Skills prompt expanded: {len(skills_prompt_1)} -> {len(skills_prompt_2)} chars")
    else:
        print(f"[FAIL] Skills prompt did not expand")

    if "Previously Read Skill Resources" in skills_prompt_2:
        print(f"[PASS] Found 'Previously Read Skill Resources' section")
    else:
        print(f"[FAIL] Missing 'Previously Read Skill Resources' section")

    if "scripts/chart_examples.py" in skills_prompt_2:
        print(f"[PASS] Found file path in skills prompt")
    else:
        print(f"[FAIL] Missing file path in skills prompt")

    print()
    print("=" * 60)
    print("Test completed")
    print("=" * 60)

if __name__ == "__main__":
    asyncio.run(test_skills_persistence())
```

运行测试：

```bash
cd "D:/develop/Useit-New/AI_Run"
python useit_ai_run/node_handler/functional_nodes/computer_use/excel_v2/test_skill/test_skills_persistence_e2e.py
```

---

## 预期效果总结

### 用户体验

✅ **AI 会把已读文件当作 Skills 的一部分**
- 不需要重复读取相同的文件
- 每次读取新文件后，Skills Package 自动扩展
- AI 能够引用之前读取的文件内容

✅ **清晰的组织结构**
- SKILL.md 在前（索引/目录）
- 已读文件在后（详细内容）
- 时间戳帮助 AI 理解读取顺序

✅ **Token 效率**
- KV Cache 友好：前缀相同，只增量缓存
- 按需加载：只有 AI 主动读取的文件才会追加

### 开发者体验

✅ **实现简单**
- 只修改了 2 个文件
- 最小侵入性
- 向后兼容

✅ **易于调试**
- 清晰的日志输出
- 状态可序列化/反序列化
- 易于查看 prompt 文件验证

✅ **易于扩展**
- 格式统一，便于未来扩展
- 支持多个 skills
- 支持多种资源类型（文件、默认参考文档）

---

## 下一步

1. **运行完整的 workflow 测试**
   - 使用包含 skills 的 workflow
   - 观察多轮交互中 skills_prompt 的变化

2. **检查 prompt 文件**
   - 验证 "Previously Read Skill Resources" 部分
   - 确认文件内容正确追加

3. **观察 AI 行为**
   - AI 是否会引用之前读取的文件
   - AI 是否避免重复读取相同的文件
