"""
包含标注的复刻代码（真实标注对象版本）
创建真正的 AutoCAD 标注对象
"""

from autocad_controller import AutoCADController
import json
import win32com.client
import pythoncom


def replicate_with_real_dimensions():
    """完整复刻图纸，包括真实的标注对象"""
    
    # 连接到 AutoCAD
    cad = AutoCADController()
    if not cad.connect():
        print("❌ 无法连接到 AutoCAD")
        print("请打开 AutoCAD 并创建新图纸")
        return
    
    print("=" * 70)
    print("开始复刻图纸（包含真实标注对象）...")
    print("=" * 70)
    
    # 读取数据
    try:
        with open('drawing_with_dimensions.json', 'r', encoding='utf-8') as f:
            data = json.load(f)
    except FileNotFoundError:
        print("❌ 找不到 drawing_with_dimensions.json 文件")
        print("请先运行: python export_with_dimensions.py")
        return
    
    layer_colors = data['layer_colors']
    elements = data['elements']
    
    # 统计
    lines = elements.get('lines', [])
    circles = elements.get('circles', [])
    arcs = elements.get('arcs', [])
    polylines = elements.get('polylines', [])
    texts = elements.get('texts', [])
    dimensions = elements.get('dimensions', [])
    
    total = len(lines) + len(circles) + len(arcs) + len(polylines) + len(texts) + len(dimensions)
    
    print(f"\n准备复刻:")
    print(f"  - 直线: {len(lines)} 条")
    print(f"  - 圆: {len(circles)} 个")
    print(f"  - 圆弧: {len(arcs)} 个")
    print(f"  - 多段线: {len(polylines)} 条")
    print(f"  - 文字: {len(texts)} 个")
    print(f"  - 标注: {len(dimensions)} 个  ⭐")
    print(f"  总计: {total} 个元素\n")
    
    # 创建图层
    create_layers(cad, layer_colors)
    
    # 绘制基本元素
    draw_lines(cad, lines)
    draw_circles(cad, circles)
    draw_arcs(cad, arcs)
    draw_polylines(cad, polylines)
    draw_texts(cad, texts)
    
    # 创建真实标注对象
    create_real_dimensions(cad, dimensions)
    
    # 缩放
    print("\n调整视图...")
    cad.zoom_extents()
    
    print()
    print("=" * 70)
    print("✅ 复刻完成！")
    print("=" * 70)
    print()
    print("说明：")
    print("  - 已创建真实的 AutoCAD 标注对象")
    print("  - 标注具有完整的编辑功能")
    print("  - 标注会自动更新测量值")


def create_layers(cad, layer_colors):
    """创建图层"""
    print("创建图层...")
    for layer_name, color in layer_colors.items():
        try:
            try:
                layer = cad.doc.Layers.Item(layer_name)
                layer.Color = color
            except:
                cad.create_layer(layer_name, color)
        except:
            pass
    print(f"✅ {len(layer_colors)} 个图层创建完成\n")


def set_properties(entity, layer, color):
    """设置实体属性"""
    try:
        entity.Layer = layer
        if color != 256:
            entity.Color = color
    except:
        pass


def draw_lines(cad, lines):
    """绘制直线"""
    if not lines:
        return
    
    print(f"绘制 {len(lines)} 条直线...")
    for line in lines:
        try:
            obj = cad.draw_line(tuple(line["start"]), tuple(line["end"]))
            if obj:
                set_properties(obj, line.get('layer', '0'), line.get('color', 7))
        except:
            pass
    print("✅ 直线完成\n")


def draw_circles(cad, circles):
    """绘制圆"""
    if not circles:
        return
    
    print(f"绘制 {len(circles)} 个圆...")
    for circle in circles:
        try:
            obj = cad.draw_circle(tuple(circle["center"]), circle["radius"])
            if obj:
                set_properties(obj, circle.get('layer', '0'), circle.get('color', 7))
        except:
            pass
    print("✅ 圆完成\n")


def draw_arcs(cad, arcs):
    """绘制圆弧"""
    if not arcs:
        return
    
    print(f"绘制 {len(arcs)} 个圆弧...")
    for arc in arcs:
        try:
            obj = cad.draw_arc(
                tuple(arc["center"]),
                arc["radius"],
                arc["start_angle"],
                arc["end_angle"]
            )
            if obj:
                set_properties(obj, arc.get('layer', '0'), arc.get('color', 7))
        except:
            pass
    print("✅ 圆弧完成\n")


def draw_polylines(cad, polylines):
    """绘制多段线"""
    if not polylines:
        return
    
    print(f"绘制 {len(polylines)} 条多段线...")
    for polyline in polylines:
        try:
            vertices = polyline['vertices']
            layer = polyline.get('layer', '0')
            color = polyline.get('color', 7)
            
            for i in range(len(vertices) - 1):
                start = vertices[i] + [0.0]
                end = vertices[i + 1] + [0.0]
                obj = cad.draw_line(tuple(start), tuple(end))
                if obj:
                    set_properties(obj, layer, color)
            
            if polyline.get('closed', False) and len(vertices) > 2:
                start = vertices[-1] + [0.0]
                end = vertices[0] + [0.0]
                obj = cad.draw_line(tuple(start), tuple(end))
                if obj:
                    set_properties(obj, layer, color)
        except:
            pass
    print("✅ 多段线完成\n")


