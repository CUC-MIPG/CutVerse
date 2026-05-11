"""
AutoCAD 控制示例集合
包含各种常用操作的示例代码
"""
from autocad_controller import AutoCADController
import math


def example_basic_shapes():
    """示例1: 绘制基本图形"""
    print("=" * 50)
    print("示例1: 绘制基本图形")
    print("=" * 50)
    
    cad = AutoCADController()
    if not cad.connect():
        return
    
    # 绘制正方形
    cad.draw_rectangle((0, 0), (50, 50))
    
    # 绘制圆
    cad.draw_circle((25, 25, 0), 20)
    
    # 绘制对角线
    cad.draw_line((0, 0, 0), (50, 50, 0))
    cad.draw_line((0, 50, 0), (50, 0, 0))
    
    cad.zoom_extents()
    print("基本图形绘制完成！\n")


def example_layer_management():
    """示例2: 图层管理"""
    print("=" * 50)
    print("示例2: 图层管理")
    print("=" * 50)
    
    cad = AutoCADController()
    if not cad.connect():
        return
    
    # 创建新图层
    cad.create_layer("墙体", 1)  # 红色
    cad.create_layer("门窗", 3)  # 绿色
    cad.create_layer("标注", 5)  # 蓝色
    
    # 在墙体图层绘制
    cad.set_active_layer("墙体")
    cad.draw_rectangle((0, 0), (200, 150))
    
    # 在门窗图层绘制
    cad.set_active_layer("门窗")
    cad.draw_rectangle((50, 0), (70, 30))
    
    # 在标注图层添加文字
    cad.set_active_layer("标注")
    cad.add_text("墙体: 200x150", (10, 160, 0), 5)
    cad.add_text("门: 20x30", (50, -10, 0), 3)
    
    cad.zoom_extents()
    print("图层管理示例完成！\n")


def example_pattern_drawing():
    """示例3: 绘制图案"""
    print("=" * 50)
    print("示例3: 绘制图案")
    print("=" * 50)
    
    cad = AutoCADController()
    if not cad.connect():
        return
    
    # 绘制网格
    spacing = 20
    for i in range(11):
        # 竖线
        cad.draw_line((i * spacing, 0, 0), (i * spacing, 200, 0))
        # 横线
        cad.draw_line((0, i * spacing, 0), (200, i * spacing, 0))
    
    # 在交点处绘制小圆
    for i in range(0, 11, 2):
        for j in range(0, 11, 2):
            cad.draw_circle((i * spacing, j * spacing, 0), 2)
    
    cad.zoom_extents()
    print("图案绘制完成！\n")


def example_geometric_shapes():
    """示例4: 绘制几何图形"""
    print("=" * 50)
    print("示例4: 绘制几何图形")
    print("=" * 50)
    
    cad = AutoCADController()
    if not cad.connect():
        return
    
    # 绘制正多边形（六边形）
    center_x, center_y = 100, 100
    radius = 40
    sides = 6
    
    for i in range(sides):
        angle1 = 2 * math.pi * i / sides
        angle2 = 2 * math.pi * (i + 1) / sides
        
        x1 = center_x + radius * math.cos(angle1)
        y1 = center_y + radius * math.sin(angle1)
        x2 = center_x + radius * math.cos(angle2)
        y2 = center_y + radius * math.sin(angle2)
        
        cad.draw_line((x1, y1, 0), (x2, y2, 0))
    
    # 在中心添加文字
    cad.add_text("六边形", (center_x - 15, center_y - 5, 0), 8)
    
    # 绘制外接圆
    cad.draw_circle((center_x, center_y, 0), radius)
    
    cad.zoom_extents()
    print("几何图形绘制完成！\n")


def example_execute_commands():
    """示例5: 执行AutoCAD命令"""
    print("=" * 50)
    print("示例5: 执行AutoCAD命令")
    print("=" * 50)
    
    cad = AutoCADController()
    if not cad.connect():
        return
    
    # 使用命令绘制圆
    cad.execute_command("_CIRCLE 50,50 30")
    
    # 使用命令绘制线
    cad.execute_command("_LINE 0,0 100,100 ")
    
    # 重生成图形
    cad.execute_command("_REGEN")
    
    cad.zoom_extents()
    print("命令执行完成！\n")


def example_house_floor_plan():
    """示例6: 绘制简单的房屋平面图"""
    print("=" * 50)
    print("示例6: 绘制房屋平面图")
    print("=" * 50)
    
    cad = AutoCADController()
    if not cad.connect():
        return
    
    # 创建图层
    cad.create_layer("外墙", 1)
    cad.create_layer("内墙", 2)
    cad.create_layer("门", 3)
    cad.create_layer("家具", 4)
    cad.create_layer("标注", 7)
    
    # 绘制外墙
    cad.set_active_layer("外墙")
    cad.draw_rectangle((0, 0), (400, 300))
    
    # 绘制内墙（分隔房间）
    cad.set_active_layer("内墙")
    cad.draw_line((200, 0, 0), (200, 300, 0))  # 中间竖墙
    cad.draw_line((0, 150, 0), (200, 150, 0))  # 左侧横墙
    
    # 绘制门
    cad.set_active_layer("门")
    cad.draw_line((180, 150, 0), (200, 150, 0))  # 门
    cad.draw_line((200, 280, 0), (200, 300, 0))  # 门
    
    # 添加标注
    cad.set_active_layer("标注")
    cad.add_text("客厅", (250, 150, 0), 15)
    cad.add_text("卧室1", (100, 200, 0), 12)
    cad.add_text("卧室2", (100, 50, 0), 12)
    cad.add_text("400 x 300", (150, -20, 0), 10)
    
    cad.zoom_extents()
    print("房屋平面图绘制完成！\n")


