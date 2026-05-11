"""
完美复刻代码
使用原图纸的准确图层颜色信息
"""

from autocad_controller import AutoCADController


# 原图纸的图层颜色信息
LAYER_COLORS = {'0': 7, 'Defpoints': 7, '标注': 3, 'DXPM': 7, '符号': 9, '结构线': 4, '填充': 9, '断面标高标注': 3, '桩号': 3, '轴线': 9}


# 图形元素数据
ELEMENTS = {'lines': [{'start': [36.39425765518581, 19.497615080094818, 0.0], 'end': [49.59938586031103, 19.497615080094818, 0.0], 'layer': '断面标高标注', 'color': 256}, {'start': [36.451049244250044, 42.21862697666887, 0.0], 'end': [49.656177449375264, 42.21862697666887, 0.0], 'layer': '断面标高标注', 'color': 256}, {'start': [36.451049244250044, 42.21862697666887, 0.0], 'end': [39.820681934696495, 42.21862697666887, 0.0], 'layer': '符号', 'color': 9}, {'start': [36.872253330584954, 41.797422890275755, 0.0], 'end': [39.399477848361585, 41.797422890275755, 0.0], 'layer': '符号', 'color': 9}, {'start': [37.293457416861656, 41.37621880388264, 0.0], 'end': [38.97827376208488, 41.37621880388264, 0.0], 'layer': '符号', 'color': 9}, {'start': [37.71466150313836, 40.95501471795518, 0.0], 'end': [38.55706967580818, 40.95501471795518, 0.0], 'layer': '符号', 'color': 9}, {'start': [36.791429539437104, 51.49760807959768, 0.0], 'end': [49.996557744562324, 51.49760807959768, 0.0], 'layer': '断面标高标注', 'color': 256}], 'circles': [], 'arcs': [{'center': [77.97237750474642, 35.49760807959768, 0.0], 'radius': 16.0, 'start_angle': 192.34336366822075, 'end_angle': 347.6566363317793, 'layer': '结构线', 'color': 256}, {'center': [77.97237750474642, 35.49760807959768, 0.0], 'radius': 20.0, 'start_angle': 192.34336366822075, 'end_angle': 347.6566363317793, 'layer': '结构线', 'color': 256}], 'polylines': [{'vertices': [[93.60252254415582, 32.07729142071997], [97.7304397677076, 51.49761508009482], [102.5304397677105, 51.49761508009482], [102.5304397677105, 47.49761508009482], [100.96957590049033, 47.49761508009482], [97.51511294709098, 31.24564465744419]], 'closed': False, 'layer': '结构线', 'color': 256}, {'vertices': [[77.97237750474642, 73.83060916722474], [77.97237750474642, 12.126617580267464]], 'closed': False, 'layer': '轴线', 'color': 256}, {'vertices': [[36.39450934086244, 21.164030060871426], [38.06092432187188, 19.497615080094818], [39.72733930288132, 21.164030060871426]], 'closed': True, 'layer': '断面标高标注', 'color': 256}, {'vertices': [[36.451300929926674, 43.88504195744548], [38.11771591093611, 42.21862697666887], [39.78413089194555, 43.88504195744548]], 'closed': True, 'layer': '断面标高标注', 'color': 256}, {'vertices': [[36.791681225113734, 53.16402306037429], [38.45809620612317, 51.49760807959768], [40.12451118713261, 53.16402306037429]], 'closed': True, 'layer': '断面标高标注', 'color': 256}, {'vertices': [[129.06744694619601, 59.53679702338644], [131.3627140235917, 55.06780262525075], [143.50683503627852, 55.05191361759802]], 'closed': False, 'layer': '标注', 'color': 256}, {'vertices': [[77.97237750474642, 35.49760807959768], [62.34223246533702, 32.07729142071997]], 'closed': False, 'layer': '标注', 'color': 256}, {'vertices': [[77.97237750474642, 35.49760807959768], [93.60252254415582, 32.07729142071997]], 'closed': False, 'layer': '标注', 'color': 256}, {'vertices': [[62.34223246533702, 32.07729142071997], [58.21431524177797, 51.49761508009482], [53.41431524178233, 51.49761508009482], [53.41431524178233, 47.49761508009482], [54.975179108995235, 47.49761508009482], [58.429642062401854, 31.24564465744419]], 'closed': False, 'layer': '结构线', 'color': 256}, {'vertices': [[93.60252254415582, 32.07729142071997], [93.60252254415582, 48.26251660255451]], 'closed': False, 'layer': '标注', 'color': 256}, {'vertices': [[62.342232465344296, 32.07729142069451], [62.342232465344296, 50.21289911006983]], 'closed': False, 'layer': '标注', 'color': 256}, {'vertices': [[62.62655204324301, 33.46262978286626], [62.057912887423754, 30.691953058580964]], 'closed': False, 'layer': '标注', 'color': 256}, {'vertices': [[65.50859424036798, 80.35585678291767], [89.85474808649496, 80.35585678291767]], 'closed': False, 'layer': '桩号', 'color': 9}, {'vertices': [[65.50859424036798, 79.73085678291767], [89.85474808649496, 79.73085678291767]], 'closed': False, 'layer': '桩号', 'color': 9}, {'vertices': [[16.892581868466095, 59.51491114353934], [34.28905488571081, 59.464103804341846], [114.28905488571081, 59.52546227853685], [144.26254379540524, 59.54845137285969]], 'closed': False, 'layer': 'DXPM', 'color': 256}, {'vertices': [[53.41431524178233, 51.49761508009482], [45.43927451173704, 59.472655810132835]], 'closed': False, 'layer': '结构线', 'color': 256}, {'vertices': [[102.5304397677105, 51.49760807959768], [110.5554303478425, 59.52259865972968]], 'closed': False, 'layer': '结构线', 'color': 256}], 'texts': [{'text': '1668.76', 'position': [40.06092432187188, 19.497615080094818, 0.0], 'height': 2.5, 'layer': '断面标高标注', 'color': 3}, {'text': '1669.22', 'position': [40.11771591093611, 42.21862697666887, 0.0], 'height': 2.5, 'layer': '断面标高标注', 'color': 3}, {'text': '1669.56', 'position': [40.45809620612317, 51.49760807959768, 0.0], 'height': 2.5, 'layer': '断面标高标注', 'color': 3}, {'text': '地面线', 'position': [131.7377140235917, 55.06780262525075, 0.0], 'height': 3.0, 'layer': '标注', 'color': 256}, {'text': '1:1', 'position': [104.08757409246337, 53.78329112422384, 0.0], 'height': 2.5, 'layer': '标注', 'color': 256}, {'text': '1:1', 'position': [49.55407923980484, 56.517630412251506, 0.0], 'height': 2.5, 'layer': '标注', 'color': 256}, {'text': 'R400', 'position': [65.27905412930055, 32.94478390188786, 0.0], 'height': 2.499999999999999, 'layer': '标注', 'color': 256}, {'text': 'K0+010', 'position': [68.44295053491976, 82.05241964768442, 0.0], 'height': 4.0, 'layer': '桩号', 'color': 256}, {'text': '1:25', 'position': [83.12860412991823, 74.54218902561055, 0.0], 'height': 3.2, 'layer': '桩号', 'color': 256}]}


