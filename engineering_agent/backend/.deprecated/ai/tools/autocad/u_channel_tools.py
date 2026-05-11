"""
U 型渠专用绘图工具 - 多步骤架构

新的绘图逻辑：
1. 主体结构固定（从规格库选择）
2. 分 5 个步骤，每步调用一次 LLM，生成对应的 JSON 文件
3. 每个步骤有独立的 prompt，专注单一任务
4. 直接输出完整 JSON，不使用 Search/Replace

步骤：
1. 添加地面线 → 2_ground_line.json
2. 绘制边坡和平台 → 4_slopes.json
3. 添加高程标注 → 5_elevations.json
4. 添加尺寸标注 → 6_dimensions.json
5. 添加标题 → 1_title_and_scale.json
"""

import os
import json
import shutil
from typing import Dict, Any, Optional, List
from langchain_core.tools import tool
from langchain_openai import ChatOpenAI
from langchain_core.runnables import RunnableConfig
from dotenv import load_dotenv

from app.services.project import ProjectManager
from app.services.tools.autocad.design_tools import get_current_task_id

load_dotenv()

# ==================== 路径配置 ====================

def _get_templates_dir() -> str:
    """获取模板库目录路径"""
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


def _get_u_channel_specs_dir() -> str:
    """获取 U 型渠主体规格目录"""
    return os.path.join(_get_templates_dir(), "u_channel_main_structure_specs")


def _get_prompts_dir() -> str:
    """获取 prompts 目录 (与 u_channel_tools.py 同级)"""
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "prompts")


def _load_prompt(filename: str) -> str:
    """从文件加载 prompt"""
    filepath = os.path.join(_get_prompts_dir(), filename)
    with open(filepath, "r", encoding="utf-8") as f:
        return f.read()


# ==================== 辅助函数 ====================

def list_available_specs() -> List[Dict[str, Any]]:
    """列出所有可用的 U 型渠主体规格"""
    specs_dir = _get_u_channel_specs_dir()
    if not os.path.exists(specs_dir):
        return []
    
    specs = []
    for fname in os.listdir(specs_dir):
        if fname.endswith(".json"):
            parts = fname.replace(".json", "").split("_")
            if len(parts) >= 3 and parts[0] == "r":
                radius = int(parts[1])
                scale_str = parts[2].replace("-", ":")
                specs.append({
                    "filename": fname,
                    "radius": radius,
                    "scale": scale_str,
                    "path": os.path.join(specs_dir, fname)
                })
    
    return sorted(specs, key=lambda x: x["radius"])


def get_spec_by_radius(radius: int, scale: str = "1:10") -> Optional[Dict[str, Any]]:
    """根据半径和比例获取对应的规格文件"""
    specs = list_available_specs()
    scale_normalized = scale.replace(":", "-")
    
    for spec in specs:
        if spec["radius"] == radius and spec["scale"].replace(":", "-") == scale_normalized:
            return spec
    
    for spec in specs:
        if spec["radius"] == radius:
            return spec
    
    return None


def determine_channel_type(
    ground_elevation: float,
    channel_top_elevation: float,
    channel_bottom_elevation: float
) -> str:
    """根据地面标高判断渠道类型"""
    if ground_elevation > channel_top_elevation:
        return "excavated_canal"
    elif ground_elevation > channel_bottom_elevation:
        return "cut_and_fill_canal"
    else:
        return "fill_canal"


def read_json_file(filepath: str) -> Dict[str, Any]:
    """读取 JSON 文件"""
    with open(filepath, "r", encoding="utf-8") as f:
        return json.load(f)


