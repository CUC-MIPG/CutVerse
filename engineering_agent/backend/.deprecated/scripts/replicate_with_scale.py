"""
支持标注比例的复刻工具
可以设置标注测量值的缩放因子
"""

from autocad_controller import AutoCADController
import json
import win32com.client
import pythoncom


# ============================================
# 在这里设置标注比例
# ============================================
DIMENSION_SCALE_FACTOR = 25  # 标注值乘以25
# ============================================


def replicate_with_scale():
    """带比例设置的标注复刻"""
    
    print("=" * 80)
    print("🎯 标注比例复刻工具")
    print("=" * 80)
    print(f"\n当前标注比例因子: {DIMENSION_SCALE_FACTOR}")
    print(f"例如：测量值 800 → 显示为 {800 * DIMENSION_SCALE_FACTOR}")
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
    
    # 创建图层
    print("创建图层...")
    create_layers(cad, layer_colors)
    
    # 绘制基本元素
    print("\n绘制基本元素...")
    draw_basic_elements(cad, lines, circles, arcs, polylines, texts)
    
    # 设置标注比例
    print("\n" + "=" * 80)
    print("设置标注比例")
    print("=" * 80)
    set_dimension_scale(cad, DIMENSION_SCALE_FACTOR)
    
    # 创建标注
    print("\n" + "=" * 80)
    print("创建标注（带比例）")
    print("=" * 80)
    create_dimensions_with_scale(cad, dimensions, DIMENSION_SCALE_FACTOR)
    
    # 缩放
    print("\n调整视图...")
    cad.zoom_extents()
    
    print("\n" + "=" * 80)
    print("✅ 复刻完成！")
    print("=" * 80)
    print(f"\n所有标注已应用 {DIMENSION_SCALE_FACTOR}x 比例")


def set_dimension_scale(cad, scale_factor):
    """设置标注比例（准备工作）"""
    print(f"标注比例因子: {scale_factor}")
    print(f"工作原理: 测量值 × {scale_factor} = 显示值")
    print(f"例如: 32 × {scale_factor} = {32 * scale_factor}")
    print(f"✅ 将使用 TextOverride 直接设置每个标注的显示文字")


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
    """绘制基本元素（简化版）"""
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


def create_dimensions_with_scale(cad, dimensions, scale_factor):
    """创建标注（带比例）"""
    
    if not dimensions:
        print("⚠️  没有标注数据")
        return
    
    print(f"\n开始创建 {len(dimensions)} 个标注（比例: {scale_factor}x）...\n")
    
    success_count = 0
    failed_count = 0
    
    for i, dim in enumerate(dimensions, 1):
        try:
            dim_type = dim.get('type', '')
            layer = dim.get('layer', '标注')
            color = dim.get('color', 7)
            measurement = dim.get('measurement', 0)
            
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
                        
                        # 关键：计算真实值并覆盖标注文字
                        scaled_value = measurement * scale_factor
                        
                        # 使用 TextOverride 直接设置显示的数值
                        try:
                            # 根据值的大小决定是否显示小数
                            if scaled_value >= 1:
                                dim_obj.TextOverride = str(int(round(scaled_value)))
                            else:
                                dim_obj.TextOverride = f"{scaled_value:.2f}"
                        except Exception as e:
                            print(f"    ⚠️ 设置文字失败: {e}")
                        
                        print(f"  ✅ 标注 #{i}: 测量 {measurement:.1f} → 显示 {scaled_value:.0f}")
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
                        
                        # 计算真实值并覆盖标注文字
                        scaled_value = measurement * scale_factor
                        
                        # 使用 TextOverride 直接设置显示的数值
                        try:
                            if scaled_value >= 1:
                                dim_obj.TextOverride = str(int(round(scaled_value)))
                            else:
                                dim_obj.TextOverride = f"{scaled_value:.2f}"
                        except Exception as e:
                            print(f"    ⚠️ 设置文字失败: {e}")
                        
                        print(f"  ✅ 标注 #{i}: 测量 {measurement:.1f} → 显示 {scaled_value:.0f}")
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
                        
                        print(f"  ⚠️  标注 #{i}: 角度标注 ({angle_deg:.1f}°)")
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
    print(f"📏 比例因子: {scale_factor}x")
    print("=" * 80)


if __name__ == "__main__":
    print("=" * 80)
    print("🎯 标注比例复刻工具")
    print("=" * 80)
    print()
    print("功能：")
    print("  ✅ 设置标注比例因子")
    print("  ✅ 自动应用到所有标注")
    print("  ✅ 显示缩放前后的值")
    print()
    print(f"当前设置: 比例因子 = {DIMENSION_SCALE_FACTOR}")
    print(f"效果: 测量值会乘以 {DIMENSION_SCALE_FACTOR}")
    print()
    print("如需修改比例，请编辑脚本顶部的 DIMENSION_SCALE_FACTOR 变量")
    print()
    print("请确保：")
    print("  1. AutoCAD 已打开")
    print("  2. 已创建新的空白图纸")
    print("  3. drawing_with_dimensions.json 文件存在")
    print()
    print("=" * 80)
    print()
    
    input("按回车键开始...")
    replicate_with_scale()
    print()
    input("完成！按任意键退出...")

