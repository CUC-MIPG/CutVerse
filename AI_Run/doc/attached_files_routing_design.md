# Attached Files 智能路由方案设计

## 1. 问题背景

### 1.1 当前实现

用户可以在请求中附加文件（`attached_files`），系统会：
1. 从 S3 下载文件到本地缓存
2. 读取文件内容
3. 将内容注入到 Planner 的 prompt 中

```json
// 请求示例
{
  "query": "分析这个文件",
  "attached_files": [
    {"path": "report.md", "name": "report.md", "type": "file"}
  ]
}
```

### 1.2 问题

**问题 1: Token 浪费**

当前实现中，只要请求带了 `attached_files`，就会把文件内容注入到 prompt。但在多步任务执行过程中：
- 第 1 步：用户说"分析这个文件" → 需要文件内容 ✓
- 第 2 步：系统执行点击操作 → 不需要文件内容 ✗
- 第 3 步：系统执行输入操作 → 不需要文件内容 ✗
- ...

如果每一步都注入文件内容（比如 35K tokens），会造成大量 token 浪费。

**问题 2: 控制权归属**

- 前端只负责传递执行结果，不应该判断"是否需要文件"
- 后端需要智能判断当前步骤是否需要文件内容

### 1.3 需求

实现一个智能路由机制，根据当前 query 和任务历史，判断是否需要将文件内容注入到 prompt。

---

## 2. 方案选择：小模型预判断

使用一个快速便宜的小模型（如 GPT-4o-mini）来判断当前请求是否需要加载附件文件。

### 2.1 判断逻辑

```
用户请求（带 attached_files）
    ↓
小模型判断：需要加载文件吗？
    ├─ 是 → 读取文件内容，注入 prompt
    └─ 否 → 不注入，节省 token
    ↓
主模型执行任务
```

### 2.2 小模型 Prompt 示例

```
You are a routing assistant. Determine if the user's current request needs access to the attached files.

## Attached Files
- report.md (markdown document)
- data.csv (data file)

## Current Query
{query}

## Task History (Summary)
{history_md}

## Instructions
Return {"need_files": true} if:
- The query asks to analyze, read, or reference file content
- The query mentions specific file names
- This is the first step and files are relevant to the task

Return {"need_files": false} if:
- The query is about UI operations (clicking, typing, scrolling)
- The task has progressed past the file analysis phase
- The query is unrelated to file content

Output JSON only:
```

### 2.3 成本估算

- 模型：GPT-4o-mini
- 输入：~500 tokens（query + history 摘要 + 文件名列表）
- 输出：~20 tokens
- 成本：约 $0.0001/次（万分之一美元）

---

## 3. 实现位置对比

### 3.1 架构概览

```
app.py (接收请求)
    ↓
flow_processor.step() (构建 NodeContext)
    ↓
NodeContext (包含 attached_files)
    ↓
Handler.execute() (异步执行)
    ↓
_convert_to_gui_context() / 构建 AgentContext
    ↓
获取 attached_files_content
    ↓
Planner (使用 prompt)
```

### 3.2 候选位置对比

| 位置 | 文件 | 优点 | 缺点 |
|------|------|------|------|
| **A. app.py** | `app.py` | 最早拦截，不需要改动下游 | 没有 history_md 上下文 |
| **B. flow_processor.step()** | `flow_processor.py` | 有完整上下文 | 需要改成异步判断 |
| **C. Handler 层** | `gui_v2/handler_v2.py`, `tool_use/handler.py` | 已经是异步环境，改动最小 | 需要改两个文件 |
| **D. NodeContext 方法** | `base_v2.py` | 单一入口 | 方法是同步的，需要改成异步 |

---

### 方案 A: 在 app.py 中判断

**位置**：`app.py` 的 `generate_action_stream_langchain` 函数，在下载文件之后

```python
# app.py

# ===== 下载 attached_files 从 S3 =====
attached_files = data.get("attached_files", [])
if attached_files and project_id:
    # 下载文件...
    
    # ===== 新增：判断是否需要加载文件 =====
    need_files = await should_include_attached_files(
        query=data["query"],
        history_md=milestone_history_md,  # 问题：此时还没生成
        file_names=[f.get("name") for f in attached_files],
    )
    if not need_files:
        data["attached_files"] = []  # 清空，后续不会加载
```

**问题**：
- `milestone_history_md` 在后面才生成，此时没有历史上下文
- 需要调整代码顺序，先生成 history 再判断

**评估**：⭐⭐ 可行但需要重构

---

### 方案 B: 在 flow_processor.step() 中判断

**位置**：`flow_processor.py` 的 `step()` 方法，构建 NodeContext 之前

