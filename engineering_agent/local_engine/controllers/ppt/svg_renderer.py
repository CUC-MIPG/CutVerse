"""
SVG to PowerPoint Renderer (V2)

解析 LLM 输出的 SVG 字符串，将其中的元素逐一映射为 PowerPoint 原生形状。

坐标系约定:
- SVG 的 viewBox 应匹配 PPT 幻灯片尺寸（单位: 磅/points）
- 标准 16:9 幻灯片: viewBox="0 0 960 540"
- 如果 viewBox 与实际幻灯片尺寸不同，会自动缩放

支持的 SVG 元素:
- <rect>            → AddShape(Rectangle / RoundedRectangle)
- <ellipse>/<circle> → AddShape(Oval)
- <text> / <tspan>   → AddTextbox
- <line>             → AddLine
- <path>             → BuildFreeform (直线 / 贝塞尔曲线 / 弧)
- <image>            → AddPicture
- <g>                → 递归处理子元素（继承样式 + transform 坐标偏移）
- <use href="#id">   → 内联 defs 模板

CSS / 样式:
- 解析 <defs><style> 中的 CSS class 定义
- 样式优先级: inline style > CSS class > XML 属性 > 继承
- stroke-dasharray → PPT 虚线
- marker-end       → PPT 箭头

特殊 data- 属性:
- data-handle-id   → Shape.Name
- data-placeholder → 仅记录位置，不创建形状
"""

import logging
import math
import re
import xml.etree.ElementTree as ET
from typing import Any, Dict, List, Optional, Tuple

from .constants import (
    MSO_TEXT_ORIENTATION_HORIZONTAL,
    SHAPE_TYPES,
    TEXT_ALIGN,
    parse_color,
)

logger = logging.getLogger(__name__)

SVG_NS = "http://www.w3.org/2000/svg"
XLINK_NS = "http://www.w3.org/1999/xlink"

# PowerPoint FreeForm constants
MSO_EDITING_AUTO = 0
MSO_EDITING_CORNER = 1
MSO_EDITING_SMOOTH = 2
MSO_SEGMENT_LINE = 0
MSO_SEGMENT_CURVE = 1

# PPT Line dash style
MSO_LINE_SOLID = 1
MSO_LINE_ROUND_DOT = 3
MSO_LINE_DASH = 4

# PPT Arrowhead
MSO_ARROWHEAD_NONE = 1
MSO_ARROWHEAD_OPEN = 3


