# 项目文件结构说明

## 📁 项目结构

```
excel_executor/
├── 📄 入口文件
│   └── iterative_pipeline.py          # 主入口：多轮迭代 Excel 自动化管道 (JSON-based)
│
├── 🔧 核心模块
│   ├── stage1_analyzer.py             # Stage 1: 截图分析，输出 JSON 格式操作
│   ├── json_executor.py               # Stage 2: JSON 解析 + PowerShell 模板执行 (NEW)
│   ├── executor.py                    # 代码执行引擎 (PowerShell/Python)
│   ├── excel_screenshot.py            # Excel 截图捕获
│   └── excel_validator.py             # Excel 数据验证 (收敛检查)
│
├── 🤖 LLM 模块
│   └── llm/
│       ├── run_llm.py                 # LLM 调用接口 (支持 GPT-4/GPT-5)
│       ├── llm_utils.py               # LLM 工具函数
│       └── load_api_key.py            # API 密钥加载
│
├── ⚙️ 配置和模板
│   ├── config/
│   │   └── api_keys.json              # API 密钥配置
│   ├── prompt_template_new.md         # JSON 输出提示词模板 (当前使用)
│   └── ps_template/                   # PowerShell 操作模板目录
│       ├── change_rate.ps1            # 修改比降操作模板
│       └── add_drop.ps1               # 添加跌水操作模板
│
├── 📂 工作目录
│   ├── test_space/                    # Excel 文件目录
│   │   └── test.xlsx                  # 测试 Excel 文件
│   └── conv_his/                      # 迭代历史输出目录
│       ├── screenshot_*.png           # Excel 截图文件
│       ├── action_json_*.json         # LLM 输出的 JSON 操作 (NEW)
│       ├── excel_code_*.ps1           # 填充后的 PowerShell 脚本
│       └── iteration_summary.json     # 迭代总结
│
│
└── 📚 文档
    ├── USAGE.md                       # 使用说明
    ├── PROJECT_STRUCTURE.md           # 本文件
    └── examples/
        └── usage_examples.md          # 使用示例
```

---

## 🚀 入口文件

### 主入口：`iterative_pipeline.py`

**功能**：JSON-based 多轮迭代 Excel 自动化管道，自动修改 Excel 直到满足收敛条件。

**架构特点**：
- **单阶段方法**：LLM 只做分析，输出结构化 JSON
- **模板驱动**：使用固定的 PowerShell 模板，只填充参数
- **更快更便宜**：每轮只需 1 次 LLM 调用 (旧版需 2 次)
- **更可靠**：避免代码生成的幻觉问题

---

### 使用方式

#### 方式 1：直接运行（使用内置 main 函数）

```bash
python iterative_pipeline.py
```

**默认配置**：
- Excel 文件：`test_space/test.xlsx`
- 输出目录：`conv_his/`
- 最大迭代次数：5 轮
- LLM 模型：`gpt-5.1`
- 收敛条件：J 列所有值满足 `-0.5 < x < 2`

#### 方式 2：作为模块导入使用

```python
from pathlib import Path
from iterative_pipeline import IterativeExcelPipeline
from llm.load_api_key import load_api_keys

# 加载 API 密钥
api_keys = load_api_keys()

# 创建管道
pipeline = IterativeExcelPipeline(
    workspace_dir=Path("test_space"),      # Excel 文件目录
    conversation_dir=Path("conv_his")      # 输出目录
)

# 运行迭代管道
result = pipeline.run_iterative_pipeline(
    excel_file_path="test_space/test.xlsx",
    max_iterations=5,                      # 最多 5 轮
    llm_model="gpt-5.1",                  # 或 "gpt-5.1"
    api_keys=api_keys
)

# 检查结果
if result["success"]:
    if result["converged"]:
        print(f"✓ 成功收敛，共 {result['total_rounds']} 轮")
    else:
        print(f"✗ 未收敛，共 {result['total_rounds']} 轮")
else:
    print(f"✗ 失败: {result.get('error')}")
```

---

## 🔄 每轮迭代步骤 (NEW JSON-based 流程)

### 1. **Stage 1 - JSON 分析** (`stage1_analyzer.py`)

**输入**：
- Excel 截图
- `prompt_template_new.md` (动态注入变量)
  - `{N}`: 当前轮次
  - `{total_rows}`: 表格总行数

