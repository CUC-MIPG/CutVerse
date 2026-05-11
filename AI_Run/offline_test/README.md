# AI Run Server Testing

本目录包含用于测试 AI Run 服务器的工具和测试用例。

## 目录结构

```
server_testing/
├── README.md                    # 本文档
├── test_airun_offline.py       # 离线测试脚本
├── test_gxw.py                  # 其他测试文件
├── graph_logic_test/           # 图逻辑测试工作流
│   ├── graph.json              # 工作流定义
│   └── screenshots/            # 测试截图 (1.png - 11.png)
└── star_rail/                  # 星穹铁道测试工作流
    ├── graph.json              # 工作流定义
    ├── trace.json              # 追踪数据
    ├── deprecated_trace.json   # 废弃的追踪数据
    ├── icons/                  # 游戏图标资源
    └── original_image_*.png    # 原始测试图片
```

## 核心测试脚本

### test_airun_offline.py - 同步服务器测试

`test_airun_offline.py` 是用于测试同步版本服务器的离线测试脚本，支持两种测试模式：

1. **常规模式**：从工作流开始测试 `/generate_action` 端点
2. **检查点模式**：从特定节点测试 `/generate_action_from_checkpoint` 端点

#### 兼容性状态

✅ **当前可用** - 该脚本与当前的 app.py 完全兼容：
- 正确调用 `/generate_action` 端点 (app.py:420)
- 正确调用 `/generate_action_from_checkpoint` 端点 (app.py:456)
- 请求格式与服务器期望的格式匹配

### test_app_async_offline.py - 异步流式服务器测试

`test_app_async_offline.py` 是用于测试异步流式版本服务器的离线测试脚本，支持三种测试模式：

1. **流式模式**：测试 `/generate_action_stream` 端点 (Server-Sent Events)
2. **非流式模式**：测试 `/generate_action` 端点 (向后兼容)
3. **对比模式**：同时测试两个端点并对比结果 (默认)

#### 主要特性

✅ **实时 SSE 解析** - 支持 Server-Sent Events 流式数据解析：
- 实时接收推理过程 (`reasoning_delta`)
- 捕获工具调用 (`tool_call`)
- 收集元数据和令牌使用情况 (`metadata`)
- 检测工作流完成状态 (`workflow_complete`, `done`)

✅ **结果对比功能** - 自动对比流式和非流式结果：
- 动作一致性检查
- 令牌使用量对比
- 成本计算对比

✅ **完整兼容性** - 与 app_async.py 完全兼容：
- 正确调用 `/generate_action_stream` 端点 (app_async.py:98)
- 正确调用 `/generate_action` 端点 (app_async.py:231)
- 支持所有必需的请求字段

### 使用方法

#### 同步服务器测试 (test_airun_offline.py)

**1. 常规模式测试**

测试完整的工作流程，从头开始：

```bash
python test_airun_offline.py
```

使用自定义参数：

```bash
python test_airun_offline.py \
    --graph_dir "your_workflow_id" \
    --screenshots_dir "/path/to/screenshots" \
    --port 5000
```

**2. 检查点模式测试**

从特定节点开始测试工作流恢复功能：

```bash
python test_airun_offline.py \
    --checkpoint \
    --node_id "1754500965251" \
    --graph_dir "your_workflow_id"
```

完整的检查点测试示例：

```bash
python test_airun_offline.py \
    --checkpoint \
    --node_id "1754500965251" \
    --graph_dir "2e2929cb-f8c3-4c19-a218-873daeacf9bd" \
    --screenshots_dir "/home/ubuntu/workspace/gxw/AI_Run/server_testing/graph_logic_test" \
    --port 5000 \
    --test_logs_dir "/home/ubuntu/workspace/gxw/AI_Run/logs/test_logs"
```

#### 异步流式服务器测试 (test_app_async_offline.py)

**1. 对比模式测试 (默认)**

同时测试流式和非流式端点并对比结果：

```bash
python test_app_async_offline.py
```