class SVGRenderer:
    """SVG → PowerPoint shapes renderer with CSS / transform / path support."""

    def render(
        self,
        slide,
        svg_string: str,
        slide_width: float,
        slide_height: float,
    ) -> Dict[str, Any]:
        handles: Dict[str, str] = {}
        placeholders: List[Dict] = []
        shapes_created = 0

        try:
            root = ET.fromstring(svg_string)
        except ET.ParseError as e:
            return {
                "success": False, "handles": {}, "placeholders": [],
                "shapes_created": 0, "error": f"SVG parse error: {e}",
            }

        css_classes, defs_map = self._parse_defs(root)
        scale_x, scale_y, offset_x, offset_y = self._parse_viewbox(
            root, slide_width, slide_height
        )

        ctx = _RenderContext(
            slide=slide,
            scale_x=scale_x, scale_y=scale_y,
            offset_x=offset_x, offset_y=offset_y,
            slide_width=slide_width, slide_height=slide_height,
            handles=handles, placeholders=placeholders,
            inherited_style={},
            css_classes=css_classes,
            defs_map=defs_map,
        )

        for child in root:
            if _strip_ns(child.tag) == "defs":
                continue
            shapes_created += self._render_element(child, ctx)

        return {
            "success": True, "handles": handles, "placeholders": placeholders,
            "shapes_created": shapes_created, "error": None,
        }

    # ==================== Defs / CSS ====================

    def _parse_defs(
        self, root: ET.Element
    ) -> Tuple[Dict[str, Dict[str, str]], Dict[str, ET.Element]]:
        css_classes: Dict[str, Dict[str, str]] = {}
        defs_map: Dict[str, ET.Element] = {}

        for elem in root:
            if _strip_ns(elem.tag) != "defs":
                continue
            for child in elem:
                child_tag = _strip_ns(child.tag)
                if child_tag == "style":
                    css_classes.update(_parse_css(child.text or ""))
                elem_id = child.get("id")
                if elem_id:
                    defs_map[elem_id] = child

        return css_classes, defs_map

    # ==================== ViewBox ====================

    def _parse_viewbox(
        self, root: ET.Element, slide_w: float, slide_h: float
    ) -> Tuple[float, float, float, float]:
        vb = root.get("viewBox")
        if vb:
            parts = vb.replace(",", " ").split()
            if len(parts) == 4:
                vb_x, vb_y, vb_w, vb_h = (float(p) for p in parts)
                sx = slide_w / vb_w if vb_w else 1.0
                sy = slide_h / vb_h if vb_h else 1.0
                return sx, sy, -vb_x * sx, -vb_y * sy

        svg_w = _float(root.get("width"), slide_w)
        svg_h = _float(root.get("height"), slide_h)
        sx = slide_w / svg_w if svg_w else 1.0
        sy = slide_h / svg_h if svg_h else 1.0
        return sx, sy, 0.0, 0.0

    # ==================== Element Dispatch ====================

    def _render_element(self, elem: ET.Element, ctx: "_RenderContext") -> int:
        tag = _strip_ns(elem.tag)

        if elem.get("data-placeholder"):
            self._record_placeholder(elem, ctx)
            return 0

        handler = {
            "rect": self._render_rect,
            "ellipse": self._render_ellipse,
            "circle": self._render_circle,
            "text": self._render_text,
            "line": self._render_line,
            "path": self._render_path,
            "image": self._render_image,
            "g": self._render_group,
            "use": self._render_use,
        }.get(tag)

        if handler:
            try:
                return handler(elem, ctx)
            except Exception as e:
                logger.warning(f"[SVGRenderer] Failed to render <{tag}>: {e}")
                return 0
        return 0

    # ==================== Shape Renderers ====================

    def _render_rect(self, elem: ET.Element, ctx: "_RenderContext") -> int:
        style = ctx.resolve_style(elem)
        x = ctx.tx(_float(elem.get("x", "0")))
        y = ctx.ty(_float(elem.get("y", "0")))
        w = ctx.sx(_float(elem.get("width", "0")))
        h = ctx.sy(_float(elem.get("height", "0")))
        if w <= 0 or h <= 0:
            return 0

        rx = _float(elem.get("rx", "0"))
        is_rounded = rx > 0 or _float(elem.get("ry", "0")) > 0
        shape_type = SHAPE_TYPES["rounded_rectangle"] if is_rounded else SHAPE_TYPES["rectangle"]
        shape = ctx.slide.Shapes.AddShape(shape_type, x, y, w, h)

        if is_rounded and rx > 0:
            try:
                # PPT adjustments range 0..1, rx relative to half the shorter side
                adj = min(rx / (min(_float(elem.get("width", "1")), _float(elem.get("height", "1"))) / 2), 0.5)
                shape.Adjustments[1] = adj
            except Exception:
                pass

        self._apply_style(shape, style, elem)
        self._set_handle(shape, elem, ctx)
        return 1

    def _render_ellipse(self, elem: ET.Element, ctx: "_RenderContext") -> int:
        style = ctx.resolve_style(elem)
        cx = ctx.tx(_float(elem.get("cx", "0")))
        cy = ctx.ty(_float(elem.get("cy", "0")))
        rx = ctx.sx(_float(elem.get("rx", "0")))
        ry = ctx.sy(_float(elem.get("ry", "0")))
        if rx <= 0 or ry <= 0:
            return 0
        shape = ctx.slide.Shapes.AddShape(SHAPE_TYPES["oval"], cx - rx, cy - ry, rx * 2, ry * 2)
        self._apply_style(shape, style, elem)
        self._set_handle(shape, elem, ctx)
        return 1

    def _render_circle(self, elem: ET.Element, ctx: "_RenderContext") -> int:
        style = ctx.resolve_style(elem)
        cx = ctx.tx(_float(elem.get("cx", "0")))
        cy = ctx.ty(_float(elem.get("cy", "0")))
        r_x = ctx.sx(_float(elem.get("r", "0")))
        r_y = ctx.sy(_float(elem.get("r", "0")))
        if r_x <= 0:
            return 0
        shape = ctx.slide.Shapes.AddShape(SHAPE_TYPES["oval"], cx - r_x, cy - r_y, r_x * 2, r_y * 2)
        self._apply_style(shape, style, elem)
        self._set_handle(shape, elem, ctx)
        return 1

    def _render_line(self, elem: ET.Element, ctx: "_RenderContext") -> int:
        style = ctx.resolve_style(elem)
        x1 = ctx.tx(_float(elem.get("x1", "0")))
        y1 = ctx.ty(_float(elem.get("y1", "0")))
        x2 = ctx.tx(_float(elem.get("x2", "0")))
        y2 = ctx.ty(_float(elem.get("y2", "0")))
        shape = ctx.slide.Shapes.AddLine(x1, y1, x2, y2)
        self._apply_line_style(shape, style, elem)
        self._set_handle(shape, elem, ctx)
        return 1

    def _render_text(self, elem: ET.Element, ctx: "_RenderContext") -> int:
        style = ctx.resolve_style(elem)
        x = ctx.tx(_float(elem.get("x", "0")))
        y = ctx.ty(_float(elem.get("y", "0")))

        raw_size = _float(style.get("font-size", elem.get("font-size", "18")))
        font_size = raw_size * ctx._scale_y

        spans = self._collect_text_spans(elem, style, ctx)
        if not spans:
            return 0

        anchor = style.get("text-anchor", elem.get("text-anchor", "start"))
        dominant_baseline = style.get("dominant-baseline", elem.get("dominant-baseline", ""))
        alignment_baseline = style.get("alignment-baseline", elem.get("alignment-baseline", ""))

        max_chars = max(len(s["text"]) for s in spans) if spans else 1
        estimated_w = max(max_chars * font_size * 0.65, 50)
        line_height = font_size * 1.3
        num_lines = len(spans)
        estimated_h = num_lines * line_height

        # SVG <text y="..."> is baseline position; convert to top-left of textbox
        baseline = dominant_baseline or alignment_baseline
        if baseline in ("central", "middle"):
            text_y = y - estimated_h / 2
        elif baseline in ("hanging", "text-before-edge"):
            text_y = y
        else:
            text_y = y - font_size * 0.85

        text_x = x
        if anchor == "middle":
            text_x = x - estimated_w / 2
        elif anchor == "end":
            text_x = x - estimated_w

        text_x = max(0, text_x)
        text_y = max(0, text_y)

        box_w = _float(elem.get("data-width"), estimated_w)
        box_h = _float(elem.get("data-height"), estimated_h)

        shape = ctx.slide.Shapes.AddTextbox(
            MSO_TEXT_ORIENTATION_HORIZONTAL, text_x, text_y, box_w, box_h
        )
        try:
            shape.Fill.Visible = 0
            shape.Fill.Transparency = 1.0
        except Exception:
            pass

        tf = shape.TextFrame
        tf.WordWrap = True
        tf.AutoSize = 1  # ppAutoSizeShapeToFitText
        try:
            tf.MarginLeft = 0
            tf.MarginRight = 0
            tf.MarginTop = 0
            tf.MarginBottom = 0
        except Exception:
            pass

        ppt_align = TEXT_ALIGN.get(
            {"start": "left", "middle": "center", "end": "right"}.get(anchor, "left"), 1
        )

        for i, span in enumerate(spans):
            if i == 0:
                para = tf.TextRange
            else:
                tf.TextRange.InsertAfter("\r")
                para = tf.TextRange.Paragraphs(i + 1)

            para.Text = span["text"]
            para.ParagraphFormat.Alignment = ppt_align
            para.ParagraphFormat.SpaceBefore = 0
            para.ParagraphFormat.SpaceAfter = 0

            font = para.Font
            if span.get("font_name"):
                font.Name = span["font_name"]
            font.Size = span.get("font_size") or font_size
            if span.get("bold"):
                font.Bold = True
            if span.get("italic"):
                font.Italic = True
            color = parse_color(span.get("fill") or span.get("color"))
            if color is not None:
                font.Color.RGB = color

        try:
            shape.Fill.Visible = 0
            shape.Fill.Transparency = 1.0
        except Exception:
            pass
        shape.Line.Visible = False
        self._set_handle(shape, elem, ctx)
        return 1

    def _render_image(self, elem: ET.Element, ctx: "_RenderContext") -> int:
        href = elem.get(f"{{{XLINK_NS}}}href") or elem.get("href") or ""
        if not href or href.startswith("data:"):
            return 0
        x = ctx.tx(_float(elem.get("x", "0")))
        y = ctx.ty(_float(elem.get("y", "0")))
        w = ctx.sx(_float(elem.get("width", "100")))
        h = ctx.sy(_float(elem.get("height", "100")))
        try:
            shape = ctx.slide.Shapes.AddPicture(
                href, LinkToFile=False, SaveWithDocument=True,
                Left=x, Top=y, Width=w, Height=h,
            )
            self._set_handle(shape, elem, ctx)
            return 1
        except Exception as e:
            logger.warning(f"[SVGRenderer] Failed to insert image {href}: {e}")
            return 0

    def _render_group(self, elem: ET.Element, ctx: "_RenderContext") -> int:
        transform = elem.get("transform", "")
        dx, dy, sx, sy = _parse_transform(transform)
        group_style = ctx.resolve_style(elem)
        child_ctx = ctx.with_transform(dx, dy, sx, sy, group_style)

        count = 0
        for child in elem:
            count += self._render_element(child, child_ctx)
        return count

    def _render_path(self, elem: ET.Element, ctx: "_RenderContext") -> int:
        style = ctx.resolve_style(elem)
        d = elem.get("d", "").strip()
        if not d:
            return 0

        commands = _parse_path_d(d)
        if not commands:
            return 0

        # Simple 2-point line: M + L
        cmd_types = [c[0] for c in commands]
        if cmd_types == ["M", "L"]:
            _, mx, my = commands[0]
            _, lx, ly = commands[1]
            shape = ctx.slide.Shapes.AddLine(
                ctx.tx(mx), ctx.ty(my), ctx.tx(lx), ctx.ty(ly)
            )
            self._apply_line_style(shape, style, elem)
            self._set_handle(shape, elem, ctx)
            return 1

        # Complex path → BuildFreeform
        builder = None
        for cmd in commands:
            t = cmd[0]
            if t == "M":
                px, py = ctx.tx(cmd[1]), ctx.ty(cmd[2])
                if builder is not None:
                    try:
                        shape = builder.ConvertToShape()
                        self._apply_style(shape, style, elem)
                    except Exception:
                        pass
                builder = ctx.slide.Shapes.BuildFreeform(MSO_EDITING_CORNER, px, py)
            elif builder is None:
                continue
            elif t == "L":
                builder.AddNodes(MSO_SEGMENT_LINE, MSO_EDITING_AUTO, ctx.tx(cmd[1]), ctx.ty(cmd[2]))
            elif t == "C":
                builder.AddNodes(
                    MSO_SEGMENT_CURVE, MSO_EDITING_SMOOTH,
                    ctx.tx(cmd[1]), ctx.ty(cmd[2]),
                    ctx.tx(cmd[3]), ctx.ty(cmd[4]),
                    ctx.tx(cmd[5]), ctx.ty(cmd[6]),
                )
            elif t == "Z":
                pass  # closed on ConvertToShape

        if builder is None:
            return 0

        shape = builder.ConvertToShape()
        self._apply_style(shape, style, elem)
        self._set_handle(shape, elem, ctx)
        return 1

    def _render_use(self, elem: ET.Element, ctx: "_RenderContext") -> int:
        href = elem.get("href") or elem.get(f"{{{XLINK_NS}}}href") or ""
        ref_id = href.lstrip("#")
        if not ref_id or ref_id not in ctx.defs_map:
            return 0

        ref_elem = ctx.defs_map[ref_id]
        use_x = _float(elem.get("x", "0"))
        use_y = _float(elem.get("y", "0"))

        transform = elem.get("transform", "")
        dx, dy, sx, sy = _parse_transform(transform)

        # SVG spec: <use x y> is translate(x,y) applied after the element's transform
        # Combined: transform_matrix * translate(use_x, use_y)
        # So total offset = dx + sx*use_x, dy + sy*use_y
        total_dx = dx + sx * use_x
        total_dy = dy + sy * use_y

        use_style = ctx.resolve_style(elem)
        child_ctx = ctx.with_transform(total_dx, total_dy, sx, sy, use_style)

        ref_tag = _strip_ns(ref_elem.tag)
        if ref_tag == "g":
            # Parse the group's own transform too
            ref_transform = ref_elem.get("transform", "")
            rdx, rdy, rsx, rsy = _parse_transform(ref_transform)
            ref_style = child_ctx.resolve_style(ref_elem)
            inner_ctx = child_ctx.with_transform(rdx, rdy, rsx, rsy, ref_style)
            count = 0
            for child in ref_elem:
                count += self._render_element(child, inner_ctx)
            return count
        else:
            return self._render_element(ref_elem, child_ctx)

    # ==================== Style Application ====================

    def _apply_style(self, shape, style: Dict, elem: ET.Element) -> None:
        fill_str = style.get("fill", elem.get("fill"))
        stroke_str = style.get("stroke", elem.get("stroke"))
        stroke_width = style.get("stroke-width", elem.get("stroke-width"))
        fill_opacity = style.get("fill-opacity", elem.get("fill-opacity"))
        opacity = style.get("opacity", elem.get("opacity"))
        dasharray = style.get("stroke-dasharray", elem.get("stroke-dasharray"))

        # Fill
        if fill_str and fill_str.lower() in ("none", "transparent"):
            try:
                shape.Fill.Visible = 0
                shape.Fill.Transparency = 1.0
            except Exception:
                pass
        elif fill_str:
            color = parse_color(fill_str)
            if color is not None:
                shape.Fill.Solid()
                shape.Fill.ForeColor.RGB = color

        if fill_opacity:
            try:
                shape.Fill.Transparency = 1.0 - float(fill_opacity)
            except Exception:
                pass

        # Stroke
        if stroke_str and stroke_str.lower() in ("none", "transparent"):
            shape.Line.Visible = False
        elif stroke_str:
            color = parse_color(stroke_str)
            if color is not None:
                shape.Line.Visible = True
                shape.Line.ForeColor.RGB = color
        else:
            shape.Line.Visible = False

        if stroke_width:
            try:
                shape.Line.Weight = _float(stroke_width)
            except Exception:
                pass

        if dasharray and dasharray.lower() != "none":
            try:
                shape.Line.Visible = True
                shape.Line.DashStyle = MSO_LINE_DASH
            except Exception:
                pass

        if opacity:
            try:
                shape.Fill.Transparency = 1.0 - float(opacity)
            except Exception:
                pass

        # Arrowhead (marker-end)
        marker_end = style.get("marker-end", elem.get("marker-end"))
        if marker_end and "arrow" in marker_end.lower():
            try:
                shape.Line.EndArrowheadStyle = MSO_ARROWHEAD_OPEN
            except Exception:
                pass

    def _apply_line_style(self, shape, style: Dict, elem: ET.Element) -> None:
        stroke = style.get("stroke", elem.get("stroke", "#000000"))
        stroke_width = style.get("stroke-width", elem.get("stroke-width", "1"))
        dasharray = style.get("stroke-dasharray", elem.get("stroke-dasharray"))
        marker_end = style.get("marker-end", elem.get("marker-end"))

        color = parse_color(stroke)
        if color is not None:
            shape.Line.ForeColor.RGB = color
        try:
            shape.Line.Weight = _float(stroke_width)
        except Exception:
            pass

        if dasharray and dasharray.lower() != "none":
            try:
                shape.Line.DashStyle = MSO_LINE_DASH
            except Exception:
                pass

        if marker_end and "arrow" in marker_end.lower():
            try:
                shape.Line.EndArrowheadStyle = MSO_ARROWHEAD_OPEN
            except Exception:
                pass

    # ==================== Helpers ====================

    def _set_handle(self, shape, elem: ET.Element, ctx: "_RenderContext") -> None:
        handle_id = elem.get("data-handle-id")
        if handle_id:
            try:
                shape.Name = handle_id
                ctx.handles[handle_id] = handle_id
            except Exception as e:
                logger.warning(f"[SVGRenderer] Failed to set handle '{handle_id}': {e}")

    def _record_placeholder(self, elem: ET.Element, ctx: "_RenderContext") -> None:
        tag = _strip_ns(elem.tag)
        x = ctx.tx(_float(elem.get("x", elem.get("cx", "0"))))
        y = ctx.ty(_float(elem.get("y", elem.get("cy", "0"))))
        w = ctx.sx(_float(elem.get("width", str(_float(elem.get("rx", "50")) * 2))))
        h = ctx.sy(_float(elem.get("height", str(_float(elem.get("ry", "50")) * 2))))
        ctx.placeholders.append({
            "id": elem.get("data-placeholder"),
            "type": elem.get("data-type", tag),
            "bounds": {"x": round(x, 2), "y": round(y, 2), "w": round(w, 2), "h": round(h, 2)},
        })

    def _collect_text_spans(
        self, elem: ET.Element, parent_style: Dict, ctx: "_RenderContext"
    ) -> List[Dict]:
        spans = []
        if elem.text and elem.text.strip():
            spans.append(self._make_span(elem.text.strip(), elem, parent_style, ctx))
        for child in elem:
            tag = _strip_ns(child.tag)
            if tag == "tspan":
                text = (child.text or "").strip()
                if text:
                    child_style = _merge_style(parent_style, ctx.resolve_style(child))
                    spans.append(self._make_span(text, child, child_style, ctx))
            if child.tail and child.tail.strip():
                spans.append(self._make_span(child.tail.strip(), elem, parent_style, ctx))
        return spans

    def _make_span(
        self, text: str, elem: ET.Element, style: Dict, ctx: "_RenderContext"
    ) -> Dict[str, Any]:
        font_size_raw = style.get("font-size", elem.get("font-size"))
        font_weight = style.get("font-weight", elem.get("font-weight", "normal"))
        font_style_val = style.get("font-style", elem.get("font-style", "normal"))
        font_family = style.get("font-family", elem.get("font-family"))
        fill = style.get("fill", elem.get("fill"))

        scaled_size = _float(font_size_raw) * ctx._scale_y if font_size_raw else None

        return {
            "text": text,
            "font_name": font_family.split(",")[0].strip().strip("'\"") if font_family else None,
            "font_size": scaled_size,
            "bold": font_weight in ("bold", "700", "800", "900"),
            "italic": font_style_val == "italic",
            "fill": fill,
        }


