"""
简化版图纸元素导出工具
专注于导出最常用的图形元素用于复刻
"""
from autocad_controller import AutoCADController
import json


def export_drawing_simple():
    """简化版导出：只导出最常用的图形元素"""
    
    # 连接到 AutoCAD
    cad = AutoCADController()
    print("\n正在连接到 AutoCAD...")
    if not cad.connect():
        print("❌ 连接失败！请确保 AutoCAD 已打开并加载了图纸")
        return None
    
    print("✅ 连接成功！\n")
    
    # 存储所有元素
    elements = {
        'lines': [],      # 直线
        'circles': [],    # 圆
        'arcs': [],       # 圆弧
        'polylines': [],  # 多段线
        'texts': [],      # 文字
    }
    
    total = cad.model_space.Count
    print(f"开始扫描图纸，共 {total} 个实体...")
    print()
    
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
    print("=" * 60)
    print("导出完成！")
    print("=" * 60)
    print(f"直线        : {len(elements['lines'])} 条")
    print(f"圆          : {len(elements['circles'])} 个")
    print(f"圆弧        : {len(elements['arcs'])} 个")
    print(f"多段线      : {len(elements['polylines'])} 条")
    print(f"文字        : {len(elements['texts'])} 个")
    print("-" * 60)
    print(f"总计        : {count} 个")
    print("=" * 60)
    
    return elements


def save_elements(elements, filename='drawing_data.json'):
    """保存元素数据到 JSON 文件"""
    try:
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(elements, f, ensure_ascii=False, indent=2)
        print(f"\n✅ 数据已保存到: {filename}")
        return True
    except Exception as e:
        print(f"\n❌ 保存失败: {e}")
        return False


def generate_replication_script(elements, output_file='replicate_simple.py'):
    """生成简化的复刻代码"""
    
    try:
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write('"""\n')
            f.write('自动生成的图纸复刻代码\n')
            f.write('运行此脚本将在新的 AutoCAD 图纸中重建原图纸\n')
            f.write('"""\n\n')
            f.write('from autocad_controller import AutoCADController\n\n\n')
            f.write('def replicate():\n')
            f.write('    """复刻图纸"""\n')
            f.write('    \n')
            f.write('    # 连接到 AutoCAD\n')
            f.write('    cad = AutoCADController()\n')
            f.write('    if not cad.connect():\n')
            f.write('        print("❌ 无法连接到 AutoCAD")\n')
            f.write('        print("请打开 AutoCAD 并创建新图纸")\n')
            f.write('        return\n')
            f.write('    \n')
            f.write('    print("开始复刻图纸...")\n')
            f.write('    print()\n')
            f.write('    \n')
            
            # 绘制直线
            if elements['lines']:
                f.write(f'    # 绘制 {len(elements["lines"])} 条直线\n')
                f.write(f'    print("绘制直线: {len(elements["lines"])} 条")\n')
                f.write('    for i, line in enumerate([\n')
                for line in elements['lines'][:10]:  # 示例：只展示前10条
                    f.write(f'        {line},\n')
                if len(elements['lines']) > 10:
                    f.write('        # ... 更多直线数据 ...\n')
                f.write('    ]):\n')
                f.write('        cad.draw_line(\n')
                f.write('            tuple(line["start"]),\n')
                f.write('            tuple(line["end"])\n')
                f.write('        )\n')
                f.write('    \n')
            
            # 实际写入所有数据
            f.write('    # 完整数据\n')
            f.write(f'    lines = {elements["lines"]}\n')
            f.write(f'    circles = {elements["circles"]}\n')
            f.write(f'    arcs = {elements["arcs"]}\n')
            f.write(f'    polylines = {elements["polylines"]}\n')
            f.write(f'    texts = {elements["texts"]}\n')
            f.write('    \n')
            
            # 绘制所有元素
            f.write('    # 绘制所有直线\n')
            f.write('    for line in lines:\n')
            f.write('        cad.draw_line(tuple(line["start"]), tuple(line["end"]))\n')
            f.write('    print(f"✅ 直线: {len(lines)} 条")\n')
            f.write('    \n')
            
            f.write('    # 绘制所有圆\n')
            f.write('    for circle in circles:\n')
            f.write('        cad.draw_circle(tuple(circle["center"]), circle["radius"])\n')
            f.write('    print(f"✅ 圆: {len(circles)} 个")\n')
            f.write('    \n')
            
            f.write('    # 绘制所有圆弧\n')
            f.write('    for arc in arcs:\n')
            f.write('        cad.draw_arc(\n')
            f.write('            tuple(arc["center"]),\n')
            f.write('            arc["radius"],\n')
            f.write('            arc["start_angle"],\n')
            f.write('            arc["end_angle"]\n')
            f.write('        )\n')
            f.write('    print(f"✅ 圆弧: {len(arcs)} 个")\n')
            f.write('    \n')
            
            f.write('    # 绘制所有文字\n')
            f.write('    for text in texts:\n')
            f.write('        cad.add_text(\n')
            f.write('            text["text"],\n')
            f.write('            tuple(text["position"]),\n')
            f.write('            text["height"]\n')
            f.write('        )\n')
            f.write('    print(f"✅ 文字: {len(texts)} 个")\n')
            f.write('    \n')
            
            f.write('    # 缩放到全部显示\n')
            f.write('    cad.zoom_extents()\n')
            f.write('    \n')
            f.write('    print()\n')
            f.write('    print("=" * 60)\n')
            f.write('    print("✅ 复刻完成！")\n')
            f.write('    print("=" * 60)\n')
            f.write('\n\n')
            f.write('if __name__ == "__main__":\n')
            f.write('    print("=" * 60)\n')
            f.write('    print("AutoCAD 图纸复刻工具")\n')
            f.write('    print("=" * 60)\n')
            f.write('    print()\n')
            f.write('    print("请确保：")\n')
            f.write('    print("  1. AutoCAD 已打开")\n')
            f.write('    print("  2. 已创建新的空白图纸")\n')
            f.write('    print()\n')
            f.write('    input("按回车键开始复刻...")\n')
            f.write('    replicate()\n')
        
        print(f"✅ 复刻代码已生成: {output_file}")
        print(f"\n使用方法:")
        print(f"  1. 在 AutoCAD 中创建新的空白图纸")
        print(f"  2. 运行: python {output_file}")
        return True
        
    except Exception as e:
        print(f"❌ 生成代码失败: {e}")
        return False


