"""
调试脚本2：深入查看托盘图标状态
"""
import uiautomation as auto
import win32gui
import win32process
import win32api
import win32con
import time

def find_wechat_in_tray():
    """尝试各种方法找到微信托盘图标"""
    print("=" * 60)
    print("方法1: 遍历 SysPager 下所有控件")
    print("=" * 60)
    
    try:
        taskbar = auto.PaneControl(ClassName="Shell_TrayWnd")
        tray_notify = taskbar.PaneControl(ClassName="TrayNotifyWnd")
        sys_pager = tray_notify.PaneControl(ClassName="SysPager")
        
        def print_control_tree(ctrl, indent=0):
            prefix = "  " * indent
            try:
                name = ctrl.Name or "(no name)"
                classname = ctrl.ClassName or "(no class)"
                ctrl_type = ctrl.ControlTypeName
                print(f"{prefix}- {ctrl_type}: class='{classname}', name='{name}'")
                
                # 尝试获取更多属性
                try:
                    rect = ctrl.BoundingRectangle
                    print(f"{prefix}  rect: {rect}")
                except:
                    pass
                
                for child in ctrl.GetChildren():
                    print_control_tree(child, indent + 1)
            except Exception as e:
                print(f"{prefix}  Error: {e}")
        
        print_control_tree(sys_pager)
        
    except Exception as e:
        print(f"Error: {e}")
    
    print("\n" + "=" * 60)
    print("方法2: 使用 FindAll 搜索按钮")
    print("=" * 60)
    
    try:
        taskbar = auto.PaneControl(ClassName="Shell_TrayWnd")
        # 搜索所有按钮
        buttons = taskbar.GetChildren()
        for btn in buttons:
            if btn.ControlTypeName == "ButtonControl":
                print(f"Button: name='{btn.Name}', class='{btn.ClassName}'")
    except Exception as e:
        print(f"Error: {e}")
    
    print("\n" + "=" * 60)
    print("方法3: 检查微信窗口的各种属性")
    print("=" * 60)
    
    try:
        results = []
        
        def enum_callback(hwnd, _):
            try:
                classname = win32gui.GetClassName(hwnd)
                title = win32gui.GetWindowText(hwnd)
                
                if "微信" in title or "wechat" in title.lower() or "WeChat" in classname:
                    # 获取窗口状态
                    style = win32gui.GetWindowLong(hwnd, win32con.GWL_STYLE)
                    ex_style = win32gui.GetWindowLong(hwnd, win32con.GWL_EXSTYLE)
                    is_visible = win32gui.IsWindowVisible(hwnd)
                    is_iconic = win32gui.IsIconic(hwnd)  # 是否最小化
                    
                    results.append({
                        "hwnd": hwnd,
                        "class": classname,
                        "title": title,
                        "visible": is_visible,
                        "iconic": is_iconic,
                        "style": hex(style),
                        "ex_style": hex(ex_style),
                    })
            except:
                pass
            return True
        
        win32gui.EnumWindows(enum_callback, None)
        
        for r in results:
            print(f"\nhwnd={r['hwnd']}")
            print(f"  class: {r['class']}")
            print(f"  title: '{r['title']}'")
            print(f"  visible: {r['visible']}, iconic: {r['iconic']}")
            print(f"  style: {r['style']}, ex_style: {r['ex_style']}")
            
    except Exception as e:
        print(f"Error: {e}")
    
    print("\n" + "=" * 60)
    print("方法4: 监控托盘图标变化 (5秒)")
    print("=" * 60)
    
    try:
        taskbar = auto.PaneControl(ClassName="Shell_TrayWnd")
        tray_notify = taskbar.PaneControl(ClassName="TrayNotifyWnd")
        sys_pager = tray_notify.PaneControl(ClassName="SysPager")
        toolbar = sys_pager.ToolBarControl(ClassName="ToolbarWindow32")
        
        if toolbar.Exists(0, 0):
            print("Toolbar found, monitoring for 5 seconds...")
            
            for i in range(10):
                items = []
                try:
                    for item in toolbar.GetChildren():
                        try:
                            name = item.Name or ""
                            items.append(name[:30] if name else "(empty)")
                        except:
                            items.append("(error)")
                except Exception as e:
                    print(f"  Iteration {i}: Error - {e}")
                    continue
                    
                print(f"  [{i}] Items: {items}")
                time.sleep(0.5)
        else:
            print("Toolbar not found")
            
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    find_wechat_in_tray()