# ==================== Render Context ====================

class _RenderContext:
    """Carries rendering state through recursive calls."""

    def __init__(
        self,
        slide,
        scale_x: float,
        scale_y: float,
        offset_x: float,
        offset_y: float,
        slide_width: float,
        slide_height: float,
        handles: Dict[str, str],
        placeholders: List[Dict],
        inherited_style: Dict,
        css_classes: Dict[str, Dict[str, str]],
        defs_map: Dict[str, ET.Element],
    ):
        self.slide = slide
        self._scale_x = scale_x
        self._scale_y = scale_y
        self._offset_x = offset_x
        self._offset_y = offset_y
        self.slide_width = slide_width
        self.slide_height = slide_height
        self.handles = handles
        self.placeholders = placeholders
        self.inherited_style = inherited_style
        self.css_classes = css_classes
        self.defs_map = defs_map

    def tx(self, svg_x: float) -> float:
        return svg_x * self._scale_x + self._offset_x

    def ty(self, svg_y: float) -> float:
        return svg_y * self._scale_y + self._offset_y

    def sx(self, svg_w: float) -> float:
        return svg_w * self._scale_x

    def sy(self, svg_h: float) -> float:
        return svg_h * self._scale_y

    def resolve_style(self, elem: ET.Element) -> Dict[str, str]:
        """Resolve: inherited → CSS classes → inline style (highest priority)."""
        result = dict(self.inherited_style)

        class_str = elem.get("class", "")
        if class_str:
            for cls_name in class_str.split():
                cls_props = self.css_classes.get(cls_name, {})
                result.update(cls_props)

        inline = _parse_inline_style(elem)
        result.update(inline)
        return result

    def with_transform(
        self, dx: float, dy: float, sx: float, sy: float, style: Dict
    ) -> "_RenderContext":
        """Child context with additional translation + scale.

        dx, dy are the combined translate in parent SVG coords (already
        accounts for scale composition via _parse_transform matrix math).
        """
        return _RenderContext(
            slide=self.slide,
            scale_x=self._scale_x * sx,
            scale_y=self._scale_y * sy,
            offset_x=self._offset_x + dx * self._scale_x,
            offset_y=self._offset_y + dy * self._scale_y,
            slide_width=self.slide_width,
            slide_height=self.slide_height,
            handles=self.handles,
            placeholders=self.placeholders,
            inherited_style=style,
            css_classes=self.css_classes,
            defs_map=self.defs_map,
        )


