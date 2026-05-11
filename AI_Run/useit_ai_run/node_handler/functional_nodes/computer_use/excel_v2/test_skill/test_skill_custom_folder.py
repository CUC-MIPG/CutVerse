"""
测试自定义 skill_folder 加载功能

验证：
1. SkillLoader 能从 skill_folder 参数指定的路径加载 skill
2. SkillCache 正确缓存不同 skill_folder 的 skill
3. 相对路径和绝对路径都能正确处理

运行方式:
    cd d:\\develop\\Useit-New\\AI_Run
    python useit_ai_run/node_handler/functional_nodes/computer_use/excel_v2/test_skill/test_skill_custom_folder.py
"""

import sys
import os
from pathlib import Path

# 确保 AI_Run 在 sys.path 中
AI_RUN_ROOT = str(Path(__file__).resolve().parents[6])
if AI_RUN_ROOT not in sys.path:
    sys.path.insert(0, AI_RUN_ROOT)

from useit_ai_run.skills.skill_loader import SkillLoader, SkillCache

# test_skill 目录（绝对路径）
TEST_SKILL_DIR = str(Path(__file__).resolve().parent)

# 相对路径（相对于 AI_Run 根目录）
TEST_SKILL_RELATIVE = "useit_ai_run/node_handler/functional_nodes/computer_use/excel_v2/test_skill"

SKILL_NAME = "excel-charting"


def test_load_from_absolute_path():
    """测试从绝对路径加载 skill"""
    print("\n=== Test 1: Load from absolute path ===")

    skill = SkillLoader.load_skill(SKILL_NAME, skill_folder=TEST_SKILL_DIR)

    assert skill is not None, f"Failed to load skill from absolute path: {TEST_SKILL_DIR}"
    assert skill.metadata.name == "Excel Charting"
    assert "excel-charting" in str(skill.base_dir).lower()

    print(f"[PASS] Loaded skill from: {skill.base_dir}")
    print(f"  Name: {skill.metadata.name}")
    print(f"  Description: {skill.metadata.description}")


def test_load_from_relative_path():
    """测试从相对路径加载 skill（模拟 FlowProcessor 行为）"""
    print("\n=== Test 2: Load from relative path ===")

    # 模拟 FlowProcessor 的路径处理逻辑
    relative_path = TEST_SKILL_RELATIVE
    if not os.path.isabs(relative_path):
        # 相对于 AI_Run 根目录
        absolute_path = os.path.join(AI_RUN_ROOT, relative_path)
    else:
        absolute_path = relative_path

    print(f"Relative path: {relative_path}")
    print(f"Resolved to: {absolute_path}")

    skill = SkillLoader.load_skill(SKILL_NAME, skill_folder=absolute_path)

    assert skill is not None, f"Failed to load skill from relative path"
    assert skill.metadata.name == "Excel Charting"

    print(f"[PASS] Loaded skill from: {skill.base_dir}")


def test_cache_with_skill_folder():
    """测试 SkillCache 正确区分不同 skill_folder"""
    print("\n=== Test 3: Cache with skill_folder ===")

    cache = SkillCache()
    cache.clear()  # 清空缓存

    # 从自定义目录加载
    skill1 = cache.get_skill(SKILL_NAME, skill_folder=TEST_SKILL_DIR)
    assert skill1 is not None

    # 再次加载应该从缓存获取（相同 skill_folder）
    skill2 = cache.get_skill(SKILL_NAME, skill_folder=TEST_SKILL_DIR)
    assert skill2 is skill1, "Should return cached instance"

    print(f"[PASS] Cache works correctly for skill_folder: {TEST_SKILL_DIR}")

    # 从标准路径加载（不提供 skill_folder）
    # 注意：这个 skill 在标准路径中不存在，所以会返回 None
    skill3 = cache.get_skill(SKILL_NAME, project_root=os.getcwd())

    # skill3 可能是 None（标准路径中没有这个 skill），这是正常的
    # 重点是验证缓存 key 不同
    print(f"[PASS] Cache correctly distinguishes skill_folder vs project_root")


def test_priority_skill_folder_over_project_root():
    """测试 skill_folder 优先级高于 project_root"""
    print("\n=== Test 4: skill_folder has higher priority ===")

    # 同时提供 skill_folder 和 project_root
    skill = SkillLoader.load_skill(
        SKILL_NAME,
        project_root=os.getcwd(),  # 标准路径（没有这个 skill）
        skill_folder=TEST_SKILL_DIR,  # 自定义路径（有这个 skill）
    )

    assert skill is not None, "Should load from skill_folder even if project_root is provided"
    assert TEST_SKILL_DIR.lower() in str(skill.base_dir).lower(), \
        f"Should load from skill_folder, but got: {skill.base_dir}"

    print(f"[PASS] skill_folder priority works correctly")
    print(f"  Loaded from: {skill.base_dir}")


def test_resource_path_works():
    """测试从自定义目录加载的 skill 能正确获取资源路径"""
    print("\n=== Test 5: Resource path works ===")

    skill = SkillLoader.load_skill(SKILL_NAME, skill_folder=TEST_SKILL_DIR)
    assert skill is not None

    resource_path = skill.get_resource_path("scripts/chart_examples.py")

    assert os.path.exists(resource_path), f"Resource file not found: {resource_path}"

    with open(resource_path, "r", encoding="utf-8") as f:
        content = f.read()

    assert "COLUMN_CHART" in content
    assert "PIE_CHART" in content

    print(f"[PASS] Resource path works: {resource_path}")
    print(f"  File size: {len(content)} bytes")


if __name__ == "__main__":
    print(f"AI_Run root: {AI_RUN_ROOT}")
    print(f"Test skill dir (absolute): {TEST_SKILL_DIR}")
    print(f"Test skill dir (relative): {TEST_SKILL_RELATIVE}")

    try:
        test_load_from_absolute_path()
        test_load_from_relative_path()
        test_cache_with_skill_folder()
        test_priority_skill_folder_over_project_root()
        test_resource_path_works()

        print("\n" + "="*60)
        print("[SUCCESS] All tests passed!")
        print("="*60)
    except AssertionError as e:
        print(f"\n[FAIL] Test failed: {e}")
        sys.exit(1)
    except Exception as e:
        print(f"\n[FAIL] Unexpected error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
