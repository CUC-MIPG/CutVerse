# UseIt AI Run - 智能工作流执行引擎

## 🎯 系统概述

UseIt AI Run 是一个基于 Flask 的智能工作流执行引擎，专门用于自动化复杂的多步骤任务。该系统通过解析工作流图（workflow graph），逐节点执行各类操作，包括 GUI 自动化、LLM 对话、条件判断、循环处理等，并支持断点续跑和完整的进度追踪。

### 🌟 核心特性

- **🔄 工作流执行**: 基于有向图的工作流定义和执行
- **🖥️ GUI 自动化**: 智能屏幕解析和操作执行
- **🤖 AI 集成**: 多种 LLM 模型支持（GPT-4o, Claude 等）
- **🔀 流程控制**: 条件分支、循环、人机协作
- **🔌 外部服务**: MCP 协议、文件系统、网页搜索等
- **💾 断点续跑**: 完整的检查点机制
- **📊 进度追踪**: 实时进度更新和历史记录

---

## 🏗️ 系统架构

### 架构分层

```
┌─────────────────────────────────────────────────────────────┐
│                     API 接口层                               │
│  Flask Server (app.py) - REST API 端点                     │
└─────────────────────────────────────────────────────────────┘
┌─────────────────────────────────────────────────────────────┐
│                   核心执行循环                               │
│  useit_loop.py - 工作流编排器                              │
└─────────────────────────────────────────────────────────────┘
┌─────────────────────────────────────────────────────────────┐
│                   工作流管理层                               │
│  FlowProcessor (状态机) + GraphManager (图管理)           │
└─────────────────────────────────────────────────────────────┘
┌─────────────────────────────────────────────────────────────┐
│                   节点处理器层                               │
│  NodeHandlerFactory + 各类型节点处理器                    │
└─────────────────────────────────────────────────────────────┘
┌─────────────────────────────────────────────────────────────┐
│                   AI 规划执行层                             │
│  Planner (规划) + Actor (执行)                             │
└─────────────────────────────────────────────────────────────┘
┌─────────────────────────────────────────────────────────────┐
│                   数据持久层                                 │
│  进度管理 + 检查点保存 + 会话缓存                           │
└─────────────────────────────────────────────────────────────┘
```

### 核心组件关系

```mermaid
graph TB
    A[Flask API] --> B[app_utils.py]
    B --> C[useit_loop.py]
    C --> D[FlowProcessor]
    C --> E[NodeHandlerFactory]
    D --> F[GraphManager]
    E --> G[各类节点处理器]
    G --> H[Planner/Actor]
    C --> I[ProgressUpdater]
    
    style C fill:#ff9999
    style D fill:#99ccff
    style E fill:#99ff99
    style H fill:#ffcc99
```

---

## 🗂️ 目录结构

```
useit_ai_run/
│
├── 📄 app_utils.py                    # 应用工具函数
│   ├── initialize_agent_components()   # 初始化所有组件
│   ├── validate_request()              # 请求验证
│   └── format_server_response()        # 响应格式化
│
├── 📁 loop/                           # 🔄 核心执行循环
│   ├── useit_loop.py                   # ⭐ 主循环编排器
│   └── node_inference/                 # 节点类型分发
│       ├── computer_use.py            # GUI 节点推理
│       ├── flow_control.py             # 控制流节点推理
│       ├── functional.py               # 功能节点推理
│       └── mcp_node.py                 # MCP 节点推理
│
├── 📁 workflow_management/            # 📊 工作流管理
│   ├── flow_processor.py               # ⭐ 流程状态机
│   ├── graph_manager.py                # ⭐ 图结构管理器
│   └── node_types.py                   # 节点类型定义
│
├── 📁 node_handler/                   # 🎯 节点处理器
│   ├── node_handler_factory.py         # ⭐ 处理器工厂
│   ├── logic_nodes/                    # 逻辑节点处理器
│   │   ├── start.py                    # 开始节点
│   │   ├── end.py                      # 结束节点
│   │   ├── loop.py                     # 循环节点
│   │   └── if_else.py                  # 条件分支节点
│   └── functional_nodes/               # 功能节点处理器
│       ├── llm_node/                   # LLM 节点
│       ├── mcp_node/                   # MCP 节点
│       ├── web_search_node/            # 网页搜索节点
│       └── human_in_the_loop/          # 人机协作节点
│
├── 📁 gui_agent/                      # 🖥️ GUI 自动化
│   ├── planner/                        # 规划器
│   │   ├── base_llm_planner.py         # ⭐ LLM 调用基类
│   │   ├── teachmode_planner.py        # GUI 规划器
│   │   ├── flowlogic_planner.py        # 流程逻辑规划器
│   │   └── tool_planner.py             # 工具规划器
│   ├── actor/                          # 执行器
│   │   ├── teachmode_actor.py          # ⭐ GUI 执行器
│   │   └── agents/                     # 多 Agent 实现
│   └── ui_parser/                      # UI 解析
│       └── gui_parser.py               # ⭐ 屏幕解析器
│
├── 📁 progress/                       # 💾 进度管理
│   └── progress_update.py              # ⭐ 进度更新器
│
├── 📁 session_progress/               # 📁 会话持久化
│   └── session_progress_utils.py       # ⭐ 进度持久化工具
│
├── 📁 external_service/               # 🔌 外部服务
│   ├── mcp_apis/                       # MCP 服务
│   └── file_system_apis/               # 文件系统
│
└── 📁 utils/                          # 🛠️ 工具库
    ├── logger_utils.py                 # ⭐ 日志工具
    ├── api_utils.py                    # API 密钥管理
    └── image_utils.py                  # 图像处理

配置文件:
config/
├── config.yaml                        # 运行时配置
└── api_keys.json                      # API 密钥

图例: ⭐ = 核心关键文件 | 📄 = 单个文件 | 📁 = 目录
```