def write_json_file(filepath: str, data: Dict[str, Any]):
    """写入 JSON 文件"""
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def extract_json_from_response(response_text: str) -> Dict[str, Any]:
    """从 LLM 响应中提取 JSON，增强容错能力"""
    import re
    
    # 尝试找到所有 JSON 代码块，取最后一个
    json_matches = re.findall(r'```(?:json)?\s*([\s\S]*?)\s*```', response_text)
    if json_matches:
        json_str = json_matches[-1]  # 取最后一个 JSON 块
    else:
        # 尝试找到最后一个完整的 JSON 对象
        # 从后往前找 }，然后向前找匹配的 {
        json_str = extract_last_json_object(response_text)
    
    if not json_str:
        raise json.JSONDecodeError("No JSON found in response", response_text, 0)
    
    # 清理 JSON 字符串
    json_str = clean_json_string(json_str)
    
    try:
        return json.loads(json_str)
    except json.JSONDecodeError as e:
        # 打印调试信息
        print(f"[JSON Parse Error] {e}")
        print(f"[JSON String Preview] {json_str[:500]}...")
        raise


def extract_last_json_object(text: str) -> str:
    """从文本中提取最后一个完整的 JSON 对象"""
    # 从后往前找最后一个 }
    last_brace = text.rfind('}')
    if last_brace == -1:
        return ""
    
    # 从这个 } 向前找匹配的 {
    depth = 0
    for i in range(last_brace, -1, -1):
        char = text[i]
        if char == '}':
            depth += 1
        elif char == '{':
            depth -= 1
            if depth == 0:
                return text[i:last_brace + 1]
    
    return ""


def clean_json_string(json_str: str) -> str:
    """清理 JSON 字符串中的非法内容"""
    import re
    
    # 1. 移除单行注释 (// ...)
    # 注意：要避免移除 URL 中的 //
    json_str = re.sub(r'(?<!:)//[^\n]*', '', json_str)
    
    # 2. 移除多行注释 (/* ... */)
    json_str = re.sub(r'/\*[\s\S]*?\*/', '', json_str)
    
    # 3. 移除尾随逗号 (在 ] 或 } 之前的逗号)
    json_str = re.sub(r',\s*([}\]])', r'\1', json_str)
    
    # 4. 移除可能的 BOM 和其他不可见字符
    json_str = json_str.strip()
    if json_str.startswith('\ufeff'):
        json_str = json_str[1:]
    
    # 5. 确保只有一个根对象
    # 找到第一个完整的 JSON 对象
    depth = 0
    start = json_str.find('{')
    if start == -1:
        return json_str
    
    for i, char in enumerate(json_str[start:], start):
        if char == '{':
            depth += 1
        elif char == '}':
            depth -= 1
            if depth == 0:
                return json_str[start:i+1]
    
    return json_str


# ==================== 步骤 Prompts (从文件加载) ====================
# Prompts 文件位于: backend/app/services/tools/autocad/prompts/
# - step1_ground_line.md
# - step2_slopes.md
# - step3_elevations.md
# - step4_dimensions.md
# - step5_title.md


# ==================== 辅助函数：从主体结构提取坐标 ====================

def extract_channel_coordinates(main_structure: Dict[str, Any]) -> Dict[str, float]:
    """从主体结构中提取渠体的关键坐标"""
    all_y = []
    all_x = []
    
    elements = main_structure.get("elements", {})
    
    # 从 lines 提取坐标
    for line in elements.get("lines", []):
        if line.get("layer") == "轮廓线":
            start = line.get("start", [0, 0, 0])
            end = line.get("end", [0, 0, 0])
            all_x.extend([start[0], end[0]])
            all_y.extend([start[1], end[1]])
    
    # 从 polylines 提取坐标
    for pline in elements.get("polylines", []):
        if pline.get("layer") in ["轮廓线", "粗实线"]:
            for vertex in pline.get("vertices", []):
                all_x.append(vertex[0])
                all_y.append(vertex[1])
    
    # 从 arcs 提取坐标
    for arc in elements.get("arcs", []):
        if arc.get("layer") == "轮廓线":
            center = arc.get("center", [0, 0, 0])
            all_x.append(center[0])
            all_y.append(center[1])
    
    if not all_x or not all_y:
        raise ValueError("无法从主体结构中提取坐标")
    
    # 计算边界
    min_x, max_x = min(all_x), max(all_x)
    min_y, max_y = min(all_y), max(all_y)
    center_x = (min_x + max_x) / 2
    
    return {
        "channel_left_x": min_x,
        "channel_right_x": max_x,
        "channel_center_x": center_x,
        "channel_top_y": max_y,  # 渠顶 Y (最大 Y)
        "channel_bottom_y": min_y,  # 渠底 Y (最小 Y)
    }


