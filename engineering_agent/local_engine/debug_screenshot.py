"""
调试脚本：测试截图方案检测图标闪烁
不需要管理员权限
"""
import time
import sys
sys.path.insert(0, r"E:\Workspace\useit_studio\local_engine")

from controllers.notification.monitors.tray_screenshot import TrayIconScreenshot

def main():
    print("=" * 60)
    print("微信图标闪烁检测测试（截图方案）")
    print("不需要管理员权限")
    print("=" * 60)
    
    detector = TrayIconScreenshot(history_size=4)
    
    # 查找微信图标位置
    print("\n正在查找微信图标...")
    rect = detector.find_tray_icon_rect("微信")
    
    if rect is None:
        rect = detector.find_tray_icon_rect("WeChat")
    
    if rect is None:
        print("未找到微信图标！")
        return
    
    print(f"找到微信图标: left={rect.left}, top={rect.top}, "
          f"right={rect.right}, bottom={rect.bottom}")
    print(f"尺寸: {rect.width}x{rect.height}")
    
    print(f"\n开始监控微信图标 (10秒)...")
    print("如果有新消息，图标会闪烁，哈希值会变化\n")
    
    for i in range(20):
        is_flashing = detector.check_flashing(rect)
        history = detector.get_hash_history()
        
        # 只显示哈希的前8位
        short_history = [h[:8] for h in history]
        
        if is_flashing is None:
            print(f"[{i:2d}] 检测失败")
        elif is_flashing:
            print(f"[{i:2d}] *** 闪烁中! *** hashes={short_history}")
        else:
            print(f"[{i:2d}] 静止 hashes={short_history}")
        
        time.sleep(0.5)
    
    print("\n监控结束")

if __name__ == "__main__":
    main()
