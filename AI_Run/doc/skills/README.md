# AI_Run Skills 系统

为 AI_Run 的 workflow nodes 提供动态 Prompt 增强能力。

## 📚 文档导航

1. **[SKILLS_INTEGRATION_DESIGN.md](./SKILLS_INTEGRATION_DESIGN.md)** - 完整设计方案
   - 架构设计和核心原则
   - 组件详细说明
   - 实现路线图
   - 最佳实践

2. **[FLEXIBLE_SKILLS_DESIGN.md](./FLEXIBLE_SKILLS_DESIGN.md)** - 灵活性增强设计 ⭐ 重要
   - 灵活的 Skill 配置（支持自定义 folder）
   - 通用的 Skills 接口（SkillManager）
   - 在任何组件中使用 skills（不仅限于 planner）
   - 同一 node type 使用不同 skills

3. **[IMPLEMENTATION_EXAMPLE.md](./IMPLEMENTATION_EXAMPLE.md)** - 实现示例
   - 完整代码实现
   - 测试用例
   - 端到端示例

4. **[ARCHITECTURE_DIAGRAMS.md](./ARCHITECTURE_DIAGRAMS.md)** - 架构图
   - 可视化架构设计
   - 数据流图
   - 各种场景图解

5. **本文档** - 快速开始指南

---

## 🚀 快速开始

### 什么是 Skill？

**Skill 不是 Function Calling，而是动态 Prompt 加载机制**：

```
┌─────────────────────────┐
│  Skill = 知识包          │
│                         │
│  ├── SKILL.md          │  ← 核心指令和示例
│  ├── references/       │  ← 详细文档
│  ├── scripts/          │  ← 可执行脚本
│  └── assets/           │  ← 模板配置
└─────────────────────────┘
         ↓ 加载到
┌─────────────────────────┐
│  Node 的 Prompt         │
└─────────────────────────┘
```

### 核心特性 ⭐

1. **灵活的配置** - 支持简单和高级配置模式
2. **自定义路径** - 可以指定 skill folder 的完整路径
3. **通用接口** - 通过 SkillManager 在任何组件中使用
4. **向后兼容** - 完全兼容 openskills 生态

### 5 分钟上手

#### 1. 安装一个 Skill（使用 openskills）

```bash
# 全局安装 PDF 处理 skill
npx openskills install anthropics/skills/pdf

# 或项目级别安装
npx openskills install anthropics/skills/pdf --project
```

Skills 会被安装到：
- 全局：`~/.claude/skills/pdf/`
- 项目：`.claude/skills/pdf/`

#### 2. 在 Workflow 中使用

编辑你的 workflow JSON（如 `workflow.json`）：

```json
{
  "nodes": [
    {
      "id": "node_1",
      "type": "computer-use-gui",
      "data": {
        "title": "Process PDF",
        "instruction": "Extract tables from report.pdf and save to Excel",
        "skills": ["pdf", "xlsx"]  👈 配置 skills
      }
    }
  ]
}
```

#### 3. 执行 Workflow

Skills 会自动加载并注入到 node 的 prompt 中：

```python
from useit_ai_run.loop.useit_step import useit_step_from_params

async for event in useit_step_from_params(
    flow_processor=fp,
    query="Extract tables from PDF",
    # ... 其他参数 ...
):
    # 处理事件
    pass
```

就是这么简单！✨

---

## 📖 核心概念

### Skill 目录结构

```
my-skill/
├── SKILL.md              # 主文件（必需）
├── .openskills.json      # 元数据
├── references/           # 详细文档
│   └── advanced.md
├── scripts/              # 脚本
│   └── helper.py
└── assets/               # 模板
    └── config.yaml
```

### SKILL.md 格式

```markdown
---
name: my-skill
description: When to use this skill (shown in listings)
context: python  # 可选
---

# My Skill

## Purpose
What this skill does.

## When to Use
- Scenario 1
- Scenario 2

## Quick Start

\```python
# Example code
\```

## Resources
- `references/advanced.md` - Detailed guide
- `scripts/helper.py` - Helper script
```

### Skill 搜索优先级

Skills 按以下顺序搜索（优先级从高到低）：

1. `.agent/skills/` (项目级别，通用)
2. `~/.agent/skills/` (全局，通用)
3. `.claude/skills/` (项目级别，Claude 专用)
4. `~/.claude/skills/` (全局，Claude 专用)

