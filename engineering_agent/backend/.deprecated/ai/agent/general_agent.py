import json
import asyncio
import os
import time
import httpx
from typing import Dict, Any, List, Optional, AsyncGenerator
from langchain_openai import ChatOpenAI
from langgraph.prebuilt import create_react_agent
from langchain_core.messages import SystemMessage, HumanMessage, AIMessageChunk, ToolMessage
from dotenv import load_dotenv
from langfuse import Langfuse
from langfuse.langchain import CallbackHandler as LangfuseCallbackHandler

# Import tools
from app.services.tools.autocad.design_tools import modify_design, autocad_draw, set_current_task_id, modify_entities
from app.services.tools.autocad.u_channel_tools import design_u_channel, list_u_channel_specs
from app.services.tools.excel.preliminary_engineering_calculations import preliminary_calculation
from app.services.tools.excel.excel_executor_tool import excel_text_executor
from app.prompts.agent.general import GENERAL_AGENT_SYSTEM_PROMPT
from app.services.project import ProjectManager

load_dotenv()

# Local Engine URL (用于获取 AutoCAD 图纸数据)
LOCAL_ENGINE_URL = os.getenv("LOCAL_ENGINE_URL", "http://localhost:8000")

# 工具显示名称映射
TOOL_DISPLAY_NAMES = {
    "modify_design": "修改设计参数",
    "autocad_draw": "AutoCAD 绘图",
    "preliminary_calculation": "初步工程计算",
    "modify_entities": "修改 CAD 实体",
    "excel_text_executor": "Excel 文件处理",
    "design_u_channel": "设计 U 型渠",
    "list_u_channel_specs": "查询 U 型渠规格",
}


async def fetch_autocad_drawing_data(only_visible: bool = True) -> Optional[Dict[str, Any]]:
    """
    从 Local Engine 获取当前 AutoCAD 图纸数据
    
    Returns:
        图纸数据字典，如果获取失败则返回 None
    """
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(
                f"{LOCAL_ENGINE_URL}/visible_drawing_data",
                params={"only_visible": only_visible}
            )
            if response.status_code == 200:
                return response.json()
            else:
                print(f"[GeneralAgent] 获取图纸数据失败: HTTP {response.status_code}")
                return None
    except httpx.ConnectError:
        print(f"[GeneralAgent] 无法连接到 Local Engine ({LOCAL_ENGINE_URL})，跳过图纸数据获取")
        return None
    except Exception as e:
        print(f"[GeneralAgent] 获取图纸数据异常: {e}")
        return None


