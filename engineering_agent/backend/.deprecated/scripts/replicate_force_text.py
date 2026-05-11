"""
强制文字版标注复刻
直接使用 JSON 中的 measurement 值，不依赖 AutoCAD 的自动计算
"""

from autocad_controller import AutoCADController
import json
import win32com.client
import pythoncom


def replicate_force_text():
    """强制设置标注文字"""
    
    print("=" * 80)
    print("🔧 强制文字版标注复刻")
    print("=" * 80)
    print("\n特点：")
    print("  - 直接使用 JSON 中的 measurement 值")
    print("  - 用 TextOverride 强制显示")
    print("  - 不依赖 AutoCAD 的自动缩放")
    print()
    
    # 连接到 AutoCAD
    cad = AutoCADController()
    if not cad.connect():
        print("❌ 无法连接到 AutoCAD")
        return
    
    print("✅ 成功连接到 AutoCAD\n")
    
    # 读取数据
    try:
        with open('drawing_with_dimensions.json', 'r', encoding='utf-8') as f:
            data = json.load(f)
    except FileNotFoundError:
        print("❌ 找不到 drawing_with_dimensions.json 文件")
        return
    
    layer_colors = data.get('layer_colors', {})
    elements = data.get('elements', {})
    
    lines = elements.get('lines', [])
    circles = elements.get('circles', [])
    arcs = elements.get('arcs', [])
    polylines = elements.get('polylines', [])
    texts = elements.get('texts', [])
    dimensions = elements.get('dimensions', [])
    
    print(f"数据统计:")
    print(f"  标注: {len(dimensions)} 个\n")
    
    # 重置 AutoCAD 标注设置
    print("=" * 80)
    print("重置 AutoCAD 标注设置")
    print("=" * 80)
    try:
        # 确保 DIMLFAC = 1（不自动缩放）
        cad.doc.SetVariable("DIMLFAC", 1.0)
        print("✅ 已设置 DIMLFAC = 1.0（不自动缩放）")
    except:
        print("⚠️  无法设置 DIMLFAC")
    print()
    
    # 创建图层
    print("创建图层...")
    create_layers(cad, layer_colors)
    
    # 绘制基本元素
    print("\n绘制基本元素...")
    draw_basic_elements(cad, lines, circles, arcs, polylines, texts)
    
    # 创建标注（强制文字）
    print("\n" + "=" * 80)
    print("创建标注（强制使用 JSON 中的值）")
    print("=" * 80)
    create_dimensions_force(cad, dimensions)
    
    # 缩放
    print("\n调整视图...")
    cad.zoom_extents()
    
    print("\n" + "=" * 80)
    print("✅ 复刻完成！")
    print("=" * 80)


def create_layers(cad, layer_colors):
    """创建图层"""
    for layer_name, color in layer_colors.items():
        try:
            try:
                layer = cad.doc.Layers.Item(layer_name)
                layer.Color = color
            except:
                cad.create_layer(layer_name, color)
        except:
            pass
    print(f"  ✅ {len(layer_colors)} 个图层")