# ==================== Module-level Helpers ====================

def _strip_ns(tag: str) -> str:
    if "}" in tag:
        return tag.split("}", 1)[1]
    return tag


def _float(val: str | None, default: float = 0.0) -> float:
    if val is None:
        return default
    val = str(val).strip()
    for suffix in ("px", "pt", "em", "rem", "%"):
        val = val.replace(suffix, "")
    try:
        return float(val)
    except ValueError:
        return default


def _parse_inline_style(elem: ET.Element) -> Dict[str, str]:
    style_str = elem.get("style", "")
    if not style_str:
        return {}
    result = {}
    for pair in style_str.split(";"):
        pair = pair.strip()
        if ":" in pair:
            k, v = pair.split(":", 1)
            result[k.strip()] = v.strip()
    return result


def _merge_style(parent: Dict, child: Dict) -> Dict:
    merged = dict(parent)
    merged.update(child)
    return merged


def _parse_css(css_text: str) -> Dict[str, Dict[str, str]]:
    """Parse CSS from <style> into {class_name: {property: value}}."""
    result: Dict[str, Dict[str, str]] = {}
    css_text = re.sub(r'/\*.*?\*/', '', css_text, flags=re.DOTALL)

    for match in re.finditer(r'\.([a-zA-Z0-9_-]+)\s*\{([^}]*)\}', css_text):
        class_name = match.group(1)
        props: Dict[str, str] = {}
        for pair in match.group(2).split(";"):
            pair = pair.strip()
            if ":" in pair:
                k, v = pair.split(":", 1)
                props[k.strip()] = v.strip()
        result[class_name] = props
    return result


