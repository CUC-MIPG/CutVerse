import math
from pyautocad import Autocad, APoint

def draw_u_shape_pyautocad(acad):
    """
    使用 pyautocad 在活动的 AutoCAD 文档中绘制 U 形截面。

    Args:
        acad (pyautocad.api.Autocad): Autocad 应用程序对象。
    """
    try:
        doc = acad.ActiveDocument
        msp = doc.ModelSpace
    except Exception as e:
        print(f"无法访问 AutoCAD 文档或模型空间。请确保 AutoCAD 正在运行且已打开一个图形。")
        print(f"错误: {e}")
        return

    print("已连接到 AutoCAD。开始绘图...")

    # 定义 U 形参数
    center_x = 0
    center_y = 0
    inner_radius = 50
    outer_radius = 70
    depth = 100

    # pyautocad 使用 APoint 定义点
    center_point = APoint(center_x, center_y)

    # 1. 定义图层
    # ACI 颜色: 4 = 青色, 3 = 绿色, 8 = 灰色
    layers = {
        "U_SHAPE_OUTLINE": 4,
        "DIMENSIONS": 3,
        "HATCH": 8,
        "CENTERLINE": 1 # 红色（用于中心线）
    }

    for layer_name, color_index in layers.items():
        try:
            layer = doc.Layers.Add(layer_name)
            layer.color = color_index
            if layer_name == "CENTERLINE":
                layer.Linetype = "CENTER" # 假设 CENTER 线型已加载
        except:
            # 图层可能已存在
            pass
    
    # 用于存储边界对象以供填充
    outer_loop_objects = []
    inner_loop_objects = []

    # 2. 绘制轮廓
    doc.ActiveLayer = doc.Layers.Item("U_SHAPE_OUTLINE")

    # --- 外轮廓 ---
    # 底部圆弧 (注意: pyautocad 使用弧度)
    start_angle = math.radians(270)
    end_angle = math.radians(90)
    arc_outer = msp.AddArc(center_point, outer_radius, start_angle, end_angle)
    outer_loop_objects.append(arc_outer)

    # 左侧直线
    p1_outer_left = APoint(center_x - outer_radius, center_y)
    p2_outer_left = APoint(center_x - outer_radius, center_y + depth)
    line_outer_left = msp.AddLine(p1_outer_left, p2_outer_left)
    outer_loop_objects.append(line_outer_left)

    # 右侧直线
    p1_outer_right = APoint(center_x + outer_radius, center_y)
    p2_outer_right = APoint(center_x + outer_radius, center_y + depth)
    line_outer_right = msp.AddLine(p1_outer_right, p2_outer_right)
    outer_loop_objects.append(line_outer_right)

    # 顶部直线
    line_outer_top = msp.AddLine(p2_outer_left, p2_outer_right)
    outer_loop_objects.append(line_outer_top)

    # --- 内轮廓 ---
    doc.ActiveLayer = doc.Layers.Item("U_SHAPE_OUTLINE") # 确保图层正确
    
    # 底部圆弧
    start_angle = math.radians(270)
    end_angle = math.radians(90)
    arc_inner = msp.AddArc(center_point, inner_radius, start_angle, end_angle)
    inner_loop_objects.append(arc_inner)

    # 左侧直线
    p1_inner_left = APoint(center_x - inner_radius, center_y)
    p2_inner_left = APoint(center_x - inner_radius, center_y + depth)
    line_inner_left = msp.AddLine(p1_inner_left, p2_inner_left)
    inner_loop_objects.append(line_inner_left)

    # 右侧直线
    p1_inner_right = APoint(center_x + inner_radius, center_y)
    p2_inner_right = APoint(center_x + inner_radius, center_y + depth)
    line_inner_right = msp.AddLine(p1_inner_right, p2_inner_right)
    inner_loop_objects.append(line_inner_right)

    # 顶部直线
    line_inner_top = msp.AddLine(p2_inner_left, p2_inner_right)
    inner_loop_objects.append(line_inner_top)

    # 3. 绘制填充 (Hatch)
    doc.ActiveLayer = doc.Layers.Item("HATCH")
    
    # 创建Hatch对象 (0 = acHatchPatternTypePredefined)
    hatch = msp.AddHatch(0, "ANSI31", True) # True = Associative
    
    # 设置填充属性 (注意: 角度也使用弧度)
    hatch.PatternScale = 0.5
    hatch.PatternAngle = math.radians(45)
    
    # 添加边界
    # (1 = acHatchLoopTypeOuter)
    hatch.AppendOuterLoop(outer_loop_objects)
    # (2 = acHatchLoopTypeInner)
    hatch.AppendInnerLoop(inner_loop_objects)
    
    hatch.Evaluate() # 计算并显示填充

    # 4. 绘制尺寸线
    doc.ActiveLayer = doc.Layers.Item("DIMENSIONS")

    # 外宽
    dim_p1 = APoint(p2_outer_left.x, p2_outer_left.y)
    dim_p2 = APoint(p2_outer_right.x, p2_outer_right.y)
    dim_loc = APoint(center_x, center_y + depth + 20)
    # AddDimRotated, 0 弧度 = 水平
    msp.AddDimRotated(dim_p1, dim_p2, dim_loc, 0) 

    # 深度 (右侧)
    dim_p3 = APoint(p1_outer_right.x, p1_outer_right.y)
    dim_p4 = APoint(p2_outer_right.x, p2_outer_right.y)
    dim_loc2 = APoint(center_x + outer_radius + 20, center_y + depth / 2)
    # AddDimRotated, math.pi/2 弧度 = 垂直
    msp.AddDimRotated(dim_p3, dim_p4, dim_loc2, math.pi / 2)

    # 5. 绘制中心线
    doc.ActiveLayer = doc.Layers.Item("CENTERLINE")
    msp.AddLine(APoint(center_x, center_y - depth/2), APoint(center_x, center_y + depth + depth/2))

    # 缩放以查看全部内容
    acad.app.ZoomExtents()
    print("绘图完成！")

# --- 主程序 ---
if __name__ == "__main__":
    try:
        # 连接到已打开的 AutoCAD 实例
        acad = Autocad(create_if_not_exists=True)
        acad.app.Visible = True # 确保 AutoCAD 窗口可见
        
        # 运行绘图函数
        draw_u_shape_pyautocad(acad)
        
    except Exception as e:
        print("无法连接到 AutoCAD。请确保：")
        print("1. AutoCAD 正在运行。")
        print("2. 您运行的是 Windows 操作系统。")
        print(f"详细错误: {e}")