def replicate():
    """完美复刻图纸"""
    
    cad = AutoCADController()
    if not cad.connect():
        print("❌ 无法连接到 AutoCAD")
        return
    
    print("=" * 70)
    print("开始完美复刻图纸...")
    print("=" * 70)
    print()
    
    # 创建图层并设置颜色
    print("创建图层...")
    for layer_name, color in LAYER_COLORS.items():
        try:
            try:
                layer = cad.doc.Layers.Item(layer_name)
                layer.Color = color
            except:
                cad.create_layer(layer_name, color)
            print(f"  ✅ 图层 '{layer_name}': 颜色 {color}")
        except Exception as e:
            print(f"  ⚠️  图层 '{layer_name}' 失败: {e}")
    print()
    
    # 绘制直线
    lines = ELEMENTS["lines"]
    if lines:
        print(f"绘制 {len(lines)} 条直线...")
        for i, line in enumerate(lines):
            try:
                obj = cad.draw_line(tuple(line["start"]), tuple(line["end"]))
                if obj:
                    obj.Layer = line["layer"]
                    if line["color"] != 256:
                        obj.Color = line["color"]
                if (i + 1) % 10 == 0:
                    print(f"  进度: {i+1}/{len(lines)}")
            except: pass
        print("✅ 直线完成\n")
    
    # 绘制圆
    circles = ELEMENTS["circles"]
    if circles:
        print(f"绘制 {len(circles)} 个圆...")
        for circle in circles:
            try:
                obj = cad.draw_circle(tuple(circle["center"]), circle["radius"])
                if obj:
                    obj.Layer = circle["layer"]
                    if circle["color"] != 256:
                        obj.Color = circle["color"]
            except: pass
        print("✅ 圆完成\n")
    
    # 绘制圆弧
    arcs = ELEMENTS["arcs"]
    if arcs:
        print(f"绘制 {len(arcs)} 个圆弧...")
        for arc in arcs:
            try:
                obj = cad.draw_arc(
                    tuple(arc["center"]), arc["radius"],
                    arc["start_angle"], arc["end_angle"]
                )
                if obj:
                    obj.Layer = arc["layer"]
                    if arc["color"] != 256:
                        obj.Color = arc["color"]
            except: pass
        print("✅ 圆弧完成\n")
    
    # 绘制多段线
    polylines = ELEMENTS["polylines"]
    if polylines:
        print(f"绘制 {len(polylines)} 条多段线...")
        for polyline in polylines:
            try:
                vertices = polyline["vertices"]
                layer = polyline["layer"]
                color = polyline["color"]
                
                for i in range(len(vertices) - 1):
                    start = vertices[i] + [0.0]
                    end = vertices[i + 1] + [0.0]
                    obj = cad.draw_line(tuple(start), tuple(end))
                    if obj:
                        obj.Layer = layer
                        if color != 256:
                            obj.Color = color
                
                if polyline["closed"] and len(vertices) > 2:
                    start = vertices[-1] + [0.0]
                    end = vertices[0] + [0.0]
                    obj = cad.draw_line(tuple(start), tuple(end))
                    if obj:
                        obj.Layer = layer
                        if color != 256:
                            obj.Color = color
            except: pass
        print("✅ 多段线完成\n")
    
    # 绘制文字
    texts = ELEMENTS["texts"]
    if texts:
        print(f"绘制 {len(texts)} 个文字...")
        for text in texts:
            try:
                obj = cad.add_text(
                    text["text"],
                    tuple(text["position"]),
                    text["height"]
                )
                if obj:
                    obj.Layer = text["layer"]
                    if text["color"] != 256:
                        obj.Color = text["color"]
            except: pass
        print("✅ 文字完成\n")
    
    cad.zoom_extents()
    
    print("=" * 70)
    print("✅ 完美复刻完成！")
    print("=" * 70)


if __name__ == "__main__":
    print("完美复刻工具 - 使用原图纸的准确颜色")
    print()
    input("按回车开始...")
    replicate()
