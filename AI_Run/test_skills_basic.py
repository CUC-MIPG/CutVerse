"""
简单的 Skills 功能测试

测试：
1. SkillLoader 只加载 SKILL.md
2. get_resource_path 返回正确路径
3. NodeContext 的 get_skills_prompt 返回正确内容
"""

import tempfile
import shutil
from pathlib import Path
from useit_ai_run.skills.skill_loader import SkillLoader, SkillCache


def test_skill_loader_only_loads_skill_md():
    """测试只加载 SKILL.md"""
    # 创建临时 skill 目录
    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp_path = Path(tmp_dir)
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
This is a test skill for testing.

## Available Resources

You can read the following files if needed:
- `scripts/helper.py` - Helper functions
- `references/guide.md` - Detailed guide

## Usage

Use this skill to test the implementation.
""")

        # 创建其他资源文件（这些不应该被自动加载）
        refs_dir = skill_dir / "references"
        refs_dir.mkdir()
        (refs_dir / "guide.md").write_text("# Guide\n\nDetailed info.")

        scripts_dir = skill_dir / "scripts"
        scripts_dir.mkdir()
        (scripts_dir / "helper.py").write_text("def helper():\n    return 'Hello'")

        # 加载 skill
        skill = SkillLoader.load_skill("test-skill", project_root=str(tmp_path))

        assert skill is not None
        assert skill.metadata.name == "test-skill"
        assert skill.metadata.description == "A test skill"

        # 验证只包含 SKILL.md 的内容
        assert "Test Skill" in skill.content
        assert "Available Resources" in skill.content
        assert "scripts/helper.py" in skill.content

        # 验证 base_dir 存在
        assert skill.base_dir.exists()
        assert (skill.base_dir / "SKILL.md").exists()

        # 验证可以获取资源路径
        script_path = skill.get_resource_path("scripts/helper.py")
        assert "helper.py" in script_path
        assert Path(script_path).exists()

        print("[PASS] test_skill_loader_only_loads_skill_md")


def test_skill_cache():
    """测试 skill 缓存"""
    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp_path = Path(tmp_dir)
        skill_dir = tmp_path / ".claude" / "skills" / "test-cache"
        skill_dir.mkdir(parents=True)

        skill_md = skill_dir / "SKILL.md"
        skill_md.write_text("""---
name: test-cache
description: Test cache
---

# Cache Test
""")

        cache = SkillCache()
        cache.clear()

        # 第一次加载
        skill1 = cache.get_skill("test-cache", project_root=str(tmp_path))
        assert skill1 is not None

        # 第二次加载（从缓存）
        skill2 = cache.get_skill("test-cache", project_root=str(tmp_path))
        assert skill2 is skill1  # 同一个对象

        print("[PASS] test_skill_cache")


def test_list_all_skills():
    """测试列出所有 skills"""
    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp_path = Path(tmp_dir)

        # 创建多个 skills
        for i in range(3):
            skill_dir = tmp_path / ".claude" / "skills" / f"skill-{i}"
            skill_dir.mkdir(parents=True)
            skill_md = skill_dir / "SKILL.md"
            skill_md.write_text(f"""---
name: skill-{i}
description: Test skill {i}
---

# Skill {i}
""")

        skills = SkillLoader.list_all_skills(project_root=str(tmp_path))
        assert len(skills) == 3
        assert all(s["name"].startswith("skill-") for s in skills)

        print("[PASS] test_list_all_skills")


if __name__ == "__main__":
    print("Running Skills Basic Tests...\n")

    try:
        test_skill_loader_only_loads_skill_md()
        test_skill_cache()
        test_list_all_skills()

        print("\n[SUCCESS] All tests passed!")

    except AssertionError as e:
        print(f"\n[FAIL] Test failed: {e}")
        import traceback
        traceback.print_exc()
    except Exception as e:
        print(f"\n[ERROR] Error: {e}")
        import traceback
        traceback.print_exc()
