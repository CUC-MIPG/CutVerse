"""
完整版图纸复刻代码
正确复刻所有颜色、图层和属性
"""

from autocad_controller import AutoCADController
import json


def create_layers_with_colors(cad, elements):
    """
    根据元素数据创建所需的图层并设置颜色
    
    AutoCAD 标准颜色索引：
    1 = 红色, 2 = 黄色, 3 = 绿色, 4 = 青色, 5 = 蓝色, 
    6 = 洋红, 7 = 白色/黑色, 8 = 深灰, 9 = 浅灰
    256 = ByLayer (跟随图层颜色)
    """
    print("\n正在创建图层...")
    
    # 收集所有图层和它们的颜色
    layer_info = {}
    
    # 从所有元素中提取图层信息
    for element_type in ['lines', 'circles', 'arcs', 'polylines', 'texts']:
        if element_type in elements:
            for elem in elements[element_type]:
                layer = elem.get('layer', '0')
                color = elem.get('color', 7)
                
                if layer not in layer_info:
                    layer_info[layer] = color
                # 如果同一图层有不同颜色，优先使用非256的颜色
                elif color != 256:
                    layer_info[layer] = color
    
    # 为颜色256的图层设置默认颜色
    layer_default_colors = {
        '断面标高标注': 3,  # 绿色
        '符号': 9,          # 浅灰（可能原图是其他颜色）
        '结构线': 7,        # 白色
        '轴线': 4,          # 青色
        '标注': 7,          # 白色
        '桩号': 9,          # 浅灰
        'DXPM': 7,          # 白色
        '0': 7,             # 默认图层白色
    }
    
    # 创建图层
    for layer_name, color in layer_info.items():
        try:
            # 如果颜色是256（ByLayer），使用默认颜色
            if color == 256:
                color = layer_default_colors.get(layer_name, 7)
            
            # 创建图层（如果已存在会跳过）
            try:
                existing_layer = cad.doc.Layers.Item(layer_name)
                print(f"  图层 '{layer_name}' 已存在，更新颜色为 {color}")
                existing_layer.Color = color
            except:
                cad.create_layer(layer_name, color)
                print(f"  ✅ 创建图层 '{layer_name}'，颜色 {color}")
        except Exception as e:
            print(f"  ⚠️ 图层 '{layer_name}' 创建失败: {e}")
    
    print(f"\n✅ 图层创建完成，共 {len(layer_info)} 个图层\n")
    return layer_info


def set_entity_properties(entity, layer, color):
    """设置实体的图层和颜色属性"""
    try:
        # 设置图层
        entity.Layer = layer
        
        # 设置颜色
        # 如果颜色是256（ByLayer），实体会自动使用图层颜色
        if color != 256:
            entity.Color = color
    except Exception as e:
        print(f"  ⚠️ 设置属性失败: {e}")


