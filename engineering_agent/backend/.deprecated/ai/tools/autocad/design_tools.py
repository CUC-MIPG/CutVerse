"""
CAD 绘图设计工具

使用 ProjectManager 管理绘图工作副本，支持：
1. 模板保护 - 原始模板在 _templates/ 目录只读
2. 会话隔离 - 每个 task_id 有独立工作区
3. 数据随命令传递 - 解决 Backend/LocalEngine 不同步问题
4. 通过 Handle 直接修改 AutoCAD 实体
"""

import os
import json
import httpx
from typing import Dict, Any, Optional, List
from langchain_core.tools import tool
from langchain_openai import ChatOpenAI
from langchain_core.runnables import RunnableConfig
from dotenv import load_dotenv

from app.services.project import ProjectManager
from app.utils.diff_tools import apply_search_replace_blocks

load_dotenv()

# Local Engine URL
LOCAL_ENGINE_URL = os.getenv("LOCAL_ENGINE_URL", "http://localhost:8000")

# 模板库根目录 (只读)
def _get_templates_dir() -> str:
    """获取模板库目录路径"""
    # backend/data/drawing/_templates
    backend_dir = os.path.dirname(
        os.path.dirname(
            os.path.dirname(
                os.path.dirname(
                    os.path.dirname(os.path.abspath(__file__))
                )
            )
        )
    )
    return os.path.join(backend_dir, "data", "drawing", "_templates")


def _get_system_prompt() -> str:
    """获取 LLM 系统提示词"""
    # backend/data/prompts/u_channel_design_system_prompt.md
    backend_dir = os.path.dirname(
        os.path.dirname(
            os.path.dirname(
                os.path.dirname(
                    os.path.dirname(os.path.abspath(__file__))
                )
            )
        )
    )
    path = os.path.join(backend_dir, "data", "prompts", "u_channel_design_system_prompt.md")
    try:
        with open(path, "r", encoding="utf-8") as f:
            return f.read()
    except:
        return "You are an AI assistant for AutoCAD design."


# 全局变量：当前会话的 task_id (由 Agent 设置)
_current_task_id: Optional[str] = None


def set_current_task_id(task_id: str):
    """设置当前任务 ID (由 Agent 在运行前调用)"""
    global _current_task_id
    _current_task_id = task_id
    print(f"[design_tools] Current task_id set to: {task_id}")


def get_current_task_id() -> Optional[str]:
    """获取当前任务 ID"""
    return _current_task_id


# ==================== Tools ====================

