"""
调试版复刻工具
输出详细的调试信息，帮助诊断标注复刻问题
"""

from autocad_controller import AutoCADController
import json
import win32com.client
import pythoncom
import traceback


def replicate_with_debug():
    """带详细调试信息的复刻"""
    
    print("=" * 80)
    print("🔍 调试版复刻工具")
    print("=" * 80)
    
    # 连接到 AutoCAD
    cad = AutoCADController()
    if not cad.connect():
        print("❌ 无法连接到 AutoCAD")
        print("请打开 AutoCAD 并创建新图纸")
        return
    
    print("✅ 成功连接到 AutoCAD")
    print(f"   版本: {cad.acad.Version}")
    print(f"   文档: {cad.doc.Name}")
    print()
    
    # 读取数据
    print("-" * 80)
    print("📂 读取数据文件...")
    print("-" * 80)
    
    try:
        with open('drawing_with_dimensions.json', 'r', encoding='utf-8') as f:
            data = json.load(f)
        print("✅ 成功读取 drawing_with_dimensions.json")
    except FileNotFoundError:
        print("❌ 找不到 drawing_with_dimensions.json 文件")
        print("请先运行: python export_with_dimensions.py")
        return
    except Exception as e:
        print(f"❌ 读取文件失败: {e}")
        return
    
    layer_colors = data.get('layer_colors', {})
    elements = data.get('elements', {})
    
    lines = elements.get('lines', [])
    circles = elements.get('circles', [])
    arcs = elements.get('arcs', [])
    polylines = elements.get('polylines', [])
    texts = elements.get('texts', [])
    dimensions = elements.get('dimensions', [])
    
    print(f"\n数据统计:")
    print(f"  图层: {len(layer_colors)} 个")
    print(f"  直线: {len(lines)} 条")
    print(f"  圆: {len(circles)} 个")
    print(f"  圆弧: {len(arcs)} 个")
    print(f"  多段线: {len(polylines)} 条")
    print(f"  文字: {len(texts)} 个")
    print(f"  标注: {len(dimensions)} 个 ⭐")
    print()
    
    if not dimensions:
        print("⚠️  警告：没有找到标注数据！")
        return
    
    # 创建图层
    print("-" * 80)
    print("🎨 创建图层...")
    print("-" * 80)
    create_layers_debug(cad, layer_colors)
    
    # 绘制基本元素（简化，只显示数量）
    print("-" * 80)
    print("✏️  绘制基本元素...")
    print("-" * 80)
    
    if lines:
        draw_elements_simple(cad, lines, "直线", draw_line_func)
    if circles:
        draw_elements_simple(cad, circles, "圆", draw_circle_func)
    if arcs:
        draw_elements_simple(cad, arcs, "圆弧", draw_arc_func)
    if polylines:
        draw_polylines_simple(cad, polylines)
    if texts:
        draw_elements_simple(cad, texts, "文字", draw_text_func)
    
    print()
    
    # 重点：调试标注
    print("=" * 80)
    print("🎯 开始调试标注创建")
    print("=" * 80)
    print()
    
    debug_dimensions(cad, dimensions)
    
    # 缩放
    print("\n" + "-" * 80)
    print("🔍 调整视图...")
    print("-" * 80)
    try:
        cad.zoom_extents()
        print("✅ 视图已调整")
    except Exception as e:
        print(f"⚠️  缩放失败: {e}")
    
    print()
    print("=" * 80)
    print("✅ 调试完成！")
    print("=" * 80)


def create_layers_debug(cad, layer_colors):
    """创建图层（带调试）"""
    success = 0
    for layer_name, color in layer_colors.items():
        try:
            try:
                layer = cad.doc.Layers.Item(layer_name)
                layer.Color = color
                print(f"  ✓ 更新图层 '{layer_name}': 颜色 {color}")
            except:
                cad.create_layer(layer_name, color)
                print(f"  + 创建图层 '{layer_name}': 颜色 {color}")
            success += 1
        except Exception as e:
            print(f"  ✗ 图层 '{layer_name}' 失败: {e}")
    
    print(f"\n✅ 图层创建完成: {success}/{len(layer_colors)}")


