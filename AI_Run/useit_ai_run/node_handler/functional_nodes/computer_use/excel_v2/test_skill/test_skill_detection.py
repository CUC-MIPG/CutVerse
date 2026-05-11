"""
快速验证 skill 是否能被正确加载和传递

运行方式：
    cd "D:/develop/Useit-New/AI_Run"
    python useit_ai_run/node_handler/functional_nodes/computer_use/excel_v2/test_skill/test_skill_detection.py
"""

import sys
from pathlib import Path

# 添加 AI_Run 到 path
ai_run = Path(r"D:\develop\Useit-New\AI_Run")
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
        preview_lines = skills_prompt[:300].split('\n')
        for line in preview_lines:
            print(f"    {line}")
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
    print()

    # Debug: Show expected path
    expected_path = Path(SKILL_FOLDER) / SKILL_NAME / "SKILL.md"
    print(f"Debug: Expected SKILL.md path:")
    print(f"  {expected_path}")
    print(f"  Exists: {expected_path.exists()}")

print("=" * 60)