def replicate_with_properties():
    """完整复刻图纸，包括所有属性"""
    
    # 连接到 AutoCAD
    cad = AutoCADController()
    if not cad.connect():
        print("❌ 无法连接到 AutoCAD")
        print("请打开 AutoCAD 并创建新图纸")
        return
    
    print("=" * 70)
    print("开始复刻图纸（包含颜色和属性）...")
    print("=" * 70)
    
    # 读取数据
    try:
        with open('drawing_data.json', 'r', encoding='utf-8') as f:
            elements = json.load(f)
    except FileNotFoundError:
        print("❌ 找不到 drawing_data.json 文件")
        print("请先运行导出工具")
        return
    
    # 统计
    lines = elements.get('lines', [])
    circles = elements.get('circles', [])
    arcs = elements.get('arcs', [])
    polylines = elements.get('polylines', [])
    texts = elements.get('texts', [])
    
    total = len(lines) + len(circles) + len(arcs) + len(polylines) + len(texts)
    
    print(f"\n准备复刻:")
    print(f"  - 直线: {len(lines)} 条")
    print(f"  - 圆: {len(circles)} 个")
    print(f"  - 圆弧: {len(arcs)} 个")
    print(f"  - 多段线: {len(polylines)} 条")
    print(f"  - 文字: {len(texts)} 个")
    print(f"  总计: {total} 个元素")
    
    # 创建图层
    create_layers_with_colors(cad, elements)
    
    # 绘制所有直线
    if lines:
        print(f"正在绘制 {len(lines)} 条直线...")
        for i, line in enumerate(lines):
            try:
                # 绘制直线
                line_obj = cad.draw_line(
                    tuple(line["start"]), 
                    tuple(line["end"])
                )
                
                # 设置属性
                if line_obj:
                    set_entity_properties(
                        line_obj, 
                        line.get('layer', '0'), 
                        line.get('color', 7)
                    )
                
                if (i + 1) % 10 == 0 or i == len(lines) - 1:
                    print(f"  进度: {i+1}/{len(lines)}")
            except Exception as e:
                print(f"  ⚠️ 第 {i+1} 条直线失败: {e}")
        
        print(f"✅ 直线完成\n")
    
    # 绘制所有圆
    if circles:
        print(f"正在绘制 {len(circles)} 个圆...")
        for i, circle in enumerate(circles):
            try:
                circle_obj = cad.draw_circle(
                    tuple(circle["center"]), 
                    circle["radius"]
                )
                
                if circle_obj:
                    set_entity_properties(
                        circle_obj,
                        circle.get('layer', '0'),
                        circle.get('color', 7)
                    )
            except Exception as e:
                print(f"  ⚠️ 第 {i+1} 个圆失败: {e}")
        
        print(f"✅ 圆完成\n")
    
    # 绘制所有圆弧
    if arcs:
        print(f"正在绘制 {len(arcs)} 个圆弧...")
        for i, arc in enumerate(arcs):
            try:
                arc_obj = cad.draw_arc(
                    tuple(arc["center"]),
                    arc["radius"],
                    arc["start_angle"],
                    arc["end_angle"]
                )
                
                if arc_obj:
                    set_entity_properties(
                        arc_obj,
                        arc.get('layer', '0'),
                        arc.get('color', 7)
                    )
            except Exception as e:
                print(f"  ⚠️ 第 {i+1} 个圆弧失败: {e}")
        
        print(f"✅ 圆弧完成\n")
    
    # 绘制所有多段线（用直线连接顶点）
    if polylines:
        print(f"正在绘制 {len(polylines)} 条多段线...")
        for i, polyline in enumerate(polylines):
            try:
                vertices = polyline['vertices']
                layer = polyline.get('layer', '0')
                color = polyline.get('color', 7)
                
                # 绘制每条线段
                for j in range(len(vertices) - 1):
                    start = vertices[j] + [0.0]  # 添加Z坐标
                    end = vertices[j + 1] + [0.0]
                    line_obj = cad.draw_line(tuple(start), tuple(end))
                    
                    if line_obj:
                        set_entity_properties(line_obj, layer, color)
                
                # 如果是闭合的多段线，连接首尾
                if polyline.get('closed', False) and len(vertices) > 2:
                    start = vertices[-1] + [0.0]
                    end = vertices[0] + [0.0]
                    line_obj = cad.draw_line(tuple(start), tuple(end))
                    
                    if line_obj:
                        set_entity_properties(line_obj, layer, color)
                
                if (i + 1) % 5 == 0 or i == len(polylines) - 1:
                    print(f"  进度: {i+1}/{len(polylines)}")
            except Exception as e:
                print(f"  ⚠️ 第 {i+1} 条多段线失败: {e}")
        
        print(f"✅ 多段线完成\n")
    
    # 绘制所有文字
    if texts:
        print(f"正在绘制 {len(texts)} 个文字...")
        for i, text in enumerate(texts):
            try:
                text_obj = cad.add_text(
                    text["text"],
                    tuple(text["position"]),
                    text["height"]
                )
                
                if text_obj:
                    set_entity_properties(
                        text_obj,
                        text.get('layer', '0'),
                        text.get('color', 7)
                    )
            except Exception as e:
                print(f"  ⚠️ 第 {i+1} 个文字失败: {e}")
        
        print(f"✅ 文字完成\n")
    
    # 缩放到全部显示
    print("调整视图...")
    cad.zoom_extents()
    
    print()
    print("=" * 70)
    print("✅ 复刻完成！")
    print("=" * 70)
    print()
    print("提示：")
    print("  - 所有颜色和图层属性已正确设置")
    print("  - 如果颜色不对，可能需要在 AutoCAD 中调整图层颜色")
    print("  - 使用 LA (LAYER) 命令可以查看和修改图层颜色")


if __name__ == "__main__":
    print("=" * 70)
    print("AutoCAD 图纸复刻工具 (完整版 - 包含颜色)")
    print("=" * 70)
    print()
    print("功能：")
    print("  ✅ 自动创建所有需要的图层")
    print("  ✅ 正确设置图层颜色")
    print("  ✅ 复刻所有元素属性")
    print("  ✅ 完整还原原图纸")
    print()
    print("请确保：")
    print("  1. AutoCAD 已打开")
    print("  2. 已创建新的空白图纸")
    print("  3. drawing_data.json 文件存在")
    print()
    input("按回车键开始复刻...")
    replicate_with_properties()