**处理流程**：
1. 打开 Excel 并截图 → `conv_his/screenshot_{N}.png`
2. 读取表格总行数 (通过 `ExcelDataValidator`)
3. 加载并填充提示词模板
4. 调用 LLM (GPT-5.1 或 gpt-5.1) 分析截图
5. 获取 JSON 格式的操作指令

**输出**：
```json
{
  "action": "modify_slope" 或 "add_drop",
  "params": {
    "target_row": 15,
    "slope_value": 0.005,
    "end_row": 40
  },
  "reasoning": "中文解释"
}
```
- 保存到：`conv_his/action_json_{N}.json`

---

### 2. **Stage 2 - 模板执行** (`json_executor.py`)

**输入**：
- Stage 1 输出的 JSON
- PowerShell 模板 (`ps_template/change_rate.ps1` 或 `add_drop.ps1`)

**处理流程**：
1. **解析 JSON**
   - 提取 `action_type` 和 `params`
   - 验证参数合法性 (类型、范围、slope 值)

2. **填充模板**
   ```python
   # 例如 modify_slope:
   $targetRow = 15        # 从 JSON 中提取
   $endRow    = 40        # 从 JSON 中提取
   $newSlope  = 0.005     # 从 JSON 中提取
   ```

3. **包装完整脚本**
   - 添加 Excel COM 连接代码
   - 添加保存和关闭代码

4. **执行 PowerShell**
   - 通过 `executor.py` 安全执行
   - 超时控制、错误捕获

**输出**：
- 填充后的脚本保存到：`conv_his/excel_code_{N}.ps1`
- 执行结果：成功/失败 + 错误信息

---

### 3. **验证收敛** (`excel_validator.py`)

**流程**：
1. 读取 Excel J 列所有数据
2. 检查是否所有值满足：`-0.5 ≤ J ≤ 2.0`
3. 返回验证结果：
   ```python
   {
       "converged": True/False,
       "total_rows": 50,
       "invalid_rows": 3,
       "invalid_values": [(行号, J值), ...]
   }
   ```

**收敛判断**：
- ✅ **收敛**：所有 J 值在范围内 → 停止迭代
- ❌ **未收敛**：存在超标值 → 继续下一轮
- ⚠️ **达到上限**：5 轮后仍未收敛 → 停止并报告

---

## 📋 PowerShell 模板说明

### `ps_template/change_rate.ps1` - 修改比降操作

**用途**：在指定行设置"接消力池"控制点，调整坡度

**占位符**：
```powershell
$targetRow = ___    # 控制点行号
$endRow    = ___    # 生效截止行号
$newSlope  = ___    # 新坡度值 (0.01/0.005/0.002/0.001)
```

**操作步骤**：
1. 设置 A 列为 "接消力池"，背景红色
2. 设置 K 列为新坡度值
3. 设置 F 列公式：`="1/"&ROUND(1/K,0)`
4. 将 K 值复制到 end_row 范围

---

### `ps_template/add_drop.ps1` - 添加跌水操作

**用途**：在指定行插入 2.2 米垂直跌水

**占位符**：
```powershell
$i = ___    # 跌水所在行号
```

**操作步骤**：
1. 设置 A 列为 "跌水2.2"，背景橙色
2. 在下一行插入新行
3. 设置新行 C 列：`=C(i)+3`
4. 设置新行 G 列：`=G(i)-2.2`
5. 复制 D-F, J-K 列公式
6. 更新下一行 G 列公式

---

## 🔄 新旧架构对比

| 维度 | 旧架构 (两阶段) | 新架构 (JSON-based) |
|------|----------------|-------------------|
| **LLM 调用** | 2 次/轮 (分析+代码生成) | 1 次/轮 (只分析) |
| **Stage 1 输出** | `modify_prompt_{N}.txt` | `action_json_{N}.json` |
| **Stage 2 方式** | LLM 生成完整 PowerShell | 填充固定模板 |
| **模板位置** | 硬编码在 `stage2_executor.py` | `ps_template/*.ps1` 文件 |
| **可维护性** | 低 (需修改代码) | 高 (直接改模板文件) |
| **可靠性** | 中 (代码生成可能出错) | 高 (模板固定) |
| **成本** | 高 (~2x token) | 低 (~1x token) |
| **速度** | 慢 (两次 API 调用) | 快 (一次 API 调用) |
| **调试难度** | 难 (需分析生成代码) | 易 (直接看 JSON 参数) |

---

