"""
调试脚本：详细测试截图
"""
import mss
from PIL import Image
import io

def main():
    print("测试 mss 截图...")
    
    # 测试全屏截图
    with mss.mss() as sct:
        print(f"显示器列表: {sct.monitors}")
        
        # 截取指定区域
        # 微信图标位置: left=3243, top=2080, right=3291, bottom=2160
        monitor = {
            "left": 3243,
            "top": 2080,
            "width": 48,
            "height": 80,
        }
        
        print(f"\n尝试截取区域: {monitor}")
        
        try:
            screenshot = sct.grab(monitor)
            print(f"截图成功! 尺寸: {screenshot.size}")
            print(f"像素数据长度: {len(screenshot.rgb)}")
            
            # 保存截图
            img = Image.frombytes("RGB", screenshot.size, screenshot.bgra, "raw", "BGRX")
            img.save("wechat_icon_test.png")
            print("已保存到 wechat_icon_test.png")
            
        except Exception as e:
            print(f"截图失败: {e}")
            import traceback
            traceback.print_exc()

if __name__ == "__main__":
    main()
