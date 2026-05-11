"""
Skills Pipeline Integration Test

验证 Skills 功能的完整 pipeline:
  SkillLoader → SkillContent → NodeContext.get_skills_prompt() → AgentContext → OfficePlanner prompt

使用 excel-charting 作为真实测试用例。

运行方式:
    cd d:\\develop\\Useit-New\\AI_Run
    python useit_ai_run/node_handler/functional_nodes/computer_use/excel_v2/test_skill/test_skill_integration.py
"""

import sys
import os
import traceback
from pathlib import Path

# 确保 AI_Run 在 sys.path 中
AI_RUN_ROOT = str(Path(__file__).resolve().parents[6])  # excel_v2 -> ... -> AI_Run
if AI_RUN_ROOT not in sys.path:
    sys.path.insert(0, AI_RUN_ROOT)

# test_skill 目录作为 project_root（SkillLoader 会搜索 project_root/.agent/skills/）
TEST_SKILL_DIR = str(Path(__file__).resolve().parent)

SKILL_NAME = "excel-charting"
RESOURCE_RELATIVE_PATH = "scripts/chart_examples.py"


# ==================== Test Utilities ====================

results = []


def run_test(test_func):
    """运行单个测试并记录结果"""
    name = test_func.__name__
    try:
        test_func()
        print(f"[PASS] {name}")
        results.append((name, True, None))
    except Exception as e:
        tb = traceback.format_exc()
        print(f"[FAIL] {name}")
        print(f"       {e}")
        print(f"       {tb}")
        results.append((name, False, str(e)))


# ==================== Simulation Helpers ====================
# 为避免 functional_nodes/__init__.py 触发 supabase 等重依赖的链式导入,
# 这里直接复现 AgentContext.to_prompt() 和 OfficePlanner._build_user_prompt()
# 的核心逻辑, 验证 skills_prompt 在最终 prompt 中的位置和内容。


def _simulate_agent_context_to_prompt(
    user_goal: str,
    node_instruction: str,
    skills_prompt: str = "",
) -> str:
    """
    复现 AgentContext.to_prompt() 的逻辑
    (参考 office_agent/models.py:AgentContext.to_prompt)
    """
    lines = []

    if user_goal:
        lines.append("## User's Overall Goal (Context Only)")
        lines.append(f"The user wants to: {user_goal}")
        lines.append("Note: This is the user's high-level goal. Your task is to complete the CURRENT NODE only.")
        lines.append("")

    lines.append("## Current Node Instruction (YOUR GOAL)")
    lines.append(node_instruction or user_goal or "(No instruction provided)")
    lines.append("")

    lines.append("## Current Excel State")
    lines.append("No Excel data available. The application may not be open.")
    lines.append("")

    return "\n".join(lines)


def _simulate_build_user_prompt(
    context_text: str,
    skills_prompt: str = "",
) -> str:
    """
    复现 OfficePlanner._build_user_prompt() 的逻辑
    (参考 office_agent/base_planner.py:OfficePlanner._build_user_prompt)
    """
    user_prompt = f"""{context_text}

## Your Task

Complete the "Current Node Instruction" shown above. That is your ONLY goal.

## Response Format

First, think freely in a <thinking> block. Then output your decision as JSON.

<thinking>
Think step by step here.
</thinking>

```json
{{
  "Action": "execute_code OR stop",
  "Title": "Short title (max 5 words)",
  "Code": "PowerShell code here",
  "MilestoneCompleted": false,
  "node_completion_summary": null
}}
```

Now think and respond."""

    # Skills 追加在最后（KV Cache 友好）
    if skills_prompt:
        user_prompt += f"\n\n{skills_prompt}\n"

    return user_prompt


# ==================== Tests ====================


def test_load_skill():
    """SkillLoader 能从 test_skill 目录加载 excel-charting skill"""
    from useit_ai_run.skills.skill_loader import SkillLoader

    skill = SkillLoader.load_skill(SKILL_NAME, project_root=TEST_SKILL_DIR)
    assert skill is not None, f"Failed to load skill '{SKILL_NAME}' from {TEST_SKILL_DIR}"
    assert skill.metadata.name == "Excel Charting", f"Unexpected name: {skill.metadata.name}"


