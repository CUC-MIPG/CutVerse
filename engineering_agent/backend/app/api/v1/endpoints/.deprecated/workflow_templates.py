"""
[DEPRECATED] Workflow Templates & Components API

这些端点已废弃，保留此文件仅供参考。

废弃原因：
- 工作流模板现在由前端或 AI_Run 服务管理
- 组件信息现在由 AI_Run 服务提供
"""

import json
from pathlib import Path
from fastapi import APIRouter

from app.services.workflow import (
    create_cua_then_rag_workflow,
    create_channel_comparison_workflow,
)

router = APIRouter()


@router.get("/workflow/templates")
async def get_workflow_templates():
    """
    [DEPRECATED] 获取可用的工作流模板
    """
    templates = []
    
    # 1. 从 workflow_templates 目录加载
    templates_dir = Path(__file__).parent.parent.parent.parent.parent / "workflow_templates"
    if templates_dir.exists():
        for json_file in templates_dir.glob("*.json"):
            try:
                with open(json_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    templates.append({
                        "id": json_file.stem,
                        "name": data.get("name", json_file.stem),
                        "description": data.get("description", ""),
                        "workflow": data,
                    })
            except Exception as e:
                print(f"Error loading template {json_file}: {e}")

    # 2. 加载旧的示例模板 (向后兼容)
    examples_dir = Path(__file__).parent.parent.parent.parent.parent / "services" / "workflow" / "examples"
    
    export_workflow = None
    export_json_path = examples_dir / "channel_comparison_export.json"
    if export_json_path.exists():
        with open(export_json_path, "r", encoding="utf-8") as f:
            export_workflow = json.load(f)

    # 检查 ID 是否冲突，避免重复
    existing_ids = {t["id"] for t in templates}
    
    if "cua_rag" not in existing_ids:
        templates.append({
            "id": "cua_rag",
            "name": "CUA + RAG 工作流 (Legacy)",
            "description": "先使用 Computer Use Agent 执行操作，再使用 RAG 生成报告",
            "workflow": create_cua_then_rag_workflow().to_dict(),
        })
        
    if "channel_comparison_legacy" not in existing_ids and "channel_comparison" not in existing_ids:
        templates.append({
            "id": "channel_comparison_legacy",
            "name": "渠道比选报告 (Legacy)",
            "description": "使用【91卫图助手】软件获取线路信息，通过RAG检索数据并生成比选报告",
            "workflow": create_channel_comparison_workflow().to_dict(),
        })
    
    if export_workflow and "channel_comparison_export" not in existing_ids:
        templates.append({
            "id": "channel_comparison_export",
            "name": "渠道比选报告 (带导出/Legacy)",
            "description": "生成渠道比选报告并导出为 Word 文档",
            "workflow": export_workflow,
        })
        
    return {"templates": templates}


@router.get("/workflow/components")
async def get_available_components():
    """
    [DEPRECATED] 获取可用的 Agent 和 Node 组件
    
    注意：这些组件现在由 AI_Run 服务提供，此端点仅返回元数据
    """
    components = {
        "agents": [
            {
                "name": "CUAAgent",
                "description": "Computer Use Agent，用于控制计算机执行操作",
                "config_schema": {
                    "provider": {"type": "string", "default": "openai"},
                    "model": {"type": "string", "default": "gpt-5.1"},
                },
            },
        ],
        "nodes": [
            {
                "name": "RAGNode",
                "description": "RAG 检索增强生成节点",
                "config_schema": {
                    "task_id": {"type": "string", "default": None},
                    "top_k": {"type": "integer", "default": 1},
                },
            },
        ],
    }
    return components