def example_luxury_house_150sqm():
    """示例7: 绘制150平米高质量三室一厅户型图"""
    print("=" * 50)
    print("示例7: 绘制150平米三室一厅户型图")
    print("=" * 50)
    
    cad = AutoCADController()
    if not cad.connect():
        return
    
    # 创建专业图层
    cad.create_layer("外墙", 1)      # 红色
    cad.create_layer("内墙", 8)      # 深灰色
    cad.create_layer("门", 3)        # 绿色
    cad.create_layer("窗户", 4)      # 青色
    cad.create_layer("家具", 6)      # 洋红色
    cad.create_layer("卫浴", 5)      # 蓝色
    cad.create_layer("标注", 7)      # 白色
    cad.create_layer("尺寸", 2)      # 黄色
    
    # 设置单位：1单位=100mm，总尺寸约12m x 12.5m = 150平米
    # 实际绘图使用厘米为单位便于计算
    
    # 外墙尺寸（单位：分米，便于计算）
    total_width = 120   # 12米
    total_height = 125  # 12.5米
    wall_thickness = 2   # 墙厚20cm
    
    # ==================== 绘制外墙 ====================
    cad.set_active_layer("外墙")
    # 外轮廓
    cad.draw_rectangle((0, 0), (total_width, total_height))
    # 内轮廓（双线墙体效果）
    cad.draw_rectangle((wall_thickness, wall_thickness), 
                      (total_width - wall_thickness, total_height - wall_thickness))
    
    # ==================== 绘制内墙 ====================
    cad.set_active_layer("内墙")
    
    # 主横向分隔墙（分隔客厅和卧室区域）
    wall_y1 = 75  # 客厅与卧室分界线
    cad.draw_line((2, wall_y1, 0), (118, wall_y1, 0))
    cad.draw_line((2, wall_y1 + wall_thickness, 0), (118, wall_y1 + wall_thickness, 0))
    
    # 主竖向分隔墙（分隔主卧和次卧）
    wall_x1 = 45
    cad.draw_line((wall_x1, wall_y1, 0), (wall_x1, 123, 0))
    cad.draw_line((wall_x1 + wall_thickness, wall_y1, 0), (wall_x1 + wall_thickness, 123, 0))
    
    # 次卧1和次卧2之间的墙
    wall_x2 = 85
    cad.draw_line((wall_x2, wall_y1, 0), (wall_x2, 123, 0))
    cad.draw_line((wall_x2 + wall_thickness, wall_y1, 0), (wall_x2 + wall_thickness, 123, 0))
    
    # 厨房和餐厅分隔墙
    wall_y2 = 42
    cad.draw_line((2, wall_y2, 0), (45, wall_y2, 0))
    cad.draw_line((2, wall_y2 + wall_thickness, 0), (45, wall_y2 + wall_thickness, 0))
    
    # 卫生间墙体（公卫）
    bath_x = 45
    bath_y = 25
    cad.draw_line((bath_x, 2, 0), (bath_x, bath_y, 0))
    cad.draw_line((bath_x + wall_thickness, 2, 0), (bath_x + wall_thickness, bath_y, 0))
    cad.draw_line((bath_x, bath_y, 0), (2, bath_y, 0))
    cad.draw_line((bath_x + wall_thickness, bath_y + wall_thickness, 0), 
                 (2, bath_y + wall_thickness, 0))
    
    # 主卫墙体
    master_bath_x = 45
    master_bath_y1 = 97
    master_bath_y2 = 110
    cad.draw_line((master_bath_x, master_bath_y1, 0), (master_bath_x + 20, master_bath_y1, 0))
    cad.draw_line((master_bath_x, master_bath_y1 + wall_thickness, 0), 
                 (master_bath_x + 20, master_bath_y1 + wall_thickness, 0))
    cad.draw_line((master_bath_x + 20, master_bath_y1, 0), (master_bath_x + 20, 123, 0))
    cad.draw_line((master_bath_x + 20 + wall_thickness, master_bath_y1, 0), 
                 (master_bath_x + 20 + wall_thickness, 123, 0))
    
    # ==================== 绘制门 ====================
    cad.set_active_layer("门")
    
    # 入户门（在走廊位置）
    door_width = 9
    entrance_x = 45 + 15
    cad.draw_line((entrance_x, 2, 0), (entrance_x + door_width, 2, 0))
    # 绘制门扇弧线
    cad.draw_line((entrance_x, 2, 0), (entrance_x + door_width, 2 + door_width, 0))
    
    # 客厅到走廊的门洞
    cad.draw_line((45 + 12, wall_y2 + wall_thickness, 0), (45 + 12 + 10, wall_y2 + wall_thickness, 0))
    
    # 主卧门
    master_door_x = 45 + 8
    cad.draw_line((master_door_x, wall_y1 + wall_thickness, 0), (master_door_x + 8, wall_y1 + wall_thickness, 0))
    cad.draw_line((master_door_x, wall_y1 + wall_thickness, 0), 
                 (master_door_x, wall_y1 + wall_thickness + 8, 0))
    
    # 次卧1门
    bed2_door_x = 45 + 20
    cad.draw_line((bed2_door_x, wall_y1 + wall_thickness, 0), (bed2_door_x + 8, wall_y1 + wall_thickness, 0))
    cad.draw_line((bed2_door_x, wall_y1 + wall_thickness, 0), 
                 (bed2_door_x, wall_y1 + wall_thickness + 8, 0))
    
    # 次卧2门
    bed3_door_x = 85 + 8
    cad.draw_line((bed3_door_x, wall_y1 + wall_thickness, 0), (bed3_door_x + 8, wall_y1 + wall_thickness, 0))
    cad.draw_line((bed3_door_x, wall_y1 + wall_thickness, 0), 
                 (bed3_door_x, wall_y1 + wall_thickness + 8, 0))
    
    # 厨房门
    kitchen_door = 20
    cad.draw_line((kitchen_door, wall_y2, 0), (kitchen_door + 7, wall_y2, 0))
    cad.draw_line((kitchen_door + 7, wall_y2, 0), (kitchen_door + 7, wall_y2 - 7, 0))
    
    # 公卫门
    cad.draw_line((bath_x, 10, 0), (bath_x, 16, 0))
    cad.draw_line((bath_x, 16, 0), (bath_x - 6, 16, 0))
    
    # 主卫门
    cad.draw_line((master_bath_x + 8, master_bath_y1, 0), 
                 (master_bath_x + 14, master_bath_y1, 0))
    cad.draw_line((master_bath_x + 14, master_bath_y1, 0), 
                 (master_bath_x + 14, master_bath_y1 - 6, 0))
    
    # ==================== 绘制窗户 ====================
    cad.set_active_layer("窗户")
    
    # 客厅落地窗
    for i in range(3):
        win_x = 10 + i * 15
        cad.draw_line((win_x, 0, 0), (win_x + 12, 0, 0))
        cad.draw_line((win_x, 2, 0), (win_x + 12, 2, 0))
        cad.draw_line((win_x + 6, 0, 0), (win_x + 6, 2, 0))
    
    # 主卧窗户
    cad.draw_line((2, 115, 0), (2, 120, 0))
    cad.draw_line((0, 115, 0), (0, 120, 0))
    cad.draw_line((1, 117.5, 0), (2, 117.5, 0))
    
    # 次卧1窗户
    cad.draw_line((master_bath_x + 28, 123, 0), (master_bath_x + 35, 123, 0))
    cad.draw_line((master_bath_x + 28, 125, 0), (master_bath_x + 35, 125, 0))
    
    # 次卧2窗户
    cad.draw_line((95, 123, 0), (105, 123, 0))
    cad.draw_line((95, 125, 0), (105, 125, 0))
    cad.draw_line((100, 123, 0), (100, 125, 0))
    
    # 厨房窗户
    cad.draw_line((15, wall_y2, 0), (25, wall_y2, 0))
    cad.draw_line((15, wall_y2 + 2, 0), (25, wall_y2 + 2, 0))
    
    # ==================== 绘制家具 ====================
    cad.set_active_layer("家具")
    
    # 客厅沙发
    cad.draw_rectangle((8, 8), (35, 18))  # 沙发
    cad.draw_rectangle((15, 20), (28, 25))  # 茶几
    
    # 餐桌
    cad.draw_circle((30, 55, 0), 6)
    for angle in [0, 90, 180, 270]:
        x = 30 + 8 * math.cos(math.radians(angle))
        y = 55 + 8 * math.sin(math.radians(angle))
        cad.draw_circle((x, y, 0), 1.5)
    
    # 主卧床
    cad.draw_rectangle((8, 85), (28, 105))
    cad.add_text("双人床", (15, 93, 0), 3)
    
    # 主卧衣柜
    cad.draw_rectangle((8, 107), (20, 115))
    
    # 次卧1床
    cad.draw_rectangle((50, 85), (65, 100))
    cad.add_text("床", (55, 90, 0), 3)
    
    # 次卧1书桌
    cad.draw_rectangle((70, 115), (82, 120))
    
    # 次卧2床
    cad.draw_rectangle((90, 85), (105, 100))
    cad.add_text("床", (95, 90, 0), 3)
    
    # 次卧2衣柜
    cad.draw_rectangle((90, 115), (100, 120))
    
    # ==================== 绘制卫浴设施 ====================
    cad.set_active_layer("卫浴")
    
    # 公卫设施
    cad.draw_rectangle((5, 5), (13, 10))      # 浴缸
    cad.add_text("浴缸", (7, 7, 0), 2)
    cad.draw_circle((38, 8, 0), 2)             # 马桶
    cad.draw_rectangle((35, 18), (42, 22))     # 洗手台
    
    # 主卫设施
    cad.draw_circle((52, 105, 0), 2)           # 马桶
    cad.draw_rectangle((58, 118), (63, 122))   # 洗手台
    cad.draw_rectangle((48, 115), (55, 122))   # 淋浴房
    
    # ==================== 添加房间标注 ====================
    cad.set_active_layer("标注")
    
    cad.add_text("客厅", (20, 25, 0), 8)
    cad.add_text("30㎡", (22, 18, 0), 4)
    
    cad.add_text("餐厅", (28, 60, 0), 6)
    cad.add_text("12㎡", (28, 54, 0), 3)
    
    cad.add_text("厨房", (15, 50, 0), 5)
    cad.add_text("8㎡", (15, 46, 0), 3)
    
    cad.add_text("主卧", (18, 95, 0), 7)
    cad.add_text("22㎡(含主卫)", (10, 88, 0), 3)
    
    cad.add_text("主卫", (52, 110, 0), 4)
    cad.add_text("6㎡", (52, 107, 0), 2.5)
    
    cad.add_text("次卧1", (65, 95, 0), 6)
    cad.add_text("15㎡", (65, 90, 0), 3)
    
    cad.add_text("次卧2", (95, 95, 0), 6)
    cad.add_text("16㎡", (95, 90, 0), 3)
    
    cad.add_text("公卫", (20, 12, 0), 4)
    cad.add_text("5㎡", (22, 8, 0), 2.5)
    
    cad.add_text("走廊", (58, 30, 0), 4)
    
    cad.add_text("阳台", (20, 2, 0), 4)
    
    # ==================== 添加尺寸标注 ====================
    cad.set_active_layer("尺寸")
    
    # 总尺寸标注
    cad.add_text("12m", (total_width/2 - 5, -8, 0), 4)
    cad.draw_line((0, -5, 0), (total_width, -5, 0))
    cad.draw_line((0, -6, 0), (0, -4, 0))
    cad.draw_line((total_width, -6, 0), (total_width, -4, 0))
    
    cad.add_text("12.5m", (-10, total_height/2 - 3, 0), 4)
    cad.draw_line((-5, 0, 0), (-5, total_height, 0))
    cad.draw_line((-6, 0, 0), (-4, 0, 0))
    cad.draw_line((-6, total_height, 0), (-4, total_height, 0))
    
    # 标题
    cad.add_text("150㎡ 三室一厅户型图", (30, 135, 0), 10)
    cad.add_text("比例 1:100", (95, 130, 0), 4)
    
    cad.zoom_extents()
    print("高质量150平米三室一厅户型图绘制完成！")
    print("包含：客厅、餐厅、厨房、主卧(带主卫)、次卧1、次卧2、公卫、走廊、阳台")
    print("\n")


