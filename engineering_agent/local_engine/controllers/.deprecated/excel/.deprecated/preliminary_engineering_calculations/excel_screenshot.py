"""
Excel Screenshot Capture Module
Captures screenshots of active Excel windows using pywin32 or pyautogui
"""

import sys
import time
from pathlib import Path
from typing import Optional, Tuple
from PIL import Image
import io

# Try to import pywin32 first (more reliable for Excel COM)
try:
    import win32com.client
    import win32gui
    import win32ui
    import win32con
    import pythoncom
    from ctypes import windll
    PYWIN32_AVAILABLE = True
except ImportError:
    PYWIN32_AVAILABLE = False
    print("Warning: pywin32 not available, will try pyautogui as fallback")

# Try to import pyautogui as fallback
try:
    import pyautogui
    PYAUTOGUI_AVAILABLE = True
except ImportError:
    PYAUTOGUI_AVAILABLE = False
    print("Warning: pyautogui not available")


class ExcelScreenshotCapture:
    """
    Capture screenshots of Excel windows
    Supports both pywin32 (preferred) and pyautogui (fallback)
    """

    def __init__(self):
        self.method = self._detect_available_method()

    def _detect_available_method(self) -> str:
        """Detect which screenshot method is available"""
        if PYWIN32_AVAILABLE:
            return "pywin32"
        elif PYAUTOGUI_AVAILABLE:
            return "pyautogui"
        else:
            raise RuntimeError("No screenshot library available. Install pywin32 or pyautogui.")

    def open_excel_file(self, file_path: str, visible: bool = True, position_left_3_4: bool = False) -> Tuple[object, object]:
        """
        Open Excel file using COM object

        Args:
            file_path: Path to Excel file
            visible: Whether to make Excel visible
            position_left_3_4: Whether to position window at left 3/4 of screen

        Returns:
            (excel_app, workbook) tuple
        """
        if not PYWIN32_AVAILABLE:
            raise RuntimeError("pywin32 is required to open Excel files")

        # Initialize COM library
        try:
            pythoncom.CoInitialize()
        except:
            pass  # Already initialized

        abs_path = str(Path(file_path).resolve())

        # Try to attach to existing Excel instance first
        try:
            excel = win32com.client.GetActiveObject("Excel.Application")
            print("Attached to existing Excel instance")

            # Check if file is already open
            for wb in excel.Workbooks:
                if wb.FullName.lower() == abs_path.lower():
                    print(f"File already open: {abs_path}")
                    workbook = wb
                    break
            else:
                # File not open, open it
                workbook = excel.Workbooks.Open(abs_path)
                print(f"Opened file in existing instance: {abs_path}")

        except:
            # No existing instance, create new one
            excel = win32com.client.Dispatch("Excel.Application")
            excel.Visible = visible
            workbook = excel.Workbooks.Open(abs_path)
            print(f"Created new Excel instance and opened: {abs_path}")

        # Make sure it's visible for screenshot
        excel.Visible = True
        try:
             # Restore if minimized
             excel.WindowState = -4143 # xlNormal
        except:
             pass

        # Position window at left 3/4 of screen if requested
        if position_left_3_4:
            self._position_window_left_3_4(excel)

        # IMPORTANT: Activate Sheet1 to ensure all operations target it
        try:
            # Try by name first
            workbook.Worksheets("Sheet1").Activate()
            print("Activated Sheet1 by name")
        except:
            # Fallback to index (1-based)
            workbook.Worksheets(1).Activate()
            print("Activated first worksheet (index 1)")

        # Give Excel time to render
        time.sleep(1)

        return excel, workbook

    def _position_window_left_3_4(self, excel_app: object):
        """
        Position Excel window at left 3/4 of screen with full height

        Args:
            excel_app: Excel COM object
        """
        if not PYWIN32_AVAILABLE:
            return

        try:
            # Get screen dimensions
            user32 = windll.user32
            screen_width = user32.GetSystemMetrics(0)  # SM_CXSCREEN
            screen_height = user32.GetSystemMetrics(1)  # SM_CYSCREEN

            # Calculate window dimensions (left 3/4 of screen)
            window_width = int(screen_width * 0.75)
            window_height = screen_height

            # Get Excel window handle
            hwnd = excel_app.Hwnd

            # Set window position and size
            # SWP_NOZORDER (0x0004) keeps the window in its current Z-order
            # SWP_SHOWWINDOW (0x0040) displays the window
            win32gui.SetWindowPos(
                hwnd,
                None,  # HWND_TOP
                0,     # x position (left edge)
                0,     # y position (top edge)
                window_width,
                window_height,
                0x0044  # SWP_NOZORDER | SWP_SHOWWINDOW
            )

            print(f"Positioned Excel window: {window_width}x{window_height} at (0, 0)")

        except Exception as e:
            print(f"Warning: Failed to position window: {str(e)}")
            # Continue execution even if positioning fails

    def capture_excel_window_pywin32(
        self,
        excel_app: object = None,
        window_title: str = None
    ) -> Image.Image:
        """
        Capture Excel window using pywin32

        Args:
            excel_app: Excel COM object (if available)
            window_title: Window title to find (if excel_app not provided)

        Returns:
            PIL Image object
        """
        if not PYWIN32_AVAILABLE:
            raise RuntimeError("pywin32 not available")

        # Find Excel window
        if excel_app:
            # Get window handle from Excel app
            hwnd = excel_app.Hwnd
        elif window_title:
            # Find window by title
            hwnd = win32gui.FindWindow(None, window_title)
            if not hwnd:
                raise ValueError(f"Window not found: {window_title}")
        else:
            # Find any Excel window
            hwnd = win32gui.FindWindow("XLMAIN", None)
            if not hwnd:
                raise ValueError("No Excel window found")

        # Bring window to foreground
        win32gui.SetForegroundWindow(hwnd)
        time.sleep(0.5)  # Wait for window to come to front

        # Get window dimensions
        left, top, right, bottom = win32gui.GetWindowRect(hwnd)
        width = right - left
        height = bottom - top

        # Capture window
        try:
            hwndDC = win32gui.GetWindowDC(hwnd)
            mfcDC = win32ui.CreateDCFromHandle(hwndDC)
            saveDC = mfcDC.CreateCompatibleDC()

            saveBitMap = win32ui.CreateBitmap()
            saveBitMap.CreateCompatibleBitmap(mfcDC, width, height)
            saveDC.SelectObject(saveBitMap)

            # Copy window content
            # result = windll.user32.PrintWindow(hwnd, saveDC.GetSafeHdc(), 3)
            # Use PrintWindow with flag 2 (PW_CLIENTONLY) or 0, 3 might be causing issues on some systems
            # Or use BitBlt which is sometimes more reliable for active windows
            
            # Try BitBlt first (captures screen content, requires window to be visible/top)
            saveDC.BitBlt((0, 0), (width, height), mfcDC, (0, 0), win32con.SRCCOPY)

            # Convert to PIL Image
            bmpinfo = saveBitMap.GetInfo()
            bmpstr = saveBitMap.GetBitmapBits(True)

            img = Image.frombuffer(
                'RGB',
                (bmpinfo['bmWidth'], bmpinfo['bmHeight']),
                bmpstr, 'raw', 'BGRX', 0, 1
            )

            # Cleanup
            win32gui.DeleteObject(saveBitMap.GetHandle())
            saveDC.DeleteDC()
            mfcDC.DeleteDC()
            win32gui.ReleaseDC(hwnd, hwndDC)
            
            return img

        except Exception as e:
            print(f"pywin32 screenshot failed: {str(e)}")
            import traceback
            traceback.print_exc()
            
            print("Falling back to pyautogui...")
            # Fallback to pyautogui if pywin32 fails
            # We already have the rect
            return pyautogui.screenshot(region=(left, top, width, height))

    def capture_excel_window_pyautogui(
        self,
        region: Tuple[int, int, int, int] = None
    ) -> Image.Image:
        """
        Capture Excel window using pyautogui
        """
        if not PYAUTOGUI_AVAILABLE:
            raise RuntimeError("pyautogui not available")

        # Wait a bit for window to be ready
        time.sleep(0.5)

        # Capture screenshot
        if region:
            screenshot = pyautogui.screenshot(region=region)
        else:
            screenshot = pyautogui.screenshot()

        return screenshot

    def capture_excel_screenshot(
        self,
        excel_app: object = None,
        window_title: str = None,
        save_path: Optional[str] = None,
        save_resized: bool = True,
        resize_max_dimension: int = 1080,
        scroll_to_row: int = None,
        target_rows: list = None
    ) -> tuple[Image.Image, Optional[Image.Image], Optional[dict]]:
        """
        Capture Excel window only (not full screen) and optionally create resized version

        Args:
            excel_app: Excel COM object
            window_title: Window title to find
            save_path: Path to save original screenshot
            save_resized: Whether to save resized version
            resize_max_dimension: Maximum dimension (width or height) for resized image
            scroll_to_row: Specific row number to scroll to before capturing
            target_rows: List of row numbers to prioritize showing (e.g., rows with errors)

        Returns:
            tuple: (original_image, resized_image or None, visible_range_info or None)
                visible_range_info: {
                    "top_row": int,      # 截图顶部可见行号
                    "bottom_row": int,   # 截图底部可见行号
                    "visible_rows": int, # 可见行数
                    "scrolled_to": int   # 滚动到的行号
                }
        """
        print(f"Capturing Excel window screenshot...")

        visible_range_info = None

        # Scroll to desired position if requested
        if excel_app and (scroll_to_row is not None or target_rows is not None):
            try:
                scrolled_to = self.scroll_to_show_rows(
                    excel_app=excel_app,
                    target_rows=target_rows,
                    scroll_row=scroll_to_row
                )
                print(f"Pre-screenshot scroll: positioned at row {scrolled_to}")

                # [NEW] Get visible row range after scrolling
                try:
                    window = excel_app.ActiveWindow
                    top_row = window.ScrollRow  # 顶部可见行

                    # 获取可见行数（使用VisibleRange）
                    visible_rows = window.VisibleRange.Rows.Count
                    bottom_row = top_row + visible_rows - 1

                    visible_range_info = {
                        "top_row": top_row,
                        "bottom_row": bottom_row,
                        "visible_rows": visible_rows,
                        "scrolled_to": scrolled_to
                    }

                    print(f"✓ 截图可见范围: 第{top_row}行 到 第{bottom_row}行 (共{visible_rows}行)")

                except Exception as e:
                    print(f"⚠ 无法获取精确可见范围，使用估算值: {e}")
                    # 备用方案：使用固定估算值
                    ESTIMATED_VISIBLE_ROWS = 25
                    visible_range_info = {
                        "top_row": scrolled_to,
                        "bottom_row": scrolled_to + ESTIMATED_VISIBLE_ROWS - 1,
                        "visible_rows": ESTIMATED_VISIBLE_ROWS,
                        "scrolled_to": scrolled_to,
                        "estimated": True  # 标记为估算值
                    }
                    print(f"  使用估算范围: 第{scrolled_to}行 到 第{scrolled_to + ESTIMATED_VISIBLE_ROWS - 1}行")

            except Exception as e:
                print(f"Warning: Could not scroll before screenshot: {e}")

        # Get Excel window and bring to front
        if excel_app:
            try:
                excel_app.Visible = True
                hwnd = excel_app.Hwnd
                try:
                    win32gui.SetForegroundWindow(hwnd)
                except:
                    pass
                time.sleep(0.5)
            except:
                hwnd = None
        else:
            hwnd = None

        # Try to capture Excel window only (not full screen)
        try:
            if hwnd and PYWIN32_AVAILABLE:
                # Get window rectangle
                left, top, right, bottom = win32gui.GetWindowRect(hwnd)
                width = right - left
                height = bottom - top

                # Capture only the Excel window using pyautogui
                if PYAUTOGUI_AVAILABLE:
                    img = pyautogui.screenshot(region=(left, top, width, height))
                    print(f"✓ Captured Excel window: {width}x{height} at ({left}, {top})")
                else:
                    # Fallback to pywin32 capture
                    img = self.capture_excel_window_pywin32(excel_app=excel_app)
            else:
                # Fallback to full screen if window handle not available
                print("Warning: Could not get Excel window handle, capturing full screen")
                img = pyautogui.screenshot()
        except Exception as e:
            print(f"Warning: Failed to capture window region, using full screen: {e}")
            img = pyautogui.screenshot()

        # Save original image
        if save_path:
            img.save(save_path)
            print(f"✓ Original screenshot saved: {save_path}")

        # Create and save resized version
        resized_img = None
        if save_resized and save_path:
            resized_img = self._resize_image(img, resize_max_dimension)

            # Generate resized path
            save_path_obj = Path(save_path)
            resized_path = save_path_obj.parent / f"{save_path_obj.stem}_resized{save_path_obj.suffix}"

            resized_img.save(resized_path)
            print(f"✓ Resized screenshot saved: {resized_path} ({resized_img.size[0]}x{resized_img.size[1]})")

        return img, resized_img, visible_range_info

    def _resize_image(self, img: Image.Image, max_dimension: int) -> Image.Image:
        """
        Resize image to fit within max_dimension while maintaining aspect ratio

        Args:
            img: PIL Image object
            max_dimension: Maximum width or height

        Returns:
            Resized PIL Image object
        """
        width, height = img.size

        # Calculate scaling factor
        if width > height:
            if width > max_dimension:
                scale = max_dimension / width
                new_width = max_dimension
                new_height = int(height * scale)
            else:
                return img  # No resize needed
        else:
            if height > max_dimension:
                scale = max_dimension / height
                new_height = max_dimension
                new_width = int(width * scale)
            else:
                return img  # No resize needed

        # Resize using high-quality Lanczos resampling
        resized = img.resize((new_width, new_height), Image.Resampling.LANCZOS)
        return resized

    def scroll_to_show_rows(
        self,
        excel_app: object,
        target_rows: list = None,
        scroll_row: int = None
    ) -> int:
        """
        Scroll Excel window to show specific rows

        Args:
            excel_app: Excel COM object
            target_rows: List of row numbers to prioritize showing (e.g., rows with errors)
            scroll_row: Specific row number to scroll to (alternative to target_rows)

        Returns:
            The row number that is now at the top of the visible area
        """
        if not PYWIN32_AVAILABLE:
            print("Warning: pywin32 not available, cannot scroll Excel window")
            return 1

        try:
            # Get active window
            window = excel_app.ActiveWindow

            # Determine scroll position
            if scroll_row is not None:
                # Explicit scroll position provided
                target_scroll_row = max(1, scroll_row)
            elif target_rows and len(target_rows) > 0:
                # Calculate optimal scroll position to show target rows
                min_row = min(target_rows)
                max_row = max(target_rows)

                # 如果目标是第1行（表头），直接滚动到第1行
                if min_row == 1:
                    target_scroll_row = 1
                    print(f"Scrolling to row 1 to show header")
                else:
                    # 其他情况：向前滚动2行以显示上下文
                    target_scroll_row = max(1, min_row - 2)
                    print(f"Target rows range: {min_row}-{max_row}, scrolling to row {target_scroll_row}")
            else:
                # No target specified, don't scroll
                print("No scroll target specified, keeping current position")
                return window.ScrollRow

            # Set scroll position (ScrollRow is 1-based)
            window.ScrollRow = target_scroll_row

            # Give Excel time to render the scroll
            time.sleep(0.5)

            print(f"✓ Scrolled Excel to row {target_scroll_row}")
            return target_scroll_row

        except Exception as e:
            print(f"Warning: Failed to scroll Excel window: {e}")
            import traceback
            traceback.print_exc()
            return 1

    def capture_and_encode_base64(
        self,
        excel_app: object = None,
        window_title: str = None,
        use_resized: bool = True,
        resize_max_dimension: int = 1080,
        scroll_to_row: int = None,
        target_rows: list = None
    ) -> str:
        """
        Capture screenshot and return as base64 encoded string

        Args:
            excel_app: Excel COM object
            window_title: Window title to find
            use_resized: Whether to use resized version (recommended for LLM)
            resize_max_dimension: Maximum dimension for resized image
            scroll_to_row: Specific row number to scroll to before capturing
            target_rows: List of row numbers to prioritize showing (e.g., rows with errors)

        Returns:
            Base64 encoded image string
        """
        import base64

        # Capture with optional resize
        original_img, resized_img = self.capture_excel_screenshot(
            excel_app=excel_app,
            window_title=window_title,
            save_path=None,
            save_resized=use_resized,
            resize_max_dimension=resize_max_dimension,
            scroll_to_row=scroll_to_row,
            target_rows=target_rows
        )

        # Use resized version if available, otherwise original
        img_to_encode = resized_img if (use_resized and resized_img) else original_img

        # Convert to base64
        buffered = io.BytesIO()
        img_to_encode.save(buffered, format="PNG")
        img_bytes = buffered.getvalue()
        img_base64 = base64.b64encode(img_bytes).decode('utf-8')

        return img_base64


