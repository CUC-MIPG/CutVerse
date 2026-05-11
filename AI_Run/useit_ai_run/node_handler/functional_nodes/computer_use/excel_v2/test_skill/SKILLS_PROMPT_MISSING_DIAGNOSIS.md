# Skills Prompt Missing - 问题诊断

## 问题描述

用户报告：在 prompt 文件（`excel_planner_*_request.json`）中没有发现 skill 的内容（SKILL.md + 已读文件）。

## 根本原因

**Skill 名称配置错误！**

### 配置现状

在 `test_excel_skills_workflow.json` 中：

```json
{
  "data": {
    "skills": ["66666666"],  // ← 错误：缺少 "skill-" 前缀
    "skill_folder": "D:/develop/Useit-New/AI_Run/SKILLS"
  }
}
```

### 实际目录结构

```
D:\develop\Useit-New\AI_Run\SKILLS\
└── skill-66666666\          ← 注意：目录名是 "skill-66666666"（带前缀）
    ├── SKILL.md
    └── scripts\
        ├── create_column_chart.ps1
        └── ...
```

### SkillLoader 搜索过程

当配置 `"skills": ["66666666"]` 时，SkillLoader 会搜索：

1. `D:/develop/Useit-New/AI_Run/SKILLS/66666666/SKILL.md` ← **不存在！**
2. `D:/develop/Useit-New/AI_Run/SKILLS/.agent/skills/66666666/SKILL.md` ← 不存在
3. `D:/develop/Useit-New/AI_Run/SKILLS/.claude/skills/66666666/SKILL.md` ← 不存在

结果：找不到 skill → `skill_contents` 为空 → `get_skills_prompt()` 返回空字符串 → prompt 中没有 skill 内容。

---

## 解决方案

### 修改 1: 更正 workflow 配置

修改 `test_excel_skills_workflow.json`:

```json
{
  "workflow_id": "test-excel-skills-v2",
  "name": "Test Excel Skills (V2)",
  "description": "测试 Excel V2 Handler 的 Skills 功能",
  "nodes": [
    {
      "id": "excel_test_node",
      "type": "computer-use-excel",
      "data": {
        "instruction": "执行 Excel Skills 测试",
        "description": "测试 execute_code, read_file, execute_script 功能",
        "skills": ["skill-66666666"],  // ← 修正：添加 "skill-" 前缀
        "skill_folder": "D:/develop/Useit-New/AI_Run/SKILLS"
      }
    }
  ],
  "edges": []
}
```

**关键变更**：`"skills": ["66666666"]` → `"skills": ["skill-66666666"]`

### 验证 1: 检查日志

修改后运行 workflow，查看日志应该出现：

```
[step] Loading skill: skill-66666666
[step] ✓ Skill loaded: skill-66666666
  Base directory: D:\develop\Useit-New\AI_Run\SKILLS\skill-66666666
  (SKILL.md only. Other files available for AI to read.)

[ExcelNodeHandlerV2] ✓ Skills loaded: skill-66666666
  (SKILL.md content will be added to prompt)
  (Other skill files available for AI to read via read_file tool)
```

如果出现 `✗ Skill not found: skill-66666666`，说明还有其他问题（见下方排查步骤）。

### 验证 2: 检查 prompt 文件

在 `excel_planner_*_request.json` 中搜索：

```bash
# 搜索 skill 关键词
grep -i "available skills" excel_planner_*_request.json
grep -i "excel charting" excel_planner_*_request.json
grep -i "skill-66666666" excel_planner_*_request.json
```

应该找到类似的内容：

```json
{
  "messages": [
    {
      "role": "user",
      "content": "...\n\n# Available Skills\n\nThe following skills are available...\n\n## Skill: Excel Charting\n\n**Base Directory**: `D:\\develop\\Useit-New\\AI_Run\\SKILLS\\skill-66666666`\n\n..."
    }
  ]
}
```

---

## 完整的数据流检查

如果修改后仍然没有 skill 内容，请按以下步骤排查：

### Step 1: 检查 FlowProcessor 日志

在 `useit_ai_run_logs/` 中搜索：

```bash
grep "Loading skill" useit_ai_run_logs/*.log
grep "Skill loaded" useit_ai_run_logs/*.log
grep "Skill not found" useit_ai_run_logs/*.log
```

**预期输出**：
```
[step] Loading skill: skill-66666666
[step] ✓ Skill loaded: skill-66666666
  Base directory: D:\develop\Useit-New\AI_Run\SKILLS\skill-66666666
```

**如果出现 "Skill not found"**：
- 检查 skill_folder 路径是否正确
- 检查 SKILL.md 文件是否存在
- 运行 test_skill_loading.py 验证 SkillLoader

### Step 2: 检查 skill_contents 传递

在 `flow_processor.py` line 309 添加调试日志：

```python
ctx = NodeContext(
    ...
    skills=skill_names,
    skill_contents=skill_contents,
)

# 添加调试日志
if skill_contents:
    self.logger.logger.info(f"[step] skill_contents keys: {list(skill_contents.keys())}")
else:
    self.logger.logger.warning(f"[step] skill_contents is None or empty!")
```