@tool
async def modify_design(
    user_requirements: str, 
    config: RunnableConfig, 
    template_name: str = "default"
) -> str:
    """
    Modifies the design of the drawing template based on the user's natural language requirements.
    Use this tool when the user asks to draw something NEW from scratch.
    
    Args:
        user_requirements: The user's request describing what to draw.
        template_name: The name of the template to use.
        
            **Template Selection Guide:**
            
            - "default" (默认模板): 
              用途: 自由绘图，从头绘制任意图形
              说明: 包含所有基本元素类型的示例（直线、圆、圆弧、多段线、文字、标注）
              使用方式: 根据用户需求完全替换模板内容
              **推荐用于大多数绘图任务**
            
            - "excavated_canal" (挖方渠道): 
              用途: 绘制 U 型渠断面图
              条件: H_地面 > H_渠顶 (地面在渠顶之上)
              
            - "cut_and_fill_canal" (半挖半填渠道): 
              用途: 绘制 U 型渠断面图
              条件: H_渠底 < H_地面 ≤ H_渠顶 (地面在渠道中间)
              
            - "fill_canal" (填方渠道): 
              用途: 绘制 U 型渠断面图
              条件: H_地面 ≤ H_渠底 (地面在渠底之下)
            
            **默认值**: "default"
            
        config: The configuration including callbacks for streaming.
    
    Returns:
        Success or error message.
    """
    task_id = get_current_task_id()
    
    print(f"\n{'#'*60}")
    print(f"[modify_design] 工具被调用")
    print(f"[modify_design] task_id: {task_id}")
    print(f"[modify_design] 用户需求: {user_requirements}")
    print(f"[modify_design] 模板名称: {template_name}")
    print(f"{'#'*60}")
    
    if not task_id:
        return "Error: No task_id set. Please create a task first."
    
    # 1. 获取 ProjectManager
    project = ProjectManager.get_or_create(task_id)
    
    # 2. 检查是否已有工作副本，没有则从模板初始化
    if not project.has_drawing_workspace():
        templates_dir = _get_templates_dir()
        print(f"[modify_design] 初始化绘图工作区，模板目录: {templates_dir}")
        
        if not project.init_drawing_from_template(template_name, templates_dir):
            return f"Error: Template '{template_name}' not found in {templates_dir}"
        
        print(f"[modify_design] 工作副本已从模板 '{template_name}' 初始化")
    else:
        print(f"[modify_design] 使用已有的工作副本")
    
    # 3. 读取工作副本作为上下文
    context = project.read_drawing_files_as_context()
    if not context:
        return "Error: Failed to read drawing files from workspace."
    
    print(f"[modify_design] 模板上下文加载成功，长度: {len(context)} 字符")
    
    # 4. 准备 LLM 调用
    system_prompt = _get_system_prompt()
    user_prompt = f"""用户需求：\n{user_requirements}\n\n下面是模板文件：\n{context}"""
    
    llm = ChatOpenAI(
        model="gpt-4.1", 
        temperature=0,
        streaming=True,
        callbacks=config.get("callbacks")
    )
    
    messages = [
        ("system", system_prompt),
        ("human", user_prompt)
    ]
    
    # 5. 调用 LLM 生成修改方案
    response = await llm.ainvoke(messages)
    full_text = response.content
    
    # 6. 应用修改到工作副本
    drawing_dir = project.get_drawing_dir()
    print(f"[modify_design] 应用修改到: {drawing_dir}")
    
    try:
        apply_search_replace_blocks(full_text, project_root=drawing_dir)
        return "Design modified successfully. Use replicate_drawing to draw it."
    except Exception as e:
        return f"Error applying design changes: {str(e)}"


@tool
def autocad_draw(template_name: str = "excavated_canal") -> Dict[str, Any]:
    """
    Retrieves the current drawing data and returns it for execution.
    Use this tool to actually draw the CAD elements after the design is finalized.
    
    The drawing data is returned directly in the response, so the local engine
    can execute it without needing to access any files.
    
    Args:
        template_name: The name of the template (used for initialization if no workspace exists).
        
            **Template Selection Guide (基于地面线在渠道断面中的相对位置):**
            
            - "excavated_canal" (挖方渠道): H_地面 > H_渠顶 (地面在渠顶之上)
            - "cut_and_fill_canal" (半挖半填): H_渠底 < H_地面 ≤ H_渠顶 (地面在渠道中间)
            - "fill_canal" (填方渠道): H_地面 ≤ H_渠底 (地面在渠底之下)
            
            **默认值**: "excavated_canal"
    
    Returns:
        A dictionary containing the 'command' and 'data' to be sent to the AutoCAD engine.
    """
    task_id = get_current_task_id()
    
    print(f"\n{'#'*60}")
    print(f"[autocad_draw] 工具被调用")
    print(f"[autocad_draw] task_id: {task_id}")
    print(f"[autocad_draw] 模板名称: {template_name}")
    print(f"{'#'*60}")
    
    if not task_id:
        return {"status": "error", "message": "No task_id set. Please create a task first."}
    
    # 1. 获取 ProjectManager
    project = ProjectManager.get_or_create(task_id)
    
    # 2. 检查是否已有工作副本，没有则从模板初始化
    if not project.has_drawing_workspace():
        templates_dir = _get_templates_dir()
        print(f"[replicate_drawing] 初始化绘图工作区，模板目录: {templates_dir}")
        
        if not project.init_drawing_from_template(template_name, templates_dir):
            return {"status": "error", "message": f"Template '{template_name}' not found."}
        
        print(f"[replicate_drawing] 工作副本已从模板 '{template_name}' 初始化")
    
    # 3. 读取绘图数据
    result_data = project.read_drawing_files()
    
    if not result_data:
        return {"status": "error", "message": "No drawing data found in workspace."}
    
    print(f"[replicate_drawing] 成功加载 {len(result_data)} 个绘图文件")
    for fname in result_data.keys():
        print(f"  ✓ {fname}")
    print(f"{'#'*60}\n")
    
    # 4. 返回完整的绘图数据 (数据随命令传递!)
    return {
        "command": "draw",
        "data": result_data,
        "message": f"Drawing data prepared from task {task_id}."
    }


