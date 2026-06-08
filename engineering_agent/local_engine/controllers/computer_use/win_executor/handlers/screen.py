"""
Screen operations (screenshot + screen info).
All coordinates are logical pixels.
"""
import base64
import ctypes
import logging
import os
from datetime import datetime
from io import BytesIO
from typing import Any, Dict, Tuple

from ..core.dependencies import (
    PIL_AVAILABLE,
    WINDOWS_API_AVAILABLE,
    MSS_AVAILABLE,
    Image,
    ImageGrab,
    mss_module,
    win32api,
    win32con,
)
from .image_utils import compress_fullscreen_screenshot

logger = logging.getLogger(__name__)

SCREENSHOT_DEBUG_DIR = os.path.join(
    os.path.dirname(__file__), "..", "..", "..", "..", "debug_screenshots"
)
os.makedirs(SCREENSHOT_DEBUG_DIR, exist_ok=True)

try:
    ctypes.windll.shcore.SetProcessDpiAwareness(0)
    logger.info("Set process DPI awareness to UNAWARE (logical coordinates)")
except Exception as e:
    logger.debug(f"SetProcessDpiAwareness failed (may already be set): {e}")


class ScreenHandler:
    @staticmethod
    def _get_logical_screen_size() -> Tuple[int, int]:
        user32 = ctypes.windll.user32
        return user32.GetSystemMetrics(0), user32.GetSystemMetrics(1)

    @staticmethod
    def _grab_screenshot_image() -> Tuple[Any, str]:
        errors = []

        if PIL_AVAILABLE and ImageGrab is not None:
            try:
                return ImageGrab.grab(), "imagegrab"
            except Exception as e:
                errors.append(f"ImageGrab: {e}")

        if MSS_AVAILABLE and mss_module is not None and Image is not None:
            try:
                with mss_module.mss() as sct:
                    monitor = sct.monitors[1] if len(sct.monitors) > 1 else sct.monitors[0]
                    shot = sct.grab(monitor)
                    img = Image.frombytes("RGB", shot.size, shot.rgb)
                    return img, "mss"
            except Exception as e:
                errors.append(f"mss: {e}")

        raise RuntimeError("; ".join(errors) if errors else "no screenshot backend available")

    @staticmethod
    def screenshot(compress: bool = True) -> Dict[str, Any]:
        if not PIL_AVAILABLE:
            return {"success": False, "error": "PIL not available"}

        try:
            screenshot, source = ScreenHandler._grab_screenshot_image()
        except Exception as e:
            return {"success": False, "error": f"screen grab failed: {e}"}

        physical_width, physical_height = screenshot.width, screenshot.height
        logical_w, logical_h = ScreenHandler._get_logical_screen_size()

        if physical_width != logical_w or physical_height != logical_h:
            logger.info(
                f"[ScreenHandler] DPI scaling detected: physical={physical_width}x{physical_height}, "
                f"logical={logical_w}x{logical_h}. Resizing to logical resolution."
            )
            screenshot = screenshot.resize((logical_w, logical_h), Image.Resampling.LANCZOS)

        try:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
            debug_path = os.path.join(SCREENSHOT_DEBUG_DIR, f"screenshot_{timestamp}.png")
            screenshot.save(debug_path, format="PNG")
            logger.info(
                f"[ScreenHandler] DEBUG: Screenshot saved ({logical_w}x{logical_h}) to {debug_path}"
            )
        except Exception as e:
            logger.warning(f"[ScreenHandler] DEBUG: Failed to save screenshot: {e}")

        if compress:
            buffered = BytesIO()
            screenshot.save(buffered, format="PNG")
            buffered.seek(0)
            raw_bytes = buffered.read()
            compressed_bytes = compress_fullscreen_screenshot(raw_bytes)
            image_data = base64.b64encode(compressed_bytes).decode()
            logger.info(
                f"[ScreenHandler] Screenshot compressed: {len(raw_bytes)/1024:.1f}KB -> {len(compressed_bytes)/1024:.1f}KB"
            )
        else:
            buffered = BytesIO()
            screenshot.save(buffered, format="PNG", optimize=True)
            buffered.seek(0)
            image_data = base64.b64encode(buffered.getvalue()).decode()

        return {
            "success": True,
            "image_data": image_data,
            "width": logical_w,
            "height": logical_h,
            "compressed": compress,
            "capture_source": source,
        }
    @staticmethod
    def get_screen_size() -> Dict[str, Any]:
        try:
            logical_w, logical_h = ScreenHandler._get_logical_screen_size()
            scale, dpi = ScreenHandler._get_dpi_scale()

            capture_source = "metrics_only"
            capture_error = None
            physical_w = int(logical_w * scale)
            physical_h = int(logical_h * scale)

            try:
                img, capture_source = ScreenHandler._grab_screenshot_image()
                physical_w, physical_h = img.width, img.height
            except Exception as e:
                capture_error = str(e)
                logger.warning(f"[ScreenHandler] get_screen_size screenshot probe failed: {e}")

            return {
                "success": True,
                "size": {"width": logical_w, "height": logical_h},
                "scale": round(scale, 4),
                "scale_percent": int(scale * 100),
                "dpi": dpi,
                "physical_size": {"width": physical_w, "height": physical_h},
                "coordinate_system": "logical",
                "note": "All coordinates (mouse, screenshot) use logical pixels",
                "capture_source": capture_source,
                "capture_error": capture_error,
            }
        except Exception as e:
            logger.error(f"Failed to get screen size: {e}")
            return {"success": False, "error": str(e)}

    @staticmethod
    def _get_dpi_scale() -> Tuple[float, int]:
        try:
            try:
                ctypes.windll.shcore.GetDpiForSystem.restype = ctypes.c_uint
                system_dpi = ctypes.windll.shcore.GetDpiForSystem()
                return system_dpi / 96.0, system_dpi
            except Exception:
                pass

            try:
                user32 = ctypes.windll.user32
                hdc = user32.GetDC(0)
                gdi32 = ctypes.windll.gdi32
                system_dpi = gdi32.GetDeviceCaps(hdc, 88)  # LOGPIXELSX
                user32.ReleaseDC(0, hdc)
                return system_dpi / 96.0, system_dpi
            except Exception:
                pass

            return 1.0, 96
        except Exception:
            return 1.0, 96

    @staticmethod
    def get_screen_info() -> Dict[str, Any]:
        result = ScreenHandler.get_screen_size()
        if not result.get("success"):
            return result

        return {
            "success": True,
            "logical_size": result["size"],
            "physical_size": result["physical_size"],
            "scale": result["scale"],
            "scale_percent": result["scale_percent"],
            "dpi": result["dpi"],
            "coordinate_system": "logical",
            "note": "All coordinates (mouse, screenshot) use logical pixels",
            "capture_source": result.get("capture_source"),
            "capture_error": result.get("capture_error"),
        }