**预期输出**：
```
[step] skill_contents keys: ['skill-66666666']
```

### Step 3: 检查 get_skills_prompt() 输出

在 `handler.py` line 153 添加调试日志：

```python
skills_prompt = ctx.get_skills_prompt()

# 添加调试日志
if skills_prompt:
    self.logger.logger.info(f"[ExcelNodeHandlerV2] skills_prompt length: {len(skills_prompt)} chars")
    self.logger.logger.info(f"[ExcelNodeHandlerV2] skills_prompt preview: {skills_prompt[:200]}")
else:
    self.logger.logger.warning(f"[ExcelNodeHandlerV2] skills_prompt is empty!")
```

**预期输出**：
```
[ExcelNodeHandlerV2] skills_prompt length: 2898 chars
[ExcelNodeHandlerV2] skills_prompt preview: # Available Skills

The following skills are available. Each skill provides guidance and references to additional resources.
If you need to access...
```

### Step 4: 检查 Agent 接收

在 `agent.run()` 或 `AgentContext` 中检查 `skills_prompt` 是否正确传递到最终 prompt。

查看 `excel_planner_*_request.json` 的完整内容，确认 skills 部分在 user message 的最后。

---

## 快速测试脚本

创建 `test_skill_detection.py` 用于快速验证：

```python
"""
快速验证 skill 是否能被正确加载和传递
"""

import sys
from pathlib import Path

# 添加 AI_Run 到 path
ai_run = Path(__file__).parent.parent.parent.parent.parent
sys.path.insert(0, str(ai_run))

from useit_ai_run.skills.skill_loader import SkillLoader

# 配置
SKILL_FOLDER = "D:/develop/Useit-New/AI_Run/SKILLS"
SKILL_NAME = "skill-66666666"  # ← 注意：带 "skill-" 前缀

print("=" * 60)
print("Skill Detection Test")
print("=" * 60)
print()

print(f"Config:")
print(f"  skill_folder: {SKILL_FOLDER}")
print(f"  skill_name: {SKILL_NAME}")
print()

# Test: Load skill
print("Test: Load skill")
print("-" * 60)
skill = SkillLoader.load_skill(
    skill_name=SKILL_NAME,
    skill_folder=SKILL_FOLDER
)

if skill:
    print(f"[PASS] Skill loaded successfully!")
    print(f"  Name: {skill.metadata.name}")
    print(f"  Description: {skill.metadata.description}")
    print(f"  Base dir: {skill.base_dir}")
    print(f"  Content length: {len(skill.content)} chars")
    print()

    # Simulate get_skills_prompt()
    print("Simulating NodeContext.get_skills_prompt():")
    print("-" * 60)

    skill_contents = {SKILL_NAME: skill}
    sections = []

    for skill_name, skill_obj in skill_contents.items():
        sections.append(f"## Skill: {skill_obj.metadata.name}\n")
        sections.append(f"**Base Directory**: `{skill_obj.base_dir}`\n")
        if skill_obj.metadata.context:
            sections.append(f"**Context**: {skill_obj.metadata.context}\n")
        sections.append(f"\n{skill_obj.content}\n")
        sections.append("\n---\n")

    if sections:
        header = "# Available Skills\n\n"
        header += "The following skills are available. Each skill provides guidance and references to additional resources.\n"
        header += "If you need to access scripts or detailed documentation mentioned in the skills, use the read_file tool.\n\n"

        skills_prompt = header + "\n".join(sections)

        print(f"[PASS] skills_prompt generated!")
        print(f"  Length: {len(skills_prompt)} chars")
        print(f"  Preview (first 300 chars):")
        print(f"    {skills_prompt[:300]}")
        print()
    else:
        print(f"[FAIL] No sections generated!")
else:
    print(f"[FAIL] Skill not found!")
    print()

    # Debug: Show search paths
    search_dirs = SkillLoader.get_search_dirs(skill_folder=SKILL_FOLDER)
    print("Debug: Search directories:")
    for i, d in enumerate(search_dirs, 1):
        exists = "[Y]" if d.exists() else "[N]"
        print(f"  {i}. {exists} {d}")

print("=" * 60)
```

运行：

```bash
cd "D:/develop/Useit-New/AI_Run"
python useit_ai_run/node_handler/functional_nodes/computer_use/excel_v2/test_skill/test_skill_detection.py
```

---

## 总结

**根本原因**：Skill 名称配置错误（`"66666666"` 应为 `"skill-66666666"`）

**解决方案**：修改 workflow 配置文件，将 `"skills": ["66666666"]` 改为 `"skills": ["skill-66666666"]`

**验证方法**：
1. 检查日志中是否有 "✓ Skill loaded"
2. 检查 prompt 文件中是否有 "# Available Skills"
3. 运行 test_skill_detection.py 快速验证

如果修改后仍有问题，请按照上述 Step 1-4 逐步排查数据流。