def demo_capture():
    """Demo: Capture Excel screenshot"""
    print("Excel Screenshot Capture Demo")
    print("=" * 80)

    # Check availability
    print(f"pywin32 available: {PYWIN32_AVAILABLE}")
    print(f"pyautogui available: {PYAUTOGUI_AVAILABLE}")
    print()

    if not PYWIN32_AVAILABLE and not PYAUTOGUI_AVAILABLE:
        print("ERROR: No screenshot library available!")
        print("Install: pip install pywin32 pyautogui")
        return

    # Create capture instance
    capture = ExcelScreenshotCapture()
    print(f"Using method: {capture.method}")
    print()

    # Demo 1: Open Excel file and capture
    workspace = Path(__file__).parent / "test_space"
    excel_file = workspace / "test.xlsx"

    if not excel_file.exists():
        print(f"ERROR: Excel file not found: {excel_file}")
        print("Please create test.xlsx in test_space directory")
        return

    try:
        # Open Excel file
        print(f"Opening Excel file: {excel_file}")
        excel, workbook = capture.open_excel_file(str(excel_file))

        # Wait for Excel to be ready
        time.sleep(2)

        # Capture screenshot
        screenshot_path = workspace / "excel_screenshot_auto.png"
        img = capture.capture_excel_screenshot(
            excel_app=excel,
            save_path=str(screenshot_path)
        )

        print(f"✓ Screenshot captured: {img.size}")
        print(f"✓ Saved to: {screenshot_path}")

        # Demo 2: Capture as base64
        print("\nCapturing as base64...")
        img_base64 = capture.capture_and_encode_base64(excel_app=excel)
        print(f"✓ Base64 length: {len(img_base64)} characters")

        print("\n✓ Demo completed successfully!")
        print("\nNote: Excel window is left open for inspection")

    except Exception as e:
        print(f"✗ Error: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    demo_capture()
