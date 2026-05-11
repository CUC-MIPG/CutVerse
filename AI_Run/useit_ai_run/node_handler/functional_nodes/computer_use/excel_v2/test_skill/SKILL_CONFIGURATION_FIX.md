# Skills 配置修复指南

## 问题诊断

### 实际目录结构
```
D:\develop\Useit-New\AI_Run\SKILLS\
└── skill-66666666\          ← skill 名称（带 skill- 前缀）
    ├── SKILL.md
    └── scripts\
        ├── chart_examples.py
        ├── create_column_chart.ps1
        └── ...
```

### 修改后的搜索逻辑

**SkillLoader.get_search_dirs()** 现在支持：
1. ✅ **直接搜索** `skill_folder/skill-{id}/` （新增）
2. `skill_folder/.agent/skills/{id}/`
3. `skill_folder/.claude/skills/{id}/`
4. 其他标准路径...

---

## 正确配置方法

### 配置 1: Node Data（workflow 中）

```json
{
  "nodes": [
    {
      "id": "excel_test",
      "type": "computer-use-excel",
      "data": {
        "instruction": "测试 skills 功能",
        "skills": ["skill-66666666"],  // ← 注意：使用完整名称（带 skill- 前缀）
        "skill_folder": "D:/develop/Useit-New/AI_Run/SKILLS"  // ← 指向 SKILLS 目录
      }
    }
  ]
}
```

### 配置 2: 验证加载

**测试脚本**:

```python
from useit_ai_run.skills.skill_loader import SkillLoader

# 测试加载
skill = SkillLoader.load_skill(
    skill_name="skill-66666666",  # ← 完整名称
    skill_folder="D:/develop/Useit-New/AI_Run/SKILLS"
)

if skill:
    print(f"✓ Skill loaded: {skill.metadata.name}")
    print(f"  Base dir: {skill.base_dir}")
    print(f"  Content length: {len(skill.content)}")
else:
    print("✗ Skill not found")
```

**预期输出**:
```
✓ Skill loaded: Excel Charting
  Base dir: D:\develop\Useit-New\AI_Run\SKILLS\skill-66666666
  Content length: 2898
```

---

## 搜索路径优先级

当配置 `skill_folder="D:/develop/Useit-New/AI_Run/SKILLS"`，`skill_name="skill-66666666"` 时：

**搜索顺序**（按优先级）：
1. ✅ `D:/develop/Useit-New/AI_Run/SKILLS/skill-66666666/SKILL.md` （直接匹配，**新增**）
2. `D:/develop/Useit-New/AI_Run/SKILLS/.agent/skills/skill-66666666/SKILL.md`
3. `D:/develop/Useit-New/AI_Run/SKILLS/.claude/skills/skill-66666666/SKILL.md`
4. 其他路径...

第 1 条会直接匹配成功！

---

## 常见问题排查

### 问题 1: Skill 没有加载

**检查清单**:
- [ ] `skill_folder` 是否配置？
- [ ] `skills` 数组是否包含正确的名称（`skill-66666666` 而非 `66666666`）？
- [ ] `SKILL.md` 文件是否存在？

**快速验证**:
```bash
# 检查文件存在
ls "D:/develop/Useit-New/AI_Run/SKILLS/skill-66666666/SKILL.md"

# 检查内容
head "D:/develop/Useit-New/AI_Run/SKILLS/skill-66666666/SKILL.md"
```

### 问题 2: Prompt 中没有 skill 内容

**原因分析**:
1. Node 类型不是 `computer-use-excel`（使用了旧版 `computer-use`）
2. Skills 配置错误（名称或路径不对）
3. SkillLoader 没有找到 skill

**解决步骤**:

**Step 1**: 确认 node type
```json
{
  "type": "computer-use-excel",  // ← 必须是这个
  "data": {...}
}
```