def draw_elements_simple(cad, elements, name, draw_func):
    """简化的绘制函数"""
    success = 0
    for elem in elements:
        try:
            draw_func(cad, elem)
            success += 1
        except:
            pass
    print(f"  ✅ {name}: {success}/{len(elements)}")


def draw_line_func(cad, line):
    obj = cad.draw_line(tuple(line["start"]), tuple(line["end"]))
    if obj:
        obj.Layer = line.get('layer', '0')
        if line.get('color', 256) != 256:
            obj.Color = line['color']


def draw_circle_func(cad, circle):
    obj = cad.draw_circle(tuple(circle["center"]), circle["radius"])
    if obj:
        obj.Layer = circle.get('layer', '0')
        if circle.get('color', 256) != 256:
            obj.Color = circle['color']


def draw_arc_func(cad, arc):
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


def draw_text_func(cad, text):
    obj = cad.add_text(
        text["text"],
        tuple(text["position"]),
        text["height"]
    )
    if obj:
        obj.Layer = text.get('layer', '0')
        if text.get('color', 256) != 256:
            obj.Color = text['color']


def draw_polylines_simple(cad, polylines):
    """绘制多段线"""
    success = 0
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
            
            success += 1
        except:
            pass
    print(f"  ✅ 多段线: {success}/{len(polylines)}")


