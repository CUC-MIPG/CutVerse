"""
按图层名称复刻的各种方法
"""

from drawing_replicator import DrawingReplicator


def example1_exact_layer_name():
    """方法1: 使用精确图层名称"""
    print("\n" + "=" * 80)
    print("方法1: 使用精确图层名称")
    print("=" * 80)
    
    replicator = DrawingReplicator()
    
    # 查看所有图层
    print("\n可用图层:")
    for layer in replicator.get_available_layers():
        print(f"  - {layer}")
    
    # 连接并复刻指定图层
    if replicator.connect():
        # 复刻单个图层（精确匹配）
        replicator.replicate_layer('标注')
        
        # 或复刻多个图层
        # replicator.replicate_layers(['0', '标注', '轮廓'])


def example2_fuzzy_match():
    """方法2: 模糊匹配图层名称"""
    print("\n" + "=" * 80)
    print("方法2: 模糊匹配图层名称")
    print("=" * 80)
    
    replicator = DrawingReplicator()
    
    # 查找包含"结构"的图层
    keyword = "结构"
    all_layers = replicator.get_available_layers()
    matched_layers = [layer for layer in all_layers if keyword in layer]
    
    print(f"\n所有图层: {', '.join(all_layers)}")
    print(f"包含'{keyword}'的图层: {', '.join(matched_layers) if matched_layers else '无'}")
    
    if matched_layers and replicator.connect():
        print(f"\n将复刻: {', '.join(matched_layers)}")
        replicator.replicate_layers(matched_layers)
    else:
        print(f"没有找到包含'{keyword}'的图层")


def example3_multiple_keywords():
    """方法3: 多个关键词匹配"""
    print("\n" + "=" * 80)
    print("方法3: 多个关键词匹配")
    print("=" * 80)
    
    replicator = DrawingReplicator()
    
    # 查找包含多个关键词的图层
    keywords = ["结构", "标注", "DIM"]  # 可以匹配多个关键词
    all_layers = replicator.get_available_layers()
    
    matched_layers = []
    for layer in all_layers:
        for keyword in keywords:
            if keyword.lower() in layer.lower():  # 不区分大小写
                matched_layers.append(layer)
                break  # 找到一个关键词就够了
    
    print(f"\n所有图层: {', '.join(all_layers)}")
    print(f"匹配的图层: {', '.join(matched_layers) if matched_layers else '无'}")
    
    if matched_layers and replicator.connect():
        replicator.replicate_layers(matched_layers)


def example4_exclude_layers():
    """方法4: 排除特定图层"""
    print("\n" + "=" * 80)
    print("方法4: 排除特定图层")
    print("=" * 80)
    
    replicator = DrawingReplicator()
    
    # 复刻除了"标注"和"辅助"图层之外的所有图层
    exclude_keywords = ["标注", "辅助", "temp"]
    all_layers = replicator.get_available_layers()
    
    # 过滤掉包含排除关键词的图层
    filtered_layers = []
    for layer in all_layers:
        should_exclude = False
        for keyword in exclude_keywords:
            if keyword.lower() in layer.lower():
                should_exclude = True
                break
        if not should_exclude:
            filtered_layers.append(layer)
    
    print(f"\n所有图层: {', '.join(all_layers)}")
    print(f"排除后的图层: {', '.join(filtered_layers) if filtered_layers else '无'}")
    
    if filtered_layers and replicator.connect():
        replicator.replicate_layers(filtered_layers)


def example5_layer_with_specific_elements():
    """方法5: 查看特定图层包含的元素"""
    print("\n" + "=" * 80)
    print("方法5: 查看图层内容")
    print("=" * 80)
    
    replicator = DrawingReplicator()
    
    # 查找包含"结构"的图层
    keyword = "结构"
    all_layers = replicator.get_available_layers()
    matched_layers = [layer for layer in all_layers if keyword in layer]
    
    if matched_layers:
        print(f"\n找到包含'{keyword}'的图层:")
        for layer in matched_layers:
            elements = replicator.get_elements_by_layer(layer)
            total = sum(len(v) for v in elements.values())
            
            print(f"\n  图层: {layer}")
            print(f"    总计: {total} 个元素")
            for elem_type, elems in elements.items():
                if elems:
                    print(f"      - {elem_type}: {len(elems)}")
        
        # 确认后再复刻
        if input("\n是否复刻这些图层? (y/n): ").lower() == 'y':
            if replicator.connect():
                replicator.replicate_layers(matched_layers)
    else:
        print(f"没有找到包含'{keyword}'的图层")


