"""
图纸诊断工具
帮助检查为什么元素没有显示
"""
from autocad_controller import AutoCADController


def diagnose():
    """诊断当前图纸"""
    
    cad = AutoCADController()
    if not cad.connect():
        print("❌ 无法连接到 AutoCAD")
        return
    
    print("\n" + "=" * 70)
    print("🔍 AutoCAD 图纸诊断工具")
    print("=" * 70)
    
    # 1. 检查实体数量
    print("\n【1】检查实体数量")
    print("-" * 70)
    model_count = cad.model_space.Count
    print(f"模型空间实体数: {model_count}")
    
    if model_count == 0:
        print("⚠️  警告：模型空间为空！")
        print("   可能的原因：")
        print("   - 复刻代码没有成功运行")
        print("   - 绘制时出错")
        print("   - 元素在图纸空间而不是模型空间")
    else:
        print(f"✅ 模型空间有 {model_count} 个实体")
    
    # 2. 检查实体类型
    print("\n【2】检查实体类型分布")
    print("-" * 70)
    entity_types = {}
    for entity in cad.model_space:
        entity_type = entity.ObjectName
        entity_types[entity_type] = entity_types.get(entity_type, 0) + 1
    
    if entity_types:
        for etype, count in sorted(entity_types.items()):
            print(f"  {etype}: {count} 个")
    
    # 3. 检查直线
    print("\n【3】详细检查直线")
    print("-" * 70)
    line_count = 0
    for entity in cad.model_space:
        if entity.ObjectName == 'AcDbLine':
            line_count += 1
            if line_count <= 3:  # 只显示前3条
                start = entity.StartPoint
                end = entity.EndPoint
                color = entity.Color
                layer = entity.Layer
                visible = entity.Visible if hasattr(entity, 'Visible') else True
                
                print(f"\n  直线 {line_count}:")
                print(f"    起点: ({start[0]:.2f}, {start[1]:.2f}, {start[2]:.2f})")
                print(f"    终点: ({end[0]:.2f}, {end[1]:.2f}, {end[2]:.2f})")
                print(f"    图层: {layer}")
                print(f"    颜色: {color}")
                print(f"    可见: {visible}")
    
    if line_count > 3:
        print(f"\n  ... 还有 {line_count - 3} 条直线")
    
    print(f"\n  总计: {line_count} 条直线")
    
    if line_count == 0:
        print("\n  ⚠️  没有找到直线！")
        print("     可能的原因：")
        print("     - 绘制命令没有执行")
        print("     - 绘制时出错")
    
    # 4. 检查图层状态
    print("\n【4】检查图层状态")
    print("-" * 70)
    layers = cad.get_layer_details()
    
    problem_layers = []
    for layer in layers:
        if not layer['是否开启'] or layer['是否冻结']:
            problem_layers.append(layer)
    
    if problem_layers:
        print("⚠️  发现问题图层:")
        for layer in problem_layers:
            status = []
            if not layer['是否开启']:
                status.append("已关闭")
            if layer['是否冻结']:
                status.append("已冻结")
            print(f"  - {layer['名称']}: {', '.join(status)}")
        print("\n  这些图层上的元素不会显示！")
        print("  解决方法：在 AutoCAD 中打开并解冻这些图层")
    else:
        print("✅ 所有图层都是开启和解冻状态")
    
    # 5. 检查边界
    print("\n【5】检查图形边界")
    print("-" * 70)
    bounds = cad.get_bounds()
    if bounds != ((0, 0), (0, 0)):
        min_p, max_p = bounds
        width = max_p[0] - min_p[0]
        height = max_p[1] - min_p[1]
        
        print(f"  最小点: ({min_p[0]:.2f}, {min_p[1]:.2f})")
        print(f"  最大点: ({max_p[0]:.2f}, {max_p[1]:.2f})")
        print(f"  宽度: {width:.2f}")
        print(f"  高度: {height:.2f}")
        
        # 检查是否太小
        if width < 1 and height < 1:
            print("\n  ⚠️  警告：图形非常小！")
            print("     可能在视图中看不见")
            print("     解决方法：使用 ZOOM EXTENTS 命令")
        elif width > 10000 or height > 10000:
            print("\n  ⚠️  警告：图形非常大！")
            print("     可能超出视图范围")
            print("     解决方法：使用 ZOOM EXTENTS 命令")
    else:
        print("  无法获取边界（可能没有可见元素）")
    
    # 6. 检查视图
    print("\n【6】检查当前视图")
    print("-" * 70)
    try:
        # 获取当前视图范围
        view_center = cad.doc.GetVariable("VIEWCTR")
        view_height = cad.doc.GetVariable("VIEWSIZE")
        
        print(f"  视图中心: ({view_center[0]:.2f}, {view_center[1]:.2f})")
        print(f"  视图高度: {view_height:.2f}")
        
        # 检查视图是否合理
        if bounds != ((0, 0), (0, 0)):
            min_p, max_p = bounds
            center_x = (min_p[0] + max_p[0]) / 2
            center_y = (min_p[1] + max_p[1]) / 2
            
            distance = ((view_center[0] - center_x)**2 + (view_center[1] - center_y)**2)**0.5
            
            if distance > max(width, height) * 2:
                print("\n  ⚠️  警告：视图中心远离图形！")
                print("     图形可能在视图之外")
                print("     解决方法：使用 ZOOM EXTENTS 命令")
    except:
        print("  无法获取视图信息")
    
    # 7. 推荐解决方案
    print("\n" + "=" * 70)
    print("💡 推荐解决方案")
    print("=" * 70)
    
    solutions = []
    
    if model_count == 0:
        solutions.append("1. 重新运行复刻代码")
    
    if line_count == 0 and model_count > 0:
        solutions.append("2. 检查是否绘制了其他类型的元素（圆、圆弧等）")
    
    if problem_layers:
        solutions.append("3. 在 AutoCAD 中打开并解冻所有图层")
        solutions.append("   命令：在【图层管理器】中选择所有图层 → 打开 → 解冻")
    
    solutions.append("4. 在 AutoCAD 中执行 ZOOM EXTENTS 命令（快捷键：Z → E）")
    solutions.append("5. 尝试使用修复版复刻代码: python replicate_fixed.py")
    
    for solution in solutions:
        print(f"  {solution}")
    
    print("\n" + "=" * 70)
    
    # 8. 自动修复选项
    print("\n是否自动尝试修复？")
    print("  1. 开启所有图层")
    print("  2. 缩放到全部显示")
    print("  3. 两者都做")
    print("  0. 不修复")
    
    choice = input("\n请选择 [0-3]: ").strip()
    
    if choice in ['1', '3']:
        print("\n正在开启所有图层...")
        try:
            for layer in cad.doc.Layers:
                layer.LayerOn = True
                layer.Freeze = False
            print("✅ 所有图层已开启并解冻")
        except Exception as e:
            print(f"❌ 修复失败: {e}")
    
    if choice in ['2', '3']:
        print("\n正在缩放到全部显示...")
        try:
            cad.zoom_extents()
            print("✅ 已缩放到全部显示")
        except Exception as e:
            print(f"❌ 缩放失败: {e}")
    
    print("\n诊断完成！")


if __name__ == "__main__":
    diagnose()