def example_reference_house_plan():
    """示例8: 根据参考图绘制四室两厅户型图"""
    print("=" * 50)
    print("示例8: 根据参考图绘制四室两厅户型图")
    print("=" * 50)
    
    cad = AutoCADController()
    if not cad.connect():
        return
    
    # 创建专业图层
    cad.create_layer("外墙", 1)      # 红色
    cad.create_layer("内墙", 8)      # 深灰色
    cad.create_layer("门", 3)        # 绿色
    cad.create_layer("窗户", 4)      # 青色
    cad.create_layer("家具", 6)      # 洋红色
    cad.create_layer("卫浴", 5)      # 蓝色
    cad.create_layer("标注", 7)      # 白色
    cad.create_layer("阳台", 2)      # 黄色
    
    # 尺寸设置（单位：分米）
    total_width = 130   # 13米
    total_height = 115  # 11.5米
    wall_thickness = 2  # 墙厚20cm
    
    # ==================== 绘制外墙 ====================
    cad.set_active_layer("外墙")
    # 外轮廓
    cad.draw_rectangle((0, 0), (total_width, total_height))
    # 内轮廓
    cad.draw_rectangle((wall_thickness, wall_thickness), 
                      (total_width - wall_thickness, total_height - wall_thickness))
    
    # ==================== 绘制主要分隔墙 ====================
    cad.set_active_layer("内墙")
    
    # 左侧区域竖墙（分隔厨房/储藏室与客厅）
    left_wall_x = 42
    cad.draw_line((left_wall_x, 2, 0), (left_wall_x, 113, 0))
    cad.draw_line((left_wall_x + wall_thickness, 2, 0), (left_wall_x + wall_thickness, 113, 0))
    
    # 厨房和储藏室之间的横墙
    kitchen_wall_y = 70
    cad.draw_line((2, kitchen_wall_y, 0), (left_wall_x, kitchen_wall_y, 0))
    cad.draw_line((2, kitchen_wall_y + wall_thickness, 0), (left_wall_x, kitchen_wall_y + wall_thickness, 0))
    
    # 餐厅区域横墙（上部）
    dining_wall_y = 85
    cad.draw_line((left_wall_x, dining_wall_y, 0), (85, dining_wall_y, 0))
    cad.draw_line((left_wall_x, dining_wall_y + wall_thickness, 0), (85, dining_wall_y + wall_thickness, 0))
    
    # 卫生间左墙
    bath_left_x = 75
    cad.draw_line((bath_left_x, dining_wall_y, 0), (bath_left_x, 113, 0))
    cad.draw_line((bath_left_x + wall_thickness, dining_wall_y, 0), (bath_left_x + wall_thickness, 113, 0))
    
    # 卫生间右墙
    bath_right_x = 95
    cad.draw_line((bath_right_x, dining_wall_y, 0), (bath_right_x, 113, 0))
    cad.draw_line((bath_right_x + wall_thickness, dining_wall_y, 0), (bath_right_x + wall_thickness, 113, 0))
    
    # 次卧室左墙
    bedroom2_left_x = 95
    cad.draw_line((bedroom2_left_x, 70, 0), (bedroom2_left_x, 113, 0))
    cad.draw_line((bedroom2_left_x + wall_thickness, 70, 0), (bedroom2_left_x + wall_thickness, 113, 0))
    
    # 次卧室下墙
    bedroom2_bottom_y = 70
    cad.draw_line((bedroom2_left_x, bedroom2_bottom_y, 0), (128, bedroom2_bottom_y, 0))
    cad.draw_line((bedroom2_left_x, bedroom2_bottom_y + wall_thickness, 0), (128, bedroom2_bottom_y + wall_thickness, 0))
    
    # 客厅和卧室区域的分隔横墙
    middle_wall_y = 50
    cad.draw_line((left_wall_x, middle_wall_y, 0), (128, middle_wall_y, 0))
    cad.draw_line((left_wall_x, middle_wall_y + wall_thickness, 0), (128, middle_wall_y + wall_thickness, 0))
    
    # 小孩房左墙
    kids_room_x = 72
    cad.draw_line((kids_room_x, 2, 0), (kids_room_x, middle_wall_y, 0))
    cad.draw_line((kids_room_x + wall_thickness, 2, 0), (kids_room_x + wall_thickness, middle_wall_y, 0))
    
    # 主卧室和主卫分隔墙（竖墙）
    master_bath_x = 105
    cad.draw_line((master_bath_x, 2, 0), (master_bath_x, bedroom2_bottom_y, 0))
    cad.draw_line((master_bath_x + wall_thickness, 2, 0), (master_bath_x + wall_thickness, bedroom2_bottom_y, 0))
    
    # 主卫上墙
    master_bath_y = 50
    cad.draw_line((master_bath_x, master_bath_y, 0), (128, master_bath_y, 0))
    cad.draw_line((master_bath_x, master_bath_y + wall_thickness, 0), (128, master_bath_y + wall_thickness, 0))
    
    # ==================== 绘制门 ====================
    cad.set_active_layer("门")
    
    # 入户门（左侧）
    entrance_y = 28
    door_w = 9
    cad.draw_line((2, entrance_y, 0), (2, entrance_y + door_w, 0))
    cad.draw_line((2, entrance_y, 0), (2 + door_w, entrance_y, 0))
    
    # 储藏室门
    storage_door_y = kitchen_wall_y + 8
    cad.draw_line((left_wall_x, storage_door_y, 0), (left_wall_x, storage_door_y + 7, 0))
    cad.draw_line((left_wall_x, storage_door_y + 7, 0), (left_wall_x - 7, storage_door_y + 7, 0))
    
    # 厨房门
    kitchen_door_y = kitchen_wall_y - 10
    cad.draw_line((left_wall_x, kitchen_door_y, 0), (left_wall_x, kitchen_door_y + 8, 0))
    cad.draw_line((left_wall_x, kitchen_door_y, 0), (left_wall_x + 8, kitchen_door_y, 0))
    
    # 卫生间门
    bath_door_x = bath_left_x + 8
    cad.draw_line((bath_door_x, dining_wall_y, 0), (bath_door_x + 8, dining_wall_y, 0))
    cad.draw_line((bath_door_x, dining_wall_y, 0), (bath_door_x, dining_wall_y - 8, 0))
    
    # 次卧室门
    bedroom2_door_x = bedroom2_left_x + 10
    cad.draw_line((bedroom2_door_x, dining_wall_y, 0), (bedroom2_door_x + 8, dining_wall_y, 0))
    cad.draw_line((bedroom2_door_x, dining_wall_y, 0), (bedroom2_door_x, dining_wall_y - 8, 0))
    
    # 小孩房门
    kids_door_y = middle_wall_y + 8
    cad.draw_line((kids_room_x, kids_door_y, 0), (kids_room_x, kids_door_y + 8, 0))
    cad.draw_line((kids_room_x, kids_door_y + 8, 0), (kids_room_x - 8, kids_door_y + 8, 0))
    
    # 主卧室门
    master_door_y = middle_wall_y + 8
    cad.draw_line((master_bath_x, master_door_y, 0), (master_bath_x, master_door_y + 8, 0))
    cad.draw_line((master_bath_x, master_door_y, 0), (master_bath_x + 8, master_door_y, 0))
    
    # 主卫门
    master_bath_door_y = master_bath_y - 8
    cad.draw_line((master_bath_x, master_bath_door_y, 0), (master_bath_x, master_bath_door_y + 6, 0))
    cad.draw_line((master_bath_x, master_bath_door_y, 0), (master_bath_x + 6, master_bath_door_y, 0))
    
    # ==================== 绘制窗户 ====================
    cad.set_active_layer("窗户")
    
    # 厨房窗户
    cad.draw_line((8, 113, 0), (18, 113, 0))
    cad.draw_line((8, 115, 0), (18, 115, 0))
    cad.draw_line((13, 113, 0), (13, 115, 0))
    
    # 储藏室窗户（小）
    cad.draw_line((0, 58, 0), (0, 63, 0))
    cad.draw_line((2, 58, 0), (2, 63, 0))
    
    # 客厅阳台窗户（大落地窗）
    for i in range(3):
        win_x = 8 + i * 10
        cad.draw_line((win_x, 0, 0), (win_x + 8, 0, 0))
        cad.draw_line((win_x, 2, 0), (win_x + 8, 2, 0))
        cad.draw_line((win_x + 4, 0, 0), (win_x + 4, 2, 0))
    
    # 小孩房窗户
    cad.draw_line((50, 0, 0), (60, 0, 0))
    cad.draw_line((50, 2, 0), (60, 2, 0))
    cad.draw_line((55, 0, 0), (55, 2, 0))
    
    # 主卧室窗户
    cad.draw_line((82, 0, 0), (95, 0, 0))
    cad.draw_line((82, 2, 0), (95, 2, 0))
    cad.draw_line((88.5, 0, 0), (88.5, 2, 0))
    
    # 主卫窗户
    cad.draw_line((115, 0, 0), (123, 0, 0))
    cad.draw_line((115, 2, 0), (123, 2, 0))
    
    # 次卧室窗户
    cad.draw_line((105, 113, 0), (118, 113, 0))
    cad.draw_line((105, 115, 0), (118, 115, 0))
    cad.draw_line((111.5, 113, 0), (111.5, 115, 0))
    
    # 卫生间窗户
    cad.draw_line((82, 113, 0), (90, 113, 0))
    cad.draw_line((82, 115, 0), (90, 115, 0))
    
    # 餐厅窗户
    cad.draw_line((56, 113, 0), (66, 113, 0))
    cad.draw_line((56, 115, 0), (66, 115, 0))
    
    # ==================== 绘制阳台 ====================
    cad.set_active_layer("阳台")
    
    # 客厅阳台轮廓
    cad.draw_line((5, 2, 0), (38, 2, 0))
    cad.draw_line((5, 0, 0), (5, 2, 0))
    cad.draw_line((38, 0, 0), (38, 2, 0))
    
    # 次卧室阳台
    cad.draw_line((100, 113, 0), (123, 113, 0))
    cad.draw_line((100, 113, 0), (100, 115, 0))
    cad.draw_line((123, 113, 0), (123, 115, 0))
    
    # ==================== 绘制家具 ====================
    cad.set_active_layer("家具")
    
    # 客厅沙发（L型）
    cad.draw_rectangle((8, 10), (35, 18))   # 长沙发
    cad.draw_rectangle((8, 18), (16, 35))   # 短沙发
    cad.draw_rectangle((18, 22), (28, 30))  # 茶几
    
    # 餐厅餐桌
    cad.draw_rectangle((50, 95), (65, 105))
    cad.add_text("餐桌", (55, 98, 0), 3)
    
    # 厨房操作台
    cad.draw_rectangle((5, 100), (12, 110))
    cad.draw_rectangle((15, 100), (22, 110))
    cad.draw_rectangle((25, 100), (38, 105))
    
    # 储藏室货架
    cad.draw_rectangle((5, 75), (15, 78))
    cad.draw_rectangle((5, 80), (15, 83))
    
    # 小孩房家具
    cad.draw_rectangle((48, 8), (65, 23))   # 床
    cad.add_text("儿童床", (53, 14, 0), 3)
    cad.draw_rectangle((48, 30), (58, 38))  # 书桌
    cad.draw_rectangle((60, 30), (68, 45))  # 衣柜
    
    # 主卧室家具
    cad.draw_rectangle((78, 8), (100, 28))  # 双人床
    cad.add_text("双人床", (85, 16, 0), 3)
    cad.draw_rectangle((78, 35), (88, 45))  # 床头柜
    cad.draw_rectangle((90, 35), (100, 45)) # 梳妆台
    
    # 次卧室家具
    cad.draw_rectangle((100, 78), (115, 93))  # 床
    cad.add_text("床", (105, 84, 0), 3)
    cad.draw_rectangle((118, 78), (125, 93))  # 衣柜
    
    # ==================== 绘制卫浴设施 ====================
    cad.set_active_layer("卫浴")
    
    # 公共卫生间
    cad.draw_rectangle((78, 95), (85, 102))  # 淋浴房
    cad.add_text("淋浴", (79, 98, 0), 2)
    cad.draw_circle((88, 97, 0), 2)          # 马桶
    cad.draw_rectangle((78, 107), (85, 110)) # 洗手台
    
    # 主卫
    cad.draw_rectangle((108, 8), (115, 15))  # 淋浴房
    cad.add_text("淋浴", (109, 11, 0), 2)
    cad.draw_circle((120, 10, 0), 2)         # 马桶
    cad.draw_rectangle((115, 40), (125, 45)) # 洗手台
    
    # ==================== 添加房间标注 ====================
    cad.set_active_layer("标注")
    
    cad.add_text("客厅", (20, 25, 0), 8)
    cad.add_text("餐厅", (55, 92, 0), 6)
    cad.add_text("厨房", (18, 108, 0), 5)
    cad.add_text("储藏室", (20, 78, 0), 4)
    cad.add_text("卫生间", (80, 105, 0), 4)
    cad.add_text("次卧室", (105, 100, 0), 5)
    cad.add_text("小孩房", (55, 35, 0), 5)
    cad.add_text("主卧室", (85, 35, 0), 6)
    cad.add_text("主卫", (115, 30, 0), 4)
    cad.add_text("阳台", (20, 4, 0), 3)
    
    # 标题
    cad.add_text("四室两厅户型图", (40, 125, 0), 10)
    cad.add_text("(参考设计)", (50, 120, 0), 5)
    
    cad.zoom_extents()
    print("参考户型图绘制完成！")
    print("包含：客厅、餐厅、厨房、储藏室、主卧(带主卫)、次卧、小孩房、公卫、阳台")
    print("\n")