@tool
def modify_entities(operations: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    通过 Handle 批量修改 AutoCAD 中的实体。
    Use this tool when you need to modify, delete, move, or copy existing CAD entities.
    
    IMPORTANT: You must have the entity handles from the current drawing context 
    (provided in the system prompt) before using this tool.
    
    Args:
        operations: List of operations to perform. Each operation is a dict with:
            - handle (str): The entity's handle (e.g., "2F8")
            - action (str): One of "modify", "delete", "move", "copy"
            - properties (dict, optional): For "modify" action, the properties to change:
                - For text: {"text": "新文字", "height": 3.0, "position": [x, y, z]}
                - For line: {"start": [x, y, z], "end": [x, y, z], "layer": "图层名"}
                - For circle: {"center": [x, y, z], "radius": 100}
                - For arc: {"center": [x, y, z], "radius": 100, "start_angle": 0, "end_angle": 90}
            - delta (list, optional): For "move"/"copy" actions, the displacement [dx, dy, dz]
    
    Example:
        operations = [
            {"handle": "2F8", "action": "modify", "properties": {"text": "底宽=800"}},
            {"handle": "2F9", "action": "delete"},
            {"handle": "2FA", "action": "move", "delta": [10.0, 20.0, 0.0]}
        ]
    
    Returns:
        {
            "status": "success" | "partial" | "error",
            "results": [{"handle": "...", "status": "success|error", "action": "..."}],
            "summary": {"success": N, "failed": M}
        }
    """
    print(f"\n{'#'*60}")
    print(f"[modify_entities] 工具被调用")
    print(f"[modify_entities] 操作数量: {len(operations)}")
    print(f"{'#'*60}")
    
    try:
        # 同步调用 Local Engine API
        import requests
        response = requests.post(
            f"{LOCAL_ENGINE_URL}/modify_entities",
            json={"operations": operations},
            timeout=30
        )
        
        if response.status_code == 200:
            result = response.json()
            print(f"[modify_entities] 完成: {result.get('summary', {})}")
            return result
        else:
            error_msg = f"Local Engine 返回错误: HTTP {response.status_code}"
            print(f"[modify_entities] {error_msg}")
            return {"status": "error", "message": error_msg}
            
    except requests.exceptions.ConnectionError:
        error_msg = f"无法连接到 Local Engine ({LOCAL_ENGINE_URL})，请确保 AutoCAD 本地引擎已启动"
        print(f"[modify_entities] {error_msg}")
        return {"status": "error", "message": error_msg}
    except Exception as e:
        error_msg = f"执行失败: {str(e)}"
        print(f"[modify_entities] {error_msg}")
        return {"status": "error", "message": error_msg}


# ==================== 辅助函数 ====================

def list_available_templates() -> list:
    """列出所有可用的模板"""
    templates_dir = _get_templates_dir()
    if not os.path.exists(templates_dir):
        return []
    
    templates = []
    for name in os.listdir(templates_dir):
        template_path = os.path.join(templates_dir, name)
        if os.path.isdir(template_path):
            # 检查是否有 JSON 文件
            json_files = [f for f in os.listdir(template_path) if f.endswith(".json")]
            if json_files:
                templates.append({
                    "name": name,
                    "files": len(json_files),
                    "path": template_path
                })
    
    return templates
