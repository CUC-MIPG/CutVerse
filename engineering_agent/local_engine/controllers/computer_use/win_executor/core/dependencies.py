"""
Dependency detection and shared controller singletons.
"""
import logging

logger = logging.getLogger(__name__)

# ============================================================
# PIL (Pillow) - screenshot
# ============================================================
try:
    from PIL import Image, ImageGrab

    PIL_AVAILABLE = True
    logger.info("PIL (Pillow) loaded successfully")
except ImportError as e:
    PIL_AVAILABLE = False
    Image = None
    ImageGrab = None
    logger.error(f"PIL import failed: {e}")

# ============================================================
# mss - screenshot fallback on Windows
# ============================================================
try:
    import mss as mss_module

    MSS_AVAILABLE = True
    logger.info("mss loaded successfully")
except ImportError as e:
    MSS_AVAILABLE = False
    mss_module = None
    logger.error(f"mss import failed: {e}")

# ============================================================
# pynput - mouse/keyboard control
# ============================================================
try:
    from pynput.keyboard import Controller as KeyboardController
    from pynput.keyboard import Key as KBKey
    from pynput.mouse import Button as MouseButton
    from pynput.mouse import Controller as MouseController

    PYNPUT_AVAILABLE = True
    logger.info("pynput loaded successfully")
except ImportError as e:
    PYNPUT_AVAILABLE = False
    KeyboardController = None
    KBKey = None
    MouseButton = None
    MouseController = None
    logger.error(f"pynput import failed: {e}")

# ============================================================
# pywin32 - Windows APIs
# ============================================================
try:
    import win32api
    import win32con
    import win32gui

    WINDOWS_API_AVAILABLE = True
    logger.info("Windows API (pywin32) loaded successfully")
except ImportError as e:
    WINDOWS_API_AVAILABLE = False
    win32api = None
    win32con = None
    win32gui = None
    logger.warning(f"Windows API import failed: {e} (some features unavailable)")

# ============================================================
# Controller singletons
# ============================================================
if PYNPUT_AVAILABLE:
    mouse = MouseController()
    keyboard = KeyboardController()
else:
    mouse = None
    keyboard = None
