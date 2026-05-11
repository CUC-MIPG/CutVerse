# Deprecated Code Archive

此目录包含已废弃的代码，保留供参考但不再使用。

## 目录结构

```
.deprecated/
├── ai/                          # AI 相关代码（已迁移到独立 repo）
│   ├── agent/                   # Agent 服务
│   │   ├── cua/                 # CUA Agent (OpenAI/Gemini)
│   │   ├── autocad/             # AutoCAD Agent
│   │   ├── cua_agent.py
│   │   └── general_agent.py
│   ├── nodes/                   # Node 服务
│   │   ├── rag_node/            # RAG 节点
│   │   └── export_node/         # 导出节点
│   ├── tools/                   # 工具
│   │   ├── autocad/             # AutoCAD 工具
│   │   └── excel/               # Excel 工具
│   └── prompts/                 # Prompt 模板
│       ├── agent/
│       ├── node/
│       └── workflow/
├── workflow_legacy/             # 旧版工作流
│   ├── executor_original.py     # 旧执行器
│   ├── models.py                # 旧模型
│   └── planner.py               # 工作流优化器 (使用 LLM)
├── workflow_orchestration/      # 工作流编排测试
├── scripts/                     # 旧脚本
├── tests/                       # 旧测试文件
└── docs/                        # 旧文档
```

## 迁移说明

### AI 功能迁移

所有 AI 推理功能已迁移到独立的 AI_Run 服务：
- CUA Agent → AI_Run `/generate_action_stream_langchain`
- RAG Node → AI_Run
- 工作流优化 (Planner) → AI_Run

### Backend 保留功能

Backend 现在专注于：
1. **API 网关** - 向 AI_Run 服务发请求，转发消息给前端
2. **文件管理** - S3 文件上传/同步、项目文件管理
3. **认证/权限** - Supabase JWT 验证
4. **Demo Parser 集成** - 视频分析

## 恢复说明

如果需要恢复某些功能，可以将对应目录移回原位置：

```bash
# 恢复 Agent
mv .deprecated/ai/agent app/services/agent

# 恢复 Nodes
mv .deprecated/ai/nodes app/services/nodes

# 恢复 Prompts
mv .deprecated/ai/prompts app/prompts
```

然后更新相关的 `__init__.py` 和 `main.py` 中的导入。

---

*迁移时间: 2026-01-12*
