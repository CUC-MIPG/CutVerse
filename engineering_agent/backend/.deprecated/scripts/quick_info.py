"""
快速获取 AutoCAD 图纸信息
最简化版本 - 只显示关键信息
"""
from autocad_controller import AutoCADController


def quick_info():
    """快速显示关键信息"""
    cad = AutoCADController()
    
    if not cad.connect():
        print("❌ 无法连接到 AutoCAD")
        return
    
    print("\n" + "=" * 60)
    print("📐 图纸快速信息")
    print("=" * 60)
    
    # 基本信息
    info = cad.get_drawing_info()
    print(f"\n文件名: {info.get('文件名')}")
    print(f"路径: {info.get('完整路径', '未保存')}")
    
    # 内容统计
    print(f"\n📊 统计:")
    print(f"  - 实体数: {info.get('模型空间实体数', 0)}")
    print(f"  - 图层数: {info.get('图层总数', 0)}")
    print(f"  - 当前图层: {info.get('当前图层')}")
    
    # 实体类型
    entities = cad.get_entities_by_type()
    if entities:
        print(f"\n🎨 主要内容:")
        type_names = {
            'AcDbLine': '直线',
            'AcDbCircle': '圆',
            'AcDbArc': '圆弧',
            'AcDbPolyline': '多段线',
            'AcDbText': '文字',
            'AcDbBlockReference': '块',
        }
        for entity_type, count in sorted(entities.items(), key=lambda x: x[1], reverse=True)[:3]:
            name = type_names.get(entity_type, entity_type)
            print(f"  - {name}: {count} 个")
    
    # 边界
    bounds = cad.get_bounds()
    if bounds != ((0, 0), (0, 0)):
        min_p, max_p = bounds
        width = max_p[0] - min_p[0]
        height = max_p[1] - min_p[1]
        print(f"\n📏 尺寸: {width:.1f} x {height:.1f}")
    
    # 图块
    blocks = cad.get_blocks_count()
    if blocks:
        print(f"\n🧩 图块: {len(blocks)} 种, 共 {sum(blocks.values())} 个")
    
    # 布局和视口
    viewports = cad.get_all_viewports_info()
    if viewports:
        total = sum(v['实际小图纸数'] for v in viewports.values())
        if total > 0:
            print(f"\n📋 包含 {total} 个小图纸视口")
    
    print("\n" + "=" * 60)


if __name__ == "__main__":
    quick_info()