def _parse_transform(transform: str) -> Tuple[float, float, float, float]:
    """Parse SVG transform via 2D affine matrix composition.

    Returns (translate_x, translate_y, scale_x, scale_y) in the combined
    coordinate frame.  SVG transforms are composed left-to-right as matrix
    multiplications (leftmost applied last to points).
    """
    if not transform:
        return 0.0, 0.0, 1.0, 1.0

    # Affine: [a c e; b d f; 0 0 1]  → x'=ax+cy+e, y'=bx+dy+f
    a, b, c, d, e, f = 1.0, 0.0, 0.0, 1.0, 0.0, 0.0

    for m in re.finditer(r'(translate|scale|rotate|matrix)\s*\(([^)]+)\)', transform):
        func = m.group(1)
        nums = [float(x) for x in re.findall(r'[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?', m.group(2))]

        if func == "translate" and nums:
            tx = nums[0]
            ty = nums[1] if len(nums) > 1 else 0.0
            # M_new = M_old * Translate(tx, ty)
            e, f = a * tx + c * ty + e, b * tx + d * ty + f

        elif func == "scale" and nums:
            sx = nums[0]
            sy = nums[1] if len(nums) > 1 else sx
            # M_new = M_old * Scale(sx, sy)
            a, c = a * sx, c * sy
            b, d = b * sx, d * sy

    return e, f, a, d


