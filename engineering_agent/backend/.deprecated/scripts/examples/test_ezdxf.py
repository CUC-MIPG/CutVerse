import ezdxf
import math

def draw_u_shape(doc, msp, center_x, center_y, inner_radius, outer_radius, depth):
    """
    绘制一个U形截面。

    Args:
        doc (ezdxf.document.Drawing): DXF文档对象。
        msp (ezdxf.layouts.Modelspace): 模型空间布局。
        center_x (float): U形底部圆弧的中心X坐标。
        center_y (float): U形底部圆弧的中心Y坐标。
        inner_radius (float): U形内侧圆弧的半径。
        outer_radius (float): U形外侧圆弧的半径。
        depth (float): U形的高度（从底部圆弧中心到顶部）。
    """
    # 定义层
    doc.layers.new("U_SHAPE_OUTLINE", dxfattribs={'color': 4})  # 青色
    doc.layers.new("DIMENSIONS", dxfattribs={'color': 3})      # 绿色
    doc.layers.new("HATCH", dxfattribs={'color': 8})           # 灰色

    # 绘制内侧U形轮廓
    # 底部圆弧
    msp.add_arc((center_x, center_y), inner_radius, 270, 90, dxfattribs={'layer': 'U_SHAPE_OUTLINE'})
    # 左侧直线
    left_inner_start = (center_x - inner_radius, center_y)
    left_inner_end = (center_x - inner_radius, center_y + depth)
    msp.add_line(left_inner_start, left_inner_end, dxfattribs={'layer': 'U_SHAPE_OUTLINE'})
    # 右侧直线
    right_inner_start = (center_x + inner_radius, center_y)
    right_inner_end = (center_x + inner_radius, center_y + depth)
    msp.add_line(right_inner_start, right_inner_end, dxfattribs={'layer': 'U_SHAPE_OUTLINE'})

    # 绘制外侧U形轮廓
    # 底部圆弧
    msp.add_arc((center_x, center_y), outer_radius, 270, 90, dxfattribs={'layer': 'U_SHAPE_OUTLINE'})
    # 左侧直线
    left_outer_start = (center_x - outer_radius, center_y)
    left_outer_end = (center_x - outer_radius, center_y + depth)
    msp.add_line(left_outer_start, left_outer_end, dxfattribs={'layer': 'U_SHAPE_OUTLINE'})
    # 右侧直线
    right_outer_start = (center_x + outer_radius, center_y)
    right_outer_end = (center_x + outer_radius, center_y + depth)
    msp.add_line(right_outer_start, right_outer_end, dxfattribs={'layer': 'U_SHAPE_OUTLINE'})

    # 绘制顶部水平线
    msp.add_line(left_inner_end, right_inner_end, dxfattribs={'layer': 'U_SHAPE_OUTLINE'})
    msp.add_line(left_outer_end, right_outer_end, dxfattribs={'layer': 'U_SHAPE_OUTLINE'})

    # 绘制填充（孵化）
    # HATCH的准确性取决于边界的精确定义。

    # *** 注意：这里是修正点 ***
    # 删除了原来定义 outer_boundary 和 inner_boundary 的错误且多余的代码块
    # (原56行至82行)

    # 定义外轮廓LWPline
    outer_lw = msp.add_lwpolyline(
        [
            (left_outer_end[0], left_outer_end[1]),
            (right_outer_end[0], right_outer_end[1]),
            (right_outer_start[0], right_outer_start[1]),
            # 以下是手动计算的圆弧点
            (center_x + outer_radius * math.cos(math.radians(90)), center_y + outer_radius * math.sin(math.radians(90))),   # 90度
            (center_x + outer_radius * math.cos(math.radians(135)), center_y + outer_radius * math.sin(math.radians(135))), # 中间点
            (center_x + outer_radius * math.cos(math.radians(180)), center_y + outer_radius * math.sin(math.radians(180))), # 180度
            (center_x + outer_radius * math.cos(math.radians(225)), center_y + outer_radius * math.sin(math.radians(225))), # 中间点
            (center_x + outer_radius * math.cos(math.radians(270)), center_y + outer_radius * math.sin(math.radians(270))), # 270度
            (left_outer_start[0], left_outer_start[1])
        ],
        close=True,
        dxfattribs={'layer': 'U_SHAPE_OUTLINE'} # 边界线也放在轮廓层
    )

    # 定义内轮廓LWPline
    inner_lw = msp.add_lwpolyline(
        [
            (left_inner_end[0], left_inner_end[1]),
            (right_inner_end[0], right_inner_end[1]),
            (right_inner_start[0], right_inner_start[1]),
            # 以下是手动计算的圆弧点
            (center_x + inner_radius * math.cos(math.radians(90)), center_y + inner_radius * math.sin(math.radians(90))),  # 90度
            (center_x + inner_radius * math.cos(math.radians(135)), center_y + inner_radius * math.sin(math.radians(135))), # 中间点
            (center_x + inner_radius * math.cos(math.radians(180)), center_y + inner_radius * math.sin(math.radians(180))), # 180度
            (center_x + inner_radius * math.cos(math.radians(225)), center_y + inner_radius * math.sin(math.radians(225))), # 中间点
            (center_x + inner_radius * math.cos(math.radians(270)), center_y + inner_radius * math.sin(math.radians(270))), # 270度
            (left_inner_start[0], left_inner_start[1])
        ],
        close=True,
        dxfattribs={'layer': 'U_SHAPE_OUTLINE'} # 边界线也放在轮廓层
    )

    # 添加HATCH
    hatch = msp.add_hatch(color=256, dxfattribs={'layer': 'HATCH'}) # 256表示BYLAYER
    hatch.set_pattern_fill('ANSI31', scale=10.0, angle=45) # 使用ANSI31图案，调整比例和角度 (比例可能需要根据你的单位调整)
    
    # 使用 LWPOLYLINE 的 get_points() 方法作为边界
    hatch.paths.add_polyline_path(outer_lw.get_points(format='xyb'), flags=ezdxf.enums.HatchPathType.OUTERMOST)
    hatch.paths.add_polyline_path(inner_lw.get_points(format='xyb'), flags=ezdxf.enums.HatchPathType.BOUNDARY)


    # 绘制尺寸线 (简化，仅绘制几个关键尺寸)
    # 底部中心线
    msp.add_line((center_x, center_y - depth/2), (center_x, center_y + depth + depth/2), dxfattribs={'layer': 'DIMENSIONS', 'linetype': 'CENTER'})

    # 宽度尺寸 (外宽)
    msp.add_dim_linear(
        base=(center_x, center_y + depth + 20),
        p1=(left_outer_end[0], center_y + depth),
        p2=(right_outer_end[0], center_y + depth),
        dxfattribs={'layer': 'DIMENSIONS'}
    ).render()

    # 深度尺寸
    msp.add_dim_linear(
        base=(center_x + outer_radius + 20, center_y + depth/2), # 调整了base点
        p1=(center_x + outer_radius, center_y),
        p2=(center_x + outer_radius, center_y + depth),
        angle=90, # 确保是垂直尺寸
        dxfattribs={'layer': 'DIMENSIONS'}
    ).render()

    # 水平线和地面线 (简化)
    ground_level = center_y + depth + 10
    msp.add_line((center_x - outer_radius - 50, ground_level), (center_x + outer_radius + 50, ground_level), dxfattribs={'layer': 'DIMENSIONS'})
    # 模拟土壤
    msp.add_line((center_x - outer_radius - 50, ground_level - 10), (center_x - outer_radius - 20, ground_level + 5), dxfattribs={'layer': 'DIMENSIONS'})
    msp.add_line((center_x + outer_radius + 50, ground_level - 10), (center_x + outer_radius + 20, ground_level + 5), dxfattribs={'layer': 'DIMENSIONS'})


# --- 主程序 ---

# 创建一个新的DXF文档
doc = ezdxf.new('R2010')  # 使用AutoCAD 2010格式

# 加载中心线型
doc.linetypes.new(
    "CENTER",
    dxfattribs={"description": "Center line ____ . ____", "pattern": "A,1.25,-0.25,0.25,-0.25"},
)

msp = doc.modelspace()

# 定义U形参数 (可以根据需要调整)
u_center_x = 0
u_center_y = 0
u_inner_radius = 50
u_outer_radius = 70
u_depth = 100

# 绘制U形截面
draw_u_shape(doc, msp, u_center_x, u_center_y, u_inner_radius, u_outer_radius, u_depth)

# 保存DXF文件
file_name = "u_shape_section_v2.dxf"
try:
    doc.saveas(file_name)
    print(f"DXF文件 '{file_name}' 已生成。")
except Exception as e:
    print(f"保存文件时出错: {e}")