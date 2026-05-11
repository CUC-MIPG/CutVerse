"""
使用 DrawingReplicator 类的各种示例
"""

from drawing_replicator import DrawingReplicator


def example1_replicate_all():
    """示例1: 复刻所有元素"""
    print("\n" + "=" * 80)
    print("示例1: 复刻所有元素")
    print("=" * 80)
    
    replicator = DrawingReplicator()
    if replicator.connect():
        replicator.replicate_all()


def example2_replicate_single_layer():
    """示例2: 复刻单个图层"""
    print("\n" + "=" * 80)
    print("示例2: 复刻单个图层")
    print("=" * 80)
    
    replicator = DrawingReplicator()
    if replicator.connect():
        # 查看所有图层
        layers = replicator.get_available_layers()
        print(f"\n可用图层: {', '.join(layers)}")
        
        # 复刻第一个图层
        if layers:
            layer_name = layers[0]
            print(f"\n将复刻图层: {layer_name}")
            replicator.replicate_layer(layer_name)


def example3_replicate_multiple_layers():
    """示例3: 复刻多个图层"""
    print("\n" + "=" * 80)
    print("示例3: 复刻多个图层")
    print("=" * 80)
    
    replicator = DrawingReplicator()
    if replicator.connect():
        # 指定要复刻的图层
        layer_names = ['0', '标注']  # 根据你的实际图层名称修改
        print(f"\n将复刻图层: {', '.join(layer_names)}")
        replicator.replicate_layers(layer_names)


def example4_replicate_only_lines():
    """示例4: 只复刻直线"""
    print("\n" + "=" * 80)
    print("示例4: 只复刻直线")
    print("=" * 80)
    
    replicator = DrawingReplicator()
    if replicator.connect():
        replicator.replicate_elements(
            lines=True,
            circles=False,
            arcs=False,
            polylines=False,
            texts=False,
            dimensions=False
        )


def example5_replicate_without_dimensions():
    """示例5: 复刻除标注外的所有元素"""
    print("\n" + "=" * 80)
    print("示例5: 复刻除标注外的所有元素")
    print("=" * 80)
    
    replicator = DrawingReplicator()
    if replicator.connect():
        replicator.replicate_elements(
            lines=True,
            circles=True,
            arcs=True,
            polylines=True,
            texts=True,
            dimensions=False  # 不复刻标注
        )


def example6_replicate_specific_layer_lines():
    """示例6: 只复刻特定图层的直线"""
    print("\n" + "=" * 80)
    print("示例6: 只复刻特定图层的直线")
    print("=" * 80)
    
    replicator = DrawingReplicator()
    if replicator.connect():
        layers = replicator.get_available_layers()
        if layers:
            target_layer = layers[0]  # 选择第一个图层
            print(f"\n只复刻图层 '{target_layer}' 的直线")
            
            replicator.replicate_elements(
                lines=True,
                circles=False,
                arcs=False,
                polylines=False,
                texts=False,
                dimensions=False,
                layers=[target_layer]
            )


def example7_check_layer_contents():
    """示例7: 检查图层内容（不绘制）"""
    print("\n" + "=" * 80)
    print("示例7: 检查图层内容")
    print("=" * 80)
    
    replicator = DrawingReplicator()
    
    # 查看所有图层
    layers = replicator.get_available_layers()
    print(f"\n图纸包含 {len(layers)} 个图层:")
    
    # 查看每个图层的元素统计
    for layer_name in layers:
        elements = replicator.get_elements_by_layer(layer_name)
        total = sum(len(v) for v in elements.values())
        
        print(f"\n  图层: {layer_name}")
        print(f"    总计: {total} 个元素")
        for elem_type, elems in elements.items():
            if elems:
                print(f"      - {elem_type}: {len(elems)}")


def example8_custom_filter():
    """示例8: 自定义过滤 - 只复刻包含"标注"图层的内容"""
    print("\n" + "=" * 80)
    print("示例8: 自定义过滤 - 只复刻标注图层")
    print("=" * 80)
    
    replicator = DrawingReplicator()
    if replicator.connect():
        # 找到所有包含"标注"的图层
        all_layers = replicator.get_available_layers()
        dimension_layers = [l for l in all_layers if '标注' in l]
        
        if dimension_layers:
            print(f"\n找到标注相关图层: {', '.join(dimension_layers)}")
            replicator.replicate_layers(dimension_layers)
        else:
            print("\n没有找到标注相关图层")


# 主菜单
def main():
    print("=" * 80)
    print("🎨 DrawingReplicator 使用示例")
    print("=" * 80)
    print()
    print("请选择示例:")
    print("  1. 复刻所有元素")
    print("  2. 复刻单个图层")
    print("  3. 复刻多个图层")
    print("  4. 只复刻直线")
    print("  5. 复刻除标注外的所有元素")
    print("  6. 只复刻特定图层的直线")
    print("  7. 检查图层内容（不绘制）")
    print("  8. 自定义过滤 - 只复刻标注图层")
    print()
    
    choice = input("请选择 (1-8) [默认: 1]: ").strip() or '1'
    
    examples = {
        '1': example1_replicate_all,
        '2': example2_replicate_single_layer,
        '3': example3_replicate_multiple_layers,
        '4': example4_replicate_only_lines,
        '5': example5_replicate_without_dimensions,
        '6': example6_replicate_specific_layer_lines,
        '7': example7_check_layer_contents,
        '8': example8_custom_filter,
    }
    
    if choice in examples:
        examples[choice]()
    else:
        print("无效选择")
    
    print()
    input("按任意键退出...")


if __name__ == "__main__":
    main()