def format_drawing_context(drawing_data: Dict[str, Any]) -> str:
    """
    将图纸数据格式化为 LLM 可理解的上下文字符串
    """
    if not drawing_data or drawing_data.get("status") != "success":
        return ""
    
    elements = drawing_data.get("elements", {})
    summary = drawing_data.get("summary", {})
    view_bounds = drawing_data.get("view_bounds", {})
    
    # 构建上下文
    context_parts = []
    context_parts.append("## 当前 AutoCAD 图纸状态")
    context_parts.append("")
    
    # 视图范围
    if view_bounds:
        context_parts.append(f"**可视区域**: ({view_bounds.get('min', [0,0])[0]:.2f}, {view_bounds.get('min', [0,0])[1]:.2f}) 到 ({view_bounds.get('max', [0,0])[0]:.2f}, {view_bounds.get('max', [0,0])[1]:.2f})")
    
    # 元素摘要
    context_parts.append(f"**元素总数**: {summary.get('total_count', 0)}")
    if summary.get("by_type"):
        type_info = ", ".join([f"{k}: {v}" for k, v in summary["by_type"].items() if v > 0])
        context_parts.append(f"**元素分布**: {type_info}")
    context_parts.append("")
    
    # 始终显示文字和标注的详情（这是最常被修改的）
    total = summary.get("total_count", 0)
    if total > 0:
        context_parts.append("### 图形元素详情（可通过 handle 修改）")
        context_parts.append("")
        
        # 文字元素（始终显示，这是最重要的）
        texts = elements.get("texts", [])
        if texts:
            context_parts.append(f"**文字** ({len(texts)} 个):")
            for t in texts[:30]:  # 显示更多文字
                pos = t.get('position', [0, 0, 0])
                context_parts.append(f"  - handle=`{t.get('handle')}`: \"{t.get('text')}\" (位置: {pos[0]:.1f}, {pos[1]:.1f})")
            if len(texts) > 30:
                context_parts.append(f"  - ... 还有 {len(texts) - 30} 个")
            context_parts.append("")
        
        # 标注（始终显示，包含尺寸信息）
        dimensions = elements.get("dimensions", [])
        if dimensions:
            context_parts.append(f"**标注** ({len(dimensions)} 个):")
            for d in dimensions[:20]:
                text = d.get('text') or f"{d.get('measurement', 0):.2f}"
                context_parts.append(f"  - handle=`{d.get('handle')}`: \"{text}\" ({d.get('type')})")
            if len(dimensions) > 20:
                context_parts.append(f"  - ... 还有 {len(dimensions) - 20} 个")
            context_parts.append("")
        
        # 直线（数量多时只显示摘要）
        lines = elements.get("lines", [])
        if lines:
            if len(lines) <= 20:
                context_parts.append(f"**直线** ({len(lines)} 条):")
                for l in lines[:10]:
                    start = l.get('start', [0,0,0])
                    end = l.get('end', [0,0,0])
                    context_parts.append(f"  - handle=`{l.get('handle')}`: ({start[0]:.1f},{start[1]:.1f}) → ({end[0]:.1f},{end[1]:.1f}), 图层: {l.get('layer')}")
                if len(lines) > 10:
                    context_parts.append(f"  - ... 还有 {len(lines) - 10} 条")
                context_parts.append("")
            else:
                context_parts.append(f"**直线**: {len(lines)} 条 *(数量较多，如需操作请描述位置)*")
                context_parts.append("")
        
        # 多段线（数量多时只显示摘要）
        polylines = elements.get("polylines", [])
        if polylines:
            if len(polylines) <= 20:
                context_parts.append(f"**多段线** ({len(polylines)} 条):")
                for p in polylines[:10]:
                    vertices = p.get('vertices', [])
                    closed = "闭合" if p.get('closed') else "开放"
                    context_parts.append(f"  - handle=`{p.get('handle')}`: {len(vertices)} 顶点, {closed}, 图层: {p.get('layer')}")
                if len(polylines) > 10:
                    context_parts.append(f"  - ... 还有 {len(polylines) - 10} 条")
                context_parts.append("")
            else:
                context_parts.append(f"**多段线**: {len(polylines)} 条 *(数量较多，如需操作请描述位置)*")
                context_parts.append("")
        
        # 圆和圆弧
        circles = elements.get("circles", [])
        arcs = elements.get("arcs", [])
        if circles:
            context_parts.append(f"**圆**: {len(circles)} 个")
        if arcs:
            context_parts.append(f"**圆弧**: {len(arcs)} 个")
    
    return "\n".join(context_parts)