```python
# flow_processor.py

async def step(self, ..., attached_files=None):
    # ...
    
    # ===== 新增：判断是否需要加载文件 =====
    if attached_files:
        history_md = self._generate_history_md()  # 需要新增方法
        need_files = await should_include_attached_files(
            query=query,
            history_md=history_md,
            file_names=[f.get("name") for f in attached_files],
        )
        if not need_files:
            attached_files = None
    
    # 构建 NodeContext
    ctx = NodeContext(
        ...,
        attached_files=attached_files,
    )
```

**优点**：
- 有完整的上下文（可以访问 RuntimeState）
- 单一入口，所有节点类型都经过这里

**缺点**：
- 需要提前生成 history_md

**评估**：⭐⭐⭐ 推荐

---

### 方案 C: 在 Handler 层判断

**位置**：各个 Handler 的 `execute()` 方法或辅助方法中

#### GUI Handler

```python
# gui_v2/handler_v2.py

async def _convert_to_gui_context(self, ctx: V2NodeContext) -> GUINodeContext:
    history_md = ctx.get_history_md()
    
    # ===== 新增：判断是否需要加载文件 =====
    attached_files_content = ""
    if ctx.attached_files:
        need_files = await should_include_attached_files(
            query=ctx.query,
            history_md=history_md,
            file_names=[f.get("name") for f in ctx.attached_files],
        )
        if need_files:
            attached_files_content = ctx.get_attached_files_content()
    
    return GUINodeContext(
        ...,
        attached_files_content=attached_files_content,
    )
```

#### Tool Use Handler

```python
# tool_use/handler.py

async def execute(self, ctx: NodeContext):
    # ...
    
    # ===== 新增：判断是否需要加载文件 =====
    attached_files_content = ""
    if ctx.attached_files:
        need_files = await should_include_attached_files(
            query=ctx.query,
            history_md=history_md,
            file_names=[f.get("name") for f in ctx.attached_files],
        )
        if need_files:
            attached_files_content = ctx.get_attached_files_content()
```

**优点**：
- 已经是异步环境，无需改变方法签名
- 改动局部，影响范围小

**缺点**：
- 需要改两个文件（GUI Handler 和 Tool Use Handler）
- 如果后续新增 Handler，需要记得加判断逻辑

**评估**：⭐⭐⭐ 推荐

---

### 方案 D: 在 NodeContext.get_attached_files_content() 中判断

**位置**：`base_v2.py` 的 `get_attached_files_content()` 方法

```python
# base_v2.py

async def get_attached_files_content(self, ...):  # 改成异步
    if not self.attached_files:
        return ""
    
    # ===== 新增：判断是否需要加载文件 =====
    history_md = self.get_history_md()
    need_files = await should_include_attached_files(
        query=self.query,
        history_md=history_md,
        file_names=[f.get("name") for f in self.attached_files],
    )
    if not need_files:
        return ""
    
    # 继续原有的文件读取逻辑...
```

**优点**：
- 单一入口，所有调用方自动生效
- 逻辑内聚

**缺点**：
- 需要把方法改成异步（`async def`）
- 所有调用方都需要改成 `await ctx.get_attached_files_content()`

**评估**：⭐⭐ 改动较大

---

## 4. 推荐方案

### 推荐：方案 B（flow_processor.step）或 方案 C（Handler 层）

| 维度 | 方案 B | 方案 C |
|------|--------|--------|
| 改动范围 | 1 个文件 | 2 个文件 |
| 代码复用 | 单一入口 | 需要在两处加判断 |
| 扩展性 | 新 Handler 自动生效 | 新 Handler 需要手动加 |
| 实现复杂度 | 中 | 低 |

**如果追求代码整洁**：选方案 B
**如果追求最小改动**：选方案 C

---

## 5. 新增文件

无论选择哪个方案，都需要新增一个路由判断模块：

```
useit_ai_run/utils/attached_files_router.py
```

```python
"""
Attached Files 智能路由

使用小模型判断当前请求是否需要加载附件文件内容。
"""

async def should_include_attached_files(
    query: str,
    history_md: str,
    file_names: List[str],
    model: str = "gpt-4o-mini",
    api_keys: Optional[Dict[str, str]] = None,
) -> bool:
    """
    判断当前请求是否需要加载附件文件
    
    Args:
        query: 用户当前查询
        history_md: 任务历史摘要
        file_names: 附件文件名列表
        model: 使用的模型
        api_keys: API 密钥
        
    Returns:
        是否需要加载文件
    """
    # 实现...
```

---

## 6. 待确认问题

1. **选择哪个实现位置？** 方案 B 还是 方案 C？
2. **判断模型**：使用 `gpt-4o-mini` 还是其他模型？
3. **缓存策略**：同一个 task_id 的判断结果是否需要缓存？
4. **降级策略**：如果判断模型调用失败，默认加载还是不加载？

---

## 7. 参考

- OpenAI Routing: https://platform.openai.com/docs/guides/routing
- Anthropic Tool Use: https://docs.anthropic.com/claude/docs/tool-use
