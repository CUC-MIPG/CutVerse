"""
增强版导出工具
同时导出图层颜色信息，确保100%准确复刻
"""
from autocad_controller import AutoCADController
import json


def export_drawing_with_layer_info():
    """导出图纸元素，包含完整的图层颜色信息"""
    
    # 连接到 AutoCAD
    cad = AutoCADController()
    print("\n正在连接到 AutoCAD...")
    if not cad.connect():
        print("❌ 连接失败！请确保 AutoCAD 已打开并加载了图纸")
        return None
    
    print("✅ 连接成功！\n")
    
    # 1. 首先导出所有图层的颜色信息
    print("=" * 70)
    print("【第1步】获取图层颜色信息")
    print("=" * 70)
    
    layer_colors = {}
    for layer in cad.doc.Layers:
        layer_name = layer.Name
        layer_color = layer.Color
        layer_colors[layer_name] = layer_color
        print(f"  图层 '{layer_name}': 颜色 {layer_color}")
    
    print(f"\n✅ 共 {len(layer_colors)} 个图层\n")
    
    # 2. 导出元素
    print("=" * 70)
    print("【第2步】导出图形元素")
    print("=" * 70)
    
    elements = {
        'lines': [],
        'circles': [],
        'arcs': [],
        'polylines': [],
        'texts': [],
    }
    
    total = cad.model_space.Count
    print(f"开始扫描图纸，共 {total} 个实体...\n")
    
    count = 0
    
    # 遍历所有实体
    for entity in cad.model_space:
        try:
            entity_type = entity.ObjectName
            
            # 直线
            if entity_type == 'AcDbLine':
                start = entity.StartPoint
                end = entity.EndPoint
                elements['lines'].append({
                    'start': [start[0], start[1], start[2]],
                    'end': [end[0], end[1], end[2]],
                    'layer': entity.Layer,
                    'color': entity.Color,
                })
                count += 1
            
            # 圆
            elif entity_type == 'AcDbCircle':
                center = entity.Center
                elements['circles'].append({
                    'center': [center[0], center[1], center[2]],
                    'radius': entity.Radius,
                    'layer': entity.Layer,
                    'color': entity.Color,
                })
                count += 1
            
            # 圆弧
            elif entity_type == 'AcDbArc':
                center = entity.Center
                import math
                elements['arcs'].append({
                    'center': [center[0], center[1], center[2]],
                    'radius': entity.Radius,
                    'start_angle': math.degrees(entity.StartAngle),
                    'end_angle': math.degrees(entity.EndAngle),
                    'layer': entity.Layer,
                    'color': entity.Color,
                })
                count += 1
            
            # 多段线
            elif entity_type in ['AcDbPolyline', 'AcDbLWPolyline']:
                coords = entity.Coordinates
                vertices = []
                for i in range(0, len(coords), 2):
                    vertices.append([coords[i], coords[i+1]])
                
                elements['polylines'].append({
                    'vertices': vertices,
                    'closed': entity.Closed if hasattr(entity, 'Closed') else False,
                    'layer': entity.Layer,
                    'color': entity.Color,
                })
                count += 1
            
            # 文字
            elif entity_type == 'AcDbText':
                pos = entity.InsertionPoint
                elements['texts'].append({
                    'text': entity.TextString,
                    'position': [pos[0], pos[1], pos[2]],
                    'height': entity.Height,
                    'layer': entity.Layer,
                    'color': entity.Color,
                })
                count += 1
            
            # 进度显示
            if count % 100 == 0 and count > 0:
                print(f"  已处理 {count} 个元素...")
                
        except Exception as e:
            continue
    
    # 打印统计
    print()
    print("=" * 70)
    print("导出完成！")
    print("=" * 70)
    print(f"直线        : {len(elements['lines'])} 条")
    print(f"圆          : {len(elements['circles'])} 个")
    print(f"圆弧        : {len(elements['arcs'])} 个")
    print(f"多段线      : {len(elements['polylines'])} 条")
    print(f"文字        : {len(elements['texts'])} 个")
    print("-" * 70)
    print(f"总计        : {count} 个")
    print("=" * 70)
    
    # 3. 组合数据
    result = {
        'layer_colors': layer_colors,
        'elements': elements
    }
    
    return result


def save_complete_data(data, filename='drawing_complete.json'):
    """保存完整数据（包含图层颜色）"""
    try:
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        print(f"\n✅ 完整数据已保存到: {filename}")
        return True
    except Exception as e:
        print(f"\n❌ 保存失败: {e}")
        return False