def example_get_drawing_info():
    """示例9: 获取当前图纸的详细信息"""
    print("=" * 50)
    print("示例9: 获取当前图纸信息")
    print("=" * 50)
    
    cad = AutoCADController()
    if not cad.connect():
        return
    
    # 显示基本图纸信息
    cad.print_drawing_info()
    
    # 显示图层详情
    cad.print_layer_details()
    
    # 显示实体统计
    cad.print_entity_statistics()
    
    # 显示图纸边界
    cad.print_bounds()
    
    print("图纸信息获取完成！\n")


def example_analyze_drawing_structure():
    """示例10: 分析图纸结构（识别小图纸数量）"""
    print("=" * 50)
    print("示例10: 图纸结构分析")
    print("=" * 50)
    
    cad = AutoCADController()
    if not cad.connect():
        return
    
    # 综合分析图纸结构
    cad.analyze_drawing_structure()
    
    # 详细显示布局和视口信息
    print("\n" + "详细布局和视口信息:")
    cad.print_layouts_and_viewports()
    
    # 显示图块统计
    cad.print_blocks_statistics()
    
    print("图纸结构分析完成！\n")


def example_draw_u_channel():
    """示例11: 绘制U型渠横断面"""
    print("=" * 50)
    print("示例11: 绘制U型渠横断面")
    print("=" * 50)
    
    cad = AutoCADController()
    if not cad.connect():
        return
    
    # ==================== 设计参数 ====================
    print("设置U型渠设计参数...")
    
    # 基本尺寸参数（单位：厘米，便于计算，1单位=10mm）
    channel_depth = 120        # 渠道总深度 120cm
    water_depth = 100          # 设计水深 100cm
    arc_radius = 60            # 底部圆弧半径 60cm
    side_slope = 0.5           # 边坡坡度 (水平:垂直 = 0.5:1)
    top_width = 200            # 渠顶总宽度 200cm
    lining_thickness = 10      # 衬砌层厚度 10cm
    
    # 计算关键点位置
    center_x = 0               # 中心线X坐标
    base_y = 0                 # 渠底基准Y坐标
    arc_center_y = base_y + arc_radius  # 圆弧圆心Y坐标
    
    # 计算圆弧与边坡的切点
    # 圆弧角度范围（从底部中心开始）
    arc_start_angle = 180      # 左侧切点角度
    arc_end_angle = 360        # 右侧切点角度
    
    # 切点坐标
    left_tangent_x = center_x - arc_radius
    left_tangent_y = arc_center_y
    right_tangent_x = center_x + arc_radius
    right_tangent_y = arc_center_y
    
    # 计算边坡顶点
    slope_height = channel_depth - arc_radius
    slope_horizontal = slope_height * side_slope
    
    left_top_x = left_tangent_x - slope_horizontal
    left_top_y = base_y + channel_depth
    right_top_x = right_tangent_x + slope_horizontal
    right_top_y = base_y + channel_depth
    
    # 顶部平台延伸
    platform_extend = 30       # 平台延伸长度
    left_platform_x = left_top_x - platform_extend
    right_platform_x = right_top_x + platform_extend
    
    # ==================== 创建图层 ====================
    print("创建专业图层...")
    cad.create_layer("渠道轮廓", 4)      # 青色
    cad.create_layer("衬砌层", 8)        # 深灰
    cad.create_layer("填充", 252)        # 浅灰
    cad.create_layer("水位线", 3)        # 绿色
    cad.create_layer("标注", 3)          # 绿色
    cad.create_layer("中心线", 7)        # 白色
    cad.create_layer("地面线", 8)        # 深灰
    
    # ==================== 绘制中心线 ====================
    print("绘制中心线...")
    cad.set_active_layer("中心线")
    cad.draw_line((center_x, base_y - 20, 0), (center_x, left_top_y + 50, 0))
    
    # ==================== 绘制外轮廓 ====================
    print("绘制渠道外轮廓...")
    cad.set_active_layer("渠道轮廓")
    
    # 底部圆弧
    cad.draw_circle((center_x, arc_center_y, 0), arc_radius)
    # 注：实际应该只绘制半圆，这里简化为全圆，实际使用时应该用arc命令
    
    # 左侧边坡
    cad.draw_line((left_tangent_x, left_tangent_y, 0), (left_top_x, left_top_y, 0))
    
    # 右侧边坡
    cad.draw_line((right_tangent_x, right_tangent_y, 0), (right_top_x, right_top_y, 0))
    
    # 左侧顶部平台
    cad.draw_line((left_platform_x, left_top_y, 0), (left_top_x, left_top_y, 0))
    
    # 右侧顶部平台
    cad.draw_line((right_top_x, right_top_y, 0), (right_platform_x, right_top_y, 0))
    
    # 底部水平连接（如果需要完全封闭）
    cad.draw_line((left_tangent_x, left_tangent_y, 0), (left_tangent_x, base_y, 0))
    cad.draw_line((right_tangent_x, right_tangent_y, 0), (right_tangent_x, base_y, 0))
    
    # ==================== 绘制内轮廓（衬砌内侧）====================
    print("绘制衬砌内轮廓...")
    cad.set_active_layer("衬砌层")
    
    # 内侧圆弧（半径减去衬砌厚度）
    inner_arc_radius = arc_radius - lining_thickness
    cad.draw_circle((center_x, arc_center_y, 0), inner_arc_radius)
    
    # 计算内侧切点
    inner_left_x = center_x - inner_arc_radius
    inner_right_x = center_x + inner_arc_radius
    inner_tangent_y = arc_center_y
    
    # 内侧边坡（考虑衬砌厚度的偏移）
    inner_slope_offset = lining_thickness / math.cos(math.atan(1/side_slope))
    
    inner_left_top_x = left_top_x + lining_thickness + slope_horizontal * (lining_thickness / slope_height)
    inner_left_top_y = left_top_y - lining_thickness
    inner_right_top_x = right_top_x - lining_thickness - slope_horizontal * (lining_thickness / slope_height)
    inner_right_top_y = right_top_y - lining_thickness
    
    # 内侧左边坡
    cad.draw_line((inner_left_x, inner_tangent_y, 0), (inner_left_top_x, inner_left_top_y, 0))
    
    # 内侧右边坡
    cad.draw_line((inner_right_x, inner_tangent_y, 0), (inner_right_top_x, inner_right_top_y, 0))
    
    # 内侧顶部连接
    cad.draw_line((inner_left_top_x, inner_left_top_y, 0), (left_top_x, left_top_y, 0))
    cad.draw_line((inner_right_top_x, inner_right_top_y, 0), (right_top_x, right_top_y, 0))
    
    # ==================== 绘制衬砌填充 ====================
    print("绘制衬砌层填充...")
    cad.set_active_layer("填充")
    
    # 在左右边坡区域绘制点状填充模拟
    # 左侧衬砌区域填充点
    for i in range(10):
        for j in range(15):
            x = left_tangent_x + (inner_left_top_x - left_tangent_x) * j / 15 + 2 * i
            y = left_tangent_y + (inner_left_top_y - left_tangent_y) * j / 15 + 3 * (i % 2)
            if left_tangent_x < x < inner_left_top_x:
                cad.draw_circle((x, y, 0), 0.5)
    
    # 右侧衬砌区域填充点
    for i in range(10):
        for j in range(15):
            x = right_tangent_x - (right_tangent_x - inner_right_top_x) * j / 15 - 2 * i
            y = right_tangent_y + (inner_right_top_y - right_tangent_y) * j / 15 + 3 * (i % 2)
            if inner_right_top_x < x < right_tangent_x:
                cad.draw_circle((x, y, 0), 0.5)
    
    # 底部圆弧区域填充点
    for angle in range(180, 360, 10):
        for r_offset in range(0, int(lining_thickness), 3):
            angle_rad = math.radians(angle)
            r = arc_radius - r_offset
            x = center_x + r * math.cos(angle_rad)
            y = arc_center_y + r * math.sin(angle_rad)
            cad.draw_circle((x, y, 0), 0.5)
    
    # ==================== 绘制水位线 ====================
    print("绘制设计水位线...")
    cad.set_active_layer("水位线")
    
    water_level_y = base_y + water_depth
    
    # 主水位线
    cad.draw_line((left_platform_x, water_level_y, 0), (right_platform_x, water_level_y, 0))
    
    # 水面波浪效果（可选）
    wave_points = 15
    for i in range(wave_points):
        x1 = left_platform_x + (right_platform_x - left_platform_x) * i / wave_points
        x2 = left_platform_x + (right_platform_x - left_platform_x) * (i + 1) / wave_points
        y_wave = water_level_y + 2 * math.sin(i * math.pi / 3)
        if i % 2 == 0:
            cad.draw_line((x1, water_level_y, 0), ((x1+x2)/2, y_wave, 0))
        else:
            cad.draw_line(((x1+x2)/2, y_wave, 0), (x2, water_level_y, 0))
    
    # 水位标注符号（左侧）
    symbol_x = left_platform_x - 20
    # 绘制水位三角符号
    cad.draw_line((symbol_x, water_level_y, 0), (symbol_x - 5, water_level_y + 5, 0))
    cad.draw_line((symbol_x, water_level_y, 0), (symbol_x - 5, water_level_y - 5, 0))
    cad.draw_line((symbol_x - 5, water_level_y + 5, 0), (symbol_x - 5, water_level_y - 5, 0))
    
    # ==================== 添加尺寸标注 ====================
    print("添加尺寸标注...")
    cad.set_active_layer("标注")
    
    # 顶部尺寸标注线
    dim_y = left_top_y + 30
    cad.draw_line((left_platform_x, dim_y, 0), (right_platform_x, dim_y, 0))
    cad.draw_line((left_platform_x, dim_y - 3, 0), (left_platform_x, dim_y + 3, 0))
    cad.draw_line((right_platform_x, dim_y - 3, 0), (right_platform_x, dim_y + 3, 0))
    
    # 尺寸标注文字
    total_width_text = f"B={top_width + 2*platform_extend}cm"
    cad.add_text(total_width_text, (center_x - 15, dim_y + 5, 0), 5)
    
    # 左侧平台宽度标注
    dim_y2 = left_top_y + 20
    cad.draw_line((left_platform_x, dim_y2, 0), (left_top_x, dim_y2, 0))
    cad.add_text(f"{platform_extend}", ((left_platform_x + left_top_x)/2 - 5, dim_y2 + 3, 0), 3)
    
    # 渠道深度标注（右侧）
    dim_x = right_platform_x + 20
    cad.draw_line((dim_x, base_y, 0), (dim_x, left_top_y, 0))
    cad.draw_line((dim_x - 3, base_y, 0), (dim_x + 3, base_y, 0))
    cad.draw_line((dim_x - 3, left_top_y, 0), (dim_x + 3, left_top_y, 0))
    cad.add_text(f"H={channel_depth}cm", (dim_x + 5, (base_y + left_top_y)/2 - 3, 0), 4)
    
    # 水深标注
    dim_x2 = right_platform_x + 40
    cad.draw_line((dim_x2, base_y, 0), (dim_x2, water_level_y, 0))
    cad.draw_line((dim_x2 - 2, base_y, 0), (dim_x2 + 2, base_y, 0))
    cad.draw_line((dim_x2 - 2, water_level_y, 0), (dim_x2 + 2, water_level_y, 0))
    cad.add_text(f"h={water_depth}cm", (dim_x2 + 5, (base_y + water_level_y)/2 - 3, 0), 4)
    
    # 圆弧半径标注
    cad.draw_line((center_x, arc_center_y, 0), (center_x - arc_radius, arc_center_y, 0))
    cad.add_text(f"R={arc_radius}cm", (center_x - arc_radius/2 - 10, arc_center_y + 5, 0), 4)
    
    # 边坡坡比标注
    slope_text = f"边坡 1:{1/side_slope}"
    cad.add_text(slope_text, (left_top_x - 30, left_top_y - 20, 0), 4)
    
    # ==================== 添加说明文字 ====================
    print("添加图纸说明...")
    cad.set_active_layer("标注")
    
    # 标题
    title_y = left_top_y + 60
    cad.add_text("U型渠横断面设计图", (center_x - 40, title_y, 0), 8)
    
    # 参数说明
    param_x = left_platform_x
    param_y = base_y - 40
    cad.add_text("设计参数:", (param_x, param_y, 0), 5)
    cad.add_text(f"渠道总深: {channel_depth}cm", (param_x, param_y - 8, 0), 3.5)
    cad.add_text(f"设计水深: {water_depth}cm", (param_x, param_y - 16, 0), 3.5)
    cad.add_text(f"底部圆弧半径: {arc_radius}cm", (param_x, param_y - 24, 0), 3.5)
    cad.add_text(f"边坡坡度: 1:{1/side_slope}", (param_x, param_y - 32, 0), 3.5)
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
    
    print("\n" + "=" * 50)
    print("U型渠横断面绘制完成！")
    print("=" * 50)
    print(f"渠道总深: {channel_depth}cm")
    print(f"设计水深: {water_depth}cm") 
    print(f"底部圆弧半径: {arc_radius}cm")
    print(f"边坡坡度: 1:{1/side_slope}")
    print(f"衬砌厚度: {lining_thickness}cm")
    print(f"渠顶宽度: {top_width + 2*platform_extend}cm")
    print("=" * 50 + "\n")