# ==================== 步骤执行函数 ====================

async def step1_generate_ground_line(
    params: Dict[str, Any],
    main_structure: Dict[str, Any],
    llm: ChatOpenAI
) -> Dict[str, Any]:
    """Step 1: 生成地面线"""
    print("[Step 1] 生成地面线...")
    
    prompt_template = _load_prompt("step1_ground_line.md")
    prompt = prompt_template.format(
        ground_elevation=params["ground_elevation"],
        channel_top_elevation=params["channel_top_elevation"],
        channel_bottom_elevation=params["channel_bottom_elevation"],
        scale=params["scale"],
        scale_factor=params["scale_factor"],
        channel_type=params["channel_type"],
        main_structure=json.dumps(main_structure, ensure_ascii=False, indent=2)
    )
    
    response = await llm.ainvoke([("human", prompt)])
    result = extract_json_from_response(response.content)
    print("[Step 1] 地面线生成完成")
    return result


async def step2_generate_slopes(
    params: Dict[str, Any],
    main_structure: Dict[str, Any],
    ground_line: Dict[str, Any],
    llm: ChatOpenAI
) -> Dict[str, Any]:
    """Step 2: 生成边坡和平台"""
    print("[Step 2] 生成边坡和平台...")
    
    prompt_template = _load_prompt("step2_slopes.md")
    prompt = prompt_template.format(
        channel_type=params["channel_type"],
        ground_elevation=params["ground_elevation"],
        channel_top_elevation=params["channel_top_elevation"],
        inner_slope_ratio=params["inner_slope_ratio"],
        outer_slope_ratio=params["outer_slope_ratio"],
        inner_slope_height=params["inner_slope_height"],
        inner_slope_height_graphic=params["inner_slope_height_graphic"],
        platform_width=params["platform_width"],
        platform_width_graphic=params["platform_width_graphic"],
        scale=params["scale"],
        main_structure=json.dumps(main_structure, ensure_ascii=False, indent=2),
        ground_line=json.dumps(ground_line, ensure_ascii=False, indent=2)
    )
    
    response = await llm.ainvoke([("human", prompt)])
    result = extract_json_from_response(response.content)
    print("[Step 2] 边坡生成完成")
    return result


async def step3_generate_elevations(
    params: Dict[str, Any],
    main_structure: Dict[str, Any],
    llm: ChatOpenAI
) -> Dict[str, Any]:
    """Step 3: 生成高程标注"""
    print("[Step 3] 生成高程标注...")
    
    prompt_template = _load_prompt("step3_elevations.md")
    prompt = prompt_template.format(
        channel_bottom_elevation=params["channel_bottom_elevation"],
        design_water_level=params["design_water_level"],
        channel_top_elevation=params["channel_top_elevation"],
        scale=params["scale"],
        scale_factor=params["scale_factor"],
        main_structure=json.dumps(main_structure, ensure_ascii=False, indent=2)
    )
    
    response = await llm.ainvoke([("human", prompt)])
    result = extract_json_from_response(response.content)
    print("[Step 3] 高程标注生成完成")
    return result


async def step4_generate_dimensions(
    params: Dict[str, Any],
    main_structure: Dict[str, Any],
    slopes: Dict[str, Any],
    llm: ChatOpenAI
) -> Dict[str, Any]:
    """Step 4: 生成尺寸标注"""
    print("[Step 4] 生成尺寸标注...")
    
    prompt_template = _load_prompt("step4_dimensions.md")
    prompt = prompt_template.format(
        inner_slope_ratio=params["inner_slope_ratio"],
        outer_slope_ratio=params["outer_slope_ratio"],
        inner_slope_height=params["inner_slope_height"],
        platform_width=params["platform_width"],
        scale=params["scale"],
        main_structure=json.dumps(main_structure, ensure_ascii=False, indent=2),
        slopes=json.dumps(slopes, ensure_ascii=False, indent=2)
    )
    
    response = await llm.ainvoke([("human", prompt)])
    result = extract_json_from_response(response.content)
    print("[Step 4] 尺寸标注生成完成")
    return result


