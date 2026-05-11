"""
包含标注的复刻代码（可视化版本）
用线条和文字模拟标注效果
"""

from autocad_controller import AutoCADController
import json
import win32com.client
import pythoncom


def replicate_complete():
    """完整复刻图纸，包括标注的可视化"""
    
    # 连接到 AutoCAD
    cad = AutoCADController()
    if not cad.connect():
        print("❌ 无法连接到 AutoCAD")
        print("请打开 AutoCAD 并创建新图纸")
        return
    
    print("=" * 70)
    print("开始复刻图纸（包含标注可视化）...")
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
    
    # 绘制标注（可视化）
    draw_dimensions_visual(cad, dimensions)
    
    # 缩放
    print("\n调整视图...")
    cad.zoom_extents()
    
    print()
    print("=" * 70)
    print("✅ 复刻完成！")
    print("=" * 70)
    print()
    print("说明：")
    print("  - 标注已用线条和文字模拟显示")
    print("  - 包含标注的测量值和位置")
    print("  - 如需真实标注对象，请在AutoCAD中手动添加")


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
            # print(f"  ✅ {layer_name}: 颜色 {color}")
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


def draw_dimensions_visual(cad, dimensions):
    """绘制标注的可视化表示"""
    if not dimensions:
        print("⚠️  没有标注数据\n")
        return
    
    print(f"绘制 {len(dimensions)} 个标注（可视化）...")
    
    success_count = 0
    
    for i, dim in enumerate(dimensions):
        try:
            dim_type = dim.get('type', '')
            layer = dim.get('layer', '标注')
            color = dim.get('color', 7)
            
            # 对齐标注和旋转标注
            if dim_type in ['AcDbAlignedDimension', 'AcDbRotatedDimension']:
                if 'ext_line1_point' in dim and 'ext_line2_point' in dim and 'dim_line_point' in dim:
                    pt1 = dim['ext_line1_point']
                    pt2 = dim['ext_line2_point']
                    dim_pt = dim['dim_line_point']
                    
                    # 绘制标注线
                    obj = cad.draw_line(tuple(pt1), tuple(pt2))
                    if obj:
                        set_properties(obj, layer, color)
                    
                    # 绘制延伸线
                    obj = cad.draw_line(tuple(pt1), tuple(dim_pt))
                    if obj:
                        set_properties(obj, layer, color)
                    
                    obj = cad.draw_line(tuple(pt2), tuple(dim_pt))
                    if obj:
                        set_properties(obj, layer, color)
                    
                    # 添加标注文字
                    if 'measurement' in dim or 'text_override' in dim:
                        text = dim.get('text_override', str(int(dim.get('measurement', 0))))
                        if 'text_position' in dim:
                            text_pos = dim['text_position']
                        else:
                            # 计算文字位置（标注线中点）
                            text_pos = [
                                (pt1[0] + pt2[0]) / 2,
                                (pt1[1] + pt2[1]) / 2,
                                (pt1[2] + pt2[2]) / 2
                            ]
                        
                        obj = cad.add_text(text, tuple(text_pos), 2.5)
                        if obj:
                            set_properties(obj, layer, color)
                    
                    success_count += 1
            
            # 半径标注
            elif dim_type == 'AcDbRadialDimension':
                if 'center' in dim and 'chord_point' in dim:
                    center = dim['center']
                    chord_pt = dim['chord_point']
                    
                    # 绘制半径线
                    obj = cad.draw_line(tuple(center), tuple(chord_pt))
                    if obj:
                        set_properties(obj, layer, color)
                    
                    # 添加文字
                    if 'measurement' in dim:
                        text = f"R{int(dim['measurement'])}"
                        text_pos = [
                            (center[0] + chord_pt[0]) / 2,
                            (center[1] + chord_pt[1]) / 2,
                            (center[2] + chord_pt[2]) / 2
                        ]
                        
                        obj = cad.add_text(text, tuple(text_pos), 2.5)
                        if obj:
                            set_properties(obj, layer, color)
                    
                    success_count += 1
            
            # 直径标注
            elif dim_type == 'AcDbDiametricDimension':
                if 'chord_point' in dim and 'far_chord_point' in dim:
                    pt1 = dim['chord_point']
                    pt2 = dim['far_chord_point']
                    
                    # 绘制直径线
                    obj = cad.draw_line(tuple(pt1), tuple(pt2))
                    if obj:
                        set_properties(obj, layer, color)
                    
                    # 添加文字
                    if 'measurement' in dim:
                        text = f"Ø{int(dim['measurement'])}"
                        text_pos = [
                            (pt1[0] + pt2[0]) / 2,
                            (pt1[1] + pt2[1]) / 2,
                            (pt1[2] + pt2[2]) / 2
                        ]
                        
                        obj = cad.add_text(text, tuple(text_pos), 2.5)
                        if obj:
                            set_properties(obj, layer, color)
                    
                    success_count += 1
            
            if (i + 1) % 5 == 0:
                print(f"  进度: {i+1}/{len(dimensions)}")
                
        except Exception as e:
            # print(f"  ⚠️ 标注 {i+1} 失败: {e}")
            pass
    
    print(f"✅ 标注完成 ({success_count} 个成功可视化)\n")


if __name__ == "__main__":
    print("=" * 70)
    print("AutoCAD 图纸完整复刻工具")
    print("(包含标注可视化)")
    print("=" * 70)
    print()
    print("功能：")
    print("  ✅ 复刻所有基本图形元素")
    print("  ✅ 复刻图层和颜色")
    print("  ✅ 用线条和文字可视化标注")
    print()
    print("请确保：")
    print("  1. AutoCAD 已打开")
    print("  2. 已创建新的空白图纸")
    print("  3. drawing_with_dimensions.json 文件存在")
    print()
    input("按回车键开始复刻...")
    replicate_complete()