---

## 🔄 执行流程

### 一次完整请求的生命周期

```mermaid
sequenceDiagram
    autonumber
    participant C as 客户端
    participant F as Flask API
    participant L as useit_loop
    participant FP as FlowProcessor
    participant NH as NodeHandler
    participant P as Planner/Actor
    
    C->>F: POST /generate_action
    F->>F: 验证 & 初始化
    F->>FP: 获取/创建 FlowProcessor
    F->>L: 调用 useit_loop()
    
    L->>FP: 获取当前活跃节点
    FP-->>L: (node_id, node_dict, state)
    
    L->>L: 判断节点类型
    L->>NH: 分发到对应处理器
    
    NH->>P: 调用 Planner/Actor
    P->>P: LLM 推理 / 执行操作
    P-->>NH: 返回结果
    
    NH-->>L: handler_result
    L->>FP: 处理结果 & 推进
    FP-->>L: next_node_id
    
    L-->>F: 标准化结果
    F->>F: 保存进度 & 检查点
    F-->>C: JSON 响应
```

### 节点类型分发

```mermaid
graph TD
    A[useit_loop 获取当前节点] --> B{判断节点类型}
    
    B -->|start/end/loop/if-else| C[控制流节点处理]
    B -->|computer-use| D[GUI 自动化处理]
    B -->|llm/search/hitl| E[功能节点处理]
    B -->|mcp| F[MCP 服务处理]
    
    C --> G[FlowLogicPlanner]
    D --> H[TeachModePlanner + Actor]
    E --> I[FunctionalToolPlanner]
    F --> J[MCP 服务调用]
    
    G --> K[逻辑决策结果]
    H --> L[GUI 操作指令]
    I --> M[功能执行结果]
    J --> N[服务调用结果]
    
    K --> O[更新状态 & 推进]
    L --> O
    M --> O
    N --> O
    
    style B fill:#ff9999
    style O fill:#99ff99
```

---

## 🎯 节点类型详解

### 控制流节点

| 节点类型 | 功能描述 | 处理器 |
|---------|---------|---------|
| **start** | 工作流开始节点 | StartNodeHandler |
| **end** | 工作流结束节点 | EndNodeHandler |
| **loop** | 循环容器节点 | LoopNodeHandler |
| **loop-start** | 循环迭代开始 | LoopStartNodeHandler |
| **loop-end** | 循环结束判断 | LoopEndNodeHandler |
| **if-else** | 条件分支节点 | IfElseNodeHandler |

### GUI 自动化节点

| 节点类型 | 功能描述 | 处理器 |
|---------|---------|---------|
| **computer-use** | 界面操作里程碑 | GUI 推理 + Actor 执行 |

**GUI 处理流程:**
1. **屏幕解析**: GUIParser 解析当前屏幕
2. **操作规划**: TeachModePlanner 生成操作计划
3. **执行操作**: TeachmodeActor 执行具体操作
4. **状态检查**: 验证操作完成情况

### 功能节点