def draw_basic_elements(cad, lines, circles, arcs, polylines, texts):
    """绘制基本元素"""
    # 直线
    if lines:
        for line in lines:
            try:
                obj = cad.draw_line(tuple(line["start"]), tuple(line["end"]))
                if obj:
                    obj.Layer = line.get('layer', '0')
                    if line.get('color', 256) != 256:
                        obj.Color = line['color']
            except:
                pass
        print(f"  ✅ 直线: {len(lines)}")
    
    # 圆
    if circles:
        for circle in circles:
            try:
                obj = cad.draw_circle(tuple(circle["center"]), circle["radius"])
                if obj:
                    obj.Layer = circle.get('layer', '0')
                    if circle.get('color', 256) != 256:
                        obj.Color = circle['color']
            except:
                pass
        print(f"  ✅ 圆: {len(circles)}")
    
    # 圆弧
    if arcs:
        for arc in arcs:
            try:
                obj = cad.draw_arc(
                    tuple(arc["center"]),
                    arc["radius"],
                    arc["start_angle"],
                    arc["end_angle"]
                )
                if obj:
                    obj.Layer = arc.get('layer', '0')
                    if arc.get('color', 256) != 256:
                        obj.Color = arc['color']
            except:
                pass
        print(f"  ✅ 圆弧: {len(arcs)}")
    
    # 多段线
    if polylines:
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
                        obj.Layer = layer
                        if color != 256:
                            obj.Color = color
                
                if polyline.get('closed', False) and len(vertices) > 2:
                    start = vertices[-1] + [0.0]
                    end = vertices[0] + [0.0]
                    obj = cad.draw_line(tuple(start), tuple(end))
                    if obj:
                        obj.Layer = layer
                        if color != 256:
                            obj.Color = color
            except:
                pass
        print(f"  ✅ 多段线: {len(polylines)}")
    
    # 文字
    if texts:
        for text in texts:
            try:
                obj = cad.add_text(
                    text["text"],
                    tuple(text["position"]),
                    text["height"]
                )
                if obj:
                    obj.Layer = text.get('layer', '0')
                    if text.get('color', 256) != 256:
                        obj.Color = text['color']
            except:
                pass
        print(f"  ✅ 文字: {len(texts)}")


