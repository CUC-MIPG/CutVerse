# 团队分工与文档导航图 (Team Map)

我们采用 **Feature Team (特性团队)** 模式进行开发，每个团队拥有端到端（Full-stack）的职责。

## 📂 团队与文档索引

| 团队 (Feature Team) | 核心职责 | 文档目录 | 关键交付物 |
| :--- | :--- | :--- | :--- |
| **01. Agent Desktop** | **虚拟环境与操控**<br>负责 Agent 的“身体”。提供稳定的虚拟机、RDP 远程控制、屏幕流传输及自动化部署。 | [`/docs/01_Agent_Desktop_Team/`](docs/01_Agent_Desktop_Team/) | - ScreenViewer 组件<br>- Local Engine 服务<br>- Bootstrap 脚本 |
| **02. File Explorer** | **文件系统**<br>负责打通本地与远程的文件传输。让用户能查看、上传、下载 Agent 的工作成果。 | [`/docs/02_File_Explorer_Team/`](docs/02_File_Explorer_Team/) | - FileExplorer 组件<br>- 文件上传/下载 API |
| **03. Agent Chat & Run** | **大脑与对话**<br>负责意图理解、视觉感知、领域技能(AutoCAD)的执行循环。 | [`/docs/03_Agent_Chat_Run_Team/`](docs/03_Agent_Chat_Run_Team/) | - ChatPanel 组件<br>- Agent Loop (Backend)<br>- Skill JSON Specs |
| **04. Workflow Orch** | **编排与协同**<br>负责将复杂任务结构化，提供可视化工作流编辑和人工介入能力。 | [`/docs/04_Workflow_Orchestration_Team/`](docs/04_Workflow_Orchestration_Team/) | - WorkflowEditor 组件<br>- Planner Service |

## 🚀 协作模式
1.  **独立迭代**: 每个目录下的 PRD 由对应团队负责维护。
2.  **接口契约**: 跨团队协作（如 Chat 团队需要调用 Desktop 团队的截图接口）需在各自的 API 文档中明确定义。
3.  **代码共存**: 虽然文档分开了，但代码仍在同一个 Monorepo 中，请遵守统一的 ESLint/Prettier 规范。



## Agent Hero Case
1. 信息搜集Agent (自动从网络构建数据库，类似爬虫，辅助数据分析)
2. 通用Excel数据分析Agent (Excel自动操作)
3. 文档修改Agent (Word自动修改排版，财务报表，合同，报告等)
4. 图纸绘制Agent (AutoCAD自动绘图)
5. 游戏代练
6. AI视频剪辑智能体