def draw_texts(cad, texts):
    """绘制文字"""
    if not texts:
        return
    
    print(f"绘制 {len(texts)} 个文字...")
    for text in texts:
        try:
            obj = cad.add_text(
                text["text"],
                tuple(text["position"]),
                text["height"]
            )
            if obj:
                set_properties(obj, text.get('layer', '0'), text.get('color', 7))
        except:
            pass
    print("✅ 文字完成\n")


def create_real_dimensions(cad, dimensions):
    """创建真实的标注对象"""
    if not dimensions:
        print("⚠️  没有标注数据\n")
        return
    
    print(f"创建 {len(dimensions)} 个标注对象...")
    
    success_count = 0
    failed_count = 0
    
    for i, dim in enumerate(dimensions):
        try:
            dim_type = dim.get('type', '')
            layer = dim.get('layer', '标注')
            color = dim.get('color', 7)
            
            dim_obj = None
            
            # 对齐标注
            if dim_type == 'AcDbAlignedDimension':
                if 'ext_line1_point' in dim and 'ext_line2_point' in dim and 'dim_line_point' in dim:
                    pt1 = win32com.client.VARIANT(pythoncom.VT_ARRAY | pythoncom.VT_R8, dim['ext_line1_point'])
                    pt2 = win32com.client.VARIANT(pythoncom.VT_ARRAY | pythoncom.VT_R8, dim['ext_line2_point'])
                    dim_pt = win32com.client.VARIANT(pythoncom.VT_ARRAY | pythoncom.VT_R8, dim['dim_line_point'])
                    
                    dim_obj = cad.model_space.AddDimAligned(pt1, pt2, dim_pt)
                    success_count += 1
            
            # 旋转标注
            elif dim_type == 'AcDbRotatedDimension':
                if 'ext_line1_point' in dim and 'ext_line2_point' in dim and 'dim_line_point' in dim:
                    pt1 = win32com.client.VARIANT(pythoncom.VT_ARRAY | pythoncom.VT_R8, dim['ext_line1_point'])
                    pt2 = win32com.client.VARIANT(pythoncom.VT_ARRAY | pythoncom.VT_R8, dim['ext_line2_point'])
                    dim_pt = win32com.client.VARIANT(pythoncom.VT_ARRAY | pythoncom.VT_R8, dim['dim_line_point'])
                    rotation = dim.get('dim_rotation', 0)
                    
                    import math
                    dim_obj = cad.model_space.AddDimRotated(pt1, pt2, dim_pt, math.radians(rotation))
                    success_count += 1
            
            # 半径标注
            elif dim_type == 'AcDbRadialDimension':
                if 'center' in dim and 'chord_point' in dim:
                    center = win32com.client.VARIANT(pythoncom.VT_ARRAY | pythoncom.VT_R8, dim['center'])
                    chord_pt = win32com.client.VARIANT(pythoncom.VT_ARRAY | pythoncom.VT_R8, dim['chord_point'])
                    leader_len = 1.0  # 默认引线长度
                    
                    dim_obj = cad.model_space.AddDimRadial(center, chord_pt, leader_len)
                    success_count += 1
            
            # 直径标注
            elif dim_type == 'AcDbDiametricDimension':
                if 'chord_point' in dim and 'far_chord_point' in dim:
                    pt1 = win32com.client.VARIANT(pythoncom.VT_ARRAY | pythoncom.VT_R8, dim['chord_point'])
                    pt2 = win32com.client.VARIANT(pythoncom.VT_ARRAY | pythoncom.VT_R8, dim['far_chord_point'])
                    leader_len = 1.0
                    
                    dim_obj = cad.model_space.AddDimDiametric(pt1, pt2, leader_len)
                    success_count += 1
            
            # 设置标注属性
            if dim_obj:
                set_properties(dim_obj, layer, color)
                
                # 如果有文字覆盖，设置它
                if 'text_override' in dim and dim['text_override']:
                    try:
                        dim_obj.TextOverride = dim['text_override']
                    except:
                        pass
            else:
                failed_count += 1
            
            if (i + 1) % 5 == 0:
                print(f"  进度: {i+1}/{len(dimensions)} (成功: {success_count}, 失败: {failed_count})")
                
        except Exception as e:
            failed_count += 1
            # print(f"  ⚠️ 标注 {i+1} 创建失败: {e}")
    
    print(f"✅ 标注完成 (成功: {success_count}, 失败: {failed_count})\n")
    
    if failed_count > 0:
        print(f"⚠️  {failed_count} 个标注创建失败")
        print("   可能原因：缺少必要的坐标点数据")
        print("   建议：使用可视化版本 (replicate_with_dimensions_visual.py)\n")


if __name__ == "__main__":
    print("=" * 70)
    print("AutoCAD 图纸完整复刻工具")
    print("(创建真实标注对象)")
    print("=" * 70)
    print()
    print("功能：")
    print("  ✅ 复刻所有基本图形元素")
    print("  ✅ 复刻图层和颜色")
    print("  ✅ 创建真实的 AutoCAD 标注对象")
    print()
    print("请确保：")
    print("  1. AutoCAD 已打开")
    print("  2. 已创建新的空白图纸")
    print("  3. drawing_with_dimensions.json 文件存在")
    print()
    input("按回车键开始复刻...")
    replicate_with_real_dimensions()

