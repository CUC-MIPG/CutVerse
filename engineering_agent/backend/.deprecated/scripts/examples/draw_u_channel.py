"""
U型渠横断面自动绘制脚本
用于绘制水利工程中的U型渠道横断面图
"""
from autocad_controller import AutoCADController
import math


def draw_u_channel(channel_depth=120, water_depth=100, arc_radius=60, 
                   side_slope=0.5, lining_thickness=10, platform_extend=30):
    """
    绘制U型渠横断面
    
    参数说明:
        channel_depth: 渠道总深度 (cm)
        water_depth: 设计水深 (cm)
        arc_radius: 底部圆弧半径 (cm)
        side_slope: 边坡坡度系数 (水平:垂直，如0.5表示1:2边坡)
        lining_thickness: 衬砌层厚度 (cm)
        platform_extend: 顶部平台延伸长度 (cm)
    """
    
    print("=" * 70)
    print("U型渠横断面自动绘制程序")
    print("=" * 70)
    print(f"\n设计参数:")
    print(f"  渠道总深: {channel_depth} cm")
    print(f"  设计水深: {water_depth} cm")
    print(f"  底部圆弧半径: {arc_radius} cm")
    print(f"  边坡坡度: 1:{1/side_slope if side_slope > 0 else '垂直'}")
    print(f"  衬砌厚度: {lining_thickness} cm")
    print(f"  平台延伸: {platform_extend} cm")
    print("\n正在连接 AutoCAD...")
    
    cad = AutoCADController()
    if not cad.connect():
        print("❌ 连接失败！请确保 AutoCAD 已打开")
        return False
    
    print("✅ 连接成功！开始绘制...\n")
    
    # ==================== 计算关键点位置 ====================
    center_x = 0
    base_y = 0
    arc_center_y = base_y + arc_radius
    
    # 圆弧切点
    left_tangent_x = center_x - arc_radius
    left_tangent_y = arc_center_y
    right_tangent_x = center_x + arc_radius
    right_tangent_y = arc_center_y
    
    # 边坡顶点
    slope_height = channel_depth - arc_radius
    slope_horizontal = slope_height * side_slope
    
    left_top_x = left_tangent_x - slope_horizontal
    left_top_y = base_y + channel_depth
    right_top_x = right_tangent_x + slope_horizontal
    right_top_y = base_y + channel_depth
    
    # 平台延伸
    left_platform_x = left_top_x - platform_extend
    right_platform_x = right_top_x + platform_extend
    
    # ==================== 创建图层 ====================
    print("📁 创建图层...")
    cad.create_layer("渠道轮廓", 4)      # 青色
    cad.create_layer("衬砌层", 8)        # 深灰
    cad.create_layer("填充", 252)        # 浅灰
    cad.create_layer("水位线", 3)        # 绿色
    cad.create_layer("标注", 3)          # 绿色
    cad.create_layer("中心线", 7)        # 白色
    
    # ==================== 绘制中心线 ====================
    print("📏 绘制中心线...")
    cad.set_active_layer("中心线")
    cad.draw_line((center_x, base_y - 20, 0), (center_x, left_top_y + 50, 0))
    
    # ==================== 绘制外轮廓 ====================
    print("🎨 绘制渠道外轮廓...")
    cad.set_active_layer("渠道轮廓")
    
    # 底部圆弧
    cad.draw_circle((center_x, arc_center_y, 0), arc_radius)
    
    # 左侧边坡
    cad.draw_line((left_tangent_x, left_tangent_y, 0), (left_top_x, left_top_y, 0))
    
    # 右侧边坡
    cad.draw_line((right_tangent_x, right_tangent_y, 0), (right_top_x, right_top_y, 0))
    
    # 顶部平台
    cad.draw_line((left_platform_x, left_top_y, 0), (left_top_x, left_top_y, 0))
    cad.draw_line((right_top_x, right_top_y, 0), (right_platform_x, right_top_y, 0))
    
    # 底部封闭
    cad.draw_line((left_tangent_x, left_tangent_y, 0), (left_tangent_x, base_y, 0))
    cad.draw_line((right_tangent_x, right_tangent_y, 0), (right_tangent_x, base_y, 0))
    
    # ==================== 绘制内轮廓（衬砌）====================
    print("🧱 绘制衬砌层...")
    cad.set_active_layer("衬砌层")
    
    inner_arc_radius = arc_radius - lining_thickness
    cad.draw_circle((center_x, arc_center_y, 0), inner_arc_radius)
    
    inner_left_x = center_x - inner_arc_radius
    inner_right_x = center_x + inner_arc_radius
    inner_tangent_y = arc_center_y
    
    inner_left_top_x = left_top_x + lining_thickness + slope_horizontal * (lining_thickness / slope_height)
    inner_left_top_y = left_top_y - lining_thickness
    inner_right_top_x = right_top_x - lining_thickness - slope_horizontal * (lining_thickness / slope_height)
    inner_right_top_y = right_top_y - lining_thickness
    
    cad.draw_line((inner_left_x, inner_tangent_y, 0), (inner_left_top_x, inner_left_top_y, 0))
    cad.draw_line((inner_right_x, inner_tangent_y, 0), (inner_right_top_x, inner_right_top_y, 0))
    cad.draw_line((inner_left_top_x, inner_left_top_y, 0), (left_top_x, left_top_y, 0))
    cad.draw_line((inner_right_top_x, inner_right_top_y, 0), (right_top_x, right_top_y, 0))
    
    # ==================== 绘制填充 ====================
    print("⚪ 绘制衬砌填充...")
    cad.set_active_layer("填充")
    
    # 左侧填充
    for i in range(10):
        for j in range(15):
            x = left_tangent_x + (inner_left_top_x - left_tangent_x) * j / 15 + 2 * i
            y = left_tangent_y + (inner_left_top_y - left_tangent_y) * j / 15 + 3 * (i % 2)
            if left_tangent_x < x < inner_left_top_x:
                cad.draw_circle((x, y, 0), 0.5)
    
    # 右侧填充
    for i in range(10):
        for j in range(15):
            x = right_tangent_x - (right_tangent_x - inner_right_top_x) * j / 15 - 2 * i
            y = right_tangent_y + (inner_right_top_y - right_tangent_y) * j / 15 + 3 * (i % 2)
            if inner_right_top_x < x < right_tangent_x:
                cad.draw_circle((x, y, 0), 0.5)
    
    # 底部圆弧填充
    for angle in range(180, 360, 10):
        for r_offset in range(0, int(lining_thickness), 3):
            angle_rad = math.radians(angle)
            r = arc_radius - r_offset
            x = center_x + r * math.cos(angle_rad)
            y = arc_center_y + r * math.sin(angle_rad)
            cad.draw_circle((x, y, 0), 0.5)
    
    # ==================== 绘制水位线 ====================
    print("💧 绘制水位线...")
    cad.set_active_layer("水位线")
    
    water_level_y = base_y + water_depth
    cad.draw_line((left_platform_x, water_level_y, 0), (right_platform_x, water_level_y, 0))
    
    # 水面波浪
    wave_points = 15
    for i in range(wave_points):
        x1 = left_platform_x + (right_platform_x - left_platform_x) * i / wave_points
        x2 = left_platform_x + (right_platform_x - left_platform_x) * (i + 1) / wave_points
        y_wave = water_level_y + 2 * math.sin(i * math.pi / 3)
        if i % 2 == 0:
            cad.draw_line((x1, water_level_y, 0), ((x1+x2)/2, y_wave, 0))
        else:
            cad.draw_line(((x1+x2)/2, y_wave, 0), (x2, water_level_y, 0))
    
    # 水位符号
    symbol_x = left_platform_x - 20
    cad.draw_line((symbol_x, water_level_y, 0), (symbol_x - 5, water_level_y + 5, 0))
    cad.draw_line((symbol_x, water_level_y, 0), (symbol_x - 5, water_level_y - 5, 0))
    cad.draw_line((symbol_x - 5, water_level_y + 5, 0), (symbol_x - 5, water_level_y - 5, 0))
    
    # ==================== 添加标注 ====================
    print("📐 添加尺寸标注...")
    cad.set_active_layer("标注")
    
    # 顶部总宽度
    dim_y = left_top_y + 30
    cad.draw_line((left_platform_x, dim_y, 0), (right_platform_x, dim_y, 0))
    cad.draw_line((left_platform_x, dim_y - 3, 0), (left_platform_x, dim_y + 3, 0))
    cad.draw_line((right_platform_x, dim_y - 3, 0), (right_platform_x, dim_y + 3, 0))
    
    total_width = (right_platform_x - left_platform_x)
    cad.add_text(f"B={total_width:.0f}cm", (center_x - 15, dim_y + 5, 0), 5)
    
    # 渠道深度
    dim_x = right_platform_x + 20
    cad.draw_line((dim_x, base_y, 0), (dim_x, left_top_y, 0))
    cad.draw_line((dim_x - 3, base_y, 0), (dim_x + 3, base_y, 0))
    cad.draw_line((dim_x - 3, left_top_y, 0), (dim_x + 3, left_top_y, 0))
    cad.add_text(f"H={channel_depth}cm", (dim_x + 5, (base_y + left_top_y)/2 - 3, 0), 4)
    
    # 水深
    dim_x2 = right_platform_x + 40
    cad.draw_line((dim_x2, base_y, 0), (dim_x2, water_level_y, 0))
    cad.draw_line((dim_x2 - 2, base_y, 0), (dim_x2 + 2, base_y, 0))
    cad.draw_line((dim_x2 - 2, water_level_y, 0), (dim_x2 + 2, water_level_y, 0))
    cad.add_text(f"h={water_depth}cm", (dim_x2 + 5, (base_y + water_level_y)/2 - 3, 0), 4)
    
    # 圆弧半径
    cad.draw_line((center_x, arc_center_y, 0), (center_x - arc_radius, arc_center_y, 0))
    cad.add_text(f"R={arc_radius}cm", (center_x - arc_radius/2 - 10, arc_center_y + 5, 0), 4)
    
    # 边坡坡比
    slope_text = f"边坡 1:{1/side_slope:.1f}"
    cad.add_text(slope_text, (left_top_x - 30, left_top_y - 20, 0), 4)
    
    # ==================== 添加说明 ====================
    print("📝 添加图纸说明...")
    
    # 标题
    title_y = left_top_y + 60
    cad.add_text("U型渠横断面设计图", (center_x - 40, title_y, 0), 8)
    
    # 参数表
    param_x = left_platform_x
    param_y = base_y - 40
    cad.add_text("设计参数:", (param_x, param_y, 0), 5)
    cad.add_text(f"渠道总深: {channel_depth}cm", (param_x, param_y - 8, 0), 3.5)
    cad.add_text(f"设计水深: {water_depth}cm", (param_x, param_y - 16, 0), 3.5)
    cad.add_text(f"底部圆弧半径: {arc_radius}cm", (param_x, param_y - 24, 0), 3.5)
    cad.add_text(f"边坡坡度: 1:{1/side_slope:.1f}", (param_x, param_y - 32, 0), 3.5)
    cad.add_text(f"衬砌厚度: {lining_thickness}cm", (param_x, param_y - 40, 0), 3.5)
    
    # 图例
    legend_x = right_platform_x - 50
    legend_y = base_y - 40
    cad.add_text("图例:", (legend_x, legend_y, 0), 5)
    cad.draw_line((legend_x, legend_y - 8, 0), (legend_x + 10, legend_y - 8, 0))
    cad.add_text("渠道轮廓", (legend_x + 12, legend_y - 10, 0), 3)
    cad.draw_line((legend_x, legend_y - 18, 0), (legend_x + 10, legend_y - 18, 0))
    cad.add_text("设计水位", (legend_x + 12, legend_y - 20, 0), 3)
    
    # 缩放显示
    cad.zoom_extents()
    
    print("\n" + "=" * 70)
    print("✅ U型渠横断面绘制完成！")
    print("=" * 70)
    print("\n图纸内容:")
    print(f"  ✓ 渠道轮廓（青色）")
    print(f"  ✓ 衬砌层（深灰，带点状填充）")
    print(f"  ✓ 设计水位线（绿色）")
    print(f"  ✓ 完整尺寸标注")
    print(f"  ✓ 参数说明表")
    print("=" * 70 + "\n")
    
    return True