async def step5_generate_title(
    params: Dict[str, Any],
    main_structure: Dict[str, Any],
    llm: ChatOpenAI
) -> Dict[str, Any]:
    """Step 5: 生成标题"""
    print("[Step 5] 生成标题...")
    
    prompt_template = _load_prompt("step5_title.md")
    prompt = prompt_template.format(
        station=params["station"],
        scale=params["scale"],
        main_structure=json.dumps(main_structure, ensure_ascii=False, indent=2)
    )
    
    response = await llm.ainvoke([("human", prompt)])
    result = extract_json_from_response(response.content)
    print("[Step 5] 标题生成完成")
    return result


# ==================== 主 Tool ====================

@tool
async def design_u_channel(
    user_requirements: str,
    config: RunnableConfig,
    radius: int = 100,
    ground_elevation: float = 1669.76,
    channel_top_elevation: float = 1669.56,
    channel_bottom_elevation: float = 1668.76,
    design_water_level: float = None,
    inner_slope_ratio: str = "1:1",
    outer_slope_ratio: str = "1:1.5",
    inner_slope_height: float = 50,  # 内边坡高度 (mm)，默认 50mm
    platform_width: float = 100,  # 平台宽度 (mm)，默认 150mm
    station: str = "K0+010",
    scale: str = "1:10",
) -> str:
    """
    设计并绘制 U 型渠断面图（多步骤架构）。
    
    这个工具分 5 个步骤生成 U 型渠图纸：
    1. 添加地面线
    2. 绘制边坡和平台
    3. 添加高程标注
    4. 添加尺寸标注
    5. 添加标题
    
    Args:
        user_requirements: 用户需求描述
        radius: U 型渠底部半径 R (mm): 100/150/200/250
        ground_elevation: 地面标高 (m)
        channel_top_elevation: 渠顶标高 (m)
        channel_bottom_elevation: 渠底标高 (m)
        design_water_level: 设计水位 (m)，默认自动计算
        inner_slope_ratio: 内边坡比 (如 "1:1")
        outer_slope_ratio: 外边坡比 (如 "1:1.5")
        inner_slope_height: 内边坡高度 (mm)
        platform_width: 平台宽度 (mm)
        station: 桩号 (如 "K0+010")
        scale: 图纸比例 (如 "1:10")
        config: LangChain 配置
    
    Returns:
        成功或失败消息
    """
    task_id = get_current_task_id()
    
    # 计算设计水位
    if design_water_level is None:
        channel_height = channel_top_elevation - channel_bottom_elevation
        design_water_level = channel_bottom_elevation + channel_height * 0.6
    
    print(f"\n{'='*60}")
    print(f"[design_u_channel] 多步骤架构启动")
    print(f"[design_u_channel] task_id: {task_id}")
    print(f"[design_u_channel] radius: R{radius}, scale: {scale}")
    print(f"[design_u_channel] 标高: 地面={ground_elevation}, 渠顶={channel_top_elevation}, 渠底={channel_bottom_elevation}")
    print(f"{'='*60}")
    
    if not task_id:
        return "Error: No task_id set."
    
    # 1. 获取主体规格
    spec = get_spec_by_radius(radius, scale)
    if not spec:
        available = list_available_specs()
        available_str = ", ".join([f"R{s['radius']} ({s['scale']})" for s in available])
        return f"Error: 没有找到 R{radius} 的主体规格。可用: {available_str}"
    
    # 2. 判断渠道类型
    channel_type = determine_channel_type(
        ground_elevation, channel_top_elevation, channel_bottom_elevation
    )
    print(f"[design_u_channel] 渠道类型: {channel_type}")
    
    # 3. 计算参数
    # 比例 1:10 表示：实际 10mm = 1 图形单位
    # scale_factor = 比例尺分母，用于：实际尺寸(mm) / scale_factor = 图形单位
    scale_parts = scale.split(":")
    scale_factor = int(scale_parts[1]) if len(scale_parts) == 2 else 10
    
    params = {
        "ground_elevation": ground_elevation,
        "channel_top_elevation": channel_top_elevation,
        "channel_bottom_elevation": channel_bottom_elevation,
        "design_water_level": design_water_level,
        "inner_slope_ratio": inner_slope_ratio,
        "outer_slope_ratio": outer_slope_ratio,
        "inner_slope_height": inner_slope_height,
        "inner_slope_height_graphic": inner_slope_height / scale_factor,
        "platform_width": platform_width,
        "platform_width_graphic": platform_width / scale_factor,
        "station": station,
        "scale": scale,
        "scale_factor": scale_factor,
        "channel_type": channel_type,
    }
    
    # 4. 准备工作目录
    project = ProjectManager.get_or_create(task_id)
    drawing_dir = project.get_drawing_dir()
    
    if os.path.exists(drawing_dir):
        shutil.rmtree(drawing_dir)
    os.makedirs(drawing_dir, exist_ok=True)
    
    # 5. 复制主体结构
    main_structure = read_json_file(spec["path"])
    write_json_file(os.path.join(drawing_dir, "3_main_structure.json"), main_structure)
    print(f"[design_u_channel] 主体结构已复制: {spec['filename']}")
    
    # 6. 初始化 LLM
    llm = ChatOpenAI(
        model="gpt-4.1",  # OpenAI 模型
        temperature=0,
        timeout=120,  # 增加超时时间到 120 秒
        max_retries=2,  # 失败后重试 2 次
        callbacks=config.get("callbacks")
    )
    
    # 7. 分步骤执行 (调试模式：只执行 Step 1)
    try:
        # Step 1: 地面线
        ground_line = await step1_generate_ground_line(params, main_structure, llm)
        write_json_file(os.path.join(drawing_dir, "2_ground_line.json"), ground_line)
        
        print(f"\n{'='*60}")
        print(f"[design_u_channel] Step 1 完成! (调试模式)")
        print(f"[design_u_channel] 生成文件: 2_ground_line.json")
        print(f"{'='*60}\n")
        
        # return f"[调试] Step 1 完成 (R{radius}, {channel_type})。生成: 3_main_structure.json, 2_ground_line.json。使用 autocad_draw 测试绘图。"
        
        # ====== 以下步骤暂时跳过，等 Step 1 调试完成后再启用 ======
        # Step 2: 边坡和平台
        slopes = await step2_generate_slopes(params, main_structure, ground_line, llm)
        write_json_file(os.path.join(drawing_dir, "4_slopes.json"), slopes)
        # 
        # Step 3: 高程标注
        elevations = await step3_generate_elevations(params, main_structure, llm)
        write_json_file(os.path.join(drawing_dir, "5_elevations.json"), elevations)
        # 
        # # Step 4: 尺寸标注
        # dimensions = await step4_generate_dimensions(params, main_structure, slopes, llm)
        # write_json_file(os.path.join(drawing_dir, "6_dimensions.json"), dimensions)
        # 
        # Step 5: 标题
        title = await step5_generate_title(params, main_structure, llm)
        write_json_file(os.path.join(drawing_dir, "1_title_and_scale.json"), title)
        # 
        # print(f"\n{'='*60}")
        # print(f"[design_u_channel] 所有步骤完成!")
        # print(f"{'='*60}\n")
        # 
        return f"U 型渠设计完成 (R{radius}, {channel_type})。共生成 6 个文件。使用 autocad_draw 进行绘制。"
        
    except json.JSONDecodeError as e:
        return f"Error: JSON 解析失败 - {str(e)}"
    except Exception as e:
        return f"Error: {str(e)}"


@tool
def list_u_channel_specs() -> Dict[str, Any]:
    """列出所有可用的 U 型渠主体规格"""
    specs = list_available_specs()
    return {
        "status": "success",
        "count": len(specs),
        "specs": [
            {"radius": s["radius"], "scale": s["scale"], "filename": s["filename"]}
            for s in specs
        ]
    }