def _parse_length(val: str | None, default: float = 0.0) -> float:
    return _float(val, default)


# ==================== SVG Path Parser ====================

def _parse_path_d(d: str) -> List[Tuple]:
    """Parse SVG path 'd' attribute into absolute commands.

    Returns list of tuples:
    - ("M", x, y)
    - ("L", x, y)
    - ("C", x1, y1, x2, y2, x, y)
    - ("Z",)
    """
    commands: List[Tuple] = []
    cx, cy = 0.0, 0.0  # current point
    sx, sy = 0.0, 0.0  # subpath start (for Z)
    last_cp: Optional[Tuple[float, float]] = None  # last control point for S

    tokens = re.findall(
        r'[MmLlHhVvCcSsQqAaZz]|[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?', d
    )

    i = 0
    cmd: Optional[str] = None

    def _nums(count: int) -> List[float]:
        nonlocal i
        vals = []
        for _ in range(count):
            if i < len(tokens):
                try:
                    vals.append(float(tokens[i]))
                    i += 1
                except ValueError:
                    break
            else:
                break
        return vals

    while i < len(tokens):
        token = tokens[i]

        if token.isalpha():
            cmd = token
            i += 1
            if cmd in ("Z", "z"):
                commands.append(("Z",))
                cx, cy = sx, sy
                last_cp = None
                continue
        elif cmd is None:
            i += 1
            continue

        if cmd == "M":
            ns = _nums(2)
            if len(ns) < 2: break
            cx, cy = ns[0], ns[1]
            sx, sy = cx, cy
            commands.append(("M", cx, cy))
            cmd = "L"
            last_cp = None
        elif cmd == "m":
            ns = _nums(2)
            if len(ns) < 2: break
            cx += ns[0]; cy += ns[1]
            sx, sy = cx, cy
            commands.append(("M", cx, cy))
            cmd = "l"
            last_cp = None
        elif cmd == "L":
            ns = _nums(2)
            if len(ns) < 2: break
            cx, cy = ns[0], ns[1]
            commands.append(("L", cx, cy))
            last_cp = None
        elif cmd == "l":
            ns = _nums(2)
            if len(ns) < 2: break
            cx += ns[0]; cy += ns[1]
            commands.append(("L", cx, cy))
            last_cp = None
        elif cmd == "H":
            ns = _nums(1)
            if not ns: break
            cx = ns[0]
            commands.append(("L", cx, cy))
            last_cp = None
        elif cmd == "h":
            ns = _nums(1)
            if not ns: break
            cx += ns[0]
            commands.append(("L", cx, cy))
            last_cp = None
        elif cmd == "V":
            ns = _nums(1)
            if not ns: break
            cy = ns[0]
            commands.append(("L", cx, cy))
            last_cp = None
        elif cmd == "v":
            ns = _nums(1)
            if not ns: break
            cy += ns[0]
            commands.append(("L", cx, cy))
            last_cp = None
        elif cmd == "C":
            ns = _nums(6)
            if len(ns) < 6: break
            commands.append(("C", ns[0], ns[1], ns[2], ns[3], ns[4], ns[5]))
            last_cp = (ns[2], ns[3])
            cx, cy = ns[4], ns[5]
        elif cmd == "c":
            ns = _nums(6)
            if len(ns) < 6: break
            x1, y1 = cx + ns[0], cy + ns[1]
            x2, y2 = cx + ns[2], cy + ns[3]
            ex, ey = cx + ns[4], cy + ns[5]
            commands.append(("C", x1, y1, x2, y2, ex, ey))
            last_cp = (x2, y2)
            cx, cy = ex, ey
        elif cmd == "S":
            ns = _nums(4)
            if len(ns) < 4: break
            if last_cp:
                rx = 2 * cx - last_cp[0]
                ry = 2 * cy - last_cp[1]
            else:
                rx, ry = cx, cy
            commands.append(("C", rx, ry, ns[0], ns[1], ns[2], ns[3]))
            last_cp = (ns[0], ns[1])
            cx, cy = ns[2], ns[3]
        elif cmd == "s":
            ns = _nums(4)
            if len(ns) < 4: break
            if last_cp:
                rx = 2 * cx - last_cp[0]
                ry = 2 * cy - last_cp[1]
            else:
                rx, ry = cx, cy
            x2, y2 = cx + ns[0], cy + ns[1]
            ex, ey = cx + ns[2], cy + ns[3]
            commands.append(("C", rx, ry, x2, y2, ex, ey))
            last_cp = (x2, y2)
            cx, cy = ex, ey
        elif cmd == "Q":
            ns = _nums(4)
            if len(ns) < 4: break
            qx, qy, ex, ey = ns
            c1x = cx + 2 / 3 * (qx - cx)
            c1y = cy + 2 / 3 * (qy - cy)
            c2x = ex + 2 / 3 * (qx - ex)
            c2y = ey + 2 / 3 * (qy - ey)
            commands.append(("C", c1x, c1y, c2x, c2y, ex, ey))
            last_cp = (qx, qy)
            cx, cy = ex, ey
        elif cmd == "q":
            ns = _nums(4)
            if len(ns) < 4: break
            qx, qy = cx + ns[0], cy + ns[1]
            ex, ey = cx + ns[2], cy + ns[3]
            c1x = cx + 2 / 3 * (qx - cx)
            c1y = cy + 2 / 3 * (qy - cy)
            c2x = ex + 2 / 3 * (qx - ex)
            c2y = ey + 2 / 3 * (qy - ey)
            commands.append(("C", c1x, c1y, c2x, c2y, ex, ey))
            last_cp = (qx, qy)
            cx, cy = ex, ey
        elif cmd in ("A", "a"):
            ns = _nums(7)
            if len(ns) < 7: break
            arc_rx, arc_ry = abs(ns[0]), abs(ns[1])
            phi = ns[2]
            fa, fs = int(ns[3]), int(ns[4])
            if cmd == "A":
                ex, ey = ns[5], ns[6]
            else:
                ex, ey = cx + ns[5], cy + ns[6]

            if arc_rx == 0 or arc_ry == 0:
                commands.append(("L", ex, ey))
            else:
                beziers = _arc_to_beziers(cx, cy, arc_rx, arc_ry, phi, fa, fs, ex, ey)
                commands.extend(beziers)

            cx, cy = ex, ey
            last_cp = None
        else:
            i += 1

    return commands