---

## 🎯 使用场景

### 场景 1：PDF 处理

```json
{
  "data": {
    "instruction": "Extract tables from invoice.pdf",
    "skills": ["pdf"]
  }
}
```

生成的 prompt 会包含：
- PDF 库的使用示例（pypdf, pdfplumber）
- 表格提取方法
- 常见问题解决方案

### 场景 2：Office 文件操作

```json
{
  "data": {
    "instruction": "Create a report: PDF → Excel → PowerPoint",
    "skills": ["pdf", "xlsx", "pptx"]
  }
}
```

### 场景 3：自定义项目工具

创建项目特定的 skill：

```bash
mkdir -p .claude/skills/my-custom-tool
cd .claude/skills/my-custom-tool
```

编写 `SKILL.md`：

```markdown
---
name: my-custom-tool
description: Project-specific data transformation
---

# My Custom Tool

\```python
from my_lib import transform
result = transform(data)
\```
```

在 workflow 中使用：

```json
{
  "data": {
    "skills": ["my-custom-tool"]
  }
}
```

---

## 🔧 高级用法

### 灵活的 Skill 配置

支持多种配置方式，同一 node type 可使用不同 skills：

```json
{
  "nodes": [
    {
      "id": "node_1",
      "type": "computer-use-gui",
      "data": {
        "skills": [
          "pdf",  // 简单模式
          {
            "name": "custom-tool",
            "folder": "./my-skills/custom-tool"  // 指定 folder
          },
          {
            "name": "xlsx",
            "enabled": true  // 显式启用
          }
        ]
      }
    }
  ]
}
```

**详见**：[FLEXIBLE_SKILLS_DESIGN.md](./FLEXIBLE_SKILLS_DESIGN.md)

### 使用 SkillManager（通用接口）

SkillManager 提供统一的 skills 访问接口，可在任何组件中使用：

```python
# 在任何组件中使用
def my_component(ctx: NodeContext):
    # 获取 skill manager
    manager = ctx.skill_manager

    # 检查 skill
    if manager.has_skill("pdf"):
        # 获取 prompt 内容
        prompt = manager.get_prompt_context()

        # 读取资源文件
        script = manager.read_skill_resource("pdf", "scripts/merge.py")

        # 获取代码示例
        examples = manager.get_code_examples("pdf")

        # 搜索内容
        results = manager.search_skill_content("table extraction")
```

**组件示例**：

```python
# 在 Planner 中使用
async def plan_streaming(ctx: NodeContext, ...):
    skills_context = ctx.skill_manager.get_prompt_context()
    # 注入到 prompt

# 在 Actor 中使用
async def execute_action(ctx: NodeContext, ...):
    script = ctx.skill_manager.read_skill_resource("pdf", "scripts/helper.py")
    # 使用脚本

# 在 Intent Refiner 中使用
async def refine_intent(ctx: NodeContext, ...):
    results = ctx.skill_manager.search_skill_content("table")
    # 使用搜索结果
```

### 在代码中动态加载 Skill

```python
from useit_ai_run.skills.skill_loader import SkillLoader

# 加载 skill
skill = SkillLoader.load_skill("pdf")

if skill:
    # 读取主内容
    print(skill.content)

    # 读取资源文件
    advanced_guide = skill.read_resource("references/advanced.md")

    # 获取资源路径
    script_path = skill.get_resource_path("scripts/merge.py")

    # 列出所有资源
    resources = skill.list_resources()
```

### 在 Handler 中访问 Skills

```python
async def execute(self, ctx: NodeContext):
    # 获取所有 skills 的 prompt 内容
    skills_context = ctx.get_skills_context()

    # 获取特定 skill
    pdf_skill = ctx.get_skill("pdf")

    if pdf_skill:
        # 读取 skill 资源
        example = pdf_skill.read_resource("examples/extract.py")
```

### Skill 缓存

```python
from useit_ai_run.skills.skill_loader import SkillCache

cache = SkillCache()

# 获取 skill（带缓存）
skill = cache.get_skill("pdf")

# 清空缓存
cache.clear()

# 使某个 skill 失效
cache.invalidate("pdf")
```

---

## 🛠️ 开发指南

### 创建自定义 Skill

1. **创建目录**：
   ```bash
   mkdir -p .claude/skills/my-skill
   cd .claude/skills/my-skill
   ```