def example6_interactive():
    """方法6: 交互式选择图层"""
    print("\n" + "=" * 80)
    print("方法6: 交互式选择")
    print("=" * 80)
    
    replicator = DrawingReplicator()
    
    # 显示所有图层
    all_layers = replicator.get_available_layers()
    print("\n可用图层:")
    for i, layer in enumerate(all_layers, 1):
        # 显示图层及其元素统计
        elements = replicator.get_elements_by_layer(layer)
        total = sum(len(v) for v in elements.values())
        print(f"  {i}. {layer} ({total} 个元素)")
    
    # 用户输入
    print("\n请选择要复刻的图层:")
    print("  - 输入图层名称（如: 标注）")
    print("  - 输入关键词匹配（如: *结构* 匹配所有包含'结构'的图层）")
    print("  - 输入多个，用逗号分隔（如: 标注,轮廓）")
    print("  - 输入 'all' 复刻所有图层")
    
    choice = input("\n你的选择: ").strip()
    
    selected_layers = []
    
    if choice.lower() == 'all':
        selected_layers = all_layers
    elif choice.startswith('*') and choice.endswith('*'):
        # 关键词匹配
        keyword = choice.strip('*')
        selected_layers = [l for l in all_layers if keyword in l]
    elif ',' in choice:
        # 多个图层
        selected_layers = [l.strip() for l in choice.split(',') if l.strip() in all_layers]
    elif choice in all_layers:
        # 单个图层
        selected_layers = [choice]
    else:
        # 尝试作为关键词匹配
        selected_layers = [l for l in all_layers if choice in l]
    
    if selected_layers:
        print(f"\n将复刻: {', '.join(selected_layers)}")
        if replicator.connect():
            replicator.replicate_layers(selected_layers)
    else:
        print("没有找到匹配的图层")


def example7_by_prefix():
    """方法7: 按前缀分组复刻"""
    print("\n" + "=" * 80)
    print("方法7: 按前缀分组")
    print("=" * 80)
    
    replicator = DrawingReplicator()
    
    # 按前缀分组图层
    all_layers = replicator.get_available_layers()
    
    # 常见的图层前缀
    prefixes = {
        '结构': [],
        '标注': [],
        '文字': [],
        '轮廓': [],
        '其他': []
    }
    
    for layer in all_layers:
        matched = False
        for prefix in prefixes.keys():
            if prefix != '其他' and layer.startswith(prefix):
                prefixes[prefix].append(layer)
                matched = True
                break
        if not matched:
            prefixes['其他'].append(layer)
    
    # 显示分组
    print("\n图层分组:")
    for prefix, layers in prefixes.items():
        if layers:
            print(f"\n  {prefix}:")
            for layer in layers:
                print(f"    - {layer}")
    
    # 选择要复刻的分组
    print("\n请选择要复刻的分组:")
    for prefix, layers in prefixes.items():
        if layers:
            print(f"  - {prefix}")
    
    choice = input("\n你的选择: ").strip()
    
    if choice in prefixes and prefixes[choice]:
        selected_layers = prefixes[choice]
        print(f"\n将复刻 '{choice}' 分组: {', '.join(selected_layers)}")
        if replicator.connect():
            replicator.replicate_layers(selected_layers)
    else:
        print("无效的选择")


# 主菜单
def main():
    print("=" * 80)
    print("🎨 按图层名称复刻 - 示例集合")
    print("=" * 80)
    print()
    print("选择一个示例:")
    print("  1. 精确图层名称")
    print("  2. 模糊匹配（如: 查找所有包含'结构'的图层）")
    print("  3. 多个关键词匹配")
    print("  4. 排除特定图层")
    print("  5. 查看图层内容后再复刻")
    print("  6. 交互式选择（推荐）⭐")
    print("  7. 按前缀分组")
    print()
    
    choice = input("请选择 (1-7) [默认: 6]: ").strip() or '6'
    
    examples = {
        '1': example1_exact_layer_name,
        '2': example2_fuzzy_match,
        '3': example3_multiple_keywords,
        '4': example4_exclude_layers,
        '5': example5_layer_with_specific_elements,
        '6': example6_interactive,
        '7': example7_by_prefix,
    }
    
    if choice in examples:
        examples[choice]()
    else:
        print("无效选择")
    
    print()
    input("按任意键退出...")


if __name__ == "__main__":
    main()

