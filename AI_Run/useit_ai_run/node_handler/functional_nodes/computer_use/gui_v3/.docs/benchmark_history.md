# Benchmark Planner — 本地 History 持久化方案

## 背景与问题

多轮对话模型（UITars、Qwen-VL 等）每步推理时需要携带过去若干步的截图和文本输出。原始实现把这些数据存在 Agent 对象的内存属性里，在多 worker 部署场景下，不同请求可能落在不同进程，导致历史丢失。

**解决方案：** 每步推理前从本地文件系统读取历史，推理完成后将更新的历史写回磁盘。所有历史管理逻辑集中在 **Planner 层**，Agent 本身不改动。

---

## 本地目录结构

历史文件存放在当前 workflow run 的日志目录下，新建 `benchmark/` 子目录：

```
logs/useit_ai_run_logs/
└── {timestamp}_{endpoint}_tid_{workflow_run_id}/     ← RunLogger.workflow_dir
    ├── workflow_info.json
    ├── stream_messages.jsonl
    ├── node_{type}_{id}/
    │   └── step_{NNN}/
    └── benchmark/                                     ← benchmark 专属目录
        ├── uitars_history.json                        ← 文本历史（每步覆盖写）
        └── images/
            ├── image_001.png                          ← 第 1 步截图
            ├── image_002.png                          ← 第 2 步截图
            └── ...
```

| 数据 | 路径 | 更新策略 |
|---|---|---|
| 文本历史 JSON | `benchmark/uitars_history.json` | 每步**覆盖写**（最新状态） |
| 截图图像 | `benchmark/images/image_{step:03d}.png` | 每步**追加**一张，不修改已有文件 |

---

## 路径构建

```python
import os
# run_logger.workflow_dir 由 RunLogger 管理（包含 tid_{workflow_run_id}）
local_benchmark_dir = os.path.join(run_logger.workflow_dir, "benchmark")
```

`local_benchmark_dir` 在创建 `BenchmarkPlanner` 时传入：

```python
from .benchmark.planner import BenchmarkPlanner

planner = BenchmarkPlanner(
    model=...,
    api_keys=...,
    profile=...,
    os_name=...,
    node_id=...,
    local_benchmark_dir=local_benchmark_dir,   # ← 新增参数
)
```

---

## `uitars_history.json` 数据结构

```json
{
  "step_count": 3,
  "thoughts": [
    "The screen shows the desktop...",
    "Now I can see Chrome opened..."
  ],
  "actions": [
    ["import pyautogui\n..."],
    ["DONE"]
  ],
  "observations": [
    {"screenshot": null, "accessibility_tree": null},
    {"screenshot": null, "accessibility_tree": null}
  ],
  "history_responses": [
    "<think>...</think>\nThought: ...\nAction: click(...)",
    "<think>...</think>\nThought: ...\nAction: finished(...)"
  ],
  "history_image_keys": [
    ".../benchmark/images/image_001.png",
    ".../benchmark/images/image_002.png",
    ".../benchmark/images/image_003.png"
  ]
}
```

- `history_images`（base64）**不**写入 JSON，避免文件膨胀
- `observations` 中的 `screenshot` 字段存 `null`（bytes 不序列化）
- `history_image_keys` 仅作调试用，**step_count 以 images/ 目录实际文件数为准**

---

## 每步执行流程（Load → Run → Save）

```
┌──────────────────────────────────────────────────────────────────┐
│  plan() 被调用                                                    │
│                                                                  │
│  1. LOAD（从本地读取）                                            │
│     ├─ 读取 benchmark/uitars_history.json                        │
│     │   → 恢复 thoughts / actions / observations /               │
│     │     history_responses                                      │
│     ├─ os.listdir("benchmark/images/") → sorted PNG 列表         │
│     │   → step_count = len(image_files)  ← 本地文件是权威来源    │
│     └─ 读取最后 history_n 张图片                                 │
│         → base64 编码，填入 agent.history_images                 │
│                                                                  │
│  2. RUN（执行 Agent）                                             │
│     └─ agent.predict(instruction, obs)                           │
│         → 内部追加当前截图到 history_images                      │
│         → 返回 prediction 和 actions                             │
│                                                                  │
│  3. SAVE（写回本地）                                              │
│     ├─ shutil.copy2(screenshot_path, images/image_{N+1:03d}.png) │
│     ├─ 由 step_count 重建 history_image_keys（无需重新扫描）      │
│     └─ 覆盖写 uitars_history.json（含最新文本历史）              │
└──────────────────────────────────────────────────────────────────┘
```

### 关键设计决策

| 操作 | 策略 | 原因 |
|---|---|---|
| 读取文本 JSON | 直接读文件 | 每步都覆盖写，直接读即为最新版本 |
| 获取 step_count | `os.listdir` + `sorted` | 本地文件数量是真实步数的权威来源 |
| 读取历史图片 | 直接 `open()` 读取 | 历史图片写入后不再修改，直接读取安全 |
| 构建 image_keys | 由 step_count 推算 | 避免 SAVE 阶段重复扫描目录 |

---

## Planner 接入规范（接入其他模型时参考）

新模型的 Planner 需要在构造函数接收 `local_benchmark_dir` 参数：

```python
class XxxBenchmarkPlanner:
    def __init__(self, agent, os_name="Windows", node_id="",
                 local_benchmark_dir: Optional[str] = None, ...):
        self._local_benchmark_dir = local_benchmark_dir

    @property
    def _local_enabled(self) -> bool:
        return bool(self._local_benchmark_dir)

    def _load_history_local(self) -> int:
        """
        1. 读 benchmark/{model}_history.json → 恢复文本历史到 agent 属性
        2. os.listdir("images/") → step_count = len(sorted_pngs)
        3. 读最后 history_n 张图 → base64 → agent.history_images
        返回 step_count
        """
        ...

    def _save_history_local(self, screenshot_path: str, step_count: int) -> None:
        """
        1. shutil.copy2(screenshot_path, images/image_{step_count+1:03d}.png)
        2. 由 step_count 重建 history_image_keys 列表
        3. 覆盖写 {model}_history.json
        """
        ...

    async def plan(self, screenshot_path, ...) -> UnifiedPlannerOutput:
        if self._local_enabled:
            loop = asyncio.get_event_loop()
            step_count = await loop.run_in_executor(None, self._load_history_local)
        else:
            step_count = 0
        # ... agent.predict() ...
        if self._local_enabled:
            try:
                await loop.run_in_executor(
                    None, self._save_history_local, screenshot_path, step_count
                )
            except Exception as exc:
                _logger.warning(f"Local history save failed: {exc}")
        return self._to_unified_output(...)
```

### 各模型的 history 字段差异

不同模型 Agent 的内存 history 字段名称可能不同：

| 模型 | JSON 键 | Agent 属性 |
|---|---|---|
| UITars | `thoughts` / `actions` / `observations` / `history_responses` | `agent.thoughts` / `.actions` / `.observations` / `.history_responses` |
| Qwen-VL / 其他 | 根据 Agent 实现定义 | 对应 Agent 属性 |

只有 `history_images`（base64）不写入 JSON，其余所有文本字段均序列化存储。

---

## 实现文件

| 文件 | 职责 |
|---|---|
| `benchmark/mm_agent/uitars15/uitars15_planner.py` | UITars 的完整实现参考 |
| `benchmark/mm_agent/{model}/{model}_planner.py` | 其他模型按上述规范实现 |
| `benchmark/planner.py` | dispatcher，接收并透传 `local_benchmark_dir` |
| `useit_ai_run/utils/run_logger.py` | `RunLogger.workflow_dir` 即为父目录 |
