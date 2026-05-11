"""
图纸结构分析脚本
自动识别大图纸中包含的小图纸数量
"""
from autocad_controller import AutoCADController


def main():
    """主函数"""
    print("=" * 70)
    print("AutoCAD 图纸结构分析工具")
    print("=" * 70)
    print("\n功能说明：")
    print("  - 自动识别大图纸中包含的小图纸数量")
    print("  - 分析布局和视口结构")
    print("  - 统计图块使用情况")
    print("  - 提供图纸组织建议")
    print("\n" + "=" * 70)
    
    # 连接到 AutoCAD
    cad = AutoCADController()
    if not cad.connect():
        print("\n❌ 无法连接到 AutoCAD！")
        print("请确保：")
        print("  1. AutoCAD 已经打开")
        print("  2. 已加载需要分析的图纸")
        return
    
    print("\n✅ 成功连接到 AutoCAD")
    print("\n正在分析图纸结构...\n")
    
    # ========== 综合分析 ==========
    cad.analyze_drawing_structure()
    
    # ========== 详细视口分析 ==========
    print("\n" + "=" * 70)
    print("详细视口分析")
    print("=" * 70)
    
    viewports_info = cad.get_all_viewports_info()
    
    if viewports_info:
        total_small = sum(v['实际小图纸数'] for v in viewports_info.values())
        print(f"\n📐 检测到 {len(viewports_info)} 个布局，共包含 {total_small} 个小图纸视口\n")
        
        for idx, (layout_name, vp_info) in enumerate(viewports_info.items(), 1):
            print(f"{idx}. 布局: {layout_name}")
            print(f"   - 视口总数: {vp_info['总视口数']}")
            print(f"   - 小图纸数: {vp_info['实际小图纸数']}")
            print()
        
        print("-" * 70)
        print(f"✅ 结论: 这是一张包含 {total_small} 个小图纸的综合图纸")
        print("-" * 70)
    else:
        print("\n📝 这是一张单一的模型空间图纸")
        print("   所有内容都在模型空间中，未使用图纸布局")
    
    # ========== 布局建议 ==========
    print("\n" + "=" * 70)
    print("图纸组织建议")
    print("=" * 70)
    
    info = cad.get_drawing_info()
    model_entities = info.get('模型空间实体数', 0)
    paper_entities = info.get('图纸空间实体数', 0)
    
    print(f"\n当前状态:")
    print(f"  - 模型空间实体: {model_entities} 个")
    print(f"  - 图纸空间实体: {paper_entities} 个")
    
    if paper_entities == 0:
        print("\n💡 建议:")
        print("  - 如需创建多个小图纸，建议使用图纸空间布局")
        print("  - 可以创建多个布局，每个布局包含多个视口")
        print("  - 这样可以将模型空间的不同视图组织在一起")
    elif viewports_info and total_small > 0:
        print("\n✅ 图纸组织良好:")
        print("  - 已使用图纸空间布局")
        print("  - 视口组织规范")
    
    # ========== 图块分析 ==========
    print("\n" + "=" * 70)
    print("图块使用分析")
    print("=" * 70)
    
    blocks = cad.get_blocks_count()
    if blocks:
        print(f"\n图块类型数: {len(blocks)}")
        print(f"图块引用总数: {sum(blocks.values())}")
        
        # 显示前5个最常用的图块
        sorted_blocks = sorted(blocks.items(), key=lambda x: x[1], reverse=True)[:5]
        print("\n最常用的图块:")
        for idx, (block_name, count) in enumerate(sorted_blocks, 1):
            print(f"  {idx}. {block_name}: {count} 次")
        
        print("\n💡 说明:")
        print("  - 图块可以提高绘图效率")
        print("  - 重复使用的元素建议制作成图块")
    else:
        print("\n未检测到图块使用")
        print("\n💡 建议:")
        print("  - 对于重复出现的图形元素，建议创建图块")
        print("  - 可以提高绘图效率和图纸管理")
    
    # ========== 实体复杂度分析 ==========
    print("\n" + "=" * 70)
    print("实体复杂度分析")
    print("=" * 70)
    
    entities = cad.get_entities_by_type()
    total_entities = sum(entities.values())
    
    print(f"\n实体总数: {total_entities}")
    
    if total_entities < 1000:
        complexity = "简单"
        print(f"复杂度: {complexity} ⚪")
    elif total_entities < 5000:
        complexity = "中等"
        print(f"复杂度: {complexity} 🟡")
    elif total_entities < 10000:
        complexity = "复杂"
        print(f"复杂度: {complexity} 🟠")
    else:
        complexity = "非常复杂"
        print(f"复杂度: {complexity} 🔴")
        print("\n⚠️  注意: 图纸实体数量较多，可能影响性能")
        print("   建议:")
        print("   - 清理不必要的实体")
        print("   - 将部分内容移至外部参照（XREF）")
        print("   - 使用图块替代重复元素")
    
    # ========== 导出报告 ==========
    print("\n" + "=" * 70)
    print("分析报告已生成")
    print("=" * 70)
    
    # 创建简单的文本报告
    report = f"""
图纸结构分析报告
{'=' * 70}

文件信息:
  文件名: {info.get('文件名', 'N/A')}
  版本: {info.get('AutoCAD版本', 'N/A')}

布局信息:
  布局数量: {len(viewports_info) if viewports_info else 0}
  小图纸数量: {sum(v['实际小图纸数'] for v in viewports_info.values()) if viewports_info else 0}

实体统计:
  模型空间: {model_entities} 个
  图纸空间: {paper_entities} 个
  总计: {model_entities + paper_entities} 个

图块统计:
  图块类型: {len(blocks) if blocks else 0}
  图块引用: {sum(blocks.values()) if blocks else 0} 次

复杂度评估: {complexity}

{'=' * 70}
分析时间: {__import__('datetime').datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
"""
    
    # 保存报告
    try:
        with open('图纸分析报告.txt', 'w', encoding='utf-8') as f:
            f.write(report)
        print("\n✅ 分析报告已保存到: 图纸分析报告.txt")
    except:
        print("\n⚠️  无法保存报告文件")
    
    print("\n" + "=" * 70)
    print("分析完成！")
    print("=" * 70)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n⚠️  用户中断操作")
    except Exception as e:
        print(f"\n\n❌ 发生错误: {e}")
        import traceback
        traceback.print_exc()
    
    input("\n按回车键退出...")

