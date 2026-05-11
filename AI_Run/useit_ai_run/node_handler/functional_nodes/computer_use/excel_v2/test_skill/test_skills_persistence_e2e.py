"""
端到端测试：验证 Skills 持久化

测试流程：
1. 首次调用 - 只有 SKILL.md
2. 调用 read_file - 读取 chart_examples.py
3. 再次调用 - 应该看到已读文件追加到 skills_prompt

运行方式：
    cd "D:/develop/Useit-New/AI_Run"
    python useit_ai_run/node_handler/functional_nodes/computer_use/excel_v2/test_skill/test_skills_persistence_e2e.py
"""

import sys
from pathlib import Path

# 添加 AI_Run 到 path
ai_run = Path(r"D:\develop\Useit-New\AI_Run")
sys.path.insert(0, str(ai_run))

from useit_ai_run.skills import SkillLoader, SkillFileReader


def test_skills_persistence():
    print("=" * 60)
    print("Skills Persistence E2E Test")
    print("=" * 60)
    print()

    # 1. 加载 skill
    print("Step 1: Load skill")
    print("-" * 60)
    skill = SkillLoader.load_skill(
        skill_name="skill-66666666",
        skill_folder="D:/develop/Useit-New/AI_Run/SKILLS"
    )

    if not skill:
        print("[FAIL] Skill not loaded")
        return False

    print(f"[PASS] Skill loaded: {skill.metadata.name}")
    print(f"  Base dir: {skill.base_dir}")
    print(f"  SKILL.md length: {len(skill.content)} chars")
    print()

    # 2. 模拟第一轮（没有已读文件）
    print("Step 2: Round 1 - No previously read files")
    print("-" * 60)

    reader1 = SkillFileReader({"skill-66666666": skill})

    # 组装 skills_prompt（模拟 handler 的逻辑）
    skills_prompt_base = f"# Available Skills\n\n## Skill: {skill.metadata.name}\n\n**Base Directory**: `{skill.base_dir}`\n\n{skill.content}"

    if reader1.accumulated_content:
        skills_prompt_1 = skills_prompt_base + reader1.accumulated_content_header + reader1.accumulated_content
    else:
        skills_prompt_1 = skills_prompt_base

    print(f"Skills prompt length: {len(skills_prompt_1)} chars")
    print(f"Read files count: {len(reader1.read_files_list)}")
    print(f"Has accumulated content: {bool(reader1.accumulated_content)}")
    print()

    # 3. 模拟读取文件
    print("Step 3: Read file (scripts/chart_examples.py)")
    print("-" * 60)

    result = reader1.read_file("scripts/chart_examples.py")
    if result.success:
        print(f"[PASS] File read successfully")
        print(f"  Cached: {result.is_cached}")
        print(f"  Content length: {len(result.content)} chars")
    else:
        print(f"[FAIL] File read failed: {result.error}")
        return False

    # 获取状态（用于持久化）
    state = reader1.get_state()
    print(f"State keys: {list(state.keys())}")
    print(f"  read_files_list: {state['read_files_list']}")
    print(f"  read_files_content length: {len(state['read_files_content'])} chars")
    print()

    # 4. 模拟第二轮（从 node_state 恢复）
    print("Step 4: Round 2 - Restore from state")
    print("-" * 60)

    node_state = {"handler_result": state}
    reader2 = SkillFileReader.from_state(node_state, {"skill-66666666": skill})

    # 组装 skills_prompt
    if reader2.accumulated_content:
        skills_prompt_2 = skills_prompt_base + reader2.accumulated_content_header + reader2.accumulated_content
    else:
        skills_prompt_2 = skills_prompt_base

    print(f"Skills prompt length: {len(skills_prompt_2)} chars")
    print(f"Read files count: {len(reader2.read_files_list)}")
    print(f"Has accumulated content: {bool(reader2.accumulated_content)}")
    print()

    # 5. 验证
    print("Step 5: Verification")
    print("-" * 60)

    success = True

    # 检查 1: Skills prompt 是否扩展
    if len(skills_prompt_2) > len(skills_prompt_1):
        print(f"[PASS] Skills prompt expanded: {len(skills_prompt_1)} -> {len(skills_prompt_2)} chars (+{len(skills_prompt_2) - len(skills_prompt_1)})")
    else:
        print(f"[FAIL] Skills prompt did not expand")
        success = False

    # 检查 2: 是否有 "Previously Read" 标题
    if "Previously Read Skill Resources" in skills_prompt_2:
        print(f"[PASS] Found 'Previously Read Skill Resources' section")
    else:
        print(f"[FAIL] Missing 'Previously Read Skill Resources' section")
        success = False

    # 检查 3: 是否包含文件路径
    if "scripts/chart_examples.py" in skills_prompt_2:
        print(f"[PASS] Found file path in skills prompt")
    else:
        print(f"[FAIL] Missing file path in skills prompt")
        success = False

    # 检查 4: 是否包含时间戳
    if "Read at:" in skills_prompt_2:
        print(f"[PASS] Found timestamp in skills prompt")
    else:
        print(f"[FAIL] Missing timestamp in skills prompt")
        success = False

    # 检查 5: 是否包含来源标识
    if "Source:" in skills_prompt_2:
        print(f"[PASS] Found source identifier in skills prompt")
    else:
        print(f"[FAIL] Missing source identifier in skills prompt")
        success = False

    print()

    # 6. 显示 skills_prompt 预览
    print("Step 6: Skills Prompt Preview")
    print("-" * 60)
    print("First 500 chars:")
    print(skills_prompt_2[:500])
    print()
    print("Last 500 chars:")
    print(skills_prompt_2[-500:])
    print()

    print("=" * 60)
    if success:
        print("[SUCCESS] All tests passed!")
        print()
        print("Next steps:")
        print("  1. Run a complete workflow with skills")
        print("  2. Check excel_planner_*_request.json for 'Previously Read' section")
        print("  3. Observe AI behavior - should reference previously read files")
    else:
        print("[FAILED] Some tests failed")
        print()
        print("Please check the error messages above.")
    print("=" * 60)

    return success


if __name__ == "__main__":
    success = test_skills_persistence()
    sys.exit(0 if success else 1)