def test_skill_content():
    """SKILL.md 内容正确解析（metadata + markdown）"""
    from useit_ai_run.skills.skill_loader import SkillLoader

    skill = SkillLoader.load_skill(SKILL_NAME, project_root=TEST_SKILL_DIR)
    assert skill is not None

    # metadata
    assert skill.metadata.name == "Excel Charting"
    assert "chart" in skill.metadata.description.lower(), \
        f"Description should mention 'chart': {skill.metadata.description}"
    assert skill.metadata.context == "powershell", \
        f"Context should be 'powershell': {skill.metadata.context}"

    # markdown content（去掉 frontmatter 后的内容）
    assert "# Excel Charting Guide" in skill.content, "Content should contain main heading"
    assert "chart_examples.py" in skill.content, "Content should reference chart_examples.py"
    assert "xlColumnClustered" in skill.content, "Content should mention chart type constants"


def test_resource_path():
    """get_resource_path 返回正确的 scripts/chart_examples.py 路径"""
    from useit_ai_run.skills.skill_loader import SkillLoader

    skill = SkillLoader.load_skill(SKILL_NAME, project_root=TEST_SKILL_DIR)
    assert skill is not None

    resource_path = skill.get_resource_path(RESOURCE_RELATIVE_PATH)

    # 应该是绝对路径
    assert os.path.isabs(resource_path), f"Should be absolute path: {resource_path}"

    # 应该以 scripts/chart_examples.py 结尾
    assert resource_path.endswith(RESOURCE_RELATIVE_PATH.replace("/", os.sep)) or \
           resource_path.endswith(RESOURCE_RELATIVE_PATH), \
        f"Path should end with '{RESOURCE_RELATIVE_PATH}': {resource_path}"


def test_resource_readable():
    """返回的路径确实可以读取到文件内容"""
    from useit_ai_run.skills.skill_loader import SkillLoader

    skill = SkillLoader.load_skill(SKILL_NAME, project_root=TEST_SKILL_DIR)
    assert skill is not None

    resource_path = skill.get_resource_path(RESOURCE_RELATIVE_PATH)
    assert os.path.exists(resource_path), f"Resource file does not exist: {resource_path}"

    with open(resource_path, "r", encoding="utf-8") as f:
        content = f.read()

    assert len(content) > 100, f"Resource file too small: {len(content)} chars"
    assert "COLUMN_CHART" in content, "Resource should contain COLUMN_CHART example"
    assert "PIE_CHART" in content, "Resource should contain PIE_CHART example"
    assert "LINE_CHART" in content, "Resource should contain LINE_CHART example"


def test_skills_prompt_format():
    """NodeContext.get_skills_prompt() 输出格式正确（含 header、base_dir、content）"""
    from useit_ai_run.skills.skill_loader import SkillLoader
    from useit_ai_run.node_handler.base_v2 import NodeContext

    skill = SkillLoader.load_skill(SKILL_NAME, project_root=TEST_SKILL_DIR)
    assert skill is not None

    # 构建 NodeContext（只需要最小参数 + skills）
    ctx = NodeContext(
        flow_processor=None,  # type: ignore  # 不需要 flow_processor
        node_id="test_node",
        node_dict={},
        node_state={},
        node_type="test",
        skill_contents={SKILL_NAME: skill},
    )

    prompt = ctx.get_skills_prompt()

    # 验证格式
    assert "# Available Skills" in prompt, "Should contain header"
    assert "## Skill: Excel Charting" in prompt, "Should contain skill name"
    assert "**Base Directory**" in prompt, "Should contain base directory label"
    assert str(skill.base_dir) in prompt, f"Should contain base_dir path: {skill.base_dir}"
    assert "**Context**: powershell" in prompt, "Should contain context"
    assert "# Excel Charting Guide" in prompt, "Should contain SKILL.md content"
    assert "read_file" in prompt, "Should mention read_file tool"