def example_replicate_channel_detailed():
    """示例12: 100%复刻U型渠横断面图 (修正版)"""
    print("=" * 70)
    print("示例12: 100%复刻U型渠横断面图 (修正版)")
    print("=" * 70)
    
    cad = AutoCADController()
    if not cad.connect():
        return

    # ==================== 1. 参数定义 (基于图像重新分析) ====================
    print("1. 重新定义设计参数...")
    center_x, center_y = 0.0, 0.0

    # 几何参数
    r_inner = 40.0
    thickness = 8.0
    r_outer = r_inner + thickness
    angle_from_vertical_deg = 60.0
    
    tangent_angle_right_deg = 270 + angle_from_vertical_deg
    tangent_angle_left_deg = 270 - angle_from_vertical_deg

    # 顶部护肩结构尺寸
    struct_base_y = 35.0
    step1_h, step1_w = 8.0, 8.0
    step2_h, step2_w = 8.0, 40.0
    ground_level_y = struct_base_y - 4.0
    embankment_slope_v_h_ratio = 0.5

    # ==================== 2. 创建图层 ====================
    print("2. 创建专业图层...")
    cad.create_layer("轮廓", 4)
    cad.create_layer("填充", 8)
    cad.create_layer("标注", 3)
    cad.create_layer("中心线", 7)
    cad.create_layer("参考线", 7)

    # ==================== 3. 精确坐标计算 ====================
    print("3. 重新计算所有关键点坐标...")
    
    def to_rad(deg): return math.radians(deg)
    def point_on_circle(r, angle_deg):
        return (center_x + r * math.cos(to_rad(angle_deg)), center_y + r * math.sin(to_rad(angle_deg)))

    t_in_r, t_out_r = point_on_circle(r_inner, tangent_angle_right_deg), point_on_circle(r_outer, tangent_angle_right_deg)
    t_in_l, t_out_l = point_on_circle(r_inner, tangent_angle_left_deg), point_on_circle(r_outer, tangent_angle_left_deg)

    tangent_slope = math.tan(to_rad(tangent_angle_right_deg + 90))

    def point_on_tangent(tangent_point, slope, y_val):
        if abs(slope) < 1e-9: return (tangent_point[0], y_val)
        x_val = tangent_point[0] + (y_val - tangent_point[1]) / slope
        return (x_val, y_val)

    p1_out_r = point_on_tangent(t_out_r, tangent_slope, struct_base_y)
    p2_out_r = (p1_out_r[0], p1_out_r[1] + step1_h)
    p3_out_r = (p2_out_r[0] - step1_w, p2_out_r[1])
    p4_out_r = (p3_out_r[0], p3_out_r[1] + step2_h)
    p5_out_r = (p4_out_r[0] - step2_w, p4_out_r[1])
    embankment_height = p5_out_r[1] - ground_level_y
    p6_out_r = (p5_out_r[0] - embankment_height / embankment_slope_v_h_ratio, ground_level_y)
    
    p_top_in_r = point_on_tangent(t_in_r, tangent_slope, struct_base_y)

    def mirror(p): return (-p[0], p[1])
    p1_out_l, p2_out_l, p3_out_l, p4_out_l, p5_out_l, p6_out_l = map(mirror, [p1_out_r, p2_out_r, p3_out_r, p4_out_r, p5_out_r, p6_out_r])
    p_top_in_l = mirror(p_top_in_r)

    # ==================== 4. 开始绘制 ====================
    print("4. 开始绘制几何图形...")
    cad.set_active_layer("参考线")
    cad.draw_line((p6_out_l[0]-20, ground_level_y, 0), (p6_out_r[0]+20, ground_level_y, 0))
    cad.set_active_layer("中心线")
    cad.draw_line((center_x, center_y-r_outer-20, 0), (center_x, p4_out_r[1]+30, 0))

    cad.set_active_layer("轮廓")
    # 外轮廓
    cad.draw_arc((center_x, center_y, 0), r_outer, tangent_angle_left_deg, tangent_angle_right_deg)
    cad.draw_line(t_out_r + (0,), p1_out_r + (0,))
    cad.draw_line(p1_out_r + (0,), p2_out_r + (0,))
    cad.draw_line(p2_out_r + (0,), p3_out_r + (0,))
    cad.draw_line(p3_out_r + (0,), p4_out_r + (0,))
    cad.draw_line(p4_out_r + (0,), p5_out_r + (0,))
    cad.draw_line(p5_out_r + (0,), p6_out_r + (0,))
    cad.draw_line(t_out_l + (0,), p1_out_l + (0,))
    cad.draw_line(p1_out_l + (0,), p2_out_l + (0,))
    cad.draw_line(p2_out_l + (0,), p3_out_l + (0,))
    cad.draw_line(p3_out_l + (0,), p4_out_l + (0,))
    cad.draw_line(p4_out_l + (0,), p5_out_l + (0,))
    cad.draw_line(p5_out_l + (0,), p6_out_l + (0,))
    # 内轮廓
    cad.draw_arc((center_x, center_y, 0), r_inner, tangent_angle_left_deg, tangent_angle_right_deg)
    cad.draw_line(t_in_r + (0,), p_top_in_r + (0,))
    cad.draw_line(t_in_l + (0,), p_top_in_l + (0,))
    cad.draw_line(p_top_in_r + (0,), p1_out_r + (0,))
    cad.draw_line(p_top_in_l + (0,), p1_out_l + (0,))

    # ==================== 5. 绘制标注和符号 ====================
    print("5. 精确绘制所有标注和符号...")
    cad.set_active_layer("标注")
    
    def draw_tick(p, size=2): cad.draw_line((p[0]-size, p[1]+size, 0), (p[0]+size, p[1]-size, 0))
    def draw_tick_v(p, size=2): cad.draw_line((p[0], p[1]-size, 0), (p[0], p[1]+size, 0))

    # 顶部水平标注
    dim_y = p4_out_r[1] + 20
    cad.draw_line((p5_out_l[0], dim_y, 0), (p5_out_r[0], dim_y, 0))
    for p in [p5_out_l, p4_out_l, p3_out_l, p3_out_r, p4_out_r, p5_out_r]: draw_tick(p + (dim_y - p[1],))
    cad.draw_line((p3_out_l[0], dim_y, 0), (p3_out_r[0], dim_y, 0))

    # 右侧垂直标注
    dim_x = p6_out_r[0] + 30
    cad.draw_line((dim_x, center_y-r_outer, 0), (dim_x, p4_out_r[1], 0))
    for y_level in [center_y-r_outer, ground_level_y, struct_base_y, p2_out_r[1], p4_out_r[1]]: draw_tick_v((dim_x, y_level))
    
    # 角度标注
    angle_dim_radius = 20
    cad.draw_arc((center_x, center_y, 0), angle_dim_radius, tangent_angle_left_deg, tangent_angle_right_deg)
    p_start = point_on_circle(angle_dim_radius + 5, tangent_angle_left_deg)
    p_end = point_on_circle(angle_dim_radius + 5, tangent_angle_right_deg)
    cad.draw_line((center_x, center_y, 0), p_start + (0,))
    cad.draw_line((center_x, center_y, 0), p_end + (0,))

    # 水位/高程符号
    def draw_level_symbol(x, y, grounded=False):
        cad.draw_line((x-10, y, 0), (x, y, 0))
        cad.draw_line((x-5, y, 0), (x, y-5, 0))
        cad.draw_line((x-5, y, 0), (x, y+5, 0))
        if grounded:
            cad.draw_line((x-10, y-2, 0), (x-3, y-2, 0))
            cad.draw_line((x-8, y-4, 0), (x-5, y-4, 0))
            cad.draw_line((x-7, y-6, 0), (x-6, y-6, 0))

    draw_level_symbol(p6_out_l[0] - 20, ground_level_y, grounded=True)
    draw_level_symbol(p6_out_l[0] - 20, center_y-r_inner/2)
    draw_level_symbol(p5_out_l[0] + 15, p4_out_l[1]+5)
    
    # 右侧特殊符号 "三|||"
    s_x, s_y = p4_out_r[0] + 10, p4_out_r[1]
    cad.add_text("三", (s_x, s_y - 2, 0), 4)
    for i in range(3): cad.draw_line((s_x+5+i*2, s_y+2, 0), (s_x+5+i*2, s_y-6, 0))
    
    # 右侧远端地形
    terrain_start = (p6_out_r[0] + 20, ground_level_y)
    cad.draw_line(terrain_start + (0,), (terrain_start[0] + 10, terrain_start[1] - 10, 0))
    cad.draw_line((terrain_start[0] + 10, terrain_start[1] - 10, 0), (terrain_start[0] + 40, terrain_start[1] - 10, 0))

    cad.zoom_extents()
    print("✅ 100% 复刻绘制完成! (修正版)")
    print("=" * 70)