def main():
    """主函数"""
    print("\n" + "=" * 70)
    print("U型渠横断面自动绘制工具")
    print("=" * 70)
    print("\n功能说明:")
    print("  本程序可以自动绘制标准的U型渠横断面图")
    print("  包含渠道轮廓、衬砌层、水位线和完整标注")
    print("\n使用方法:")
    print("  1. 打开 AutoCAD")
    print("  2. 运行本程序")
    print("  3. 选择使用默认参数或自定义参数")
    print("\n" + "=" * 70)
    
    choice = input("\n使用默认参数？(y/n，直接回车=y): ").strip().lower()
    
    if choice == '' or choice == 'y':
        # 使用默认参数
        print("\n使用默认参数绘制...")
        draw_u_channel()
    else:
        # 自定义参数
        print("\n请输入自定义参数（直接回车使用默认值）:")
        
        try:
            depth = input("  渠道总深(cm) [默认120]: ").strip()
            channel_depth = float(depth) if depth else 120
            
            water = input("  设计水深(cm) [默认100]: ").strip()
            water_depth = float(water) if water else 100
            
            radius = input("  底部圆弧半径(cm) [默认60]: ").strip()
            arc_radius = float(radius) if radius else 60
            
            slope = input("  边坡坡度系数 [默认0.5，即1:2]: ").strip()
            side_slope = float(slope) if slope else 0.5
            
            lining = input("  衬砌厚度(cm) [默认10]: ").strip()
            lining_thickness = float(lining) if lining else 10
            
            platform = input("  平台延伸(cm) [默认30]: ").strip()
            platform_extend = float(platform) if platform else 30
            
            print("\n开始绘制...")
            draw_u_channel(channel_depth, water_depth, arc_radius, 
                          side_slope, lining_thickness, platform_extend)
        except ValueError as e:
            print(f"\n❌ 参数输入错误: {e}")
            print("请输入有效的数值")
            return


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