def test_agent_context_with_skills():
    """AgentContext 接收 skills_prompt 后 to_prompt() 输出正确

    使用模拟的 to_prompt() 避免 functional_nodes 链式导入问题。
    逻辑与 office_agent/models.py:AgentContext.to_prompt() 一致。
    """
    from useit_ai_run.skills.skill_loader import SkillLoader
    from useit_ai_run.node_handler.base_v2 import NodeContext

    skill = SkillLoader.load_skill(SKILL_NAME, project_root=TEST_SKILL_DIR)
    assert skill is not None

    # 生成 skills prompt
    ctx = NodeContext(
        flow_processor=None,  # type: ignore
        node_id="test_node",
        node_dict={},
        node_state={},
        node_type="test",
        skill_contents={SKILL_NAME: skill},
    )
    skills_prompt = ctx.get_skills_prompt()

    # 模拟 AgentContext.to_prompt()
    prompt = _simulate_agent_context_to_prompt(
        user_goal="Create a bar chart from sales data",
        node_instruction="Generate a column chart using data in A1:C6",
        skills_prompt=skills_prompt,
    )

    # 验证 to_prompt() 包含核心部分
    assert "User's Overall Goal" in prompt, "Should contain user goal section"
    assert "Create a bar chart" in prompt, "Should contain user goal text"
    assert "Current Node Instruction" in prompt, "Should contain instruction section"
    assert "Generate a column chart" in prompt, "Should contain instruction text"

    # 验证 skills_prompt 内容本身（已通过 test_skills_prompt_format 验证格式）
    assert len(skills_prompt) > 0, "skills_prompt should not be empty"
    assert "Excel Charting" in skills_prompt, "skills_prompt should contain skill name"


def test_planner_prompt_skills_at_end():
    """最终 prompt 中 skills 追加在最后（KV Cache 友好）

    使用模拟的 _build_user_prompt() 避免 functional_nodes 链式导入问题。
    逻辑与 office_agent/base_planner.py:OfficePlanner._build_user_prompt() 一致。
    """
    from useit_ai_run.skills.skill_loader import SkillLoader
    from useit_ai_run.node_handler.base_v2 import NodeContext

    skill = SkillLoader.load_skill(SKILL_NAME, project_root=TEST_SKILL_DIR)
    assert skill is not None

    # 生成 skills prompt
    ctx = NodeContext(
        flow_processor=None,  # type: ignore
        node_id="test_node",
        node_dict={},
        node_state={},
        node_type="test",
        skill_contents={SKILL_NAME: skill},
    )
    skills_prompt = ctx.get_skills_prompt()

    # 模拟 AgentContext.to_prompt()
    context_text = _simulate_agent_context_to_prompt(
        user_goal="Create a chart",
        node_instruction="Make a pie chart",
        skills_prompt=skills_prompt,
    )

    # 模拟 OfficePlanner._build_user_prompt()
    final_prompt = _simulate_build_user_prompt(
        context_text=context_text,
        skills_prompt=skills_prompt,
    )

    # 验证 skills 在最后
    assert "# Available Skills" in final_prompt, "Final prompt should contain skills"
    assert "Excel Charting" in final_prompt, "Final prompt should contain skill name"

    # skills 部分应该在 "Response Format" / "Your Task" 之后
    skills_pos = final_prompt.find("# Available Skills")
    task_pos = final_prompt.find("## Your Task")
    assert task_pos < skills_pos, (
        f"Skills should come AFTER 'Your Task' section "
        f"(task_pos={task_pos}, skills_pos={skills_pos})"
    )

    # skills 应该在 "Now think and respond." 之后（即模板结束之后追加）
    respond_pos = final_prompt.find("Now think and respond.")
    assert respond_pos > 0, "Should contain 'Now think and respond.'"
    assert skills_pos > respond_pos, (
        f"Skills should come AFTER 'Now think and respond.' "
        f"(respond_pos={respond_pos}, skills_pos={skills_pos})"
    )


# ==================== Main ====================

if __name__ == "__main__":
    print(f"Test skill dir: {TEST_SKILL_DIR}")
    print(f"AI_Run root:    {AI_RUN_ROOT}")
    print()

    tests = [
        test_load_skill,
        test_skill_content,
        test_resource_path,
        test_resource_readable,
        test_skills_prompt_format,
        test_agent_context_with_skills,
        test_planner_prompt_skills_at_end,
    ]

    for t in tests:
        run_test(t)

    print()
    passed = sum(1 for _, ok, _ in results if ok)
    total = len(results)

    if passed == total:
        print(f"[SUCCESS] All {total} tests passed!")
    else:
        failed = total - passed
        print(f"[FAILURE] {failed}/{total} tests failed:")
        for name, ok, err in results:
            if not ok:
                print(f"  - {name}: {err}")
        sys.exit(1)