def example_replicate_pyautocad_version():
    """示例13: 复刻pyautocad版本的U型渠"""
    print("=" * 70)
    print("示例13: 复刻pyautocad版本的U型渠")
    print("=" * 70)

    cad = AutoCADController()
    if not cad.connect():
        return

    # ==================== 1. 参数定义 ====================
    print("1. 定义设计参数...")
    center_x = 0
    center_y = 0
    inner_radius = 50
    outer_radius = 70
    depth = 100

    # ==================== 2. 创建图层 ====================
    print("2. 创建专业图层...")
    cad.create_layer("U_SHAPE_OUTLINE", 4)
    cad.create_layer("DIMENSIONS", 3)
    cad.create_layer("HATCH", 8)
    cad.create_layer("CENTERLINE", 1)

    # ==================== 3. 绘制轮廓 ====================
    print("3. 绘制轮廓...")
    cad.set_active_layer("U_SHAPE_OUTLINE")

    # 外轮廓
    cad.draw_arc((center_x, center_y, 0), outer_radius, 270, 90)
    p1_outer_left = (center_x - outer_radius, center_y)
    p2_outer_left = (center_x - outer_radius, center_y + depth)
    cad.draw_line(p1_outer_left + (0,), p2_outer_left + (0,))
    
    p1_outer_right = (center_x + outer_radius, center_y)
    p2_outer_right = (center_x + outer_radius, center_y + depth)
    cad.draw_line(p1_outer_right + (0,), p2_outer_right + (0,))
    cad.draw_line(p2_outer_left + (0,), p2_outer_right + (0,))

    # 内轮廓
    cad.draw_arc((center_x, center_y, 0), inner_radius, 270, 90)
    p1_inner_left = (center_x - inner_radius, center_y)
    p2_inner_left = (center_x - inner_radius, center_y + depth)
    cad.draw_line(p1_inner_left + (0,), p2_inner_left + (0,))

    p1_inner_right = (center_x - inner_radius, center_y)
    p2_inner_right = (center_x - inner_radius, center_y + depth)
    cad.draw_line(p1_inner_right + (0,), p2_inner_right + (0,))
    cad.draw_line(p2_inner_left + (0,), p2_inner_right + (0,))

    # ==================== 4. 绘制尺寸线 (简化) ====================
    print("4. 绘制尺寸线...")
    cad.set_active_layer("DIMENSIONS")
    
    # 外宽
    dim_loc_y = center_y + depth + 20
    cad.add_text(f"Width: {2*outer_radius}", (center_x - 20, dim_loc_y + 5, 0), 5)
    cad.draw_line((p2_outer_left[0], p2_outer_left[1] + 5, 0), (p2_outer_left[0], dim_loc_y, 0))
    cad.draw_line((p2_outer_right[0], p2_outer_right[1] + 5, 0), (p2_outer_right[0], dim_loc_y, 0))
    cad.draw_line((p2_outer_left[0], dim_loc_y, 0), (p2_outer_right[0], dim_loc_y, 0))

    # 深度
    dim_loc_x = center_x + outer_radius + 20
    cad.add_text(f"Depth: {depth}", (dim_loc_x + 5, center_y + depth / 2, 0), 5)
    cad.draw_line((p1_outer_right[0]+5, p1_outer_right[1], 0), (dim_loc_x, p1_outer_right[1], 0))
    cad.draw_line((p2_outer_right[0]+5, p2_outer_right[1], 0), (dim_loc_x, p2_outer_right[1], 0))
    cad.draw_line((dim_loc_x, p1_outer_right[1], 0), (dim_loc_x, p2_outer_right[1], 0))

    # ==================== 5. 绘制中心线 ====================
    print("5. 绘制中心线...")
    cad.set_active_layer("CENTERLINE")
    cad.draw_line((center_x, center_y - depth/2, 0), (center_x, center_y + depth + depth/2, 0))

    cad.zoom_extents()
    print("✅ 复刻绘制完成!")

