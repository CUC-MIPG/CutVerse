# Skills 集成实现示例

本文档提供具体的代码实现示例，帮助快速实现 Skills 集成。

## 核心理念 ⚠️ 重要

**Skill 不是自动运行的程序，而是给 AI 看的"说明书"**：

1. **只自动加载 SKILL.md** - 作为"目录"和"索引"，告诉 AI 有哪些资源
2. **按需读取其他文件** - AI 通过 tools（read file）按需获取
3. **KV Cache 友好** - 新读取的内容追加在最后，不破坏已有的 cache

```
┌─────────────────────────────────────┐
│  初始 Prompt = Base + SKILL.md     │  ← 只包含 SKILL.md
└─────────────────────────────────────┘
            ↓
    AI 看到："See scripts/helper.py"
            ↓
┌─────────────────────────────────────┐
│  AI 使用 read_file tool             │  ← AI 主动读取
│  读取 scripts/helper.py             │
└─────────────────────────────────────┘
            ↓
┌─────────────────────────────────────┐
│  追加：helper.py 的内容             │  ← 追加在最后
│  （保持 KV cache 有效）             │
└─────────────────────────────────────┘
```

---

## 目录

1. [SkillLoader 实现](#1-skillloader-实现)
2. [NodeContext 集成](#2-nodecontext-集成)
3. [useit_step 集成](#3-useit_step-集成)
4. [Handler 使用](#4-handler-使用)
5. [端到端测试](#5-端到端测试)

---

## 1. SkillLoader 实现

### 文件：`useit_ai_run/skills/__init__.py`

```python
"""
Skills 模块

Skill 是给 AI 看的"说明书"：
- 只自动加载 SKILL.md（目录/索引）
- 其他文件由 AI 按需通过 tools 读取
"""

from .skill_loader import SkillLoader, SkillContent, SkillMetadata

__all__ = ['SkillLoader', 'SkillContent', 'SkillMetadata']
```

### 文件：`useit_ai_run/skills/skill_loader.py`

```python
"""
Skill Loader - 负责 skill 的发现和加载

核心原则：
1. 只加载 SKILL.md - 其他文件按需读取
2. 提供 base_dir - 让 AI 知道去哪里找文件
3. 不预加载资源 - 避免浪费 tokens
"""

from dataclasses import dataclass
from typing import List, Optional, Dict, Any
from pathlib import Path
import os
import logging

logger = logging.getLogger(__name__)


@dataclass
class SkillMetadata:
    """Skill 元数据（从 YAML frontmatter 解析）"""
    name: str
    description: str
    context: Optional[str] = None  # python, javascript, etc
    license: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            'name': self.name,
            'description': self.description,
            'context': self.context,
            'license': self.license,
        }


@dataclass
class SkillContent:
    """
    加载后的 Skill 内容

    ⚠️ 重要：只包含 SKILL.md 的内容！

    其他文件（scripts, references 等）不会预加载，
    而是让 AI 通过 read file tool 按需读取。
    """
    metadata: SkillMetadata
    content: str  # SKILL.md 的 markdown 内容（不含 frontmatter）
    base_dir: Path  # skill 根目录 - AI 可以据此找到其他文件

    def get_resource_path(self, relative_path: str) -> str:
        """
        获取资源的绝对路径（字符串格式）

        这个路径会被提供给 AI，AI 可以用 read_file tool 读取。

        Args:
            relative_path: 相对路径，如 "scripts/helper.py"

        Returns:
            绝对路径字符串
        """
        return str(self.base_dir / relative_path)

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典（用于序列化）"""
        return {
            'metadata': self.metadata.to_dict(),
            'content': self.content,
            'base_dir': str(self.base_dir),
        }


class SkillLoader:
    """
    Skill 加载器

    只加载 SKILL.md，不预加载其他资源。
    """

    @staticmethod
    def get_search_dirs(project_root: Optional[str] = None) -> List[Path]:
        """获取 skill 搜索目录（优先级顺序）"""
        if project_root is None:
            project_root = os.getcwd()

        home = Path.home()
        project = Path(project_root)

        return [
            project / ".agent" / "skills",      # 1. 项目通用
            home / ".agent" / "skills",          # 2. 全局通用
            project / ".claude" / "skills",     # 3. 项目 Claude
            home / ".claude" / "skills",         # 4. 全局 Claude
        ]

    @staticmethod
    def find_skill(skill_name: str, project_root: Optional[str] = None) -> Optional[Path]:
        """查找 skill 目录"""
        search_dirs = SkillLoader.get_search_dirs(project_root)

        for base_dir in search_dirs:
            if not base_dir.exists():
                continue

            skill_dir = base_dir / skill_name
            skill_md = skill_dir / "SKILL.md"

            if skill_md.exists() and skill_md.is_file():
                logger.debug(f"Found skill '{skill_name}' at: {skill_dir}")
                return skill_dir

        logger.debug(f"Skill '{skill_name}' not found in search paths")
        return None

    @staticmethod
    def load_skill(skill_name: str, project_root: Optional[str] = None) -> Optional[SkillContent]:
        """
        加载 skill

        ⚠️ 只加载 SKILL.md，不加载其他文件！

        Args:
            skill_name: skill 名称
            project_root: 项目根目录

        Returns:
            SkillContent 对象（只包含 SKILL.md 内容）
        """
        skill_dir = SkillLoader.find_skill(skill_name, project_root)
        if not skill_dir:
            return None

        try:
            # 只读取 SKILL.md
            skill_md_path = skill_dir / "SKILL.md"
            content = skill_md_path.read_text(encoding='utf-8')

            # 解析 YAML frontmatter
            metadata, markdown_content = SkillLoader._parse_frontmatter(content, skill_name)

            logger.info(
                f"Loaded skill: {skill_name} from {skill_dir}\n"
                f"  (Only SKILL.md is loaded. Other files will be read by AI via tools.)"
            )

            return SkillContent(
                metadata=metadata,
                content=markdown_content,
                base_dir=skill_dir,
            )

        except Exception as e:
            logger.error(f"Failed to load skill '{skill_name}': {e}")
            return None

    @staticmethod
    def _parse_frontmatter(content: str, skill_name: str) -> tuple[SkillMetadata, str]:
        """解析 YAML frontmatter"""
        import yaml

        if not content.startswith('---'):
            logger.warning(f"Skill '{skill_name}' has no YAML frontmatter")
            return SkillMetadata(name=skill_name, description=""), content

        parts = content.split('---', 2)
        if len(parts) < 3:
            logger.warning(f"Skill '{skill_name}' has malformed frontmatter")
            return SkillMetadata(name=skill_name, description=""), content

        yaml_text = parts[1].strip()
        markdown_content = parts[2].strip()

        try:
            metadata_dict = yaml.safe_load(yaml_text) or {}
        except yaml.YAMLError as e:
            logger.error(f"Failed to parse YAML for '{skill_name}': {e}")
            metadata_dict = {}

        metadata = SkillMetadata(
            name=metadata_dict.get('name', skill_name),
            description=metadata_dict.get('description', ''),
            context=metadata_dict.get('context'),
            license=metadata_dict.get('license'),
        )

        return metadata, markdown_content

    @staticmethod
    def list_all_skills(project_root: Optional[str] = None) -> List[Dict[str, Any]]:
        """列出所有可用的 skills"""
        search_dirs = SkillLoader.get_search_dirs(project_root)
        skills = []
        seen_names = set()

        for base_dir in search_dirs:
            if not base_dir.exists():
                continue

            if project_root and str(base_dir).startswith(str(Path(project_root))):
                location = "project"
            else:
                location = "global"

            for skill_dir in base_dir.iterdir():
                if not skill_dir.is_dir():
                    continue

                skill_md = skill_dir / "SKILL.md"
                if not skill_md.exists():
                    continue

                skill_name = skill_dir.name
                if skill_name in seen_names:
                    continue

                seen_names.add(skill_name)

                try:
                    content = skill_md.read_text(encoding='utf-8')
                    metadata, _ = SkillLoader._parse_frontmatter(content, skill_name)

                    skills.append({
                        'name': skill_name,
                        'description': metadata.description,
                        'location': location,
                        'path': str(skill_dir),
                    })
                except Exception as e:
                    logger.warning(f"Failed to read skill '{skill_name}': {e}")

        return skills


class SkillCache:
    """
    全局 skill 缓存（单例）

    缓存已加载的 SKILL.md 内容。
    """
    _instance = None
    _cache: Dict[str, Optional[SkillContent]] = {}

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def get_skill(self, skill_name: str, project_root: Optional[str] = None) -> Optional[SkillContent]:
        """获取 skill（带缓存）"""
        cache_key = f"{project_root or os.getcwd()}:{skill_name}"

        if cache_key not in self._cache:
            skill = SkillLoader.load_skill(skill_name, project_root)
            self._cache[cache_key] = skill

        return self._cache.get(cache_key)

    def clear(self):
        """清空缓存"""
        self._cache.clear()

    def invalidate(self, skill_name: str, project_root: Optional[str] = None):
        """使某个 skill 的缓存失效"""
        cache_key = f"{project_root or os.getcwd()}:{skill_name}"
        self._cache.pop(cache_key, None)
```

---

## 2. NodeContext 集成

### 文件：`useit_ai_run/node_handler/base_v2.py`（修改）

在 `NodeContext` dataclass 中添加：

```python
from typing import Dict, Any, Optional, List
from dataclasses import dataclass, field

if TYPE_CHECKING:
    from useit_ai_run.skills.skill_loader import SkillContent


@dataclass
class NodeContext:
    # ... 现有字段 ...

    # ===== Skills 支持 =====
    skills: List[str] = field(default_factory=list)
    """配置的 skill 名称列表"""

    skill_contents: Optional[Dict[str, 'SkillContent']] = None
    """加载后的 skill 内容映射（只包含 SKILL.md）"""

    # ===== Skills 访问方法 =====

    def get_skills_prompt(self) -> str:
        """
        获取 skills 的初始 prompt 内容

        ⚠️ 只包含 SKILL.md 的内容！

        其他文件（scripts, references）由 AI 按需读取。
        在 SKILL.md 中应该包含：
        - 简介和使用说明
        - 告诉 AI 哪些文件可用（如 "See scripts/helper.py"）
        - AI 会自己决定是否需要读取这些文件

        Returns:
            格式化的 skills prompt（只包含 SKILL.md）
        """
        if not self.skill_contents:
            return ""

        sections = []

        for skill_name, skill in self.skill_contents.items():
            sections.append(f"## Skill: {skill.metadata.name}\n")
            sections.append(f"**Base Directory**: `{skill.base_dir}`\n")

            if skill.metadata.context:
                sections.append(f"**Context**: {skill.metadata.context}\n")

            # 只包含 SKILL.md 的内容
            sections.append(f"\n{skill.content}\n")

            sections.append("\n---\n")

        if not sections:
            return ""

        header = "# Available Skills\n\n"
        header += "The following skills are available. Each skill provides guidance and references to additional resources.\n"
        header += "If you need to access scripts or detailed documentation mentioned in the skills, use the read_file tool.\n\n"

        return header + "\n".join(sections)

    def get_skill(self, skill_name: str) -> Optional['SkillContent']:
        """
        获取特定的 skill

        Args:
            skill_name: skill 名称

        Returns:
            SkillContent（只包含 SKILL.md 内容）
        """
        if not self.skill_contents:
            return None
        return self.skill_contents.get(skill_name)

    def get_skill_resource_path(self, skill_name: str, relative_path: str) -> Optional[str]:
        """
        获取 skill 资源的绝对路径

        这个路径可以传递给 AI，AI 可以用 read_file tool 读取。

        Args:
            skill_name: skill 名称
            relative_path: 资源相对路径，如 "scripts/helper.py"

        Returns:
            绝对路径字符串，如果 skill 不存在返回 None
        """
        skill = self.get_skill(skill_name)
        if not skill:
            return None
        return skill.get_resource_path(relative_path)
```

---

## 3. useit_step 集成

### 文件：`useit_ai_run/loop/useit_step.py`（修改）

在 `build_node_context` 函数中添加 skill 加载逻辑：

```python
def build_node_context(...) -> NodeContext:
    """构建节点上下文"""

    # ... 现有代码 ...

    # ===== 加载 skills =====
    from useit_ai_run.skills.skill_loader import SkillCache

    node_data = current_node.get("data", {})
    skill_names = node_data.get("skills", [])  # 从 node 配置读取

    skill_contents: Optional[Dict[str, SkillContent]] = None

    if skill_names:
        cache = SkillCache()
        loaded_skills = {}

        for skill_name in skill_names:
            logger.info(f"Loading skill: {skill_name}")

            # 只加载 SKILL.md
            skill = cache.get_skill(skill_name, project_root=os.getcwd())

            if skill:
                loaded_skills[skill_name] = skill
                logger.info(
                    f"✓ Skill loaded: {skill_name}\n"
                    f"  Base directory: {skill.base_dir}\n"
                    f"  (SKILL.md only. Other files available for AI to read.)"
                )
            else:
                logger.warning(f"✗ Skill not found: {skill_name}")

        if loaded_skills:
            skill_contents = loaded_skills

    # ===== 构建 NodeContext =====
    ctx = NodeContext(
        # ... 现有参数 ...
        skills=skill_names,
        skill_contents=skill_contents,
    )

    return ctx
```

---

## 4. Handler 使用

### 示例 1：Excel Handler（Office Agent 架构）

Excel 使用 OfficeAgent 架构，需要在 handler 和 agent 层面都添加 skills 支持。

#### 4.1 修改 Excel Handler

```python
# useit_ai_run/node_handler/functional_nodes/computer_use/excel_v2/handler.py

async def execute(self, ctx: V2NodeContext) -> AsyncGenerator[Dict[str, Any], None]:
    """执行 Excel 节点"""

    # ... 现有代码（初始化等）...

    # 获取附件文件内容
    attached_files_content = ""
    if hasattr(ctx, 'get_attached_files_content'):
        attached_files_content = await ctx.get_attached_files_content()

    # ===== 获取 Skills Prompt（只包含 SKILL.md）=====
    skills_prompt = ""
    if hasattr(ctx, 'get_skills_prompt'):
        skills_prompt = ctx.get_skills_prompt()

        if skills_prompt:
            # 有 skills：记录日志
            skill_names = ", ".join(ctx.skills) if ctx.skills else "unknown"
            logger.logger.info(
                f"[ExcelNodeHandlerV2] ✓ Skills loaded: {skill_names}\n"
                f"  (SKILL.md content will be added to prompt)\n"
                f"  (Other skill files available for AI to read via read_file tool)"
            )
        else:
            # 没有 skills：记录说明
            logger.logger.info("[ExcelNodeHandlerV2] No skills configured, using default behavior")
    else:
        # NodeContext 不支持 skills
        logger.logger.info("[ExcelNodeHandlerV2] Skills feature not available")

    # ===== 调用 Agent =====
    agent_gen = agent.run(
        user_goal=user_goal,
        node_instruction=node_instruction,
        initial_snapshot=initial_snapshot,
        max_steps=10,
        log_dir=ctx.log_folder,
        history_md=history_md,
        attached_files_content=attached_files_content,
        additional_context=ctx.additional_context or "",
        skills_prompt=skills_prompt,  # 新增：传入 skills prompt
    )

    async for event in agent_gen:
        # 处理事件...
        yield event
```

#### 4.2 修改 OfficeAgent（base_agent.py）

```python
# useit_ai_run/node_handler/functional_nodes/computer_use/office_agent/base_agent.py

async def run(
    self,
    user_goal: str = "",
    node_instruction: str = "",
    initial_snapshot: Optional[Any] = None,
    max_steps: int = 10,
    log_dir: Optional[str] = None,
    history_md: str = "",
    attached_files_content: str = "",
    additional_context: str = "",
    skills_prompt: str = "",  # 新增参数
) -> AsyncGenerator[Dict[str, Any], None]:
    """
    运行决策循环

    Args:
        skills_prompt: Skills 的 prompt 内容（只包含 SKILL.md）
    """

    # 初始化上下文
    context = AgentContext(
        user_goal=user_goal,
        node_instruction=node_instruction,
        current_snapshot=initial_snapshot,
        history_md=history_md,
        attached_files_content=attached_files_content,
        additional_context=additional_context,
        skills_prompt=skills_prompt,  # 新增
    )

    for step in range(1, max_steps + 1):
        # 调用 planner
        async for event in self.planner.plan_streaming(context, log_dir):
            yield event
        # ...
```

#### 4.3 修改 AgentContext（models.py）

```python
# useit_ai_run/node_handler/functional_nodes/computer_use/office_agent/models.py

@dataclass
class AgentContext:
    """Agent 执行上下文"""
    user_goal: str = ""
    node_instruction: str = ""
    current_snapshot: Optional[Any] = None
    history_md: str = ""
    attached_files_content: str = ""
    additional_context: str = ""
    skills_prompt: str = ""  # 新增：Skills prompt
```

#### 4.4 修改 OfficePlanner（base_planner.py）

```python
# useit_ai_run/node_handler/functional_nodes/computer_use/office_agent/base_planner.py

def _build_user_prompt(
    self,
    context: AgentContext,
    snapshot_text: str,
) -> str:
    """
    构建用户 prompt

    ⚠️ Skills 必须追加在最后（KV Cache 友好）
    """

    # 构建主要内容
    user_prompt = self.user_prompt_template.format(
        user_goal=context.user_goal,
        node_instruction=context.node_instruction,
        snapshot=snapshot_text,
        history_md=context.history_md,
        attached_files_content=context.attached_files_content,
        additional_context=context.additional_context,
    )

    # ⚠️ 关键：Skills 追加在最后
    if context.skills_prompt:
        user_prompt += f"\n\n{context.skills_prompt}\n"

    return user_prompt
```

### 示例 2：GUI Handler（不同架构）

```python
# useit_ai_run/node_handler/functional_nodes/computer_use/gui_v2/core/planner.py

def _build_user_prompt(
    self,
    task_description: str,
    milestone_objective: str,
    guidance_steps: List[str],
    history_md: str = "",
    knowledge_context: str = "",
    attached_files_content: str = "",
    skills_prompt: str = "",  # 新增参数
) -> str:
    """
    构建用户 prompt

    Args:
        skills_prompt: Skills 的 prompt 内容（只包含 SKILL.md）
    """

    # 格式化 guidance steps
    guidance_text = "\n".join(
        f"{i+1}. {step}" for i, step in enumerate(guidance_steps)
    )

    # 构建各部分
    attached_files_section = ""
    if attached_files_content:
        attached_files_section = attached_files_content

    knowledge_section = ""
    if knowledge_context:
        knowledge_section = f"\n\n## Knowledge Base\n\n{knowledge_context}\n"

    # 组合主 prompt
    user_prompt = PLANNER_USER_PROMPT.format(
        task_description=task_description,
        milestone_objective=milestone_objective,
        guidance_steps=guidance_text,
        history_md=history_md,
        knowledge_section=knowledge_section,
        attached_files_section=attached_files_section,
    )

    # ⚠️ 关键：Skills 追加在最后，保持 KV Cache 有效
    if skills_prompt:
        user_prompt += f"\n\n{skills_prompt}\n"

    return user_prompt
```

### 示例 3：添加 read_file Tool 支持（在有 skills 的情况下）

当 skills 被加载时，需要确保 AI 可以通过 tool 读取 skill 资源文件。

#### 方式 A：在 System Prompt 中说明（推荐）

```python
# 在 system prompt 或 user prompt 中添加说明

SYSTEM_PROMPT_WITH_SKILLS = """
You are a helpful assistant for Excel automation.

# Available Tools

You have access to the following tools:
1. execute_code - Execute PowerShell code to manipulate Excel
2. read_file - Read file contents (useful for reading skill resources)

When skills are loaded and mention resource files (like scripts/helper.py),
you can use the read_file tool to access them using the base directory provided.

Example:
- Skill base directory: /path/to/.claude/skills/excel-advanced
- To read scripts/helper.py: read_file("/path/to/.claude/skills/excel-advanced/scripts/helper.py")
"""
```

#### 方式 B：在 Skills Prompt Header 中说明

```python
def get_skills_prompt(self) -> str:
    """获取 skills prompt（在 NodeContext 中）"""
    if not self.skill_contents:
        return ""

    sections = []

    for skill_name, skill in self.skill_contents.items():
        sections.append(f"## Skill: {skill.metadata.name}\n")
        sections.append(f"**Base Directory**: `{skill.base_dir}`\n")

        # 只包含 SKILL.md 的内容
        sections.append(f"\n{skill.content}\n")
        sections.append("\n---\n")

    if not sections:
        return ""

    # ⚠️ 重要：说明如何读取其他文件
    header = "# Available Skills\n\n"
    header += "The following skills are loaded and available for use.\n\n"
    header += "**Reading Skill Resources**:\n"
    header += "- Each skill provides a base directory\n"
    header += "- If the skill mentions files (e.g., `scripts/helper.py`), you can read them using:\n"
    header += "  `read_file(\"{base_dir}/scripts/helper.py\")`\n"
    header += "- Use the read_file tool with absolute paths constructed from base_dir\n\n"

    return header + "\n".join(sections)
```

#### 方式 C：Tool Definition（如果使用 Function Calling）

```python
# 在 LLM 的 tools 定义中添加 read_file

TOOLS_DEFINITION = [
    {
        "type": "function",
        "function": {
            "name": "execute_code",
            "description": "Execute PowerShell code to manipulate Excel",
            "parameters": {
                "type": "object",
                "properties": {
                    "code": {"type": "string"},
                    "language": {"type": "string"},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "read_file",
            "description": "Read file contents. Useful for reading skill resource files mentioned in loaded skills.",
            "parameters": {
                "type": "object",
                "properties": {
                    "file_path": {
                        "type": "string",
                        "description": "Absolute path to the file (e.g., {skill_base_dir}/scripts/helper.py)",
                    },
                },
                "required": ["file_path"],
            },
        },
    },
]
```

### 完整的 Handler 调用示例（带条件判断）

```python
# useit_ai_run/node_handler/functional_nodes/computer_use/excel_v2/handler_v2.py

async def execute(self, ctx: V2NodeContext) -> AsyncGenerator[Dict[str, Any], None]:
    """执行 Excel 节点"""

    # ... 前面的代码 ...

    # ===== 检查并获取 Skills =====
    skills_prompt = ""
    has_skills = False

    if hasattr(ctx, 'get_skills_prompt') and hasattr(ctx, 'skills'):
        skills_prompt = ctx.get_skills_prompt()
        has_skills = bool(skills_prompt)

    # ===== 记录日志 =====
    if has_skills:
        skill_names = ", ".join(ctx.skills)
        logger.logger.info(
            f"[ExcelHandler] ✓ Using skills: {skill_names}\n"
            f"  - SKILL.md will be added to prompt\n"
            f"  - AI can read other files via read_file tool\n"
            f"  - Skill resources available at: {[s.base_dir for s in ctx.skill_contents.values()]}"
        )
    else:
        logger.logger.info(
            f"[ExcelHandler] No skills loaded, using standard prompt"
        )

    # ===== 调用 Agent（根据是否有 skills）=====
    agent_gen = agent.run(
        user_goal=user_goal,
        node_instruction=node_instruction,
        initial_snapshot=initial_snapshot,
        max_steps=10,
        log_dir=ctx.log_folder,
        history_md=history_md,
        attached_files_content=attached_files_content,
        additional_context=ctx.additional_context or "",
        skills_prompt=skills_prompt if has_skills else "",
    )

    async for event in agent_gen:
        # 如果是 tool_call 事件，可能包含 read_file
        if event.get("type") == "tool_call":
            tool_name = event.get("name")

            if tool_name == "read_file" and has_skills:
                # AI 正在读取 skill 资源
                file_path = event.get("args", {}).get("file_path", "")
                logger.logger.info(f"[ExcelHandler] AI reading skill resource: {file_path}")

        yield event
```

---

## 5. 端到端测试

### 测试文件：`tests/skills/test_skill_integration.py`

```python
"""Skills 集成测试"""

import pytest
from pathlib import Path
from useit_ai_run.skills.skill_loader import SkillLoader, SkillCache
from useit_ai_run.node_handler.base_v2 import NodeContext
from unittest.mock import Mock


@pytest.fixture
def sample_skill_dir(tmp_path):
    """创建示例 skill 目录"""
    skill_dir = tmp_path / ".claude" / "skills" / "test-skill"
    skill_dir.mkdir(parents=True)

    # 创建 SKILL.md
    skill_md = skill_dir / "SKILL.md"
    skill_md.write_text("""---
name: test-skill
description: A test skill
context: python
---

# Test Skill

## Purpose
This is a test skill.

## Available Resources

You can read the following files if needed:
- `scripts/helper.py` - Helper functions
- `references/guide.md` - Detailed guide

## Usage

\```python
# Example code here
print("Hello from test skill")
\```
""")

    # 创建资源文件（这些不会被自动加载）
    refs_dir = skill_dir / "references"
    refs_dir.mkdir()
    (refs_dir / "guide.md").write_text("# Guide\n\nDetailed info.")

    scripts_dir = skill_dir / "scripts"
    scripts_dir.mkdir()
    (scripts_dir / "helper.py").write_text("def helper():\n    return 'Hello'")

    return tmp_path


def test_skill_loader_only_loads_skill_md(sample_skill_dir):
    """测试只加载 SKILL.md"""
    skill = SkillLoader.load_skill("test-skill", project_root=str(sample_skill_dir))

    assert skill is not None
    assert skill.metadata.name == "test-skill"

    # 验证只包含 SKILL.md 的内容
    assert "Test Skill" in skill.content
    assert "Available Resources" in skill.content

    # 验证 base_dir 存在
    assert skill.base_dir.exists()
    assert (skill.base_dir / "SKILL.md").exists()


def test_get_resource_path(sample_skill_dir):
    """测试获取资源路径（不读取内容）"""
    skill = SkillLoader.load_skill("test-skill", project_root=str(sample_skill_dir))

    # 获取路径
    script_path = skill.get_resource_path("scripts/helper.py")

    # 验证路径正确
    assert "scripts/helper.py" in script_path
    assert Path(script_path).exists()


def test_node_context_skills_prompt(sample_skill_dir):
    """测试 NodeContext 的 skills prompt（只包含 SKILL.md）"""
    skill = SkillLoader.load_skill("test-skill", project_root=str(sample_skill_dir))

    flow_processor = Mock()
    ctx = NodeContext(
        flow_processor=flow_processor,
        node_id="test_node",
        node_dict={},
        node_state={},
        node_type="computer-use-gui",
        skills=["test-skill"],
        skill_contents={"test-skill": skill},
    )

    # 获取 skills prompt
    skills_prompt = ctx.get_skills_prompt()

    # 验证包含 SKILL.md 内容
    assert "Available Skills" in skills_prompt
    assert "test-skill" in skills_prompt
    assert "Test Skill" in skills_prompt
    assert str(skill.base_dir) in skills_prompt

    # 验证包含资源引用（来自 SKILL.md）
    assert "scripts/helper.py" in skills_prompt
    assert "references/guide.md" in skills_prompt


def test_get_skill_resource_path_from_context(sample_skill_dir):
    """测试从 context 获取资源路径"""
    skill = SkillLoader.load_skill("test-skill", project_root=str(sample_skill_dir))

    flow_processor = Mock()
    ctx = NodeContext(
        flow_processor=flow_processor,
        node_id="test_node",
        node_dict={},
        node_state={},
        node_type="computer-use-gui",
        skills=["test-skill"],
        skill_contents={"test-skill": skill},
    )

    # 获取资源路径
    path = ctx.get_skill_resource_path("test-skill", "scripts/helper.py")

    assert path is not None
    assert "scripts/helper.py" in path
    assert Path(path).exists()


def test_skill_cache(sample_skill_dir):
    """测试 skill 缓存"""
    cache = SkillCache()
    cache.clear()

    # 第一次加载
    skill1 = cache.get_skill("test-skill", project_root=str(sample_skill_dir))
    assert skill1 is not None

    # 第二次加载（从缓存）
    skill2 = cache.get_skill("test-skill", project_root=str(sample_skill_dir))
    assert skill2 is skill1  # 同一个对象
```

### 运行测试

```bash
pytest tests/skills/test_skill_integration.py -v
```

---

## 6. 重要提示 ⚠️

### Skill 设计原则

1. **SKILL.md 是"目录"**
   - 告诉 AI 有哪些资源可用
   - 简要说明每个资源的用途
   - 示例："See `scripts/merge.py` for merging PDFs"

2. **按需读取**
   - AI 会根据任务需要决定是否读取
   - 使用 read_file tool 读取
   - 不要一次性加载所有内容

3. **KV Cache 友好**
   - Skills prompt 追加在最后
   - 不插入到中间位置
   - AI 读取的文件内容也会追加在后面

### SKILL.md 编写建议

```markdown
---
name: pdf
description: PDF processing skill
---

# PDF Processing

## Quick Start

Basic PDF operations:
\```python
from pypdf import PdfReader
reader = PdfReader("file.pdf")
\```

## Available Scripts

If you need detailed examples, read:
- `scripts/extract_tables.py` - Extract tables from PDF
- `scripts/merge_pdfs.py` - Merge multiple PDFs
- `references/advanced.md` - Advanced operations

## Common Tasks

### Extract Text
Use pdfplumber for better text extraction.
See `references/text_extraction.md` for details.

### Merge PDFs
See `scripts/merge_pdfs.py` for a complete example.
```

### Prompt 构建顺序

```
1. Base Prompt
2. History
3. Knowledge Base
4. Attached Files
5. Skills Prompt ← 追加在最后（KV Cache 友好）
```

---

## 总结

**核心改动**：

1. ✅ **只加载 SKILL.md** - 不预加载其他文件
2. ✅ **提供 base_dir** - AI 知道去哪里找文件
3. ✅ **按需读取** - AI 使用 read_file tool 读取资源
4. ✅ **KV Cache 友好** - Skills 追加在 prompt 最后

**工作流程**：

```
1. 加载 SKILL.md → 添加到 prompt
2. AI 看到："See scripts/helper.py"
3. AI 使用 read_file tool 读取
4. 内容追加到对话后面（保持 KV cache）
```

这样设计既节省 tokens，又保持了 KV cache 的有效性！
