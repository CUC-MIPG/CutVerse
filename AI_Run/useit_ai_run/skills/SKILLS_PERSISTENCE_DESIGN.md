# Skills 持久化方案

## 问题分析

### 当前实现

```
第一轮:
  skills_prompt: SKILL.md 内容
  + agent 调用 read_file("scripts/chart_examples.py")
  + reader.accumulated_content 追加到 attached_files_content

第二轮:
  skills_prompt: SKILL.md 内容 (还是只有这个！)
  + reader.accumulated_content (从 node_state 恢复) 追加到 attached_files_content
```

**问题**：AI 看到的是：
- Skills 部分：只有 SKILL.md
- Attached Files 部分：有之前读取的 skill 文件

AI 会认为这是两个独立的部分，**不会把已读文件当作 Skills 的一部分**。

### 期望行为

```
第一轮:
  Skills Package: SKILL.md

第二轮:
  Skills Package:
    - SKILL.md
    - 已读文件 1 (scripts/chart_examples.py)

第三轮:
  Skills Package:
    - SKILL.md
    - 已读文件 1
    - 已读文件 2 (scripts/create_column_chart.ps1)
```

AI 应该看到一个**不断扩展的 Skills Package**，而不是分散的部分。

---

## 解决方案（最简单）

### 方案概述

在 handler 中组装 **完整的 skills_prompt**，包含：
1. SKILL.md（通过 `ctx.get_skills_prompt()`）
2. 已读文件（通过 `reader.accumulated_content`）

### 实现步骤

#### Step 1: 增强 SkillFileReader 的输出格式

修改 `skill_file_reader.py`，让输出更清晰：

```python
class SkillFileReader:
    def read_file(self, file_path: str, skill_name: Optional[str] = None) -> ReadResult:
        # ... 现有逻辑 ...

        # 格式化（增强版）
        block = f"""
---

### Skill File: {file_path}

**Source**: {skill_name or "Auto-detected"}
**Read at**: {self._get_timestamp()}

```
{content}
```
"""

        self._read_keys.append(file_path)
        self._accumulated += block

        return ReadResult(success=True, content=block)

    def read_default_reference(self, content: str, label: str = "Default Reference") -> ReadResult:
        # ... 现有逻辑 ...

        # 格式化（增强版）
        block = f"""
---

### {label}

**Type**: Default Reference (Lazy Loaded)
**Read at**: {self._get_timestamp()}

{content}
"""

        self._read_keys.append(key)
        self._accumulated += block

        return ReadResult(success=True, content=block)

    @property
    def accumulated_content_header(self) -> str:
        """
        已读文件的标题头（用于追加到 skills_prompt）
        """
        if not self._accumulated:
            return ""

        count = len(self._read_keys)
        return f"\n\n## Previously Read Skill Resources ({count} items)\n"

    def _get_timestamp(self) -> str:
        """获取当前时间戳"""
        from datetime import datetime
        return datetime.now().strftime("%Y-%m-%d %H:%M:%S")
```

#### Step 2: 在 handler 中组装完整 skills_prompt

修改 `excel_v2/handler.py`：

```python
async def execute(self, ctx: V2NodeContext):
    # ... 前面代码 ...

    # ===== 获取 Skills Prompt（只包含 SKILL.md）=====
    skills_prompt_base = ""
    if hasattr(ctx, 'get_skills_prompt'):
        skills_prompt_base = ctx.get_skills_prompt()

    # ===== SkillFileReader：恢复已读文件状态 =====
    skill_contents = getattr(ctx, 'skill_contents', None) or {}
    reader = SkillFileReader.from_state(ctx.node_state, skill_contents)

    # ===== 组装完整的 skills_prompt =====
    if reader.accumulated_content:
        # 追加已读文件到 skills_prompt
        skills_prompt = skills_prompt_base + reader.accumulated_content_header + reader.accumulated_content
        logger.logger.info(
            f"[ExcelNodeHandlerV2] ✓ Skills prompt assembled:\n"
            f"  - SKILL.md: {len(skills_prompt_base)} chars\n"
            f"  - Previously read: {len(reader.accumulated_content)} chars ({len(reader.read_files_list)} files)"
        )
    else:
        skills_prompt = skills_prompt_base
        if skills_prompt_base:
            logger.logger.info(
                f"[ExcelNodeHandlerV2] ✓ Skills loaded: {', '.join(ctx.skills)}\n"
                f"  (SKILL.md content will be added to prompt)"
            )

    # ===== 运行 Agent（传入完整的 skills_prompt）=====
    agent_gen = agent.run(
        user_goal=user_goal,
        node_instruction=node_instruction,
        initial_snapshot=initial_snapshot,
        max_steps=10,
        log_dir=ctx.log_folder,
        history_md=history_md,
        attached_files_content=attached_files_content,  # 不包含 reader.accumulated_content！
        additional_context=ctx.additional_context or "",
        skills_prompt=skills_prompt,  # 完整的 skills package
    )
```

**关键变化**：
- `attached_files_content` **不再包含** `reader.accumulated_content`
- `skills_prompt` **包含** SKILL.md + 已读文件

---

## 输出示例

### 第一轮（没有已读文件）

```markdown
# Available Skills

## Skill: Excel Charting

**Base Directory**: `D:\develop\Useit-New\AI_Run\SKILLS\skill-66666666`

This skill provides PowerShell scripts for creating Excel charts...

Available scripts:
- scripts/create_column_chart.ps1
- scripts/create_line_chart.ps1
- scripts/chart_examples.py (detailed examples)

---
```

