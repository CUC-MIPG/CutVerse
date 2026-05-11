"""
PPT Action Executor - 结构化 Action 解析与执行

统一调度入口，将大模型输出的 JSON actions 路由到对应的处理函数。

支持的 Action 类型:

[幻灯片管理]
  add_slide          - 添加幻灯片
  delete_slide       - 删除幻灯片
  duplicate_slide    - 复制幻灯片
  move_slide         - 移动幻灯片

[感知]
  get_current_context - 获取当前幻灯片完整上下文（占位符、元素、样式）

[SVG 渲染]
  render_svg_layout  - 将 SVG 字符串渲染为 PPT 形状

[原生复杂对象]
  insert_native_chart - 插入原生图表
  insert_native_table - 插入原生表格
  insert_media        - 插入图片/媒体

[状态编辑]
  update_element     - 按 handle_id 修改已有元素属性
  delete_element     - 按 handle_id 删除元素
  group_elements     - 将多个元素组合为一个 Group
  ungroup_elements   - 解散一个 Group
"""

import logging
from typing import Any, Dict, List, Optional

from .constants import (
    PLACEHOLDER_TYPES,
    SHAPE_TYPE_NAMES,
    SHAPE_TYPES,
    SLIDE_LAYOUTS,
    TEXT_ALIGN,
    Z_ORDER_COMMANDS,
    color_int_to_hex,
    find_shape_by_handle,
    parse_color,
    resolve_slide,
    resolve_slide_with_app,
)
from .macro_executor import MacroExecutor
from .svg_renderer import SVGRenderer

logger = logging.getLogger(__name__)