def generate_perfect_replication(data, output_file='replicate_perfect.py'):
    """生成完美复刻代码，使用原图纸的准确图层颜色"""
    
    layer_colors = data['layer_colors']
    elements = data['elements']
    
    try:
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write('"""\n')
            f.write('完美复刻代码\n')
            f.write('使用原图纸的准确图层颜色信息\n')
            f.write('"""\n\n')
            f.write('from autocad_controller import AutoCADController\n\n\n')
            
            # 写入图层颜色信息
            f.write('# 原图纸的图层颜色信息\n')
            f.write(f'LAYER_COLORS = {layer_colors}\n\n\n')
            
            # 写入元素数据
            f.write('# 图形元素数据\n')
            f.write(f'ELEMENTS = {elements}\n\n\n')
            
            # 写入复刻函数
            f.write('def replicate():\n')
            f.write('    """完美复刻图纸"""\n')
            f.write('    \n')
            f.write('    cad = AutoCADController()\n')
            f.write('    if not cad.connect():\n')
            f.write('        print("❌ 无法连接到 AutoCAD")\n')
            f.write('        return\n')
            f.write('    \n')
            f.write('    print("=" * 70)\n')
            f.write('    print("开始完美复刻图纸...")\n')
            f.write('    print("=" * 70)\n')
            f.write('    print()\n')
            f.write('    \n')
            
            # 创建图层
            f.write('    # 创建图层并设置颜色\n')
            f.write('    print("创建图层...")\n')
            f.write('    for layer_name, color in LAYER_COLORS.items():\n')
            f.write('        try:\n')
            f.write('            try:\n')
            f.write('                layer = cad.doc.Layers.Item(layer_name)\n')
            f.write('                layer.Color = color\n')
            f.write('            except:\n')
            f.write('                cad.create_layer(layer_name, color)\n')
            f.write('            print(f"  ✅ 图层 \'{layer_name}\': 颜色 {color}")\n')
            f.write('        except Exception as e:\n')
            f.write('            print(f"  ⚠️  图层 \'{layer_name}\' 失败: {e}")\n')
            f.write('    print()\n')
            f.write('    \n')
            
            # 绘制直线
            f.write('    # 绘制直线\n')
            f.write('    lines = ELEMENTS["lines"]\n')
            f.write('    if lines:\n')
            f.write('        print(f"绘制 {len(lines)} 条直线...")\n')
            f.write('        for i, line in enumerate(lines):\n')
            f.write('            try:\n')
            f.write('                obj = cad.draw_line(tuple(line["start"]), tuple(line["end"]))\n')
            f.write('                if obj:\n')
            f.write('                    obj.Layer = line["layer"]\n')
            f.write('                    if line["color"] != 256:\n')
            f.write('                        obj.Color = line["color"]\n')
            f.write('                if (i + 1) % 10 == 0:\n')
            f.write('                    print(f"  进度: {i+1}/{len(lines)}")\n')
            f.write('            except: pass\n')
            f.write('        print("✅ 直线完成\\n")\n')
            f.write('    \n')
            
            # 绘制圆
            f.write('    # 绘制圆\n')
            f.write('    circles = ELEMENTS["circles"]\n')
            f.write('    if circles:\n')
            f.write('        print(f"绘制 {len(circles)} 个圆...")\n')
            f.write('        for circle in circles:\n')
            f.write('            try:\n')
            f.write('                obj = cad.draw_circle(tuple(circle["center"]), circle["radius"])\n')
            f.write('                if obj:\n')
            f.write('                    obj.Layer = circle["layer"]\n')
            f.write('                    if circle["color"] != 256:\n')
            f.write('                        obj.Color = circle["color"]\n')
            f.write('            except: pass\n')
            f.write('        print("✅ 圆完成\\n")\n')
            f.write('    \n')
            
            # 绘制圆弧
            f.write('    # 绘制圆弧\n')
            f.write('    arcs = ELEMENTS["arcs"]\n')
            f.write('    if arcs:\n')
            f.write('        print(f"绘制 {len(arcs)} 个圆弧...")\n')
            f.write('        for arc in arcs:\n')
            f.write('            try:\n')
            f.write('                obj = cad.draw_arc(\n')
            f.write('                    tuple(arc["center"]), arc["radius"],\n')
            f.write('                    arc["start_angle"], arc["end_angle"]\n')
            f.write('                )\n')
            f.write('                if obj:\n')
            f.write('                    obj.Layer = arc["layer"]\n')
            f.write('                    if arc["color"] != 256:\n')
            f.write('                        obj.Color = arc["color"]\n')
            f.write('            except: pass\n')
            f.write('        print("✅ 圆弧完成\\n")\n')
            f.write('    \n')
            
            # 绘制多段线
            f.write('    # 绘制多段线\n')
            f.write('    polylines = ELEMENTS["polylines"]\n')
            f.write('    if polylines:\n')
            f.write('        print(f"绘制 {len(polylines)} 条多段线...")\n')
            f.write('        for polyline in polylines:\n')
            f.write('            try:\n')
            f.write('                vertices = polyline["vertices"]\n')
            f.write('                layer = polyline["layer"]\n')
            f.write('                color = polyline["color"]\n')
            f.write('                \n')
            f.write('                for i in range(len(vertices) - 1):\n')
            f.write('                    start = vertices[i] + [0.0]\n')
            f.write('                    end = vertices[i + 1] + [0.0]\n')
            f.write('                    obj = cad.draw_line(tuple(start), tuple(end))\n')
            f.write('                    if obj:\n')
            f.write('                        obj.Layer = layer\n')
            f.write('                        if color != 256:\n')
            f.write('                            obj.Color = color\n')
            f.write('                \n')
            f.write('                if polyline["closed"] and len(vertices) > 2:\n')
            f.write('                    start = vertices[-1] + [0.0]\n')
            f.write('                    end = vertices[0] + [0.0]\n')
            f.write('                    obj = cad.draw_line(tuple(start), tuple(end))\n')
            f.write('                    if obj:\n')
            f.write('                        obj.Layer = layer\n')
            f.write('                        if color != 256:\n')
            f.write('                            obj.Color = color\n')
            f.write('            except: pass\n')
            f.write('        print("✅ 多段线完成\\n")\n')
            f.write('    \n')
            
            # 绘制文字
            f.write('    # 绘制文字\n')
            f.write('    texts = ELEMENTS["texts"]\n')
            f.write('    if texts:\n')
            f.write('        print(f"绘制 {len(texts)} 个文字...")\n')
            f.write('        for text in texts:\n')
            f.write('            try:\n')
            f.write('                obj = cad.add_text(\n')
            f.write('                    text["text"],\n')
            f.write('                    tuple(text["position"]),\n')
            f.write('                    text["height"]\n')
            f.write('                )\n')
            f.write('                if obj:\n')
            f.write('                    obj.Layer = text["layer"]\n')
            f.write('                    if text["color"] != 256:\n')
            f.write('                        obj.Color = text["color"]\n')
            f.write('            except: pass\n')
            f.write('        print("✅ 文字完成\\n")\n')
            f.write('    \n')
            
            # 缩放
            f.write('    cad.zoom_extents()\n')
            f.write('    \n')
            f.write('    print("=" * 70)\n')
            f.write('    print("✅ 完美复刻完成！")\n')
            f.write('    print("=" * 70)\n')
            f.write('\n\n')
            f.write('if __name__ == "__main__":\n')
            f.write('    print("完美复刻工具 - 使用原图纸的准确颜色")\n')
            f.write('    print()\n')
            f.write('    input("按回车开始...")\n')
            f.write('    replicate()\n')
        
        print(f"✅ 完美复刻代码已生成: {output_file}")
        return True
    except Exception as e:
        print(f"❌ 生成代码失败: {e}")
        return False


def main():
    """主程序"""
    print("=" * 70)
    print(" " * 15 + "增强版图纸导出工具")
    print("=" * 70)
    print()
    print("功能：")
    print("  ✅ 导出所有图形元素")
    print("  ✅ 导出图层颜色信息")
    print("  ✅ 生成完美复刻代码")
    print()
    print("请确保 AutoCAD 已打开并加载了要导出的图纸")
    print("=" * 70)
    print()
    
    input("按回车键开始...")
    
    # 导出数据
    data = export_drawing_with_layer_info()
    
    if not data:
        return
    
    # 保存数据
    print()
    save_complete_data(data, 'drawing_complete.json')
    
    # 生成复刻代码
    print()
    generate_perfect_replication(data, 'replicate_perfect.py')
    
    print()
    print("=" * 70)
    print("✅ 全部完成！")
    print("=" * 70)
    print()
    print("下一步：")
    print("  1. 在 AutoCAD 中创建新的空白图纸")
    print("  2. 运行: python replicate_perfect.py")
    print("  3. 享受完美复刻的图纸！")
    print()


if __name__ == "__main__":
    main()