### 第二轮（已读取 1 个文件）

```markdown
# Available Skills

## Skill: Excel Charting

**Base Directory**: `D:\develop\Useit-New\AI_Run\SKILLS\skill-66666666`

This skill provides PowerShell scripts for creating Excel charts...

---

## Previously Read Skill Resources (1 items)

---

### Skill File: scripts/chart_examples.py

**Source**: skill-66666666
**Read at**: 2024-01-15 10:30:22

```python
# PowerShell Excel Chart Examples
# This file contains detailed examples...

$excel = [System.Runtime.InteropServices.Marshal]::GetActiveObject("Excel.Application")
...
```

---
```

### 第三轮（已读取 2 个文件）

```markdown
# Available Skills

## Skill: Excel Charting

**Base Directory**: `D:\develop\Useit-New\AI_Run\SKILLS\skill-66666666`

...

---

## Previously Read Skill Resources (2 items)

---

### Skill File: scripts/chart_examples.py

**Source**: skill-66666666
**Read at**: 2024-01-15 10:30:22

```python
...
```

---

### Default Reference: Excel COM API Reference

**Type**: Default Reference (Lazy Loaded)
**Read at**: 2024-01-15 10:32:45

## PowerShell Excel COM Reference

### Opening Excel and Workbooks
...

---
```

---

## 优势

### 1. AI 理解清晰

- **单一 Skills Package**：AI 看到的是一个完整的、不断扩展的技能包
- **明确关联**：已读文件明确标注为 "Previously Read Skill Resources"
- **时间顺序**：时间戳帮助 AI 理解读取顺序

### 2. 实现简单

- **最小修改**：只需修改 SkillFileReader 的格式化输出 + handler 组装逻辑
- **向后兼容**：不影响 NodeContext、AgentContext 等核心接口
- **无需新概念**：继续使用 skills_prompt 参数，不引入新的数据结构

### 3. KV Cache 友好

- **Skills Package 追加式增长**：
  - 第一轮：1000 tokens (SKILL.md)
  - 第二轮：1000 + 500 tokens (+ chart_examples.py)
  - 第三轮：1000 + 500 + 300 tokens (+ API reference)
- **前缀相同**：`# Available Skills\n\n## Skill: ...` 保持不变
- **只增量 cache**：新增的已读文件部分

### 4. 符合语义

- **skills_prompt 参数的语义**：所有与 skills 相关的内容
- **attached_files_content 参数的语义**：用户附加的项目文件
- **明确分离**：AI 不会混淆 skill 文件和项目文件

---

## 实现清单

### 修改 1: skill_file_reader.py

- [ ] `read_file()` - 增强格式化输出（加时间戳、分隔线）
- [ ] `read_default_reference()` - 增强格式化输出
- [ ] 新增 `accumulated_content_header` 属性
- [ ] 新增 `_get_timestamp()` 方法

### 修改 2: excel_v2/handler.py

- [ ] `execute()` - 组装完整 skills_prompt
- [ ] `_handle_execution_callback()` - 组装完整 skills_prompt
- [ ] 日志输出优化（显示 SKILL.md 和已读文件的大小）

### 修改 3: base_v2.py（可选）

如果其他 handler 也需要这个功能，可以在 NodeContext 中增加辅助方法：

```python
def get_complete_skills_prompt(self, reader: Optional[SkillFileReader] = None) -> str:
    """
    获取完整的 skills prompt（SKILL.md + 已读文件）

    Args:
        reader: SkillFileReader 实例

    Returns:
        完整的 skills prompt
    """
    base = self.get_skills_prompt()

    if reader and reader.accumulated_content:
        return base + reader.accumulated_content_header + reader.accumulated_content

    return base
```

---

## 测试验证

### 测试场景

1. **场景 1**：首次调用，没有已读文件
   - 验证：skills_prompt 只包含 SKILL.md

2. **场景 2**：第二次调用，读取了 1 个文件
   - 验证：skills_prompt 包含 SKILL.md + "Previously Read Skill Resources (1 items)" + 文件内容

3. **场景 3**：第三次调用，读取了 2 个文件
   - 验证：skills_prompt 包含 SKILL.md + "Previously Read Skill Resources (2 items)" + 2 个文件内容

### 验证方法

在 handler 中添加调试日志：

```python
if skills_prompt:
    logger.logger.debug(f"[DEBUG] skills_prompt preview:\n{skills_prompt[:500]}...")
    logger.logger.debug(f"[DEBUG] skills_prompt total length: {len(skills_prompt)} chars")
```

检查 `excel_planner_*_request.json` 文件：

```bash
# 搜索 "Previously Read"
grep -i "previously read" excel_planner_*_request.json

# 查看 skills 部分长度变化
grep -A 50 "# Available Skills" excel_planner_*_request.json | wc -l
```

---

## 总结

**核心改进**：
- ✅ 已读文件内容追加到 `skills_prompt`（而不是 `attached_files_content`）
- ✅ 形成统一的 "Skills Package" 概念
- ✅ 格式清晰，AI 容易理解
- ✅ 实现简单，最小修改

**使用体验**：
- AI 会把已读文件当作 Skills 的一部分，而不是独立的附件
- 每次读取新文件后，Skills Package 自动扩展
- 不需要重复读取相同的文件
