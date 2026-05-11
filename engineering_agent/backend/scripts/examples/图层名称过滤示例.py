"""
使用新增的图层名称过滤功能
"""

from drawing_replicator import DrawingReplicator


def demo_find_by_keyword():
    """演示：按单个关键词查找"""
    print("\n" + "=" * 80)
    print("演示1: 查找包含'结构'的图层")
    print("=" * 80)
    
    replicator = DrawingReplicator()
    
    # 查找包含"结构"的图层
    layers = replicator.find_layers_by_keyword('结构')
    print(f"\n找到 {len(layers)} 个图层: {', '.join(layers) if layers else '无'}")
    
    # 连接并复刻
    if layers and replicator.connect():
        replicator.replicate_layers(layers)


def demo_find_by_multiple_keywords():
    """演示：按多个关键词查找"""
    print("\n" + "=" * 80)
    print("演示2: 查找包含'结构'或'标注'或'DIM'的图层")
    print("=" * 80)
    
    replicator = DrawingReplicator()
    
    # 查找包含任意关键词的图层
    layers = replicator.find_layers_by_keywords(['结构', '标注', 'DIM'], match_any=True)
    print(f"\n找到 {len(layers)} 个图层: {', '.join(layers) if layers else '无'}")
    
    if layers:
        for layer in layers:
            elements = replicator.get_elements_by_layer(layer)
            total = sum(len(v) for v in elements.values())
            print(f"  - {layer}: {total} 个元素")


def demo_exclude_by_keyword():
    """演示：排除特定关键词"""
    print("\n" + "=" * 80)
    print("演示3: 复刻除了'标注'之外的所有图层")
    print("=" * 80)
    
    replicator = DrawingReplicator()
    
    # 获取不包含"标注"的图层
    layers = replicator.exclude_layers_by_keyword('标注')
    print(f"\n找到 {len(layers)} 个图层: {', '.join(layers) if layers else '无'}")
    
    if layers and replicator.connect():
        replicator.replicate_layers(layers)


def demo_complex_filter():
    """演示：复杂过滤"""
    print("\n" + "=" * 80)
    print("演示4: 复杂过滤 - 包含'结构'但不包含'辅助'")
    print("=" * 80)
    
    replicator = DrawingReplicator()
    
    # 先找包含"结构"的
    layers_with_structure = replicator.find_layers_by_keyword('结构')
    print(f"\n包含'结构'的图层: {', '.join(layers_with_structure)}")
    
    # 再排除包含"辅助"的
    final_layers = [l for l in layers_with_structure if '辅助' not in l.lower()]
    print(f"排除'辅助'后: {', '.join(final_layers) if final_layers else '无'}")
    
    if final_layers and replicator.connect():
        replicator.replicate_layers(final_layers)


def demo_case_sensitive():
    """演示：区分大小写"""
    print("\n" + "=" * 80)
    print("演示5: 区分大小写查找")
    print("=" * 80)
    
    replicator = DrawingReplicator()
    
    # 不区分大小写（默认）
    layers_insensitive = replicator.find_layers_by_keyword('dim', case_sensitive=False)
    print(f"\n不区分大小写 'dim': {', '.join(layers_insensitive) if layers_insensitive else '无'}")
    
    # 区分大小写
    layers_sensitive = replicator.find_layers_by_keyword('dim', case_sensitive=True)
    print(f"区分大小写 'dim': {', '.join(layers_sensitive) if layers_sensitive else '无'}")


def demo_practical_use_cases():
    """演示：实际使用场景"""
    print("\n" + "=" * 80)
    print("演示6: 实际使用场景")
    print("=" * 80)
    
    replicator = DrawingReplicator()
    
    print("\n场景1: 只导出结构相关图层")
    structure_layers = replicator.find_layers_by_keywords(['结构', '轮廓', '主体'])
    print(f"  找到: {', '.join(structure_layers) if structure_layers else '无'}")
    
    print("\n场景2: 只导出标注相关图层")
    dim_layers = replicator.find_layers_by_keywords(['标注', 'DIM', 'dimension'])
    print(f"  找到: {', '.join(dim_layers) if dim_layers else '无'}")
    
    print("\n场景3: 导出除辅助和临时图层外的所有内容")
    exclude_keywords = ['辅助', '临时', 'temp', 'aux']
    all_layers = replicator.get_available_layers()
    main_layers = [l for l in all_layers 
                   if not any(kw in l.lower() for kw in exclude_keywords)]
    print(f"  找到: {', '.join(main_layers) if main_layers else '无'}")
    
    # 选择一个场景执行
    print("\n" + "-" * 80)
    choice = input("选择要执行的场景 (1/2/3) [回车跳过]: ").strip()
    
    selected_layers = None
    if choice == '1':
        selected_layers = structure_layers
    elif choice == '2':
        selected_layers = dim_layers
    elif choice == '3':
        selected_layers = main_layers
    
    if selected_layers and replicator.connect():
        replicator.replicate_layers(selected_layers)


# 主菜单
def main():
    print("=" * 80)
    print("🎨 图层名称过滤功能演示")
    print("=" * 80)
    print()
    print("新增功能:")
    print("  ✅ find_layers_by_keyword() - 单关键词查找")
    print("  ✅ find_layers_by_keywords() - 多关键词查找")
    print("  ✅ exclude_layers_by_keyword() - 排除关键词")
    print("  ✅ 支持不区分大小写")
    print()
    print("选择演示:")
    print("  1. 按单个关键词查找（如: 结构）")
    print("  2. 按多个关键词查找（如: 结构/标注/DIM）")
    print("  3. 排除特定关键词（如: 排除标注）")
    print("  4. 复杂过滤（如: 包含结构但不包含辅助）")
    print("  5. 区分大小写")
    print("  6. 实际使用场景（推荐）⭐")
    print()
    
    choice = input("请选择 (1-6) [默认: 6]: ").strip() or '6'
    
    demos = {
        '1': demo_find_by_keyword,
        '2': demo_find_by_multiple_keywords,
        '3': demo_exclude_by_keyword,
        '4': demo_complex_filter,
        '5': demo_case_sensitive,
        '6': demo_practical_use_cases,
    }
    
    if choice in demos:
        demos[choice]()
    else:
        print("无效选择")
    
    print()
    input("按任意键退出...")


if __name__ == "__main__":
    main()