def main():
    """主程序"""
    print("=" * 60)
    print(" " * 15 + "图纸复刻工具")
    print("=" * 60)
    print()
    print("功能：导出当前图纸的所有图形元素")
    print("      并生成可以在新图纸中复刻的代码")
    print()
    print("支持的元素：")
    print("  ✅ 直线")
    print("  ✅ 圆")
    print("  ✅ 圆弧")
    print("  ✅ 多段线")
    print("  ✅ 文字")
    print()
    print("请确保 AutoCAD 已打开并加载了要复刻的图纸")
    print("=" * 60)
    print()
    
    input("按回车键开始...")
    
    # 导出元素
    elements = export_drawing_simple()
    
    if not elements:
        return
    
    # 检查是否有数据
    total_elements = sum([
        len(elements['lines']),
        len(elements['circles']),
        len(elements['arcs']),
        len(elements['polylines']),
        len(elements['texts']),
    ])
    
    if total_elements == 0:
        print("\n⚠️  没有找到支持的图形元素")
        return
    
    # 保存选项
    print()
    print("=" * 60)
    print("接下来要做什么？")
    print("=" * 60)
    print("  1. 保存数据为 JSON 文件")
    print("  2. 生成复刻代码（推荐）")
    print("  3. 两者都做")
    print("=" * 60)
    
    choice = input("\n请选择 [1-3]: ").strip()
    
    if choice == '1':
        save_elements(elements)
    
    elif choice == '2':
        generate_replication_script(elements)
    
    elif choice == '3':
        save_elements(elements)
        generate_replication_script(elements)
    
    print()
    print("=" * 60)
    print("✅ 完成！")
    print("=" * 60)
    print()
    print("下一步：")
    print("  1. 在 AutoCAD 中创建新的空白图纸")
    print("  2. 运行生成的复刻代码: python replicate_simple.py")
    print()


if __name__ == "__main__":
    main()

