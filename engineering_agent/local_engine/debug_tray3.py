"""
调试脚本3：检测微信图标闪烁（通过图标可见性/位置变化）
"""
import uiautomation as auto
import time

def monitor_wechat_icon():
    """监控微信图标的属性变化"""
    print("正在查找微信图标...")
    
    taskbar = auto.PaneControl(ClassName="Shell_TrayWnd")
    tray_notify = taskbar.PaneControl(ClassName="TrayNotifyWnd")
    sys_pager = tray_notify.PaneControl(ClassName="SysPager")
    toolbar = sys_pager.ToolBarControl(ClassName="ToolbarWindow32")
    
    if not toolbar.Exists(0, 0):
        print("Toolbar not found!")
        return
    
    # 找到微信按钮
    wechat_btn = None
    for item in toolbar.GetChildren():
        name = item.Name or ""
        if "微信" in name or "WeChat" in name.lower():
            wechat_btn = item
            print(f"找到微信图标: name='{name}'")
            break
    
    if not wechat_btn:
        print("未找到微信图标!")
        return
    
    print("\n开始监控微信图标属性变化 (10秒)...")
    print("如果有新消息，请观察输出是否有变化\n")
    
    last_state = None
    
    for i in range(20):
        try:
            # 获取各种属性
            rect = wechat_btn.BoundingRectangle
            name = wechat_btn.Name
            
            # 尝试获取更多属性
            try:
                # 获取控件的 NativeWindowHandle
                handle = wechat_btn.NativeWindowHandle
            except:
                handle = None
            
            # 尝试获取 AutomationId
            try:
                auto_id = wechat_btn.AutomationId
            except:
                auto_id = None
            
            # 尝试获取 IsEnabled
            try:
                is_enabled = wechat_btn.IsEnabled
            except:
                is_enabled = None
            
            # 尝试获取 IsOffscreen
            try:
                is_offscreen = wechat_btn.IsOffscreen
            except:
                is_offscreen = None
                
            # 尝试获取 ProcessId
            try:
                process_id = wechat_btn.ProcessId
            except:
                process_id = None
            
            current_state = {
                "rect": str(rect),
                "name": name,
                "handle": handle,
                "auto_id": auto_id,
                "enabled": is_enabled,
                "offscreen": is_offscreen,
                "pid": process_id,
            }
            
            # 检测变化
            if last_state is None:
                print(f"[{i:2d}] 初始状态: {current_state}")
            elif current_state != last_state:
                print(f"[{i:2d}] *** 变化检测到! ***")
                for key in current_state:
                    if current_state[key] != last_state.get(key):
                        print(f"      {key}: {last_state.get(key)} -> {current_state[key]}")
            else:
                print(f"[{i:2d}] 无变化")
            
            last_state = current_state
            
        except Exception as e:
            print(f"[{i:2d}] Error: {e}")
        
        time.sleep(0.5)
    
    print("\n监控结束")

if __name__ == "__main__":
    monitor_wechat_icon()