class GeneralAgent:
    def __init__(self, model: str = "gpt-5.1", system_prompt: str = None):
        self.model_name = model
        self.tools = [
            modify_design,
            autocad_draw,
            modify_entities,  # 通过 handle 修改实体
            design_u_channel,  # U 型渠专用设计工具
            list_u_channel_specs,  # 查询可用 U 型渠规格
            preliminary_calculation,
            excel_text_executor,
        ]

        # System Prompt（从集中管理模块导入，或使用自定义）
        self.system_prompt = system_prompt if system_prompt is not None else GENERAL_AGENT_SYSTEM_PROMPT
        
        # Initialize LLM
        self.llm = ChatOpenAI(
            model=self.model_name, 
            temperature=0, 
            streaming=True
        )
        
        self.agent = create_react_agent(self.llm, tools=self.tools)

    async def a_run(
        self, 
        input_text: str, 
        images: Optional[List[str]] = None, 
        session_id: str = None, 
        user_id: str = None,
        task_id: str = None,
        fetch_drawing: bool = True  # 新增：是否自动获取图纸数据
    ):
        """
        Run the agent with the user input (Async) using LangGraph.
        
        Args:
            input_text: User's input message
            images: Optional list of base64 encoded images
            session_id: Session ID for tracing
            user_id: User ID for tracing
            task_id: Task ID for ProjectManager (auto-created if not provided)
            fetch_drawing: Whether to automatically fetch current AutoCAD drawing data
        """
        
        # 0. 设置 task_id (用于 design_tools)
        if not task_id:
            # 自动创建新任务
            project = ProjectManager.create_new_task(user_id=user_id)
            task_id = project.task_id
            print(f"[GeneralAgent] Created new task: {task_id}")
        else:
            # 使用已有任务
            project = ProjectManager.get_or_create(task_id, user_id=user_id)
            print(f"[GeneralAgent] Using existing task: {task_id}")
        
        # 设置全局 task_id 供 design_tools 使用
        set_current_task_id(task_id)
        
        # 0.5 自动获取当前 AutoCAD 图纸状态
        drawing_context = ""
        if fetch_drawing:
            print(f"[GeneralAgent] 正在获取 AutoCAD 图纸数据...")
            drawing_data = await fetch_autocad_drawing_data(only_visible=True)
            if drawing_data:
                drawing_context = format_drawing_context(drawing_data)
                print(f"[GeneralAgent] 成功获取图纸数据，共 {drawing_data.get('summary', {}).get('total_count', 0)} 个元素")
                yield {"type": "drawing_context", "content": drawing_data.get("summary", {})}
            else:
                print(f"[GeneralAgent] 未能获取图纸数据（AutoCAD 可能未打开）")
        
        # 1. Initialize Langfuse Handler for Tracing
        langfuse_handler = LangfuseCallbackHandler()
        
        # Prepare config with metadata for tracing
        run_config = {
            "callbacks": [langfuse_handler],
            "metadata": {
                "session_id": session_id if session_id else "unknown-session",
                "user_id": user_id if user_id else "anonymous",
                "tags": ["autocad_agent", "langgraph"]
            }
        }
        
        # 2. 构建系统提示（包含图纸上下文）
        full_system_prompt = self.system_prompt
        if drawing_context:
            full_system_prompt = f"{self.system_prompt}\n\n---\n\n{drawing_context}"
        
        # 3. Prepare content for HumanMessage (support multimodal)
        content = input_text
        if images:
            content = [{"type": "text", "text": input_text}]
            for img in images:
                # simple data uri prefix check
                url = img if img.startswith("data:") else f"data:image/png;base64,{img}"
                content.append({
                    "type": "image_url", 
                    "image_url": {"url": url}
                })

        input_messages = [SystemMessage(content=full_system_prompt), HumanMessage(content=content)]
        
        # 追踪工具调用状态
        current_tool_call = None
        tool_call_start_time = None
        sent_tool_ids = set()  # 用于去重，避免重复发送 tool_call_start
        
        async for message_chunk, metadata in self.agent.astream(
            {"messages": input_messages},
            stream_mode="messages",
            config=run_config
        ):  
            # print(f"DEBUG: Chunk Type: {type(message_chunk)}, Msg Type: {getattr(message_chunk, 'type', 'N/A')}, Content: {message_chunk.content}")

            # 1. Capture LLM Tokens (AIMessageChunk with content)
            # Only yield if it's from the 'agent' node (LLM)
            if message_chunk.content and (message_chunk.type == "AIMessageChunk" or isinstance(message_chunk, AIMessageChunk)):
                yield {"type": "token", "content": message_chunk.content}
            
            # 1.5 Capture Tool Call Start (from AIMessageChunk with tool_calls)
            if hasattr(message_chunk, 'tool_calls') and message_chunk.tool_calls:
                for tool_call in message_chunk.tool_calls:
                    tool_name = tool_call.get('name', '')
                    tool_args = tool_call.get('args', {})
                    tool_id = tool_call.get('id', '')
                    
                    # 跳过无效或已发送的工具调用
                    if not tool_name or not tool_id:
                        continue
                    if tool_id in sent_tool_ids:
                        continue
                    
                    sent_tool_ids.add(tool_id)
                    
                    current_tool_call = {
                        "name": tool_name,
                        "id": tool_id,
                        "args": tool_args
                    }
                    tool_call_start_time = time.time()
                    
                    # 发送工具调用开始事件
                    yield {
                        "type": "tool_call_start",
                        "tool_name": tool_name,
                        "tool_display_name": TOOL_DISPLAY_NAMES.get(tool_name, tool_name),
                        "tool_id": tool_id,
                        "input": tool_args
                    }

            # 2. Capture Tool Execution Results
            # In stream_mode="messages", Tool executions appear as ToolMessage(content="...", ...)
            if message_chunk.type == "tool" or isinstance(message_chunk, ToolMessage):
                # 计算执行时间
                duration = None
                if tool_call_start_time:
                    duration = time.time() - tool_call_start_time
                
                # The content of ToolMessage is usually the stringified result.
                tool_output = message_chunk.content
                tool_id = getattr(message_chunk, 'tool_call_id', '') or (current_tool_call.get('id') if current_tool_call else '')
                tool_name = current_tool_call.get('name', 'unknown') if current_tool_call else 'unknown'
                
                # 检查是否是错误
                is_error = False
                if isinstance(tool_output, str) and tool_output.lower().startswith('error'):
                    is_error = True
                
                # 发送工具调用完成事件
                yield {
                    "type": "tool_call_complete",
                    "tool_name": tool_name,
                    "tool_display_name": TOOL_DISPLAY_NAMES.get(tool_name, tool_name),
                    "tool_id": tool_id,
                    "output": tool_output if isinstance(tool_output, str) else json.dumps(tool_output, ensure_ascii=False),
                    "status": "error" if is_error else "completed",
                    "duration": duration
                }
                
                # 重置状态
                current_tool_call = None
                tool_call_start_time = None
                
                try:
                    # Clean up potentially weird json string or double encoded strings
                    content_str = message_chunk.content
                    if isinstance(content_str, str):
                        try:
                            # Attempt to parse JSON if it looks like one
                            if "{" in content_str:
                                data = json.loads(content_str)
                                # Double decode if necessary
                                if isinstance(data, str):
                                    try:
                                        data = json.loads(data)
                                    except:
                                        pass
                                
                                # Check for commands
                                if isinstance(data, dict):
                                    command = data.get("command")

                                    # 🔥 处理流式 Excel 命令
                                    if command == "execute_excel_text_stream":
                                        # 调用 Local Engine 的流式端点并转发事件
                                        try:
                                            import httpx
                                            async with httpx.AsyncClient(timeout=300.0) as client:
                                                async with client.stream(
                                                    "POST",
                                                    f"{LOCAL_ENGINE_URL}/execute_excel_text",
                                                    json=data.get("data")
                                                ) as response:
                                                    async for line in response.aiter_lines():
                                                        if line.strip():
                                                            try:
                                                                event = json.loads(line)
                                                                # 转发事件到前端
                                                                yield event
                                                            except json.JSONDecodeError:
                                                                pass
                                        except Exception as stream_error:
                                            print(f"Error in Excel stream handling: {stream_error}")
                                            yield {
                                                "type": "error",
                                                "content": f"Excel 处理失败: {str(stream_error)}"
                                            }

                                    # 🔥 处理迭代计算流式命令
                                    elif command == "calculate_excel":
                                        try:
                                            import httpx
                                            async with httpx.AsyncClient(timeout=600.0) as client:
                                                async with client.stream(
                                                    "POST",
                                                    f"{LOCAL_ENGINE_URL}/execute_calculation",
                                                    json=data.get("data")
                                                ) as response:
                                                    async for line in response.aiter_lines():
                                                        if line.strip():
                                                            try:
                                                                event = json.loads(line)
                                                                # 转发事件到前端
                                                                yield event
                                                            except json.JSONDecodeError:
                                                                pass
                                        except Exception as stream_error:
                                            print(f"Error in calculation stream handling: {stream_error}")
                                            yield {
                                                "type": "error",
                                                "content": f"计算处理失败: {str(stream_error)}"
                                            }

                                    # 处理其他非流式命令
                                    elif command in ["draw", "computer_use", "execute_excel_text"]:
                                        yield {
                                            "type": "command",
                                            "command": command,
                                            "data": data.get("data")
                                        }
                        except json.JSONDecodeError:
                            pass
                except Exception as e:
                    print(f"Error parsing tool output: {e}")
                    pass

        yield {"type": "status", "content": "Done"}

if __name__ == "__main__":
    # Test the agent
    async def main():
        agent = GeneralAgent()
        print("Agent initialized. Running test...")
        async for event in agent.a_run("把底宽改为800，然后画出来", session_id="test-session"):
            print(event)
    
    asyncio.run(main())
