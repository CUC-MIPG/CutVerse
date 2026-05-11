"""
调试脚本：测试内存读取检测图标闪烁
"""
import ctypes
import struct
import time
import win32gui
import win32api
import win32process
import uiautomation as auto

# Windows 常量
MEM_COMMIT = 0x1000
MEM_RELEASE = 0x8000
PAGE_READWRITE = 0x04
TB_BUTTONCOUNT = 0x0418
TB_GETBUTTON = 0x0417
PROCESS_ALL_ACCESS = 0x1F0FFF

def is_admin():
    try:
        return ctypes.windll.shell32.IsUserAnAdmin() != 0
    except:
        return False

def get_tray_hwnd():
    hwnd = win32gui.FindWindow("Shell_TrayWnd", None)
    hwnd = win32gui.FindWindowEx(hwnd, 0, "TrayNotifyWnd", None)
    hwnd = win32gui.FindWindowEx(hwnd, 0, "SysPager", None)
    hwnd = win32gui.FindWindowEx(hwnd, 0, "ToolbarWindow32", None)
    return hwnd

def find_wechat_index():
    """通过 UI Automation 找到微信的索引"""
    taskbar = auto.PaneControl(ClassName="Shell_TrayWnd")
    tray_notify = taskbar.PaneControl(ClassName="TrayNotifyWnd")
    sys_pager = tray_notify.PaneControl(ClassName="SysPager")
    toolbar = sys_pager.ToolBarControl(ClassName="ToolbarWindow32")
    
    if toolbar.Exists(0, 0):
        for i, item in enumerate(toolbar.GetChildren()):
            name = item.Name or ""
            if "微信" in name or "WeChat" in name.lower():
                print(f"找到微信图标，索引: {i}, 名称: '{name}'")
                return i
    return None

def read_button_bitmap(tray_hwnd, button_index):
    """读取指定按钮的 iBitmap 值"""
    try:
        _, pid = win32process.GetWindowThreadProcessId(tray_hwnd)
        h_process = win32api.OpenProcess(PROCESS_ALL_ACCESS, False, pid)
        
        if not h_process:
            return None
        
        try:
            remote_mem = win32process.VirtualAllocEx(
                h_process, None, 4096, MEM_COMMIT, PAGE_READWRITE
            )
            
            if not remote_mem:
                return None
            
            try:
                win32gui.SendMessage(tray_hwnd, TB_GETBUTTON, button_index, remote_mem)
                buffer = win32process.ReadProcessMemory(h_process, remote_mem, 64)
                i_bitmap = struct.unpack('I', buffer[0:4])[0]
                return i_bitmap
            finally:
                win32process.VirtualFreeEx(h_process, remote_mem, 0, MEM_RELEASE)
        finally:
            win32api.CloseHandle(h_process)
    except Exception as e:
        return None

def main():
    print("=" * 60)
    print("微信图标闪烁检测测试（内存读取方式）")
    print("=" * 60)
    
    if not is_admin():
        print("\n警告：未以管理员权限运行！内存读取可能失败。")
        print("请右键点击 PowerShell/CMD，选择'以管理员身份运行'\n")
    else:
        print("\n已以管理员权限运行\n")
    
    tray_hwnd = get_tray_hwnd()
    if not tray_hwnd:
        print("无法找到托盘窗口")
        return
    
    print(f"托盘窗口句柄: {tray_hwnd}")
    
    wechat_index = find_wechat_index()
    if wechat_index is None:
        print("未找到微信图标")
        return
    
    print(f"\n开始监控微信图标 iBitmap 值 (10秒)...")
    print("如果有新消息，iBitmap 值会在两个数字之间跳动\n")
    
    history = []
    
    for i in range(20):
        bitmap = read_button_bitmap(tray_hwnd, wechat_index)
        
        if bitmap is None:
            print(f"[{i:2d}] 读取失败")
            continue
        
        history.append(bitmap)
        if len(history) > 4:
            history.pop(0)
        
        unique = set(history)
        is_flashing = len(unique) > 1
        
        status = "闪烁中!" if is_flashing else "静止"
        print(f"[{i:2d}] iBitmap={bitmap}, 历史={history}, 状态={status}")
        
        time.sleep(0.5)
    
    print("\n监控结束")

if __name__ == "__main__":
    main()