def debug_dimensions(cad, dimensions):
    """详细调试每个标注的创建过程"""
    
    print(f"发现 {len(dimensions)} 个标注，开始逐个尝试创建...\n")
    
    success_count = 0
    failed_count = 0
    
    for i, dim in enumerate(dimensions, 1):
        print("-" * 80)
        print(f"📏 标注 #{i}/{len(dimensions)}")
        print("-" * 80)
        
        try:
            dim_type = dim.get('type', 'Unknown')
            layer = dim.get('layer', '标注')
            color = dim.get('color', 7)
            measurement = dim.get('measurement', 'N/A')
            
            print(f"类型: {dim_type}")
            print(f"图层: {layer}")
            print(f"颜色: {color}")
            print(f"测量值: {measurement}")
            
            # 显示关键坐标
            if 'ext_line1_point' in dim:
                print(f"延伸线1: {dim['ext_line1_point']}")
            if 'ext_line2_point' in dim:
                print(f"延伸线2: {dim['ext_line2_point']}")
            if 'dim_line_point' in dim:
                print(f"标注线点: {dim['dim_line_point']}")
            if 'text_position' in dim:
                print(f"文字位置: {dim['text_position']}")
            
            # 尝试创建标注
            print("\n尝试创建...")
            
            dim_obj = None
            error_msg = None
            
            try:
                # 对齐标注
                if dim_type == 'AcDbAlignedDimension':
                    if all(k in dim for k in ['ext_line1_point', 'ext_line2_point', 'dim_line_point']):
                        pt1 = win32com.client.VARIANT(
                            pythoncom.VT_ARRAY | pythoncom.VT_R8, 
                            dim['ext_line1_point']
                        )
                        pt2 = win32com.client.VARIANT(
                            pythoncom.VT_ARRAY | pythoncom.VT_R8, 
                            dim['ext_line2_point']
                        )
                        dim_pt = win32com.client.VARIANT(
                            pythoncom.VT_ARRAY | pythoncom.VT_R8, 
                            dim['dim_line_point']
                        )
                        
                        print("  → 调用 AddDimAligned...")
                        dim_obj = cad.model_space.AddDimAligned(pt1, pt2, dim_pt)
                        print("  ✅ 标注对象创建成功！")
                    else:
                        error_msg = "缺少必要的坐标点"
                
                # 旋转标注
                elif dim_type == 'AcDbRotatedDimension':
                    if all(k in dim for k in ['ext_line1_point', 'ext_line2_point', 'dim_line_point']):
                        pt1 = win32com.client.VARIANT(
                            pythoncom.VT_ARRAY | pythoncom.VT_R8, 
                            dim['ext_line1_point']
                        )
                        pt2 = win32com.client.VARIANT(
                            pythoncom.VT_ARRAY | pythoncom.VT_R8, 
                            dim['ext_line2_point']
                        )
                        dim_pt = win32com.client.VARIANT(
                            pythoncom.VT_ARRAY | pythoncom.VT_R8, 
                            dim['dim_line_point']
                        )
                        rotation = dim.get('dim_rotation', 0)
                        
                        import math
                        rotation_rad = math.radians(rotation)
                        
                        print(f"  → 调用 AddDimRotated (旋转角度: {rotation}°)...")
                        dim_obj = cad.model_space.AddDimRotated(pt1, pt2, dim_pt, rotation_rad)
                        print("  ✅ 标注对象创建成功！")
                    else:
                        error_msg = "缺少必要的坐标点"
                
                # 半径标注
                elif dim_type == 'AcDbRadialDimension':
                    if 'center' in dim and 'chord_point' in dim:
                        center = win32com.client.VARIANT(
                            pythoncom.VT_ARRAY | pythoncom.VT_R8, 
                            dim['center']
                        )
                        chord_pt = win32com.client.VARIANT(
                            pythoncom.VT_ARRAY | pythoncom.VT_R8, 
                            dim['chord_point']
                        )
                        leader_len = 1.0
                        
                        print("  → 调用 AddDimRadial...")
                        dim_obj = cad.model_space.AddDimRadial(center, chord_pt, leader_len)
                        print("  ✅ 标注对象创建成功！")
                    else:
                        error_msg = "缺少圆心或弦点"
                
                # 直径标注
                elif dim_type == 'AcDbDiametricDimension':
                    if 'chord_point' in dim and 'far_chord_point' in dim:
                        pt1 = win32com.client.VARIANT(
                            pythoncom.VT_ARRAY | pythoncom.VT_R8, 
                            dim['chord_point']
                        )
                        pt2 = win32com.client.VARIANT(
                            pythoncom.VT_ARRAY | pythoncom.VT_R8, 
                            dim['far_chord_point']
                        )
                        leader_len = 1.0
                        
                        print("  → 调用 AddDimDiametric...")
                        dim_obj = cad.model_space.AddDimDiametric(pt1, pt2, leader_len)
                        print("  ✅ 标注对象创建成功！")
                    else:
                        error_msg = "缺少弦点"
                
                else:
                    error_msg = f"不支持的标注类型: {dim_type}"
                
                # 设置属性
                if dim_obj:
                    print("  → 设置图层和颜色...")
                    dim_obj.Layer = layer
                    if color != 256:
                        dim_obj.Color = color
                    
                    # 设置文字覆盖
                    if dim.get('text_override'):
                        try:
                            dim_obj.TextOverride = dim['text_override']
                            print(f"  → 设置文字覆盖: {dim['text_override']}")
                        except:
                            pass
                    
                    print("✅ 标注 #{} 创建成功！".format(i))
                    success_count += 1
                else:
                    print(f"❌ 失败: {error_msg}")
                    failed_count += 1
                    
            except Exception as e:
                error_msg = str(e)
                print(f"❌ 创建失败: {error_msg}")
                print(f"   详细错误:\n{traceback.format_exc()}")
                failed_count += 1
        
        except Exception as e:
            print(f"❌ 处理标注数据失败: {e}")
            print(f"   详细错误:\n{traceback.format_exc()}")
            failed_count += 1
        
        print()
    
    # 总结
    print("=" * 80)
    print("📊 标注创建总结")
    print("=" * 80)
    print(f"总数: {len(dimensions)}")
    print(f"✅ 成功: {success_count} ({success_count/len(dimensions)*100:.1f}%)")
    print(f"❌ 失败: {failed_count} ({failed_count/len(dimensions)*100:.1f}%)")
    print("=" * 80)


if __name__ == "__main__":
    print()
    print("=" * 80)
    print(" " * 25 + "🔍 调试版复刻工具")
    print(" " * 20 + "详细显示每个标注的创建过程")
    print("=" * 80)
    print()
    print("功能：")
    print("  ✅ 显示详细的连接信息")
    print("  ✅ 显示数据统计")
    print("  ✅ 显示每个标注的详细信息")
    print("  ✅ 显示每个标注的创建结果")
    print("  ✅ 显示详细的错误信息")
    print()
    print("请确保：")
    print("  1. AutoCAD 已打开")
    print("  2. 已创建新的空白图纸")
    print("  3. drawing_with_dimensions.json 文件存在")
    print()
    print("=" * 80)
    print()
    
    input("按回车键开始调试复刻...")
    print()
    
    replicate_with_debug()
    
    print()
    input("按任意键退出...")

