"""
PPT COM Constants and Type Mappings

集中管理所有 PowerPoint COM 自动化所需的常量和映射表。
"""

# ==================== Slide Layouts ====================

SLIDE_LAYOUTS = {
    "blank": 12,
    "title": 1,
    "title_and_content": 2,
    "section_header": 3,
    "two_content": 4,
    "comparison": 5,
    "title_only": 11,
    "content_with_caption": 7,
    "picture_with_caption": 8,
}

# ==================== AutoShape Types (msoAutoShapeType) ====================

SHAPE_TYPES = {
    "rectangle": 1,
    "rounded_rectangle": 5,
    "oval": 9,
    "diamond": 4,
    "triangle": 7,
    "right_triangle": 6,
    "parallelogram": 2,
    "trapezoid": 3,
    "pentagon": 56,
    "hexagon": 10,
    "octagon": 57,
    "cross": 11,
    "star_5": 12,
    "star_4": 91,
    "right_arrow": 33,
    "left_arrow": 34,
    "up_arrow": 35,
    "down_arrow": 36,
    "left_right_arrow": 37,
    "up_down_arrow": 38,
    "callout_rectangle": 105,
    "callout_rounded_rectangle": 106,
    "callout_oval": 107,
    "callout_cloud": 108,
    "heart": 21,
    "lightning_bolt": 22,
    "sun": 23,
    "moon": 24,
    "arc": 25,
    "line_callout_1": 109,
    "chevron": 52,
    "cube": 14,
    "can": 13,
    "donut": 18,
    "no_symbol": 19,
    "block_arc": 20,
    "smiley_face": 17,
}

# ==================== Chart Types (xlChartType) ====================

CHART_TYPES = {
    "column_clustered": 51,
    "column_stacked": 52,
    "column_100_stacked": 53,
    "bar_clustered": 57,
    "bar_stacked": 58,
    "bar_100_stacked": 59,
    "line": 4,
    "line_markers": 65,
    "line_stacked": 63,
    "pie": 5,
    "pie_exploded": 69,
    "pie_3d": -4102,
    "doughnut": -4120,
    "doughnut_exploded": 80,
    "area": 1,
    "area_stacked": 76,
    "xy_scatter": -4169,
    "xy_scatter_lines": 74,
    "xy_scatter_smooth": 72,
    "radar": -4151,
    "radar_filled": 82,
    "bubble": 15,
    "stock_hlc": 88,
    "treemap": 117,
    "sunburst": 120,
    "waterfall": 119,
    "funnel": 123,
    "combo": -4152,
}

# ==================== Placeholder Types ====================

PLACEHOLDER_TYPES = {
    1: "title",
    2: "body",
    3: "center_title",
    4: "subtitle",
    5: "vertical_title",
    6: "vertical_body",
    7: "object",
    8: "chart",
    9: "bitmap",
    10: "media_clip",
    11: "org_chart",
    12: "table",
    13: "slide_number",
    14: "header",
    15: "footer",
    16: "date",
}

# ==================== Text Alignment ====================

TEXT_ALIGN = {
    "left": 1,        # ppAlignLeft
    "center": 2,      # ppAlignCenter
    "right": 3,       # ppAlignRight
    "justify": 4,     # ppAlignJustify
    "distribute": 5,  # ppAlignDistribute
}

# ==================== Text Orientation ====================
MSO_TEXT_ORIENTATION_HORIZONTAL = 1

# ==================== Shape Type IDs (msoShapeType, for reading) ====================

SHAPE_TYPE_NAMES = {
    1: "auto_shape",
    2: "callout",
    3: "chart",
    4: "comment",
    5: "freeform",
    6: "group",
    7: "embedded_ole_object",
    8: "form_control",
    9: "line",
    10: "linked_ole_object",
    11: "linked_picture",
    12: "ole_control_object",
    13: "picture",
    14: "placeholder",
    15: "text_effect",
    16: "media",
    17: "textbox",
    18: "script_anchor",
    19: "table",
    20: "canvas",
    21: "diagram",
    22: "ink",
    23: "ink_comment",
    24: "smart_art",
    25: "slicer",
    26: "web_video",
    27: "content_app",
    28: "graphic",
    29: "linked_graphic",
    30: "3d_model",
    31: "linked_3d_model",
}

# ==================== Z-Order Commands (MsoZOrderCmd) ====================

Z_ORDER_COMMANDS = {
    "bring_to_front": 0,     # msoBringToFront
    "send_to_back": 1,       # msoSendToBack
    "bring_forward": 2,      # msoBringForward
    "send_backward": 3,      # msoSendBackward
}

# ==================== Line Dash Styles ====================