def _arc_to_beziers(
    x1: float, y1: float,
    rx: float, ry: float,
    phi_deg: float, fa: int, fs: int,
    x2: float, y2: float,
) -> List[Tuple]:
    """Convert SVG arc to cubic bezier curve(s).

    Implements the endpoint-to-center parameterization from the SVG spec,
    then splits the arc into ≤90° segments approximated by cubic beziers.
    """
    if (x1 == x2 and y1 == y2) or rx == 0 or ry == 0:
        return [("L", x2, y2)]

    phi = math.radians(phi_deg)
    cos_phi = math.cos(phi)
    sin_phi = math.sin(phi)

    # Step 1: (x1', y1')
    dx = (x1 - x2) / 2
    dy = (y1 - y2) / 2
    x1p = cos_phi * dx + sin_phi * dy
    y1p = -sin_phi * dx + cos_phi * dy

    # Adjust radii if too small
    x1p2, y1p2 = x1p * x1p, y1p * y1p
    rx2, ry2 = rx * rx, ry * ry
    lam = x1p2 / rx2 + y1p2 / ry2
    if lam > 1:
        s = math.sqrt(lam)
        rx *= s; ry *= s
        rx2 = rx * rx; ry2 = ry * ry

    # Step 2: (cx', cy')
    num = max(0, rx2 * ry2 - rx2 * y1p2 - ry2 * x1p2)
    den = rx2 * y1p2 + ry2 * x1p2
    sq = math.sqrt(num / den) if den > 0 else 0
    if fa == fs:
        sq = -sq
    cxp = sq * rx * y1p / ry
    cyp = -sq * ry * x1p / rx

    # Step 3: (cx, cy)
    cx_c = cos_phi * cxp - sin_phi * cyp + (x1 + x2) / 2
    cy_c = sin_phi * cxp + cos_phi * cyp + (y1 + y2) / 2

    # Step 4: angles
    def _angle(ux, uy, vx, vy):
        n = math.hypot(ux, uy) * math.hypot(vx, vy)
        if n == 0:
            return 0
        c = max(-1, min(1, (ux * vx + uy * vy) / n))
        a = math.acos(c)
        return -a if ux * vy - uy * vx < 0 else a

    theta1 = _angle(1, 0, (x1p - cxp) / rx, (y1p - cyp) / ry)
    dtheta = _angle(
        (x1p - cxp) / rx, (y1p - cyp) / ry,
        (-x1p - cxp) / rx, (-y1p - cyp) / ry,
    )
    if fs == 0 and dtheta > 0:
        dtheta -= 2 * math.pi
    elif fs == 1 and dtheta < 0:
        dtheta += 2 * math.pi

    # Split into segments ≤ 90°
    n_segs = max(1, int(math.ceil(abs(dtheta) / (math.pi / 2))))
    seg_angle = dtheta / n_segs
    alpha = 4.0 / 3.0 * math.tan(seg_angle / 4)

    beziers: List[Tuple] = []
    for i in range(n_segs):
        t1 = theta1 + i * seg_angle
        t2 = theta1 + (i + 1) * seg_angle
        cos1, sin1 = math.cos(t1), math.sin(t1)
        cos2, sin2 = math.cos(t2), math.sin(t2)

        c1x = rx * cos1 - alpha * rx * sin1
        c1y = ry * sin1 + alpha * ry * cos1
        c2x = rx * cos2 + alpha * rx * sin2
        c2y = ry * sin2 - alpha * ry * cos2
        epx = rx * cos2
        epy = ry * sin2

        def _to_global(px, py):
            return (
                cos_phi * px - sin_phi * py + cx_c,
                sin_phi * px + cos_phi * py + cy_c,
            )

        gc1 = _to_global(c1x, c1y)
        gc2 = _to_global(c2x, c2y)
        gep = _to_global(epx, epy)
        beziers.append(("C", gc1[0], gc1[1], gc2[0], gc2[1], gep[0], gep[1]))

    return beziers