class PPTActionExecutor:
    """
    结构化 Action 执行器

    接收 actions 列表，按顺序执行，返回每个 action 的结果。
    """

    def __init__(self):
        self.svg_renderer = SVGRenderer()
        self.macro_executor = MacroExecutor()

    def execute_actions(
        self, app, pres, actions: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """
        批量执行 actions。

        Args:
            app: COM PowerPoint.Application object
            pres: COM Presentation object
            actions: action 列表

        Returns:
            {
                "success": bool,       # 全部成功为 True
                "results": [...],      # 每个 action 的结果
                "error": str|None,     # 第一个失败的错误信息
            }
        """
        results = []
        overall_success = True
        first_error = None

        for i, action in enumerate(actions):
            action_name = action.get("action")
            if not action_name:
                result = {"success": False, "error": "Missing 'action' field"}
            else:
                handler = self._get_handler(action_name)
                if handler is None:
                    result = {
                        "success": False,
                        "error": f"Unknown action: {action_name}",
                    }
                else:
                    try:
                        result = handler(app, pres, action)
                    except Exception as e:
                        logger.error(
                            f"[ActionExecutor] Action '{action_name}' (#{i}) failed: {e}",
                            exc_info=True,
                        )
                        result = {"success": False, "error": str(e)}

            results.append({"action": action_name, "index": i, **result})

            if not result.get("success", False):
                overall_success = False
                if first_error is None:
                    first_error = f"Action #{i} ({action_name}): {result.get('error', 'unknown')}"
                # Don't break on error — continue executing remaining actions
                # (the LLM might have independent actions after a failed one)

        return {
            "success": overall_success,
            "results": results,
            "error": first_error,
        }

    def _get_handler(self, action_name: str):
        """Map action name to handler method."""
        return {
            "add_slide": self._handle_add_slide,
            "delete_slide": self._handle_delete_slide,
            "duplicate_slide": self._handle_duplicate_slide,
            "move_slide": self._handle_move_slide,
            "goto_slide": self._handle_goto_slide,
            "render_svg_layout": self._handle_render_svg_layout,
            "insert_native_chart": self._handle_insert_native_chart,
            "insert_native_table": self._handle_insert_native_table,
            "insert_media": self._handle_insert_media,
            "update_element": self._handle_update_element,
            "delete_element": self._handle_delete_element,
            "group_elements": self._handle_group_elements,
            "ungroup_elements": self._handle_ungroup_elements,
        }.get(action_name)

    # ==================== 幻灯片管理 ====================

    def _handle_add_slide(
        self, app, pres, params: Dict
    ) -> Dict[str, Any]:
        """
        添加幻灯片。

        Params:
            layout: str|int  - 版式名称（见 SLIDE_LAYOUTS）或 ppLayoutType 整数
            index: int       - 插入位置（可选，默认追加到末尾）
        """
        layout = params.get("layout", "blank")
        index = params.get("index")

        if isinstance(layout, str):
            layout_id = SLIDE_LAYOUTS.get(layout.lower())
            if layout_id is None:
                return {
                    "success": False,
                    "error": f"Unknown layout: {layout}. Available: {list(SLIDE_LAYOUTS.keys())}",
                }
        else:
            layout_id = int(layout)

        if index is None:
            index = pres.Slides.Count + 1

        slide = pres.Slides.Add(index, layout_id)

        try:
            app.ActiveWindow.View.GotoSlide(slide.SlideIndex)
        except Exception:
            pass

        logger.info(f"[ActionExecutor] Added slide at index {slide.SlideIndex}, layout={layout}")

        return {
            "success": True,
            "slide_index": slide.SlideIndex,
        }

    def _handle_goto_slide(
        self, app, pres, params: Dict
    ) -> Dict[str, Any]:
        """
        跳转到指定幻灯片。

        Params:
            slide: int|"first"|"last"|"next"|"prev" - 目标幻灯片
        """
        target = params.get("slide")
        if target is None:
            return {"success": False, "error": "Missing 'slide' parameter"}

        total = pres.Slides.Count
        if total == 0:
            return {"success": False, "error": "No slides in presentation"}

        current = app.ActiveWindow.View.Slide.SlideIndex

        if isinstance(target, str):
            target_map = {
                "first": 1,
                "last": total,
                "next": min(current + 1, total),
                "prev": max(current - 1, 1),
            }
            idx = target_map.get(target.lower())
            if idx is None:
                return {"success": False, "error": f"Invalid slide target: {target}. Use int, first, last, next, prev"}
        else:
            idx = int(target)

        if idx < 1 or idx > total:
            return {"success": False, "error": f"Slide index {idx} out of range (1-{total})"}

        app.ActiveWindow.View.GotoSlide(idx)
        logger.info(f"[ActionExecutor] Navigated to slide {idx}")

        return {"success": True, "slide_index": idx}

    def _handle_delete_slide(
        self, app, pres, params: Dict
    ) -> Dict[str, Any]:
        """
        删除幻灯片。

        Params:
            slide: int - 要删除的幻灯片索引（1-based）
        """
        slide_ref = params.get("slide")
        if slide_ref is None:
            return {"success": False, "error": "Missing 'slide' parameter"}

        slide = resolve_slide_with_app(app, pres, slide_ref)
        slide_idx = slide.SlideIndex
        slide.Delete()
        logger.info(f"[ActionExecutor] Deleted slide {slide_idx}")

        return {"success": True, "deleted_index": slide_idx}

    def _handle_duplicate_slide(
        self, app, pres, params: Dict
    ) -> Dict[str, Any]:
        """
        复制幻灯片。

        Params:
            slide: int - 要复制的幻灯片索引
        """
        slide_ref = params.get("slide")
        if slide_ref is None:
            return {"success": False, "error": "Missing 'slide' parameter"}

        slide = resolve_slide(pres, slide_ref)
        new_slide = slide.Duplicate()
        new_index = new_slide(1).SlideIndex  # Duplicate returns SlideRange
        logger.info(f"[ActionExecutor] Duplicated slide {slide_ref} → {new_index}")

        return {"success": True, "new_slide_index": new_index}

    def _handle_move_slide(
        self, app, pres, params: Dict
    ) -> Dict[str, Any]:
        """
        移动幻灯片。

        Params:
            slide: int    - 要移动的幻灯片索引
            to_index: int - 目标位置
        """
        slide_ref = params.get("slide")
        to_index = params.get("to_index")
        if slide_ref is None or to_index is None:
            return {"success": False, "error": "Missing 'slide' or 'to_index'"}

        slide = resolve_slide(pres, slide_ref)
        slide.MoveTo(to_index)
        logger.info(f"[ActionExecutor] Moved slide {slide_ref} → {to_index}")

        return {"success": True}

    # ==================== SVG 渲染 ====================

    def _handle_render_svg_layout(
        self, app, pres, params: Dict
    ) -> Dict[str, Any]:
        """
        将 SVG 渲染为 PPT 形状。

        Params:
            slide: int|"current" - 目标幻灯片
            svg: str             - SVG 字符串
            clear_slide: bool    - 是否先清空幻灯片（默认 False）
        """
        slide_ref = params.get("slide", "current")
        svg_string = params.get("svg")
        clear_slide = params.get("clear_slide", False)

        if not svg_string:
            return {"success": False, "error": "Missing 'svg' parameter"}

        slide = resolve_slide_with_app(app, pres, slide_ref)
        slide_width = pres.PageSetup.SlideWidth
        slide_height = pres.PageSetup.SlideHeight

        if clear_slide:
            # Delete all shapes on slide (reverse order to avoid index shift)
            for i in range(slide.Shapes.Count, 0, -1):
                try:
                    slide.Shapes(i).Delete()
                except Exception:
                    pass

        result = self.svg_renderer.render(slide, svg_string, slide_width, slide_height)
        return result

    # ==================== 原生复杂对象 ====================

    def _handle_insert_native_chart(
        self, app, pres, params: Dict
    ) -> Dict[str, Any]:
        """
        插入原生图表。

        Params:
            slide: int|"current"
            chart_type: str
            bounding_box: {"x","y","w","h"}
            data: [[...], [...]]  (二维数组)
            title: str (可选)
            style: int (可选)
            handle_id: str (可选)
        """
        slide_ref = params.get("slide", "current")
        slide = resolve_slide_with_app(app, pres, slide_ref)

        return self.macro_executor.insert_chart(
            slide=slide,
            chart_type=params.get("chart_type", "column_clustered"),
            bounds=params.get("bounding_box", {}),
            data_matrix=params.get("data", []),
            title=params.get("title"),
            style=params.get("style"),
            handle_id=params.get("handle_id"),
        )

    def _handle_insert_native_table(
        self, app, pres, params: Dict
    ) -> Dict[str, Any]:
        """
        插入原生表格。

        Params:
            slide: int|"current"
            bounding_box: {"x","y","w","h"}
            data: [[...], [...]]
            first_row_header: bool (默认 True)
            handle_id: str (可选)
        """
        slide_ref = params.get("slide", "current")
        slide = resolve_slide_with_app(app, pres, slide_ref)

        return self.macro_executor.insert_table(
            slide=slide,
            bounds=params.get("bounding_box", {}),
            data_matrix=params.get("data", []),
            first_row_header=params.get("first_row_header", True),
            handle_id=params.get("handle_id"),
        )

    def _handle_insert_media(
        self, app, pres, params: Dict
    ) -> Dict[str, Any]:
        """
        插入媒体文件（图片/视频）。

        Params:
            slide: int|"current"
            media_path: str     - 文件绝对路径
            bounding_box: {"x","y","w","h"}
            handle_id: str (可选)
        """
        slide_ref = params.get("slide", "current")
        slide = resolve_slide_with_app(app, pres, slide_ref)
        media_path = params.get("media_path")

        if not media_path:
            return {"success": False, "error": "Missing 'media_path' parameter"}

        return self.macro_executor.insert_media(
            slide=slide,
            media_path=media_path,
            bounds=params.get("bounding_box", {}),
            handle_id=params.get("handle_id"),
        )

    # ==================== 状态编辑 ====================

    def _handle_update_element(
        self, app, pres, params: Dict
    ) -> Dict[str, Any]:
        """
        按 handle_id 修改已有元素属性。

        Params:
            slide: int|"current"
            handle_id: str          - Shape.Name（由 render_svg_layout 或 insert_* 设置）
            properties: {           - 要修改的属性
                "x": float,
                "y": float,
                "width": float,
                "height": float,
                "fill_color": str,
                "line_color": str,
                "line_weight": float,
                "text": str,
                "font_name": str,
                "font_size": float,
                "font_bold": bool,
                "font_italic": bool,
                "font_color": str,
                "text_align": str,
                "rotation": float,
                "visible": bool,
                "z_order": str,     - "bring_to_front"|"send_to_back"|"bring_forward"|"send_backward"
            }
        """
        slide_ref = params.get("slide", "current")
        handle_id = params.get("handle_id")
        properties = params.get("properties", {})

        if not handle_id:
            return {"success": False, "error": "Missing 'handle_id'"}
        if not properties:
            return {"success": False, "error": "Missing 'properties'"}

        slide = resolve_slide_with_app(app, pres, slide_ref)
        shape = find_shape_by_handle(slide, handle_id)

        if shape is None:
            return {
                "success": False,
                "error": f"Shape not found: '{handle_id}' on slide {slide.SlideIndex}",
            }

        try:
            self._apply_properties(shape, properties)
            logger.info(
                f"[ActionExecutor] Updated element '{handle_id}': "
                f"{list(properties.keys())}"
            )
            return {"success": True, "handle_id": handle_id}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def _handle_delete_element(
        self, app, pres, params: Dict
    ) -> Dict[str, Any]:
        """
        按 handle_id 删除元素。

        Params:
            slide: int|"current"
            handle_id: str
        """
        slide_ref = params.get("slide", "current")
        handle_id = params.get("handle_id")

        if not handle_id:
            return {"success": False, "error": "Missing 'handle_id'"}

        slide = resolve_slide_with_app(app, pres, slide_ref)
        shape = find_shape_by_handle(slide, handle_id)

        if shape is None:
            return {
                "success": False,
                "error": f"Shape not found: '{handle_id}'",
            }

        shape.Delete()
        logger.info(f"[ActionExecutor] Deleted element '{handle_id}'")
        return {"success": True, "deleted": handle_id}

    def _handle_group_elements(
        self, app, pres, params: Dict
    ) -> Dict[str, Any]:
        """
        将多个元素组合为一个 Group。

        Params:
            slide: int|"current"
            handle_ids: list[str]   - 要组合的 Shape.Name 列表（至少 2 个）
            group_name: str         - 组合后的 Group 名称（可选）
        """
        slide_ref = params.get("slide", "current")
        handle_ids = params.get("handle_ids", [])
        group_name = params.get("group_name")

        if len(handle_ids) < 2:
            return {"success": False, "error": "Need at least 2 handle_ids to group"}

        slide = resolve_slide_with_app(app, pres, slide_ref)

        indices = []
        missing = []
        for hid in handle_ids:
            found = False
            for i in range(1, slide.Shapes.Count + 1):
                try:
                    if slide.Shapes(i).Name == hid:
                        indices.append(i)
                        found = True
                        break
                except Exception:
                    continue
            if not found:
                missing.append(hid)

        if missing:
            return {
                "success": False,
                "error": f"Shapes not found: {missing}",
            }

        try:
            shape_range = slide.Shapes.Range(indices)
            group = shape_range.Group()

            if group_name:
                group.Name = group_name

            result_name = group.Name
            logger.info(
                f"[ActionExecutor] Grouped {len(handle_ids)} elements → '{result_name}'"
            )
            return {"success": True, "handle_id": result_name}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def _handle_ungroup_elements(
        self, app, pres, params: Dict
    ) -> Dict[str, Any]:
        """
        解散一个 Group，释放其中的子元素。

        Params:
            slide: int|"current"
            handle_id: str  - Group 的 Shape.Name
        """
        slide_ref = params.get("slide", "current")
        handle_id = params.get("handle_id")

        if not handle_id:
            return {"success": False, "error": "Missing 'handle_id'"}

        slide = resolve_slide_with_app(app, pres, slide_ref)
        shape = find_shape_by_handle(slide, handle_id)

        if shape is None:
            return {
                "success": False,
                "error": f"Shape not found: '{handle_id}'",
            }

        try:
            ungrouped = shape.Ungroup()
            child_names = []
            for i in range(1, ungrouped.Count + 1):
                child_names.append(ungrouped(i).Name)
            logger.info(
                f"[ActionExecutor] Ungrouped '{handle_id}' → {len(child_names)} elements"
            )
            return {"success": True, "children": child_names}
        except Exception as e:
            return {"success": False, "error": str(e)}

    # ==================== Property Application ====================

    def _apply_properties(self, shape, props: Dict) -> None:
        """Apply a dict of properties to a shape."""
        # Position
        if "x" in props:
            shape.Left = float(props["x"])
        if "y" in props:
            shape.Top = float(props["y"])

        # Size
        if "width" in props:
            shape.Width = float(props["width"])
        if "height" in props:
            shape.Height = float(props["height"])

        # Rotation
        if "rotation" in props:
            shape.Rotation = float(props["rotation"])

        # Visibility
        if "visible" in props:
            shape.Visible = bool(props["visible"])

        # Z-Order
        if "z_order" in props:
            cmd_name = props["z_order"]
            cmd = Z_ORDER_COMMANDS.get(cmd_name)
            if cmd is not None:
                shape.ZOrder(cmd)
            else:
                raise ValueError(
                    f"Unknown z_order command: '{cmd_name}'. "
                    f"Available: {list(Z_ORDER_COMMANDS.keys())}"
                )

        # Fill
        if "fill_color" in props:
            color = parse_color(props["fill_color"])
            if color is not None:
                shape.Fill.Solid()
                shape.Fill.ForeColor.RGB = color
            else:
                shape.Fill.Background()

        # Line
        if "line_color" in props:
            color = parse_color(props["line_color"])
            if color is not None:
                shape.Line.Visible = True
                shape.Line.ForeColor.RGB = color
            else:
                shape.Line.Visible = False

        if "line_weight" in props:
            shape.Line.Weight = float(props["line_weight"])

        # Text
        if "text" in props and shape.HasTextFrame:
            shape.TextFrame.TextRange.Text = str(props["text"])

        # Font properties
        if shape.HasTextFrame:
            font = shape.TextFrame.TextRange.Font
            if "font_name" in props:
                font.Name = str(props["font_name"])
            if "font_size" in props:
                font.Size = float(props["font_size"])
            if "font_bold" in props:
                font.Bold = bool(props["font_bold"])
            if "font_italic" in props:
                font.Italic = bool(props["font_italic"])
            if "font_color" in props:
                color = parse_color(props["font_color"])
                if color is not None:
                    font.Color.RGB = color

        # Text alignment
        if "text_align" in props and shape.HasTextFrame:
            align = TEXT_ALIGN.get(props["text_align"])
            if align is not None:
                for i in range(1, shape.TextFrame.TextRange.Paragraphs().Count + 1):
                    shape.TextFrame.TextRange.Paragraphs(i).ParagraphFormat.Alignment = align
