# 03. Agent Core & Chat - 产品需求文档

**小组**: Agent Core & Chat Team
**涉及模块**:
- Frontend: `ChatPanel`
- Backend: `agent_service`, `planner`, `memory`
- Data: `drawing_templates`, `spec_definitions`

## 1. 概述
本小组负责打造 Agent 的“大脑”与沟通接口。核心职责是理解用户意图，调用领域知识，做出决策，并反馈结果。

## 2. 核心功能

### 2.1 多模态对话系统 (Chat Interface)
*   **UI 组件**: `ChatPanel.tsx`
    *   支持混合输入：文本 + 截图 + 文件引用。
    *   消息流渲染：区分“用户消息”、“Agent 思考”、“工具执行结果”、“系统通知”。
*   **交互逻辑**:
    *   支持中途打断（Interrupt）。
    *   支持由 Agent 主动发起询问（"请确认这个参数是否正确？"）。

### 2.2 智能体内核 (The Brain)
*   **感知 (Perception)**:
    *   结合 Vision Model (GPT-4o/Claude) 识别屏幕元素。
    *   OCR 读取 CAD 弹窗信息。
*   **记忆 (Memory)**:
    *   短期记忆：当前任务的操作步骤历史。
    *   长期记忆：存储常用的 CAD 绘图规范、用户偏好。
*   **决策循环 (Loop)**:
    *   Observe (看屏幕) -> Think (想下一步) -> Act (调工具) -> Verify (查结果)。

### 2.3 领域技能与数据 (Domain Skills)
*   **技能注册**:
    *   管理 AutoCAD 绘图能力的 JSON 配置文件。
    *   路径: `backend/data/drawing/_templates/`
*   **规格定义 (Specs)**:
    *   定义 `u_channel` 等构件的参数结构 (JSON Schema)。
    *   负责解析自然语言指令并填充这些参数结构。

## 3. 接口规范
*   `POST /agent/chat`: 发送消息（包含文本和附件 ID）。
*   `WS /agent/events`: 推送 Agent 的思考过程和状态变更。
*   `GET /skills/list`: 获取当前支持的绘图技能列表。

