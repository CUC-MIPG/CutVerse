# Skills 集成实现清单

按照此清单逐步实现 Skills 功能。

## ⚠️ 核心理念

**Skill 是给 AI 看的"说明书"，不是自动运行的程序**：

1. **只自动加载 SKILL.md** - 作为"目录"和"索引"
2. **按需读取** - AI 通过 tools（read_file）按需获取其他文件
3. **KV Cache 友好** - 新内容追加在最后，不破坏 cache

```
初始 Prompt = Base + SKILL.md（说明书）
      ↓
AI 看到："See scripts/helper.py"
      ↓
AI 使用 read_file tool 读取
      ↓
内容追加在最后（保持 KV cache）
```

---

## Phase 1: 核心基础（MVP）✨

### 1.1 创建 Skills 模块

- [ ] 创建目录 `useit_ai_run/skills/`
- [ ] 创建 `useit_ai_run/skills/__init__.py`
- [ ] 创建 `useit_ai_run/skills/skill_loader.py`

**文件内容参考**：[IMPLEMENTATION_EXAMPLE.md § 1](./IMPLEMENTATION_EXAMPLE.md#1-skillloader-实现)

### 1.2 实现 SkillLoader

- [ ] 实现 `SkillMetadata` dataclass
  - [ ] `name: str`
  - [ ] `description: str`
  - [ ] `context: Optional[str]`
  - [ ] `license: Optional[str]`

- [ ] 实现 `SkillContent` dataclass
  - [ ] `metadata: SkillMetadata`
  - [ ] `content: str` - **⚠️ 只包含 SKILL.md 的内容**
  - [ ] `base_dir: Path` - 用于 AI 通过 tools 按需读取其他文件
  - [ ] `get_resource_path(relative_path) -> str` - 返回绝对路径字符串
  - [ ] ⚠️ **不实现 `read_resource()` 等预加载方法** - 让 AI 使用 read_file tool

- [ ] 实现 `SkillLoader` class
  - [ ] `get_search_dirs(project_root) -> List[Path]`
  - [ ] `find_skill(skill_name, project_root) -> Optional[Path]`
  - [ ] `load_skill(skill_name, project_root) -> Optional[SkillContent]`
    - [ ] ⚠️ **只读取 SKILL.md，不读取其他文件**
    - [ ] 添加日志："Only SKILL.md is loaded. Other files will be read by AI via tools."
  - [ ] `_parse_frontmatter(content, skill_name) -> tuple`
  - [ ] `list_all_skills(project_root) -> List[Dict]`

- [ ] 实现 `SkillCache` class
  - [ ] 单例模式
  - [ ] `get_skill(skill_name, project_root) -> Optional[SkillContent]`
  - [ ] `clear()`
  - [ ] `invalidate(skill_name, project_root)`

**依赖安装**：
```bash
pip install pyyaml
```

### 1.3 扩展 NodeContext

**文件**：`useit_ai_run/node_handler/base_v2.py`

- [ ] 添加字段到 `NodeContext` dataclass
  - [ ] `skills: List[str] = field(default_factory=list)`
  - [ ] `skill_contents: Optional[Dict[str, 'SkillContent']] = None`

- [ ] 实现方法
  - [ ] `get_skills_prompt() -> str`
    - [ ] ⚠️ **只返回 SKILL.md 的内容**
    - [ ] 添加 header 说明："If you need to access scripts or documentation mentioned in the skills, use the read_file tool."
    - [ ] 格式化为清晰的 markdown
  - [ ] `get_skill(skill_name: str) -> Optional['SkillContent']`
  - [ ] `get_skill_resource_path(skill_name: str, relative_path: str) -> Optional[str]`
    - [ ] 返回资源的绝对路径（供 AI 使用）

- [ ] 添加类型导入
  ```python
  if TYPE_CHECKING:
      from useit_ai_run.skills.skill_loader import SkillContent
  ```

**参考**：[IMPLEMENTATION_EXAMPLE.md § 2](./IMPLEMENTATION_EXAMPLE.md#2-nodecontext-集成)

### 1.4 集成到 useit_step

**文件**：`useit_ai_run/loop/useit_step.py`

- [ ] 在 `build_node_context()` 函数中添加 skill 加载逻辑
  - [ ] 从 `node_data.get("skills", [])` 读取配置
  - [ ] 使用 `SkillCache.get_skill()` 加载 skills
  - [ ] ⚠️ **只加载 SKILL.md，不加载其他文件**
  - [ ] 将加载的 skills 传递给 `NodeContext`
  - [ ] 添加日志
    - [ ] 成功："✓ Skill loaded: {name} (SKILL.md only. Other files available for AI to read.)"
    - [ ] 失败："✗ Skill not found: {name}"

- [ ] 错误处理
  - [ ] Skill 未找到时 warning，继续执行
  - [ ] Skill 加载失败时 error，继续执行

**参考**：[IMPLEMENTATION_EXAMPLE.md § 3](./IMPLEMENTATION_EXAMPLE.md#3-useit_step-集成)

### 1.5 修改 Agent/Planner 层（以 Excel 为例）

根据不同的 handler 架构，修改方式略有不同。这里以 Excel（使用 OfficeAgent）为例。

#### 任务清单

- [ ] **修改 AgentContext（models.py）**
  - [ ] 添加字段 `skills_prompt: str = ""`
  - [ ] 用于在 agent 内部传递 skills

- [ ] **修改 OfficeAgent.run()（base_agent.py）**
  - [ ] 添加参数 `skills_prompt: str = ""`
  - [ ] 将其传递给 `AgentContext`
  - [ ] 示例：
    ```python
    context = AgentContext(
        ...,
        skills_prompt=skills_prompt,
    )
    ```

- [ ] **修改 OfficePlanner._build_user_prompt()（base_planner.py）**
  - [ ] 从 `context.skills_prompt` 获取 skills 内容
  - [ ] ⚠️ **将 skills_prompt 追加在最后**（KV Cache 友好）
  - [ ] 不要插入到中间位置
  - [ ] 示例：
    ```python
    user_prompt = TEMPLATE.format(...)
    if context.skills_prompt:
        user_prompt += f"\n\n{context.skills_prompt}\n"  # 追加在最后
    ```

- [ ] **添加 read_file tool 支持（可选但推荐）** Note:可以使用，并且进行配套。因为skill.md里面是相对路径，不是绝对路径， 如果模型输出这种read_file，其实就是会有一个函数自动去读取对应的文件，然后加入prompt。
  - [ ] 在 system prompt 或 skills header 中说明如何读取文件
  - [ ] 告知 AI 可以使用 read_file tool 读取 skill 资源
  - [ ] 示例：
    ```python
    header = "# Available Skills\n\n"
    header += "To read skill resources, use: read_file(\"{base_dir}/path/to/file\")\n\n"
    ```

**参考**：[IMPLEMENTATION_EXAMPLE.md § 4.1-4.4](./IMPLEMENTATION_EXAMPLE.md#41-修改-excel-handler)

### 1.6 修改 Handler（以 Excel 为例）

**文件**：`useit_ai_run/node_handler/functional_nodes/computer_use/excel_v2/handler.py`

- [ ] **在主执行流程中获取 skills**
  - [ ] 使用 `hasattr` 检查 `ctx` 是否支持 skills
  - [ ] 调用 `ctx.get_skills_prompt()` 获取 skills 内容
  - [ ] 示例：
    ```python
    skills_prompt = ""
    if hasattr(ctx, 'get_skills_prompt'):
        skills_prompt = ctx.get_skills_prompt()
    ```

- [ ] **添加条件日志**
  - [ ] ✅ **有 skills 时**：
    ```python
    if skills_prompt:
        skill_names = ", ".join(ctx.skills)
        logger.info(
            f"✓ Skills loaded: {skill_names}\n"
            f"  (SKILL.md will be added to prompt)\n"
            f"  (Other files available via read_file tool)"
        )
    ```
  - [ ] ❌ **没有 skills 时**：
    ```python
    else:
        logger.info("No skills configured, using default behavior")
    ```

- [ ] **传递 skills_prompt 给 agent**
  - [ ] 在调用 `agent.run()` 时添加参数
  - [ ] 示例：
    ```python
    agent_gen = agent.run(
        ...,
        skills_prompt=skills_prompt,  # 新增
    )
    ```

- [ ] **在执行回调中也添加 skills 支持**
  - [ ] 在 `_handle_execution_callback` 方法中
  - [ ] 同样获取 skills_prompt
  - [ ] 传递给后续的 agent 调用

- [ ] **处理 tool_call 事件（可选）**
  - [ ] 监听 `read_file` tool call
  - [ ] 记录 AI 正在读取哪些 skill 资源
  - [ ] 示例：
    ```python
    if event.get("type") == "tool_call":
        tool_name = event.get("name")
        if tool_name == "read_file" and skills_prompt:
            file_path = event.get("args", {}).get("file_path")
            logger.info(f"AI reading skill resource: {file_path}")
    ```

**参考**：[IMPLEMENTATION_EXAMPLE.md § 4.1 和 § 完整示例](./IMPLEMENTATION_EXAMPLE.md#41-修改-excel-handler)

### 1.7 测试

- [ ] 创建测试目录 `tests/skills/`
- [ ] 创建测试文件 `tests/skills/test_skill_integration.py`

**测试用例**：
- [ ] `test_skill_loader_only_loads_skill_md()` - 验证只加载 SKILL.md
- [ ] `test_get_resource_path()` - 测试获取资源路径（不读取内容）
- [ ] `test_node_context_skills_prompt()` - 测试 skills prompt（只包含 SKILL.md）
- [ ] `test_get_skill_resource_path_from_context()` - 测试从 context 获取资源路径
- [ ] `test_skill_cache()` - 测试缓存
- [ ] ⚠️ **不测试预加载资源** - 因为不会预加载

**运行测试**：
```bash
pytest tests/skills/test_skill_integration.py -v
```

**参考**：[IMPLEMENTATION_EXAMPLE.md § 5](./IMPLEMENTATION_EXAMPLE.md#5-端到端测试)

### 1.8 端到端测试

- [ ] 安装一个测试 skill
  ```bash
  npx openskills install anthropics/skills/pdf
  ```

- [ ] 创建测试 workflow
  ```json
  {
    "nodes": [{
      "id": "test",
      "type": "computer-use-gui",
      "data": {
        "skills": ["pdf"]
      }
    }]
  }
  ```

- [ ] 运行 workflow，验证：
  - [ ] Skill 被正确加载（只加载 SKILL.md）
  - [ ] SKILL.md 内容出现在 prompt 中
  - [ ] base_dir 被正确提供
  - [ ] 日志正确输出
  - [ ] ⚠️ **验证其他文件（scripts, references）没有被预加载**

### 1.9 编写 SKILL.md 指南

- [ ] 创建文档：`AI_Run/doc/skills/SKILL_WRITING_GUIDE.md`

- [ ] 包含内容：
  - [ ] SKILL.md 的作用："目录"和"索引"
  - [ ] 如何引用其他文件："See `scripts/helper.py`"
  - [ ] 最佳实践：
    - [ ] 简要说明每个资源的用途
    - [ ] 让 AI 知道有哪些可用资源
    - [ ] 不要复制粘贴大量代码到 SKILL.md
  - [ ] 示例 SKILL.md

### 1.10 文档更新

- [ ] 更新 README.md
  - [ ] 强调"按需读取"的概念
  - [ ] 添加 SKILL.md 编写建议
- [ ] 更新 ARCHITECTURE_DIAGRAMS.md
  - [ ] 添加"按需读取"流程图
- [ ] 创建常见问题文档
  - [ ] "为什么只加载 SKILL.md？"
  - [ ] "AI 如何读取其他文件？"
  - [ ] "如何编写好的 SKILL.md？"

---

## Phase 2: 增强功能 🔧

### 2.1 Skill 推荐系统

- [ ] 实现基于任务的 skill 推荐
  - [ ] 分析 task description
  - [ ] 推荐相关 skills
  - [ ] 添加到日志

### 2.2 Skill 使用统计

- [ ] 记录 skill 使用情况
  - [ ] 哪些 skills 被加载
  - [ ] AI 读取了哪些资源文件
  - [ ] 使用频率统计

### 2.3 Skill 验证

- [ ] 验证 SKILL.md 格式
  - [ ] YAML frontmatter 是否正确
  - [ ] 是否包含必需字段
  - [ ] 资源引用是否有效

---

## Phase 3: 生态集成 🌍

### 3.1 Python CLI 工具（可选）

创建类似 openskills 的 Python CLI：

- [ ] 实现命令
  - [ ] `ai-skills list` - 列出所有 skills
  - [ ] `ai-skills info <name>` - 显示 skill 信息
  - [ ] `ai-skills validate <name>` - 验证 skill 格式

### 3.2 Skill 模板

- [ ] 创建 skill 模板
  - [ ] 标准的 SKILL.md 模板
  - [ ] 包含常见的目录结构
  - [ ] 示例文件

---

## 验收标准

### Phase 1 完成标准

- ✅ 可以从 workflow JSON 配置 skills
- ✅ **只加载 SKILL.md**，不预加载其他文件
- ✅ SKILL.md 内容正确添加到 prompt 中
- ✅ base_dir 被正确提供给 AI
- ✅ **Skills prompt 追加在最后**（KV Cache 友好）
- ✅ 所有单元测试通过
- ✅ 端到端测试成功
- ✅ 未找到的 skills 不影响 workflow 执行
- ✅ 日志清晰记录：
  - "SKILL.md only. Other files available for AI to read."
  - "Skills prompt will be added to the end (KV cache friendly)"

### 验收测试

**测试 1：验证只加载 SKILL.md**

```python
skill = SkillLoader.load_skill("pdf")

# ✅ SKILL.md 内容被加载
assert "PDF Processing" in skill.content

# ✅ base_dir 存在
assert skill.base_dir.exists()

# ✅ 其他文件没有被读取
# （没有预加载 scripts/ 或 references/）
```

**测试 2：验证 AI 可以按需读取**

```python
ctx = NodeContext(...)

# ✅ 获取资源路径
path = ctx.get_skill_resource_path("pdf", "scripts/helper.py")
assert path is not None

# ✅ AI 可以使用这个路径通过 read_file tool 读取
```

**测试 3：验证 KV Cache 友好**

```python
prompt = planner._build_user_prompt(
    ...,
    skills_prompt=skills_prompt,
)

# ✅ Skills 内容在最后
assert prompt.endswith(skills_prompt) or \
       prompt.index(skills_prompt) > len(prompt) * 0.8
```

---

## 时间估算

- **Phase 1 (MVP)**: 1-2 天
  - SkillLoader 实现: 2-3 小时（简化版，只加载 SKILL.md）
  - NodeContext 集成: 1-2 小时
  - Handler 修改: 2-3 小时（注意 KV cache 友好）
  - 测试: 2-3 小时
  - 文档: 1-2 小时

- **Phase 2**: 1 天
- **Phase 3**: 2-3 天

**总计**: 约 4-6 天（比之前少，因为实现更简洁）

---

## 风险和注意事项

### 关键风险

1. **Prompt 顺序**
   - 风险：Skills 插入到中间位置会破坏 KV cache
   - 缓解：**必须追加在最后**

2. **过度加载**
   - 风险：误将所有文件都预加载
   - 缓解：**只加载 SKILL.md**，在代码中明确注释

3. **SKILL.md 编写不当**
   - 风险：AI 不知道如何使用 skill
   - 缓解：提供清晰的编写指南和示例

### 关键依赖

- `pyyaml` - YAML 解析（Phase 1）

---

## 实现检查点

### 检查点 1：SkillLoader 完成

- [ ] 只加载 SKILL.md ✓
- [ ] 提供 base_dir ✓
- [ ] 不预加载其他文件 ✓
- [ ] 缓存正常工作 ✓

### 检查点 2：NodeContext 完成

- [ ] `get_skills_prompt()` 只返回 SKILL.md 内容 ✓
- [ ] `get_skill_resource_path()` 返回正确路径 ✓
- [ ] 添加了 header 说明（使用 read_file tool）✓

### 检查点 3：Prompt 构建完成

- [ ] Skills 追加在最后 ✓
- [ ] 不插入到中间 ✓
- [ ] KV cache 友好 ✓

### 检查点 4：测试完成

- [ ] 单元测试通过 ✓
- [ ] 端到端测试通过 ✓
- [ ] 验证只加载 SKILL.md ✓
- [ ] 验证 AI 可以按需读取 ✓

---

## 下一步行动

1. **开始 Phase 1 实现**
   - 先实现 SkillLoader（最简版）
   - 确保只加载 SKILL.md
   - 每完成一项就打勾 ✓

2. **持续测试**
   - 每实现一个功能就测试
   - 确保不破坏现有功能
   - **重点测试：只加载 SKILL.md**

3. **编写 SKILL.md 指南**
   - 让团队知道如何编写好的 SKILL.md
   - 提供清晰的示例
   - 强调"目录"的概念

4. **定期 Review**
   - 每天回顾进度
   - 确保理解"按需读取"的概念
   - 调整计划

---

## 重要提醒 ⚠️

### 核心原则（时刻牢记）

1. **只加载 SKILL.md**
   - 不要加载 scripts/
   - 不要加载 references/
   - 只提供 base_dir

2. **追加在最后**
   - Skills prompt 必须追加在最后
   - 不要插入到中间
   - 保持 KV cache 有效

3. **按需读取**
   - AI 使用 read_file tool
   - 不是我们预加载
   - SKILL.md 是"目录"

### 编码时的自我检查

在编写代码时问自己：

- [ ] 我是不是只加载了 SKILL.md？
- [ ] 我是不是把 skills 追加在了最后？
- [ ] 我的日志是不是说明了"按需读取"？
- [ ] 测试是不是验证了"只加载 SKILL.md"？

---

**祝实现顺利！🎉**

关键记住：
- **只加载 SKILL.md**（说明书）
- **追加在最后**（KV Cache 友好）
- **按需读取**（AI 用 read_file tool）

有问题请参考：
- [实现示例](./IMPLEMENTATION_EXAMPLE.md)
- [设计文档](./SKILLS_INTEGRATION_DESIGN.md)
- [快速指南](./README.md)