使用自定义参数：

```bash
python test_app_async_offline.py \
    --graph_dir "your_workflow_id" \
    --screenshots_dir "/path/to/screenshots" \
    --port 8000
```

**2. 仅流式端点测试**

只测试 `/generate_action_stream` 端点：

```bash
python test_app_async_offline.py --streaming
```

**3. 仅非流式端点测试**

只测试 `/generate_action` 端点：

```bash
python test_app_async_offline.py --non-streaming
```

**4. 完整自定义测试示例**

```bash
python test_app_async_offline.py \
    --graph_dir "2e2929cb-f8c3-4c19-a218-873daeacf9bd" \
    --screenshots_dir "graph_logic_test/screenshots" \
    --port 8000 \
    --test_logs_dir "/home/ubuntu/workspace/gxw/AI_Run/logs/async_test_logs" \
    --streaming
```

### 命令行参数

#### test_airun_offline.py (同步服务器)

| 参数 | 默认值 | 描述 |
|------|--------|------|
| `--graph_dir` | `"2e2929cb-f8c3-4c19-a218-873daeacf9bd"` | 工作流目录/ID |
| `--screenshots_dir` | `"/home/ubuntu/workspace/gxw/AI_Run/.cache/test/infinite_screenshots"` | 测试截图目录 |
| `--port` | `5000` | 服务器端口 |
| `--test_logs_dir` | `"/home/ubuntu/workspace/gxw/AI_Run/logs/test_logs"` | 测试日志保存目录 |
| `--checkpoint` | `False` | 启用检查点模式 |
| `--node_id` | `None` | 检查点节点ID（检查点模式必需） |

#### test_app_async_offline.py (异步流式服务器)

| 参数 | 默认值 | 描述 |
|------|--------|------|
| `--graph_dir` | `"2e2929cb-f8c3-4c19-a218-873daeacf9bd"` | 工作流目录/ID |
| `--screenshots_dir` | `"graph_logic_test/screenshots"` | 测试截图目录 |
| `--port` | `8000` | 服务器端口 (app_async.py 默认端口) |
| `--test_logs_dir` | `"/home/ubuntu/workspace/gxw/AI_Run/logs/async_test_logs"` | 测试日志保存目录 |
| `--streaming` | `False` | 仅测试流式端点 |
| `--non-streaming` | `False` | 仅测试非流式端点 |

**注意：** 如果不指定 `--streaming` 或 `--non-streaming`，默认会测试两个端点并进行对比。

### 测试工作流

#### graph_logic_test

- **用途**：图逻辑测试
- **截图**：11张测试截图 (1.png - 11.png)
- **适用于**：测试基本的工作流逻辑

## 使用前准备

### 1. 启动服务器

#### 同步服务器 (app.py)

```bash
python app.py
```

服务器将在 `http://localhost:5000` 启动。

#### 异步流式服务器 (app_async.py)

```bash
python app_async.py
```

服务器将在 `http://localhost:8000` 启动。

### 2. 准备测试数据

确保以下目录和文件存在：

- 工作流定义文件：`/path/to/graph_database/{workflow_id}/graph.json`
- 测试截图目录：包含编号的 PNG 文件 (1.png, 2.png, ...)
- 日志目录：确保有写权限

### 3. 验证检查点（仅检查点模式）

使用检查点模式前，可以先验证检查点是否可用：

```bash
curl -X POST http://localhost:5000/task_progress/check_available_checkpoint \
-H "Content-Type: application/json" \
-d '{
    "workflow_id": "your_workflow_id",
    "node_id": "your_node_id"
}'
```

## 测试脚本工作原理

### 1. 请求处理流程

1. **加载截图**：从指定目录顺序加载 PNG 文件
2. **构建请求**：创建包含任务信息、截图和查询的 JSON 请求
3. **发送请求**：向服务器发送 POST 请求
4. **处理响应**：解析响应并保存结果
5. **流程控制**：根据响应类型决定是否继续下一张截图