2. **编写 SKILL.md**：
   ```markdown
   ---
   name: my-skill
   description: Brief description for when to use
   ---

   # My Skill

   ## Purpose
   ...

   ## Usage
   ...
   ```

3. **添加资源**（可选）：
   ```bash
   mkdir references scripts assets
   echo "# Advanced Guide" > references/advanced.md
   echo "#!/usr/bin/env python3" > scripts/helper.py
   ```

4. **测试**：
   ```python
   from useit_ai_run.skills.skill_loader import SkillLoader
   skill = SkillLoader.load_skill("my-skill")
   print(skill.content if skill else "Not found")
   ```

### Skill 最佳实践

1. **描述清晰**：在 `description` 中说明何时使用
2. **代码优先**：提供可直接运行的示例
3. **渐进披露**：SKILL.md 简洁，详细内容放 references/
4. **自包含**：包含所有必需的信息
5. **命名规范**：使用 kebab-case（如 `pdf-advanced`）

---

## 📊 与 openskills 的兼容性

AI_Run Skills 完全兼容 openskills 生态：

| 特性 | openskills | AI_Run Skills |
|------|-----------|---------------|
| 目录结构 | ✅ | ✅ 完全相同 |
| SKILL.md 格式 | ✅ | ✅ 完全兼容 |
| 搜索路径 | ✅ | ✅ 完全相同 |
| CLI 工具 | `npx openskills` | 未来支持 |

**可以互用**：
- 用 openskills 安装的 skills 可以在 AI_Run 中使用
- 在 AI_Run 项目中创建的 skills 可以被 Claude Code 识别

---

## 🐛 故障排除

### Skill 未找到

```python
# 检查搜索路径
from useit_ai_run.skills.skill_loader import SkillLoader
print(SkillLoader.get_search_dirs())

# 手动查找
skill_dir = SkillLoader.find_skill("pdf")
print(skill_dir)
```

### 查看日志

```python
import logging
logging.basicConfig(level=logging.DEBUG)

# 日志会显示 skill 加载过程
```

### 列出所有可用 Skills

```python
from useit_ai_run.skills.skill_loader import SkillLoader

skills = SkillLoader.list_all_skills()
for skill in skills:
    print(f"{skill['name']} ({skill['location']}): {skill['description']}")
```

---

## 🎓 学习资源

### 官方 Skills 市场

浏览和安装官方 skills：
- [Anthropic Skills Marketplace](https://github.com/anthropics/skills)

常用 skills：
- `pdf` - PDF 文件处理
- `xlsx` - Excel 文件操作
- `pptx` - PowerPoint 创建
- `docx` - Word 文档处理
- `web-artifacts-builder` - Web 应用构建

### 示例 Workflows

查看 `examples/` 目录中的示例 workflows。

---

## 📝 下一步

1. **安装常用 skills**：
   ```bash
   npx openskills install anthropics/skills/pdf
   npx openskills install anthropics/skills/xlsx
   ```

2. **阅读设计文档**：[SKILLS_INTEGRATION_DESIGN.md](./SKILLS_INTEGRATION_DESIGN.md)

3. **查看实现示例**：[IMPLEMENTATION_EXAMPLE.md](./IMPLEMENTATION_EXAMPLE.md)

4. **开始实现**：按照 Phase 1 的任务清单开始实现

---

## 💡 常见问题

**Q: Skill 会增加多少 token？**
A: 典型 skill 约 2000-5000 tokens。只在需要时加载以控制成本。

**Q: 可以在一个 node 上使用多个 skills 吗？**
A: 可以！`"skills": ["pdf", "xlsx", "pptx"]`

**Q: Skill 可以包含可执行代码吗？**
A: 可以！放在 `scripts/` 目录，LLM 可以读取并使用。

**Q: 如何更新 skills？**
A: 使用 `npx openskills update <skill-name>` 或手动更新文件。

**Q: Project 还是 Global skills？**
A: 通用 skills 用 global，项目特定用 project。

---

## 🤝 贡献

欢迎贡献！

- 报告 Bug：[GitHub Issues](https://github.com/your-repo/issues)
- 提交 PR：[GitHub Pull Requests](https://github.com/your-repo/pulls)
- 分享 Skills：创建自己的 skill 并分享

---

## 📄 许可证

与 AI_Run 项目保持一致。

---

**Happy Coding with Skills! 🎉**
