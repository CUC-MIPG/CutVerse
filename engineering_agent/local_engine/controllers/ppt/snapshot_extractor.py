"""
PPT Snapshot Extractor - 演示文稿快照采集

负责从 PowerPoint COM 对象中提取结构化内容和截图。
由 PPTController 调用，不直接管理 COM 连接生命周期。

当 current_slide_only=True 时，返回的内容与 get_current_context 同等丰富：
  handle_id、fill/line 颜色、字体详情、rotation、z_order、占位符、背景色。
AI 每次执行后即可拿到完整感知信息，无需额外调用 get_current_context。
"""

import base64
import logging
from typing import Any, Dict, List, Optional

from .constants import (
    PLACEHOLDER_TYPES,
    SHAPE_TYPE_NAMES,
    color_int_to_hex,
    parse_color,
)

logger = logging.getLogger(__name__)


class SnapshotExtractor:
    """PPT 快照采集：内容提取 + 截图"""

    def get_snapshot(
        self,
        app,
        pres,
        include_content: bool,
        include_screenshot: bool,
        max_slides: Optional[int],
        current_slide_only: bool = False,
    ) -> Dict[str, Any]:
        """
        采集演示文稿快照。

        Args:
            app: COM PowerPoint.Application
            pres: COM Presentation
            include_content: 是否包含内容
            include_screenshot: 是否包含截图
            max_slides: 最大幻灯片数
            current_slide_only: 只返回当前幻灯片
        """
        result: Dict[str, Any] = {
            "presentation_info": self.extract_presentation_info(app, pres)
        }

        if include_content:
            if current_slide_only:
                result["content"] = self._extract_current_slide_content(app, pres)
            else:
                result["content"] = self._extract_content(pres, max_slides)

        if include_screenshot:
            screenshot = self.take_screenshot(app, pres)
            if screenshot:
                result["screenshot"] = screenshot

        return result

    # ==================== Presentation Info ====================

    def extract_presentation_info(self, app, pres) -> Dict[str, Any]:
        """提取演示文稿基本信息（包含当前幻灯片编号）"""
        try:
            slide_count = pres.Slides.Count
        except Exception as e:
            logger.warning(f"[SnapshotExtractor] Failed to get slide count: {e}")
            slide_count = -1

        try:
            if app.ActiveWindow and app.ActiveWindow.View:
                current_slide = app.ActiveWindow.View.Slide.SlideIndex
            else:
                current_slide = 1
        except Exception as e:
            logger.warning(f"[SnapshotExtractor] Failed to get current slide: {e}")
            current_slide = -1

        try:
            slide_width = pres.PageSetup.SlideWidth
            slide_height = pres.PageSetup.SlideHeight
        except Exception:
            slide_width = slide_height = -1

        return {
            "name": pres.Name,
            "path": pres.FullName if pres.Path else None,
            "saved": pres.Saved,
            "current_slide": current_slide,
            "slide_count": slide_count,
            "slide_width": slide_width,
            "slide_height": slide_height,
        }

    # ==================== Content Extraction ====================

    def _extract_content(self, pres, max_slides: Optional[int]) -> Dict[str, Any]:
        """提取演示文稿内容"""
        slides = []
        slide_count = pres.Slides.Count
        limit = min(slide_count, max_slides) if max_slides else slide_count

        for i in range(1, limit + 1):
            try:
                slide = pres.Slides(i)
                slide_info = self._extract_slide_info(slide, i)
                slides.append(slide_info)
            except Exception as e:
                logger.warning(f"[SnapshotExtractor] Failed to read slide {i}: {e}")

        return {
            "slides": slides,
            "total_slides": slide_count,
            "truncated": max_slides is not None and slide_count > max_slides,
        }

    def _extract_current_slide_content(self, app, pres) -> Dict[str, Any]:
        """
        提取当前幻灯片的完整上下文（与 get_current_context 同等丰富）。

        包含：slide 元信息、占位符、所有元素（handle_id / 颜色 / 字体 / z_order）、
        背景色、备注、全幻灯片标题摘要。
        """
        try:
            current_slide_index = 1
            if app.ActiveWindow and app.ActiveWindow.View:
                current_slide_index = app.ActiveWindow.View.Slide.SlideIndex

            total_slides = pres.Slides.Count
            slide = pres.Slides(current_slide_index)

            # Slide dimensions
            slide_width = pres.PageSetup.SlideWidth
            slide_height = pres.PageSetup.SlideHeight

            # Layout name (try real name first, fallback to number)
            layout_name = None
            try:
                layout_name = slide.CustomLayout.Name
            except Exception:
                try:
                    layout_name = str(slide.Layout)
                except Exception:
                    pass

            # Background color
            background = None
            try:
                bg_fill = slide.Background.Fill
                if bg_fill.Type == 1:  # msoFillSolid
                    background = color_int_to_hex(bg_fill.ForeColor.RGB)
            except Exception:
                pass

            # Placeholders
            placeholders = self._extract_placeholders(slide)

            # Collect selected shape names + text selection info first
            selected_names, selection_info = self._get_selection_context(app)

            # All elements (rich detail, with selected flag)
            elements = []
            try:
                for i in range(1, slide.Shapes.Count + 1):
                    shape = slide.Shapes(i)
                    elem = self._extract_shape_detailed(shape, i)
                    if elem.get("handle_id") in selected_names:
                        elem["selected"] = True
                    elements.append(elem)
            except Exception as e:
                logger.warning(f"[SnapshotExtractor] Failed to read shapes: {e}")

            # Notes
            notes = None
            try:
                np = slide.NotesPage
                if np.Shapes.Count >= 2:
                    notes_text = np.Shapes(2).TextFrame.TextRange.Text.strip()
                    if notes_text:
                        notes = notes_text
            except Exception:
                pass

            # All slides summary (title + all text boxes)
            all_slides_summary = []
            for i in range(1, total_slides + 1):
                try:
                    s = pres.Slides(i)
                    title = self._get_slide_title(s)
                    texts = self._collect_slide_texts(s)
                    all_slides_summary.append({"index": i, "title": title, "texts": texts})
                except Exception:
                    all_slides_summary.append({"index": i, "title": None, "texts": []})

            logger.info(f"[SnapshotExtractor] Current slide {current_slide_index}/{total_slides}")

            return {
                "current_slide": {
                    "index": current_slide_index,
                    "width": round(slide_width, 2),
                    "height": round(slide_height, 2),
                    "layout": layout_name,
                    "background": background,
                    "title": self._get_slide_title(slide),
                    "placeholders": placeholders,
                    "elements": elements,
                    "notes": notes,
                    "selection": selection_info,
                },
                "current_slide_index": current_slide_index,
                "total_slides": total_slides,
                "all_slides_summary": all_slides_summary,
            }

        except Exception as e:
            logger.error(
                f"[SnapshotExtractor] Failed to extract current slide content: {e}",
                exc_info=True,
            )
            return self._extract_content(pres, max_slides=10)

    def _extract_placeholders(self, slide) -> List[Dict[str, Any]]:
        """提取幻灯片占位符信息"""
        placeholders: List[Dict[str, Any]] = []
        seen: set = set()

        def _append_placeholder(ph_obj, fallback_name: Optional[str] = None) -> None:
            """Read placeholder info from a COM shape-like object and append if unique."""
            try:
                ph_type_raw = ph_obj.PlaceholderFormat.Type
            except Exception:
                return

            try:
                name = ph_obj.Name
            except Exception:
                name = None
            if not name:
                name = fallback_name or f"placeholder_{len(placeholders) + 1}"

            try:
                bounds = {
                    "x": round(ph_obj.Left, 2),
                    "y": round(ph_obj.Top, 2),
                    "w": round(ph_obj.Width, 2),
                    "h": round(ph_obj.Height, 2),
                }
            except Exception:
                bounds = {"x": 0.0, "y": 0.0, "w": 0.0, "h": 0.0}

            ph_info: Dict[str, Any] = {
                "type": PLACEHOLDER_TYPES.get(ph_type_raw, f"type_{ph_type_raw}"),
                "name": name,
                "bounds": bounds,
                "has_content": False,
                "text": "",
            }

            try:
                if ph_obj.HasTextFrame and ph_obj.TextFrame.HasText:
                    ph_info["has_content"] = True
                    ph_info["text"] = ph_obj.TextFrame.TextRange.Text.strip()
            except Exception:
                pass

            # Dedup by type + geometry; name is often unstable across templates.
            dedup_key = (
                ph_info["type"],
                bounds["x"], bounds["y"], bounds["w"], bounds["h"],
            )
            if dedup_key in seen:
                return
            seen.add(dedup_key)
            placeholders.append(ph_info)

        try:
            for i in range(1, slide.Placeholders.Count + 1):
                _append_placeholder(slide.Placeholders(i), fallback_name=f"placeholder_{i}")
        except Exception as e:
            logger.warning(f"[SnapshotExtractor] Failed to read placeholders: {e}")

        # Fallback/补充：某些模板中 Slide.Placeholders 为空，但 Shapes 中仍可读到 PlaceholderFormat。
        try:
            for i in range(1, slide.Shapes.Count + 1):
                shape = slide.Shapes(i)
                is_placeholder = False
                try:
                    is_placeholder = shape.Type == 14  # msoPlaceholder
                except Exception:
                    pass
                if not is_placeholder:
                    try:
                        _ = shape.PlaceholderFormat.Type
                        is_placeholder = True
                    except Exception:
                        pass
                if is_placeholder:
                    _append_placeholder(shape, fallback_name=f"shape_placeholder_{i}")
        except Exception as e:
            logger.warning(f"[SnapshotExtractor] Failed to read placeholders from shapes: {e}")

        return placeholders

    # ==================== Selection Extraction ====================

    _SELECTION_TYPES = {
        0: "none",       # ppSelectionNone
        1: "slides",     # ppSelectionSlides
        2: "shapes",     # ppSelectionShapes
        3: "text",       # ppSelectionText
    }

    def _get_selection_context(self, app) -> tuple:
        """
        提取选区上下文：选中的 shape 名称集合 + 轻量 selection 摘要。

        Returns:
            (selected_names: set[str], selection_info: dict|None)

        selected_names 用于在 elements 列表中标记 selected=True。
        selection_info 只保留不可从 elements 推断的信息（选区类型、选中文字）。
        """
        selected_names: set = set()
        selection_info: Optional[Dict[str, Any]] = None

        try:
            sel = app.ActiveWindow.Selection
            sel_type = sel.Type
            type_name = self._SELECTION_TYPES.get(sel_type, f"type_{sel_type}")

            if sel_type in (2, 3):  # ppSelectionShapes or ppSelectionText
                try:
                    sr = sel.ShapeRange
                    for i in range(1, sr.Count + 1):
                        selected_names.add(sr(i).Name)
                except Exception as e:
                    logger.warning(f"[SnapshotExtractor] Failed to read ShapeRange: {e}")

            if sel_type == 3:  # ppSelectionText — record highlighted text
                try:
                    selection_info = {
                        "type": type_name,
                        "selected_text": sel.TextRange.Text,
                        "shape_handle_id": sel.ShapeRange(1).Name,
                    }
                except Exception as e:
                    logger.warning(f"[SnapshotExtractor] Failed to read TextRange: {e}")

            if selection_info is None and selected_names:
                selection_info = {"type": type_name}

        except Exception as e:
            logger.warning(f"[SnapshotExtractor] Failed to read selection: {e}")

        return selected_names, selection_info

    # ==================== Slide / Shape Extraction ====================

    def _extract_slide_info(self, slide, index: int, detailed: bool = False) -> Dict[str, Any]:
        """
        提取幻灯片概览信息（轻量级，用于多幻灯片列表）。

        只保留 AI 关心的内容：标题、所有文本、是否有表格/图表、备注。
        表格内容直接转为 markdown。
        """
        info: Dict[str, Any] = {
            "index": index,
            "title": self._get_slide_title(slide),
            "texts": [],
            "has_table": False,
            "has_chart": False,
            "notes": None,
        }

        try:
            for i in range(1, slide.Shapes.Count + 1):
                shape = slide.Shapes(i)
                try:
                    if shape.HasTable:
                        info["has_table"] = True
                        md = self._table_to_markdown(shape.Table)
                        if md:
                            info["texts"].append(md)
                        continue
                except Exception:
                    pass
                try:
                    if shape.HasChart:
                        info["has_chart"] = True
                        continue
                except Exception:
                    pass
                try:
                    if shape.HasTextFrame and shape.TextFrame.HasText:
                        text = shape.TextFrame.TextRange.Text.strip()
                        if text:
                            info["texts"].append(text)
                except Exception:
                    pass
        except Exception as e:
            logger.warning(f"[SnapshotExtractor] Failed to read shapes on slide {index}: {e}")

        try:
            notes_page = slide.NotesPage
            if notes_page.Shapes.Count >= 2:
                notes_text = notes_page.Shapes(2).TextFrame.TextRange.Text
                info["notes"] = notes_text.strip() if notes_text else None
        except Exception:
            pass

        return info

    def _extract_shape_detailed(self, shape, index: int) -> Dict[str, Any]:
        """提取形状的完整上下文（detailed 模式，与 action_executor.get_current_context 对齐）"""
        info: Dict[str, Any] = {
            "index": index,
            "handle_id": None,
            "type": None,
            "type_name": None,
            "bounds": {},
            "text": None,
            "font": None,
            "fill_color": None,
            "line_color": None,
            "line_weight": None,
            "rotation": 0,
            "z_order": None,
        }

        try:
            info["handle_id"] = shape.Name
        except Exception:
            pass

        try:
            type_id = shape.Type
            info["type"] = type_id
            info["type_name"] = SHAPE_TYPE_NAMES.get(type_id, f"type_{type_id}")
        except Exception:
            pass

        try:
            info["bounds"] = {
                "x": round(shape.Left, 2),
                "y": round(shape.Top, 2),
                "w": round(shape.Width, 2),
                "h": round(shape.Height, 2),
            }
        except Exception:
            pass

        try:
            info["rotation"] = round(shape.Rotation, 2)
        except Exception:
            pass

        try:
            info["z_order"] = shape.ZOrderPosition
        except Exception:
            pass

        # Text + Font
        try:
            if shape.HasTextFrame and shape.TextFrame.HasText:
                info["text"] = shape.TextFrame.TextRange.Text.strip()
                try:
                    first_para = shape.TextFrame.TextRange.Paragraphs(1)
                    font = first_para.Font
                    info["font"] = {
                        "name": font.Name if font.Name else None,
                        "size": font.Size if font.Size > 0 else None,
                        "bold": bool(font.Bold) if font.Bold != -2 else None,
                        "italic": bool(font.Italic) if font.Italic != -2 else None,
                        "color": None,
                    }
                    try:
                        info["font"]["color"] = color_int_to_hex(font.Color.RGB)
                    except Exception:
                        pass
                except Exception:
                    pass
        except Exception:
            pass

        # Fill color
        try:
            fill = shape.Fill
            if fill.Type == 1:  # msoFillSolid
                info["fill_color"] = color_int_to_hex(fill.ForeColor.RGB)
        except Exception:
            pass

        # Line
        try:
            line = shape.Line
            if line.Visible:
                try:
                    info["line_color"] = color_int_to_hex(line.ForeColor.RGB)
                except Exception:
                    pass
                try:
                    info["line_weight"] = round(line.Weight, 2)
                except Exception:
                    pass
        except Exception:
            pass

        # Table / Chart
        try:
            if shape.HasTable:
                t = shape.Table
                info["table"] = {
                    "rows": t.Rows.Count,
                    "columns": t.Columns.Count,
                    "markdown": self._table_to_markdown(t),
                }
        except Exception:
            pass
        try:
            if shape.HasChart:
                info["has_chart"] = True
        except Exception:
            pass

        return info

    def _table_to_markdown(self, table, max_rows: int = 20) -> str:
        """
        将 COM Table 对象转为 markdown 表格字符串。

        Args:
            table: COM Table object
            max_rows: 最大行数（防止超大表格爆 token）
        """
        try:
            num_rows = min(table.Rows.Count, max_rows)
            num_cols = table.Columns.Count

            rows: List[List[str]] = []
            for r in range(1, num_rows + 1):
                row: List[str] = []
                for c in range(1, num_cols + 1):
                    try:
                        cell_text = table.Cell(r, c).Shape.TextFrame.TextRange.Text.strip()
                        cell_text = cell_text.replace("|", "\\|").replace("\n", " ")
                        row.append(cell_text[:80])
                    except Exception:
                        row.append("")
                rows.append(row)

            if not rows:
                return ""

            lines: List[str] = []
            lines.append("| " + " | ".join(rows[0]) + " |")
            lines.append("| " + " | ".join("---" for _ in rows[0]) + " |")
            for row in rows[1:]:
                lines.append("| " + " | ".join(row) + " |")

            if table.Rows.Count > max_rows:
                lines.append(f"| ... ({table.Rows.Count - max_rows} more rows) |")

            return "\n".join(lines)
        except Exception as e:
            logger.warning(f"[SnapshotExtractor] table_to_markdown failed: {e}")
            return ""

    def _collect_slide_texts(self, slide) -> List[str]:
        """收集幻灯片上所有文本框的文字内容（用于 all_slides_summary）"""
        texts: List[str] = []
        try:
            for i in range(1, slide.Shapes.Count + 1):
                shape = slide.Shapes(i)
                try:
                    if shape.HasTable:
                        md = self._table_to_markdown(shape.Table)
                        if md:
                            texts.append(md)
                        continue
                except Exception:
                    pass
                try:
                    if shape.HasTextFrame and shape.TextFrame.HasText:
                        text = shape.TextFrame.TextRange.Text.strip()
                        if text:
                            texts.append(text)
                except Exception:
                    pass
        except Exception as e:
            logger.warning(f"[SnapshotExtractor] _collect_slide_texts failed: {e}")
        return texts

    def _get_slide_title(self, slide) -> Optional[str]:
        """获取幻灯片标题"""
        try:
            if slide.Shapes.HasTitle:
                title_shape = slide.Shapes.Title
                if title_shape.HasTextFrame:
                    return title_shape.TextFrame.TextRange.Text.strip()
        except Exception:
            pass

        try:
            for i in range(1, slide.Shapes.Count + 1):
                shape = slide.Shapes(i)
                if shape.HasTextFrame:
                    text = shape.TextFrame.TextRange.Text.strip()
                    if text:
                        return text[:100]
        except Exception:
            pass

        return None

    # ==================== Screenshot ====================

    def take_screenshot(self, app, pres) -> Optional[str]:
        """
        截取 PowerPoint 窗口截图

        使用 PIL.ImageGrab 截取窗口区域，DWM 去阴影，压缩到 ~300KB。
        """
        try:
            import win32gui
            import ctypes
            from ctypes import wintypes
            from PIL import ImageGrab
            import time
            from controllers.computer_use.win_executor.handlers.image_utils import (
                compress_screenshot_from_pil,
            )

            hwnd = None

            def find_ppt_window(hwnd_candidate, _):
                nonlocal hwnd
                try:
                    title = win32gui.GetWindowText(hwnd_candidate)
                    if "PowerPoint" in title and win32gui.IsWindowVisible(hwnd_candidate):
                        hwnd = hwnd_candidate
                        return False
                except Exception:
                    pass
                return True

            win32gui.EnumWindows(find_ppt_window, None)

            if not hwnd:
                try:
                    hwnd = int(app.HWND)
                except Exception:
                    pass

            if not hwnd:
                logger.warning("[SnapshotExtractor] Could not find PowerPoint window handle")
                return None

            try:
                win32gui.SetForegroundWindow(hwnd)
                time.sleep(0.3)
            except Exception:
                pass

            try:
                rect = wintypes.RECT()
                DWMWA_EXTENDED_FRAME_BOUNDS = 9
                ctypes.windll.dwmapi.DwmGetWindowAttribute(
                    hwnd,
                    DWMWA_EXTENDED_FRAME_BOUNDS,
                    ctypes.byref(rect),
                    ctypes.sizeof(rect),
                )
                left, top, right, bottom = rect.left, rect.top, rect.right, rect.bottom
            except Exception:
                left, top, right, bottom = win32gui.GetWindowRect(hwnd)

            img = ImageGrab.grab(bbox=(left, top, right, bottom))
            original_size = f"{right - left}x{bottom - top}"

            compressed_bytes = compress_screenshot_from_pil(img)
            base64_str = base64.b64encode(compressed_bytes).decode("utf-8")

            logger.info(
                f"[SnapshotExtractor] Screenshot captured: {original_size}, "
                f"compressed to {len(compressed_bytes) / 1024:.1f}KB"
            )
            return base64_str

        except Exception as e:
            logger.warning(f"[SnapshotExtractor] Screenshot failed: {e}", exc_info=True)
            return None