def create_dimensions_force(cad, dimensions):
    """创建标注（强制使用JSON中的值）"""
    
    if not dimensions:
        print("⚠️  没有标注数据")
        return
    
    print(f"\n开始创建 {len(dimensions)} 个标注...\n")
    
    success_count = 0
    failed_count = 0
    
    for i, dim in enumerate(dimensions, 1):
        try:
            dim_type = dim.get('type', '')
            layer = dim.get('layer', '标注')
            color = dim.get('color', 7)
            measurement = dim.get('measurement', 0)
            
            # 获取或使用已有的 text_override
            text_override = dim.get('text_override', '')
            
            # 如果没有 text_override，使用 measurement
            if not text_override:
                # 格式化显示值
                if measurement >= 1:
                    display_text = str(int(round(measurement)))
                else:
                    display_text = f"{measurement:.2f}"
            else:
                display_text = text_override
            
            dim_obj = None
            
            # 对齐标注
            if dim_type == 'AcDbAlignedDimension':
                if 'ext_line1_point' in dim and 'ext_line2_point' in dim:
                    pt1 = dim['ext_line1_point']
                    pt2 = dim['ext_line2_point']
                    
                    if 'text_position' in dim:
                        dim_pt = dim['text_position']
                    else:
                        mid_x = (pt1[0] + pt2[0]) / 2
                        mid_y = (pt1[1] + pt2[1]) / 2
                        dim_pt = [mid_x, mid_y + 10, 0.0]
                    
                    try:
                        pt1_var = win32com.client.VARIANT(pythoncom.VT_ARRAY | pythoncom.VT_R8, pt1)
                        pt2_var = win32com.client.VARIANT(pythoncom.VT_ARRAY | pythoncom.VT_R8, pt2)
                        dim_pt_var = win32com.client.VARIANT(pythoncom.VT_ARRAY | pythoncom.VT_R8, dim_pt)
                        
                        dim_obj = cad.model_space.AddDimAligned(pt1_var, pt2_var, dim_pt_var)
                        
                        # 关键：强制设置显示文字
                        dim_obj.TextOverride = display_text
                        
                        print(f"  ✅ 标注 #{i}: 显示 '{display_text}' (JSON值: {measurement:.1f})")
                        success_count += 1
                        
                    except Exception as e:
                        print(f"  ❌ 标注 #{i}: 创建失败 - {str(e)[:50]}")
                        failed_count += 1
                else:
                    failed_count += 1
            
            # 旋转标注
            elif dim_type == 'AcDbRotatedDimension':
                if 'ext_line1_point' in dim and 'ext_line2_point' in dim:
                    pt1 = dim['ext_line1_point']
                    pt2 = dim['ext_line2_point']
                    
                    if 'text_position' in dim:
                        dim_pt = dim['text_position']
                    else:
                        mid_x = (pt1[0] + pt2[0]) / 2
                        mid_y = (pt1[1] + pt2[1]) / 2
                        dim_pt = [mid_x, mid_y + 10, 0.0]
                    
                    rotation = dim.get('dim_rotation', 0)
                    
                    try:
                        pt1_var = win32com.client.VARIANT(pythoncom.VT_ARRAY | pythoncom.VT_R8, pt1)
                        pt2_var = win32com.client.VARIANT(pythoncom.VT_ARRAY | pythoncom.VT_R8, pt2)
                        dim_pt_var = win32com.client.VARIANT(pythoncom.VT_ARRAY | pythoncom.VT_R8, dim_pt)
                        
                        import math
                        rotation_rad = math.radians(rotation)
                        
                        dim_obj = cad.model_space.AddDimRotated(pt1_var, pt2_var, dim_pt_var, rotation_rad)
                        
                        # 强制设置显示文字
                        dim_obj.TextOverride = display_text
                        
                        print(f"  ✅ 标注 #{i}: 显示 '{display_text}' (JSON值: {measurement:.1f})")
                        success_count += 1
                        
                    except Exception as e:
                        print(f"  ❌ 标注 #{i}: 创建失败")
                        failed_count += 1
                else:
                    failed_count += 1
            
            # 角度标注 - 用文字表示
            elif 'Angular' in dim_type:
                if 'text_position' in dim:
                    try:
                        import math
                        angle_deg = math.degrees(measurement)
                        
                        text = f"{angle_deg:.1f}°"
                        text_pos = dim['text_position']
                        
                        obj = cad.add_text(text, tuple(text_pos), 2.5)
                        if obj:
                            obj.Layer = layer
                            if color != 256:
                                obj.Color = color
                        
                        print(f"  ⚠️  标注 #{i}: 角度 {angle_deg:.1f}°")
                        failed_count += 1
                    except:
                        failed_count += 1
                else:
                    failed_count += 1
            
            else:
                failed_count += 1
            
            # 设置属性
            if dim_obj:
                try:
                    dim_obj.Layer = layer
                    if color != 256:
                        dim_obj.Color = color
                except:
                    pass
                    
        except Exception as e:
            failed_count += 1
    
    # 总结
    print()
    print("=" * 80)
    print("📊 标注创建总结")
    print("=" * 80)
    print(f"总数: {len(dimensions)}")
    print(f"✅ 成功: {success_count} ({success_count/len(dimensions)*100:.1f}%)")
    print(f"❌ 失败: {failed_count} ({failed_count/len(dimensions)*100:.1f}%)")
    print("=" * 80)
    print("\n说明：")
    print("  所有标注都使用 TextOverride 强制显示")
    print("  显示的是 JSON 中的 measurement 值")
    print("  不受 AutoCAD 标注设置影响")


if __name__ == "__main__":
    print("=" * 80)
    print("🔧 强制文字版标注复刻工具")
    print("=" * 80)
    print()
    print("特点：")
    print("  ✅ 直接使用 JSON 中的 measurement 值")
    print("  ✅ 用 TextOverride 强制显示")
    print("  ✅ 设置 DIMLFAC = 1.0（禁用自动缩放）")
    print("  ✅ 不依赖 AutoCAD 的标注样式设置")
    print()
    print("适用场景：")
    print("  - 标注值显示不正确")
    print("  - AutoCAD 自动应用了不需要的缩放")
    print("  - 需要精确控制显示的值")
    print()
    print("请确保：")
    print("  1. AutoCAD 已打开")
    print("  2. 已创建新的空白图纸")
    print("  3. drawing_with_dimensions.json 文件存在")
    print()
    print("=" * 80)
    print()
    
    input("按回车键开始...")
    replicate_force_text()
    print()
    input("完成！按任意键退出...")

