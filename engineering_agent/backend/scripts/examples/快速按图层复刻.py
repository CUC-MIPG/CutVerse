"""
快速按图层名称复刻 - 最简单的方式
"""

from drawing_replicator import DrawingReplicator


def replicate_by_name(layer_keyword: str):
    """
    根据图层名称关键词复刻
    
    Args:
        layer_keyword: 图层名称关键词，如 "结构线", "标注", "轮廓" 等
    """
    print("=" * 80)
    print(f"🎨 复刻包含 '{layer_keyword}' 的图层")
    print("=" * 80)
    
    # 创建复刻器
    replicator = DrawingReplicator()
    
    # 查找匹配的图层
    matched_layers = replicator.find_layers_by_keyword(layer_keyword)
    
    if not matched_layers:
        print(f"\n❌ 没有找到包含 '{layer_keyword}' 的图层")
        print("\n所有可用图层:")
        for layer in replicator.get_available_layers():
            print(f"  - {layer}")
        return
    
    # 显示找到的图层
    print(f"\n✅ 找到 {len(matched_layers)} 个匹配的图层:")
    for layer in matched_layers:
        elements = replicator.get_elements_by_layer(layer)
        total = sum(len(v) for v in elements.values())
        print(f"  - {layer} ({total} 个元素)")
    
    # 连接 AutoCAD
    print("\n连接 AutoCAD...")
    if not replicator.connect():
        return
    
    # 复刻
    print(f"\n开始复刻...")
    replicator.replicate_layers(matched_layers)
    
    print(f"\n✅ 完成！")


# 使用示例
if __name__ == "__main__":
    print("=" * 80)
    print("🎨 快速按图层复刻工具")
    print("=" * 80)
    print()
    print("这个工具可以快速复刻包含特定名称的图层")
    print()
    
    # 先显示所有图层
    replicator = DrawingReplicator()
    all_layers = replicator.get_available_layers()
    
    print("当前图纸的所有图层:")
    for i, layer in enumerate(all_layers, 1):
        elements = replicator.get_elements_by_layer(layer)
        total = sum(len(v) for v in elements.values())
        print(f"  {i}. {layer} ({total} 个元素)")
    
    print()
    print("=" * 80)
    print()
    print("请输入图层名称或关键词:")
    print("  例如: 结构线, 标注, 轮廓, DIM, 0")
    print("  支持部分匹配，如输入 '结构' 会匹配 '结构线'、'结构-主' 等")
    print()
    
    keyword = input("请输入: ").strip()
    
    if keyword:
        print()
        replicate_by_name(keyword)
    else:
        print("\n❌ 未输入关键词")
    
    print()
    input("按任意键退出...")