def menu():
    """显示菜单"""
    print("\n" + "=" * 50)
    print("AutoCAD 控制示例程序")
    print("=" * 50)
    print("请先打开 AutoCAD，然后选择要运行的示例：")
    print()
    print("1. 绘制基本图形（矩形、圆、线）")
    print("2. 图层管理示例")
    print("3. 绘制网格图案")
    print("4. 绘制几何图形（正多边形）")
    print("5. 执行AutoCAD命令")
    print("6. 绘制房屋平面图")
    print("7. 绘制150平米高质量三室一厅户型图 ⭐")
    print("8. 绘制四室两厅户型图(参考图) 🏡")
    print("9. 获取当前图纸信息 📊")
    print("10. 分析图纸结构（识别小图纸数量）🔍")
    print("11. 绘制U型渠横断面 🌊")
    print("12. 100%复刻U型渠图 🎨")
    print("13. 复刻pyautocad版U型渠 🐍")
    print("0. 退出")
    print("=" * 50)


if __name__ == "__main__":
    while True:
        menu()
        choice = input("\n请输入选项 (0-12): ").strip()
        
        if choice == "1":
            example_basic_shapes()
        elif choice == "2":
            example_layer_management()
        elif choice == "3":
            example_pattern_drawing()
        elif choice == "4":
            example_geometric_shapes()
        elif choice == "5":
            example_execute_commands()
        elif choice == "6":
            example_house_floor_plan()
        elif choice == "7":
            example_luxury_house_150sqm()
        elif choice == "8":
            example_reference_house_plan()
        elif choice == "9":
            example_get_drawing_info()
        elif choice == "10":
            example_analyze_drawing_structure()
        elif choice == "11":
            example_draw_u_channel()
        elif choice == "12":
            example_replicate_channel_detailed()
        elif choice == "13":
            example_replicate_pyautocad_version()
        elif choice == "0":
            print("\n感谢使用！再见！")
            break
        else:
            print("\n无效选项，请重新选择！")
        
        input("\n按回车键继续...")

