# 04. Workflow Orchestration - 产品需求文档

**小组**: Workflow Orchestration Team
**涉及模块**:
- Frontend: `WorkflowEditor`, `WorkflowOverview`
- Backend: `workflow_engine`, `planner`

## 1. 概述
本小组负责将 Agent 的思考过程结构化、可视化。让“黑盒”的 AI 变成“白盒”的工作流，允许人类专家在关键节点进行审查和干预。

## 2. 核心功能

### 2.1 动态规划器 (Dynamic Planner)
*   **任务拆解**:
    *   将 High-level Goal ("画U型渠") 拆解为有向无环图 (DAG) 或线性步骤。
    *   例：`Load Template` -> `Read Excel` -> `Draw Geometry` -> `Export PDF`。
*   **重规划 (Re-planning)**:
    *   当某一步骤失败时，自动生成新的修复路径，而不是直接报错退出。

### 2.2 可视化编辑器 (Workflow Visualizer)
*   **UI 组件**: `WorkflowEditor.tsx`
    *   以节点图 (Node Graph) 形式展示当前的执行计划。
    *   **实时状态**: 节点颜色代表状态 (Pending/Running/Success/Failed)。
    *   **数据流向**: 显示步骤之间的参数传递（如：Excel 读取的数据流向绘图节点）。

### 2.3 人机协作 (Human-in-the-loop)
*   **断点调试**:
    *   用户可以在特定节点设置“断点”，Agent 执行到此时暂停，等待确认。
*   **参数修正**:
    *   如果 Agent 提取的参数有误（如识别错尺寸），用户可在可视化界面直接修改参数值，然后让 Agent 继续执行。
*   **分步执行**: 支持 Step-over / Step-into 操作。

## 3. 接口规范
*   `GET /workflow/current`: 获取当前任务的执行计划图。
*   `POST /workflow/pause`: 暂停执行。
*   `POST /workflow/resume`: 恢复执行（可带修正后的参数）。
*   `POST /workflow/modify_node`: 修改特定节点的输入参数。