| 节点类型 | 功能描述 | 处理器 |
|---------|---------|---------|
| **llm** | LLM 对话任务 | LLMNodeHandler |
| **web-search** | 网页搜索规划 | WebSearchNodeHandler |
| **human-in-the-loop** | 人机协作判断 | HumanInTheLoopNodeHandler |

### 外部服务节点

| 节点类型 | 功能描述 | 处理器 |
|---------|---------|---------|
| **mcp** | MCP 协议服务调用 | MCPNodeHandler |

---

## 🔧 关键功能

### 1. 循环机制

循环节点支持复杂的迭代逻辑：

```mermaid
graph LR
    A[loop 节点] --> B[设置循环上下文]
    B --> C[loop-start 节点]
    C --> D[循环体节点执行]
    D --> E[loop-end 节点]
    E -->|继续迭代| C
    E -->|跳出循环| F[后续节点]
```

**循环特性:**
- 自动迭代计数
- LLM 智能判断循环结束条件
- 循环状态隔离和管理

### 2. 条件分支

if-else 节点通过 LLM 智能判断分支:

```python
# 分支判断流程
1. 读取节点配置的分支选项
2. LLM 分析当前状态和截图
3. 选择合适的分支 edge_id
4. 更新状态并跳转到目标节点
```

### 3. 进度管理

完整的检查点机制支持断点续跑:

```
.cache/{workflow_id}/
├── full_progress.json        # 完整进度
└── {node_id}.json           # 节点检查点
```

**检查点功能:**
- 节点级别的状态保存
- 执行历史记录
- 错误恢复机制
- Markdown 历史生成

---

## 📊 配置与部署

### 配置文件

**config.yaml**
```yaml
# LLM 配置
llm_model: "gpt-4o"                    # 默认 LLM 模型
planner_screen_max_side_length: 1024   # 截图压缩尺寸

# 目录配置
cache_folder: ".cache"                 # 缓存目录
graph_database_dir: "graph_database"   # 工作流图目录
session_cache_root_dir: ".cache"       # 会话缓存根目录

# 外部服务
mcp_server_url: "http://localhost:8000" # MCP 服务器地址
```

**api_keys.json**
```json
{
    "OPENAI_API_KEY": "sk-...",
    "GOOGLE_API_KEY": "...",
    "ANTHROPIC_API_KEY": "...",
    "TAVILY_API_KEY": "tvly-..."
}
```