## 📊 输出文件说明

### `conv_his/` 目录内容

每次运行会在 `conv_his/` 生成以下文件：

```
conv_his/
├── screenshot_1.png              # 第 1 轮截图
├── action_json_1.json            # 第 1 轮 JSON 操作
├── excel_code_1.ps1              # 第 1 轮填充后的脚本
├── screenshot_2.png              # 第 2 轮截图
├── action_json_2.json            # 第 2 轮 JSON 操作
├── excel_code_2.ps1              # 第 2 轮填充后的脚本
├── ...
└── iteration_summary.json        # 完整执行摘要
```

### `action_json_{N}.json` 示例

```json
{
  "action": "modify_slope",
  "params": {
    "target_row": 15,
    "slope_value": 0.005,
    "end_row": 40
  },
  "reasoning": "第20-35行J值持续>2，在上游第15行将坡度从0.01降为0.005"
}
```

### `iteration_summary.json` 示例

```json
{
  "timestamp": "2025-01-26 14:30:00",
  "total_rounds": 3,
  "converged": true,
  "total_time": 45.2,
  "iterations": [
    {
      "round": 1,
      "stage1": {
        "success": true,
        "prompt_file": "conv_his/action_json_1.json",
        "token_usage": {"gpt-5.1": 1500}
      },
      "stage2": {
        "success": true,
        "attempts": 1,
        "execution_time": 2.1
      },
      "validation": {
        "converged": false,
        "invalid_rows": 10
      }
    },
    ...
  ]
}
```

---

## 🛠️ 关键模块详解

### `json_executor.py` (NEW)

**核心类**：`JsonBasedExecutor`

**主要方法**：
- `parse_json()`: 解析 LLM 输出 (支持 markdown 包裹)
- `_validate_*_params()`: 严格参数验证
- `fill_template()`: 填充 PowerShell 模板
- `execute_from_json()`: 主入口方法

**特点**：
- ✅ 严格的参数验证 (类型、范围、合法值)
- ✅ 支持 JSON 提取 (纯 JSON 或 ```json 包裹)
- ✅ 自动保存填充后的脚本
- ✅ 复用 `executor.py` 的安全执行机制

---

### `stage1_analyzer.py` (MODIFIED)

**关键改动**：
- ✅ 切换到 `prompt_template_new.md`
- ✅ 动态注入变量 (`{N}`, `{total_rows}`)
- ✅ 强调 JSON 输出的 system prompt
- ✅ 保存为 `.json` 文件而非 `.txt`

---

### `prompt_template_new.md` (NEW)

**结构**：
1. **第一部分**：表格数据结构说明
2. **第二部分**：工程约束与目标
3. **第三部分**：操作模板详细说明
4. **第四部分**：决策分析流程
5. **第五部分**：JSON 输出格式 (严格遵守)

**动态变量**：
- `{N}`: 当前轮次 (1, 2, 3...)
- `{total_rows}`: 表格总行数

---

## 🚨 注意事项

1. **API 密钥配置**
   - 确保 `config/api_keys.json` 包含 `OPENAI_API_KEY`
   - GPT-5.1 需要专门的 API 访问权限

2. **Excel 文件路径**
   - 必须使用绝对路径或确保相对路径正确
   - Excel 必须可被 COM 访问 (Windows only)

3. **PowerShell 执行权限**
   - 确保系统允许运行 PowerShell 脚本
   - 脚本会使用 `-ExecutionPolicy Bypass` 标志

4. **错误恢复**
   - JSON 解析失败 → 自动进入下一轮迭代
   - PowerShell 执行失败 → 自动进入下一轮迭代
   - 只有严重错误才会终止整个管线

---

## 🔧 调试技巧

1. **查看 LLM 输出**
   ```bash
   cat conv_his/action_json_1.json
   ```

2. **查看填充后的脚本**
   ```bash
   cat conv_his/excel_code_1.ps1
   ```

3. **手动运行 PowerShell 脚本**
   ```powershell
   powershell -ExecutionPolicy Bypass -File conv_his/excel_code_1.ps1
   ```

4. **检查迭代历史**
   ```bash
   cat conv_his/iteration_summary.json | jq
   ```

---

## 📖 相关文档

- [USAGE.md](USAGE.md) - 详细使用说明
- [prompt_template_new.md](prompt_template_new.md) - JSON 提示词模板
- [ps_template/](ps_template/) - PowerShell 模板目录