LINE_DASH_STYLES = {
    "solid": 1,         # msoLineSolid
    "dash": 4,          # msoLineDash
    "dot": 3,           # msoLineSquareDot
    "dash_dot": 5,      # msoLineDashDot
    "dash_dot_dot": 6,  # msoLineDashDotDot
    "long_dash": 7,     # msoLineLongDash
    "round_dot": 2,     # msoLineRoundDot
}

# ==================== Named Colors ====================

NAMED_COLORS = {
    "black": "#000000",
    "white": "#FFFFFF",
    "red": "#FF0000",
    "green": "#008000",
    "blue": "#0000FF",
    "yellow": "#FFFF00",
    "cyan": "#00FFFF",
    "magenta": "#FF00FF",
    "orange": "#FFA500",
    "purple": "#800080",
    "gray": "#808080",
    "grey": "#808080",
    "silver": "#C0C0C0",
    "navy": "#000080",
    "teal": "#008080",
    "maroon": "#800000",
    "olive": "#808000",
    "lime": "#00FF00",
    "aqua": "#00FFFF",
    "fuchsia": "#FF00FF",
    "pink": "#FFC0CB",
    "brown": "#A52A2A",
    "coral": "#FF7F50",
    "gold": "#FFD700",
    "indigo": "#4B0082",
    "violet": "#EE82EE",
    "tomato": "#FF6347",
    "salmon": "#FA8072",
    "khaki": "#F0E68C",
    "crimson": "#DC143C",
    "transparent": None,
    "none": None,
}


# ==================== Utility Functions ====================

def parse_color(color_str: str) -> int | None:
    """
    Parse SVG/CSS color string to COM RGB integer.

    Supports: #hex, #short-hex, rgb(), named colors.
    Returns None for 'none'/'transparent'.
    """
    if not color_str:
        return None

    color_str = color_str.strip().lower()

    if color_str in ("none", "transparent", ""):
        return None

    if color_str in NAMED_COLORS:
        hex_val = NAMED_COLORS[color_str]
        if hex_val is None:
            return None
        color_str = hex_val

    if color_str.startswith("#"):
        hex_str = color_str[1:]
        if len(hex_str) == 3:
            hex_str = hex_str[0]*2 + hex_str[1]*2 + hex_str[2]*2
        if len(hex_str) == 6:
            r = int(hex_str[0:2], 16)
            g = int(hex_str[2:4], 16)
            b = int(hex_str[4:6], 16)
            return r + g * 256 + b * 65536
        if len(hex_str) == 8:
            r = int(hex_str[0:2], 16)
            g = int(hex_str[2:4], 16)
            b = int(hex_str[4:6], 16)
            return r + g * 256 + b * 65536

    if color_str.startswith("rgb"):
        import re
        m = re.match(r'rgba?\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)', color_str)
        if m:
            r, g, b = int(m.group(1)), int(m.group(2)), int(m.group(3))
            return r + g * 256 + b * 65536

    return None


def color_int_to_hex(color_int: int) -> str:
    """Convert COM RGB integer to hex string (#RRGGBB)."""
    r = color_int & 0xFF
    g = (color_int >> 8) & 0xFF
    b = (color_int >> 16) & 0xFF
    return f"#{r:02X}{g:02X}{b:02X}"


def resolve_slide(pres, slide_ref) -> object:
    """
    Resolve a slide reference to a COM Slide object.

    slide_ref can be:
    - int: 1-based slide index
    - "current": the currently active slide
    - "last": the last slide
    """
    if isinstance(slide_ref, int):
        if slide_ref < 1 or slide_ref > pres.Slides.Count:
            raise ValueError(f"Slide index {slide_ref} out of range (1-{pres.Slides.Count})")
        return pres.Slides(slide_ref)

    if slide_ref == "last":
        if pres.Slides.Count == 0:
            raise ValueError("No slides in presentation")
        return pres.Slides(pres.Slides.Count)

    raise ValueError(f"Invalid slide reference: {slide_ref}")


def resolve_slide_with_app(app, pres, slide_ref):
    """Like resolve_slide but also handles 'current' via app.ActiveWindow."""
    if slide_ref == "current" or slide_ref is None:
        try:
            return app.ActiveWindow.View.Slide
        except Exception:
            if pres.Slides.Count > 0:
                return pres.Slides(1)
            raise ValueError("No slides in presentation and no active slide")
    return resolve_slide(pres, slide_ref)


def find_shape_by_handle(slide, handle_id: str):
    """Find a shape on a slide by its Name property (handle_id)."""
    for i in range(1, slide.Shapes.Count + 1):
        shape = slide.Shapes(i)
        try:
            if shape.Name == handle_id:
                return shape
        except Exception:
            continue
    return None


def find_shape_by_index(slide, index: int):
    """Find a shape on a slide by its 1-based index."""
    if 1 <= index <= slide.Shapes.Count:
        return slide.Shapes(index)
    return None