> 💡 **TAVILY_API_KEY**: 用于 Web Search 工具。可在 [tavily.com](https://tavily.com) 免费获取（1000次/月）。

### 启动服务

```bash
# 生产环境
python app.py

# 开发环境
python app_dev.py

# 指定端口
python app.py --port 5000
```

---

## 🚀 快速开始

### 1. 基本工作流调用

```python
import requests

# 执行工作流
response = requests.post('http://localhost:5000/generate_action', json={
    "task_id": "task-123",
    "workflow_id": "login-flow",
    "query": "登录到系统",
    "screenshot": "base64_encoded_screenshot"
})

result = response.json()
print(f"Action: {result['action']}")
print(f"Next Node: {result['next_node_id_to_process']}")
```

### 2. 从检查点恢复

```python
# 从指定节点恢复执行
response = requests.post('http://localhost:5000/generate_action_from_checkpoint', json={
    "task_id": "task-123",
    "workflow_id": "login-flow",
    "node_id": "login-step",
    "screenshot": "base64_encoded_screenshot"
})
```

### 3. 查看进度

```python
# 获取任务进度
response = requests.get(f'http://localhost:5000/progress/{task_id}')
progress = response.json()
print(f"Current Node: {progress['current_node_id']}")
print(f"Completed Nodes: {progress['completed_nodes']}")
```

---

## 🛠️ 开发指南

### 添加新节点类型

1. **创建节点处理器**
```python
# node_handler/functional_nodes/my_node.py
from node_handler.logic_nodes.base import BaseNodeHandler

class MyNodeHandler(BaseNodeHandler):
    def handle(self, planner, current_node, current_state, **kwargs):
        # 实现节点逻辑
        return {
            "Instruction": "执行结果",
            "is_node_completed": True,
            "current_state": {"key": "value"}
        }
```

2. **注册到工厂**
```python
# node_handler_factory.py
HANDLER_MAP = {
    "my-node": MyNodeHandler,
    # ...
}
```

3. **更新节点类型分组**
```python
# workflow_management/node_types.py
FUNCTIONAL_NODE_TYPES = {
    "my-node",
    # ...
}
```

### 扩展外部服务

1. 在 `external_service/` 下创建服务模块
2. 在 `config.yaml` 中添加配置项
3. 创建相应的功能节点处理器
4. 在工作流图中使用新服务节点

---

## 🔍 日志与调试

### 日志结构

```
logs/useit_ai_run_logs/{timestamp}_gen-act_tid_{task_id}/
└── {timestamp}_step{N}/
    ├── request.json      # 请求参数
    ├── response.json     # 返回结果
    ├── plan.json         # LLM 生成的计划
    └── screenshot.png    # 屏幕截图
```

### 调试技巧

**查看执行流程:**
```python
# 在 useit_loop.py 中查看日志
app_logger.logger.info(f"Processing node: {active_node_id}, type: {current_node_type}")
```

**检查节点状态:**
```python
# 在 FlowProcessor 中
print(flow_processor.node_states)
print(flow_processor.active_node_id)
print(flow_processor.execution_history)
```

**查看 LLM 交互:**
- 所有 Planner 会记录请求/响应到日志文件
- 包含完整的提示词和模型响应

---

## 🧪 测试

### 测试脚本

```bash
# 主要测试 (需要服务器运行)
python test_airun.py --graph_dir example_workflow \
                     --screenshots_dir ./screenshots \
                     --port 5000

# 离线测试
python test_airun_offline.py

# 服务器测试
cd server_testing && python run_tests.py
```

### 测试目录

```
server_testing/
├── example_graphs/          # 示例工作流图
├── screenshots/             # 测试截图
└── test_scripts/           # 测试脚本
```

---

## 📋 API 参考

### 主要端点

| 端点 | 方法 | 功能 |
|------|------|------|
| `/generate_action` | POST | 执行工作流节点 |
| `/generate_action_from_checkpoint` | POST | 从检查点恢复执行 |
| `/progress/<task_id>` | GET | 获取任务进度 |
| `/list_checkpoints/<workflow_id>` | GET | 列出检查点 |
| `/usage/<task_id>` | GET | 获取用量统计 |

### 响应格式

```json
{
    "action": {
        "type": "click",
        "target": "登录按钮",
        "coordinates": [100, 200]
    },
    "plan_details": {
        "reasoning": "需要点击登录按钮",
        "steps": ["点击按钮", "等待跳转"]
    },
    "processed_node_id": "login-step",
    "is_node_completed": true,
    "is_workflow_completed": false,
    "next_node_id_to_process": "fill-username",
    "token_usage": {
        "total_tokens": 150,
        "cost": 0.003
    }
}
```

---

## 🤝 贡献指南

### 提交规范

- **commit**: 简洁、祈使语气（如："add usage tracking", "fix checkpoint load"）
- **PR**: 说明目的、改动摘要、验证方法

### 开发流程

1. Fork 项目
2. 创建 feature 分支
3. 实现功能和测试
4. 提交 Pull Request
5. 代码审查和合并

---

## 📚 相关资源

### 文档链接

- **工作流图格式**: `graph_database/` 目录下的示例
- **提示词模板**: `gui_agent/prompt_templates/templates/`
- **配置参考**: `config/` 目录示例文件

### 外部依赖

- **Flask**: Web 服务框架
- **OpenAI/Anthropic**: LLM API 服务
- **Pillow**: 图像处理
- **Requests**: HTTP 客户端

---

## 📈 性能优化

### 优化建议

1. **截图压缩**: 使用 `planner_screen_max_side_length` 控制图像尺寸
2. **缓存策略**: 合理使用 UI 解析结果缓存
3. **LLM 调用**: 避免重复的模型请求
4. **并发处理**: 合理设计多任务并发机制

### 监控指标

- Token 使用量和成本
- 节点执行时间
- 错误率和重试次数
- 系统资源使用情况

---

## 🔒 安全考虑

### 安全措施

- API 密钥安全存储
- 输入验证和清理
- 日志敏感信息过滤
- 访问权限控制

### 最佳实践

- 定期更新 API 密钥
- 监控异常访问
- 备份重要数据
- 错误信息脱敏

---

## 📄 许可证

此项目遵循内部开源协议，仅供团队内部使用和开发。

---

## 📞 支持与联系

- **技术支持**: 联系开发团队
- **问题反馈**: 提交 Issue 到项目仓库
- **功能建议**: 通过 PR 或 Issue 提出

---

**最后更新**: 2025-11-05  
**版本**: v1.0  
**维护者**: UseIt AI Team