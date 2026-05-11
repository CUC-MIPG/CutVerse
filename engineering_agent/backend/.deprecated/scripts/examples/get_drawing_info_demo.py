"""
获取 AutoCAD 图纸信息演示脚本
演示如何使用各种信息获取功能
"""
from autocad_controller import AutoCADController


def demo_get_info():
    """演示获取图纸信息的各种方法"""
    
    # 连接到 AutoCAD
    cad = AutoCADController()
    if not cad.connect():
        print("无法连接到 AutoCAD，请确保 AutoCAD 已打开！")
        return
    
    print("\n" + "🔍 开始获取图纸信息...\n")
    
    # 1. 获取基本图纸信息
    print("【1】基本图纸信息")
    cad.print_drawing_info()
    
    # 2. 获取图层详情
    print("【2】图层详细信息")
    cad.print_layer_details()
    
    # 3. 获取实体统计
    print("【3】实体类型统计")
    cad.print_entity_statistics()
    
    # 4. 获取图纸边界
    print("【4】图纸边界信息")
    cad.print_bounds()
    
    # 5. 编程方式获取信息（返回字典）
    print("【5】编程方式获取数据")
    print("=" * 60)
    
    # 获取图纸信息字典
    info = cad.get_drawing_info()
    print(f"文件名: {info.get('文件名')}")
    print(f"实体总数: {info.get('模型空间实体数')}")
    print(f"图层数: {info.get('图层总数')}")
    
    # 获取图层列表
    layers = cad.get_all_layers()
    print(f"图层列表: {', '.join(layers[:5])}{'...' if len(layers) > 5 else ''}")
    
    # 获取实体类型统计
    entities = cad.get_entities_by_type()
    print(f"实体类型: {list(entities.keys())[:3]}")
    
    # 获取边界
    bounds = cad.get_bounds()
    print(f"边界范围: {bounds}")
    
    print("=" * 60)
    
    print("\n✅ 信息获取完成！")


def demo_get_specific_info():
    """演示获取特定信息"""
    
    cad = AutoCADController()
    if not cad.connect():
        return
    
    print("\n" + "=" * 60)
    print("获取特定图层信息示例")
    print("=" * 60)
    
    # 获取图层详细信息
    layers = cad.get_layer_details()
    
    # 筛选特定图层
    print("\n开启的图层：")
    for layer in layers:
        if layer['是否开启']:
            print(f"  - {layer['名称']} (颜色: {layer['颜色']})")
    
    print("\n冻结的图层：")
    frozen_layers = [l for l in layers if l['是否冻结']]
    if frozen_layers:
        for layer in frozen_layers:
            print(f"  - {layer['名称']}")
    else:
        print("  无冻结图层")
    
    print("\n锁定的图层：")
    locked_layers = [l for l in layers if l['是否锁定']]
    if locked_layers:
        for layer in locked_layers:
            print(f"  - {layer['名称']}")
    else:
        print("  无锁定图层")


if __name__ == "__main__":
    print("=" * 60)
    print("AutoCAD 图纸信息获取演示")
    print("=" * 60)
    print("请确保 AutoCAD 已打开并加载了图纸\n")
    
    input("按回车键开始...")
    
    # 运行主演示
    demo_get_info()
    
    # 询问是否查看特定信息
    choice = input("\n是否查看图层筛选示例？(y/n): ").strip().lower()
    if choice == 'y':
        demo_get_specific_info()
    
    print("\n感谢使用！")

