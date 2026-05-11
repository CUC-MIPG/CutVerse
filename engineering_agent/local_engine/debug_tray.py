"""
调试脚本：查看系统托盘里的所有图标
"""
import uiautomation as auto

def list_tray_icons():
    print("=" * 60)
    print("正在扫描系统托盘...")
    print("=" * 60)
    
    # 方法1: 主托盘区域
    print("\n[1] 主托盘区域 (Shell_TrayWnd)")
    try:
        taskbar = auto.PaneControl(ClassName="Shell_TrayWnd")
        print(f"  Shell_TrayWnd exists: {taskbar.Exists(0, 0)}")
        
        if taskbar.Exists(0, 0):
            # 打印所有子控件
            print("  子控件:")
            for child in taskbar.GetChildren():
                print(f"    - {child.ControlTypeName}: ClassName={child.ClassName}, Name={child.Name}")
            
            # 查找 TrayNotifyWnd
            tray_notify = taskbar.PaneControl(ClassName="TrayNotifyWnd")
            print(f"\n  TrayNotifyWnd exists: {tray_notify.Exists(0, 0)}")
            
            if tray_notify.Exists(0, 0):
                print("  TrayNotifyWnd 子控件:")
                for child in tray_notify.GetChildren():
                    print(f"    - {child.ControlTypeName}: ClassName={child.ClassName}, Name={child.Name}")
                
                # 查找 SysPager
                sys_pager = tray_notify.PaneControl(ClassName="SysPager")
                print(f"\n  SysPager exists: {sys_pager.Exists(0, 0)}")
                
                if sys_pager.Exists(0, 0):
                    print("  SysPager 子控件:")
                    for child in sys_pager.GetChildren():
                        print(f"    - {child.ControlTypeName}: ClassName={child.ClassName}, Name={child.Name}")
                    
                    # 查找 ToolbarWindow32
                    toolbar = sys_pager.ToolBarControl(ClassName="ToolbarWindow32")
                    print(f"\n  ToolbarWindow32 exists: {toolbar.Exists(0, 0)}")
                    
                    if toolbar.Exists(0, 0):
                        print("\n  托盘图标列表:")
                        for i, item in enumerate(toolbar.GetChildren()):
                            print(f"    [{i}] Type={item.ControlTypeName}, Name='{item.Name}'")
    except Exception as e:
        print(f"  错误: {e}")
    
    # 方法2: 溢出区域
    print("\n" + "=" * 60)
    print("[2] 溢出区域 (NotifyIconOverflowWindow)")
    try:
        overflow = auto.PaneControl(ClassName="NotifyIconOverflowWindow")
        print(f"  NotifyIconOverflowWindow exists: {overflow.Exists(0, 0)}")
        
        if overflow.Exists(0, 0):
            toolbar = overflow.ToolBarControl(ClassName="ToolbarWindow32")
            print(f"  ToolbarWindow32 exists: {toolbar.Exists(0, 0)}")
            
            if toolbar.Exists(0, 0):
                print("\n  溢出区域图标列表:")
                for i, item in enumerate(toolbar.GetChildren()):
                    print(f"    [{i}] Type={item.ControlTypeName}, Name='{item.Name}'")
    except Exception as e:
        print(f"  错误: {e}")
    
    # 方法3: 尝试直接搜索包含 "微信" 或 "WeChat" 的控件
    print("\n" + "=" * 60)
    print("[3] 全局搜索微信相关控件")
    try:
        # 搜索桌面上所有包含微信的按钮
        desktop = auto.GetRootControl()
        
        # 尝试用 Name 搜索
        wechat_controls = desktop.GetChildren()
        print(f"  桌面顶层窗口数: {len(wechat_controls)}")
        
        # 查找微信窗口
        for ctrl in wechat_controls:
            name = ctrl.Name or ""
            classname = ctrl.ClassName or ""
            if "微信" in name or "wechat" in name.lower() or "WeChat" in classname:
                print(f"  找到微信相关: Type={ctrl.ControlTypeName}, Class={classname}, Name='{name}'")
    except Exception as e:
        print(f"  错误: {e}")
    
    # 方法4: 使用 win32gui 查找
    print("\n" + "=" * 60)
    print("[4] 使用 win32gui 查找微信窗口")
    try:
        import win32gui
        import win32process
        
        def callback(hwnd, results):
            try:
                classname = win32gui.GetClassName(hwnd)
                title = win32gui.GetWindowText(hwnd)
                if "微信" in title or "wechat" in title.lower() or "WeChat" in classname:
                    results.append({
                        "hwnd": hwnd,
                        "class": classname,
                        "title": title
                    })
            except:
                pass
            return True
        
        results = []
        win32gui.EnumWindows(callback, results)
        
        if results:
            print("  找到的微信窗口:")
            for r in results:
                print(f"    hwnd={r['hwnd']}, class={r['class']}, title='{r['title']}'")
        else:
            print("  未找到微信窗口")
    except Exception as e:
        print(f"  错误: {e}")

if __name__ == "__main__":
    list_tray_icons()