**Step 2**: 检查日志
查找日志中是否有：
```
[ExcelNodeHandlerV2] ✓ Skills loaded: skill-66666666
  (SKILL.md content will be added to prompt)
```

如果没有这条日志，说明 skills 没有正确加载。

**Step 3**: 测试加载
运行上面的测试脚本验证 SkillLoader 是否能找到 skill。

### 问题 3: 找到了但是 prompt 中还是没有

**检查 prompt 生成**:

在 `excel_planner_{node_id}_prompt.md` 中搜索：
```
grep -i "excel charting" excel_planner_*_prompt.md
grep -i "skill" excel_planner_*_prompt.md
grep -i "create_column_chart" excel_planner_*_prompt.md
```

如果找不到，检查 `handler.py` 中的 skills_prompt 传递：
```python
# 应该有这段代码
skills_prompt = ctx.get_skills_prompt()
...
agent.run(..., skills_prompt=skills_prompt)
```

---

## 完整测试流程

### 1. 验证目录结构

```bash
cd "D:/develop/Useit-New/AI_Run/SKILLS"
ls -la skill-66666666/
# 应该看到 SKILL.md 和 scripts/
```

### 2. 测试 SkillLoader

创建 `test_skill_load.py`:

```python
import sys
from pathlib import Path

# 添加 AI_Run 到 path
ai_run = Path(__file__).parent.parent.parent.parent.parent
sys.path.insert(0, str(ai_run))

from useit_ai_run.skills.skill_loader import SkillLoader

print("Testing SkillLoader...")
print(f"Skill folder: D:/develop/Useit-New/AI_Run/SKILLS")
print(f"Skill name: skill-66666666")
print()

skill = SkillLoader.load_skill(
    skill_name="skill-66666666",
    skill_folder="D:/develop/Useit-New/AI_Run/SKILLS"
)

if skill:
    print("[PASS] Skill loaded successfully!")
    print(f"  Name: {skill.metadata.name}")
    print(f"  Description: {skill.metadata.description}")
    print(f"  Base dir: {skill.base_dir}")
    print(f"  Content preview: {skill.content[:200]}...")
else:
    print("[FAIL] Skill not found!")

    # 调试信息
    search_dirs = SkillLoader.get_search_dirs(
        skill_folder="D:/develop/Useit-New/AI_Run/SKILLS"
    )
    print("\nSearch directories:")
    for d in search_dirs:
        exists = "✓" if d.exists() else "✗"
        print(f"  {exists} {d}")
```

运行：
```bash
python test_skill_load.py
```

### 3. 测试完整流程

使用正确的配置创建 workflow：

```json
{
  "workflow_id": "test-skills-v2",
  "nodes": [
    {
      "id": "test_excel",
      "type": "computer-use-excel",
      "data": {
        "instruction": "使用 create_column_chart.ps1 脚本创建柱状图",
        "skills": ["skill-66666666"],
        "skill_folder": "D:/develop/Useit-New/AI_Run/SKILLS"
      }
    }
  ]
}
```

---

## 修改总结

### 修改内容
**文件**: `useit_ai_run/skills/skill_loader.py`

**修改**: 在 `get_search_dirs()` 中添加直接搜索 `skill_folder/` 的支持

**代码**:
```python
if skill_folder:
    custom = Path(skill_folder)
    search_dirs.extend([
        custom,                          # ← 新增：直接搜索
        custom / ".agent" / "skills",
        custom / ".claude" / "skills",
    ])
```

### 影响范围
- ✅ 现在支持 `SKILLS/skill-{id}/SKILL.md` 格式
- ✅ 向后兼容原有格式（`.agent/skills/` 等）
- ✅ 最小修改（仅添加 1 行）

---

## 下一步

1. **运行测试脚本** 验证 SkillLoader 能找到 skill
2. **检查日志** 确认 skills_prompt 被正确生成
3. **查看 prompt 文件** 确认 SKILL.md 内容在 prompt 中
4. **测试完整流程** 使用正确的 workflow 配置