### 2. 响应处理逻辑

- **flow-control-node**：重新发送同一张截图
- **其他节点类型**：移动到下一张截图
- **complete_flag=true**：结束测试

### 3. 日志和输出

测试过程中会生成：
- 详细的控制台日志
- 时间戳命名的响应 JSON 文件
- 错误追踪信息

## 常见问题和解决方案

### 1. 文件不存在错误

```
Screenshot file not found at: /path/to/screenshot.png
```

**解决方案**：
- 检查截图目录路径是否正确
- 确保截图文件存在且命名正确 (1.png, 2.png, ...)

### 2. 服务器连接失败

```
requests.exceptions.ConnectionError
```

**解决方案**：
- 确认服务器正在运行
- 检查端口号是否正确
- 验证防火墙设置

### 3. 检查点不存在

```
No session progress found for workflow_id: xxx, task_id: xxx
```

**解决方案**：
- 先运行常规模式生成检查点数据
- 使用 `/task_progress/check_available_checkpoint` 验证检查点
- 检查工作流ID和节点ID是否正确

### 4. JSON 解析错误

```
Could not parse response as JSON
```

**解决方案**：
- 检查服务器是否返回有效的 JSON
- 查看服务器日志确认是否有错误
- 验证请求格式是否正确

## 扩展测试用例

### 添加新的测试工作流

1. 在 `server_testing/` 下创建新目录
2. 添加 `graph.json` 工作流定义
3. 准备相应的测试截图
4. 更新测试脚本的默认参数或使用命令行参数指定

### 自定义测试参数

可以通过修改脚本中的以下变量来自定义测试：

```python
# 在 test_airun_offline.py 中
total_screenshots = 5              # 截图总数
max_requests_per_screenshot = 5    # 每张截图最大请求次数
query = "Set Up Challenge Target." # 测试查询
```

## 性能监控

测试脚本会记录以下性能指标：

- 总测试时间
- 每个请求的处理时间
- 令牌使用量和成本信息
- 服务器响应时间

这些信息保存在测试日志文件中，便于性能分析和优化。

## 异步流式测试特殊说明

### SSE 流式数据格式

`test_app_async_offline.py` 能够解析以下 Server-Sent Events (SSE) 事件类型：

```
data: {"type": "status", "content": "Processing..."}
data: {"type": "reasoning_delta", "content": "思考增量文本..."}
data: {"type": "reasoning_summary", "content": "思考摘要"}
data: {"type": "tool_call", "action": {...}}
data: {"type": "metadata", "content": {...}}
data: {"type": "workflow_complete", "content": {...}}
data: {"type": "done"}
```

### 流式测试优势

相比同步测试，异步流式测试提供：

- **实时监控**：可以观察推理过程的实时进展
- **更好的用户体验**：模拟真实的流式 UI 交互
- **调试能力**：可以在推理过程中检测问题
- **性能分析**：更精细的时间和资源使用统计

### 结果对比功能

当同时启用流式和非流式测试时，脚本会自动对比：

- ✅ **动作一致性**：确保两种模式产生相同的最终动作
- 📊 **令牌使用**：对比令牌消耗是否一致
- 💰 **成本计算**：验证成本计算的准确性
- ⚡ **性能差异**：分析两种模式的性能表现

### 超时和错误处理

异步测试使用更长的超时设置 (300 秒) 来适应：

- 流式数据的渐进传输特性
- 复杂推理过程的处理时间
- 网络连接的稳定性要求

### 日志文件区分

测试结果文件会根据模式自动命名：

```
response_streaming_{task_id}_screenshot{idx}_{timestamp}.json
response_non-streaming_{task_id}_screenshot{idx}_{timestamp}.json
```

## 安全注意事项

- 不要在生产环境中运行大量测试
- 注意 API 调用成本和令牌使用
- 定期清理测试日志以节省存储空间
- 确保测试数据不包含敏感信息
- 流式测试可能产生更多日志数据，注意存储空间管理