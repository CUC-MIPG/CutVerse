import os
import json
import cv2
import numpy as np
import datetime
import glob
from PIL import Image

from .text_detection import text_detection
from .icon_detection import detect_icons, IconDetector
from .utils import *
from .icon_matcher_client import IconMatcherClient
from useit_ai_run.utils.logger_utils import LoggerUtils
from ..llm.llm_utils import decode_chn


class GUIParser():
    def __init__(self,
                mode: str = "teach",
                ocr_mode: str = "googleocr",
                cache_folder=".cache/",
                api_keys=None):

        super(GUIParser, self).__init__()
        
        self.cache_folder = cache_folder
        
        self.icon_template_threshold = 0.7

        self.exclude_class_name_list = []
        self.api_keys = api_keys

        # icon detection mode
        self.mode = "remote"
        self.icon_matcher_server_url = "http://54.202.110.38:5100"
        self.icon_matcher_threshold = {
            "rgba": 0.91,
            "edge": 0.7,
            "default": 0.85,
        }
        self.icon_matcher_client = IconMatcherClient(self.icon_matcher_server_url)
        if not self.icon_matcher_client.health_check():
            print("icon_matcher_client not running, switch to local mode")
            self.mode = "local"
        
        self.icon_matcher_visualize = True
        
        self.ocr_mode = ocr_mode
        self.mode = mode

        # Initialize logger
        self.logger = LoggerUtils(component_name="gui_parser")

    
    @staticmethod
    def is_image_path(text):
        if text is None:
            return False
        
        # Checking if the input text ends with typical image file extensions
        image_extensions = (".jpg", ".jpeg", ".png", ".gif", ".bmp", ".tiff", ".tif")
        if text.endswith(image_extensions):
            return True
        else:
            return False

    @staticmethod
    def merge_elements(panel_item):
        # 检查是否为空
        if not panel_item or not any(panel_item.values()):
            return []
        
        # 收集所有元素
        all_elements = []
        for key, value in panel_item.items():
            if isinstance(value, list):
                all_elements.extend(value)
        
        if not all_elements:
            return []
        
        # 按Y轴分组,同一行的阈值为15像素
        y_sorted = sorted(all_elements, key=lambda x: (x["rectangle"][1] + x["rectangle"][3]) / 2)
        merged_control = []
        current_row = []
        previous_y = None
        
        for element in y_sorted:
            y_center = (element["rectangle"][1] + element["rectangle"][3]) / 2
            
            if previous_y is not None and abs(y_center - previous_y) > 15:
                if current_row:
                    # 对当前行按X轴排序
                    current_row.sort(key=lambda x: x["rectangle"][0])
                    merged_control.append(current_row)
                current_row = []
                
            current_row.append(element)
            previous_y = y_center
        
        # 添加最后一行
        if current_row:
            current_row.sort(key=lambda x: x["rectangle"][0])
            merged_control.append(current_row)
            
        # 对所有行按Y轴中心点排序
        merged_control.sort(
            key=lambda row: (row[0]["rectangle"][1] + row[0]["rectangle"][3]) / 2
        )
        
        return merged_control

    
    def get_panel_uia(self, control_info_list):
        # 定义文本到面板名称的映射
        text2panel_name = {
            "新建会话属性": "New session properties",
            "会话管理器": "Session manager",
            "任务栏": "Taskbar",
        }

        # 递归处理控件信息
        def recurse_controls(control_info, dialog_components, depth, software_name):
            children = control_info.get("children", [])
            if not children:
                return
            
            for child_control in children:
                child_properties = child_control.get("properties", {})
                child_friendly_class_name = child_properties.get("friendly_class_name", "")
                
                # 如果控件类型在排除列表中，跳过处理
                if child_friendly_class_name in self.exclude_class_name_list:
                    continue
                    
                # 获取控件名称
                child_texts = child_properties.get("texts", [])
                if not child_texts:
                    child_properties_name = ""
                elif isinstance(child_texts[0], list):
                    result = []
                    for item in child_texts:
                        if isinstance(item, list) and item and isinstance(item[0], str):
                            result.append("".join(item))
                        elif isinstance(item, str):
                            result.append(item)
                    child_properties_name = "".join(result)
                else:
                    child_properties_name = child_texts[0]
                
                # 特殊处理编辑框和组合框
                if child_friendly_class_name in ["Edit", "ComboBox"] and not child_properties_name:
                    child_properties_name = "Search Bar"
                
                # 判断是否需要处理该控件
                rectangle = child_properties.get("rectangle", [0, 0, 0, 0])
                automation_id = child_properties.get("automation_id", "")
                
                # 放宽控件过滤条件
                browser_list = ["Edge", "Chrome", "Firefox", "Opera", "Safari"]
                is_browser = False
                for browser in browser_list:
                    if browser in software_name:
                        is_browser = True
                        break
                should_process = (
                    # 任务栏特殊处理
                    (software_name == "Taskbar" and child_friendly_class_name in ["Button", "Static", "Image"]) or
                    # 浏览器特殊处理
                    (is_browser and child_friendly_class_name in ["Pane", "Button", "Edit", "Tab", "TabItem", "Document", "Group"]) or
                    # 常规控件处理
                    (not child_control.get("children", []) or  # 没有子控件的元素保留
                     automation_id or  # 有automation_id的控件保留
                     child_friendly_class_name not in self.exclude_class_name_list)  # 不在排除列表中的控件保留
                ) and (
                    # 基本条件检查
                    len(rectangle) == 4 and
                    not all(element == 0 for element in rectangle) and
                    (child_properties_name not in ["", '"'] or automation_id)  # 允许有automation_id的空名称控件
                )
                
                if should_process:
                    # 获取控件的矩形边界
                    left, top, right, bottom = rectangle
                    dialog_rect = dialog_components.get("rectangle", [0, 0, 0, 0])
                    if len(dialog_rect) != 4:
                        dialog_rect = [0, 0, 0, 0]
                    left_bound, top_bound, right_bound, bottom_bound = dialog_rect

                    # 根据软件名称进行特殊逻辑处理
                    if software_name not in ["Taskbar"] and not is_browser:  # 任务栏和浏览器不裁剪坐标
                        child_properties["rectangle"] = [
                            max(left, left_bound),
                            max(top, top_bound),
                            min(right, right_bound),
                            min(bottom, bottom_bound)
                        ]
                    else:
                        child_properties["rectangle"] = [left, top, right, bottom]
                    
                    # 检查矩形有效性
                    if (child_properties["rectangle"][0] < child_properties["rectangle"][2] 
                        and child_properties["rectangle"][1] < child_properties["rectangle"][3]):
                        
                        # 添加控件信息到对话框组件
                        element_info = {
                            "name": child_properties_name.replace("\u200b", ""),
                            "rectangle": child_properties["rectangle"],
                            "class_name": child_friendly_class_name,
                            # "type": ["Click", "rightClick"],
                            # "depth": f"{depth}-{dialog_components.get('count', 1)}"
                        }
                        
                        # 添加automation_id（如果存在）
                        if automation_id:
                            element_info["automation_id"] = automation_id
                            
                        dialog_components.setdefault("elements", []).append(element_info)
                        dialog_components["count"] = dialog_components.get("count", 1) + 1

                # 递归处理子控件
                recurse_controls(child_control, dialog_components, depth, software_name)

        dialog_components = {}

        # 遍历每个软件的控件信息
        for software_name, controls in control_info_list.items():
            if not controls:  # 跳过空的控件列表
                continue
                
            dialog_components[software_name] = []
            
            for control_info in controls:
                # 判断是否为需要处理的对话框类型
                control_properties = control_info.get("properties", {})
                friendly_class_name = control_properties.get("friendly_class_name", "")
                
                # 放宽面板类型的限制
                panel_types = ["Dialog", "Pane", "GroupBox", "TitleBar", "Menu", "Document", "ListBox", "AppBar", "Tab", "Group"]
                if (friendly_class_name in panel_types and control_info.get("children")):
                    
                    control_texts = control_properties.get("texts", [""])
                    control_name = control_texts[0] if control_texts else ""
                    automation_id = control_properties.get("automation_id", "")
                    
                    # 设置控件名称
                    if not control_name and automation_id:
                        control_name = automation_id  # 使用automation_id作为备选名称
                    elif not control_name:
                        if friendly_class_name == "TitleBar":
                            control_name = "Title Bar"
                        elif friendly_class_name == "Document":
                            control_name = "Main Content"
                        elif friendly_class_name == "Pane":
                            if software_name == "Taskbar":
                                control_name = "Taskbar"
                            elif "Edge" in software_name or "Chrome" in software_name or "Firefox" in software_name:
                                control_name = "Browser Content"
                            else:
                                control_name = "Navigation Bar" if software_name in ["web", "web video"] else "Main Content"
                    elif friendly_class_name == "Document" and software_name in ["web", "web video"]:
                        control_name = "Main Content"
                    
                    # print(f"control_name: {control_name}")
                    if isinstance(control_name, list):
                        control_name = control_name[0]
                    
                    # 转换文本名称
                    control_name = text2panel_name.get(control_name, control_name)

                    # 初始化对话框组件并递归处理控件
                    panel_info = {
                        "name": control_name,
                        "rectangle": control_properties.get("rectangle", [0, 0, 0, 0]),
                        "class_name": friendly_class_name,
                        "elements": [],
                    }
                    
                    # 添加automation_id（如果存在）
                    if automation_id:
                        panel_info["automation_id"] = automation_id
                        
                    dialog_components[software_name].append(panel_info)
                    recurse_controls(control_info, dialog_components[software_name][-1], "1", software_name)
                    
        return dialog_components


    def merge_uia_and_teach_results(self, uia_result, teach_result, width, height):
        
        def calculate_overlap_ratio(ocr_rect, uia_rect):
            """Calculate the overlap ratio between two rectangles"""
            x1 = max(ocr_rect[0], uia_rect[0])
            y1 = max(ocr_rect[1], uia_rect[1])
            x2 = min(ocr_rect[2], uia_rect[2])
            y2 = min(ocr_rect[3], uia_rect[3])
            
            if x1 >= x2 or y1 >= y2:
                return 0
                
            overlap_area = (x2 - x1) * (y2 - y1)
            ocr_area = (ocr_rect[2] - ocr_rect[0]) * (ocr_rect[3] - ocr_rect[1])
            
            return overlap_area / ocr_area if ocr_area > 0 else 0

        def has_significant_overlap_with_any_uia_element(element, merged_result):
            """Check if element has significant overlap with any UIA element"""
            for window_name, panels in merged_result.items():
                for panel in panels:
                    for elements_list in panel.get("elements", []):
                        for uia_element in elements_list:
                            if calculate_overlap_ratio(element["rectangle"], uia_element["rectangle"]) > 0.5:
                                return True
            return False

        # Copy UIA results to the merged result
        merged_result = uia_result.copy()
        
        # Collect all elements from teach result
        all_ocr_elements = []
        
        # Process teach mode elements
        for screen in teach_result.get("Screen", []):
            for elements_row in screen.get("elements", []):
                for element in elements_row:
                    # For text elements, check for overlap with UIA elements
                    if element["is_text"]:
                        if not has_significant_overlap_with_any_uia_element(element, merged_result):
                            all_ocr_elements.append(element)
                    else:
                        # Non-text elements are always added
                        all_ocr_elements.append(element)
        
        # Add OCR panel to the merged result
        merged_result["OCR"] = [{
            "name": "Main Content",
            "rectangle": [0, 0, width, height],
            "elements": [all_ocr_elements]
        }]
        
        return merged_result


    def filter_parsed_elements(self, merged_result, min_length=2):

        ocr_elements = merged_result["OCR"][0]["elements"][0]
        for element in ocr_elements:
            if len(element["name"]) < min_length:
                ocr_elements.remove(element)
        merged_result["OCR"][0]["elements"][0] = ocr_elements

        return merged_result
    
    
    def postprocess_uia(self, metadata):

        # iterate each window
        for window_data in metadata.values():

            for element_data in window_data:
                # get all elements of current level
                elements = element_data.get("elements", [])

                # if the class name is TitleBar, regain the rectangle of the whole panel
                if element_data["class_name"] == "TitleBar" and len(elements) > 0:
                    left = min(e.get("rectangle", [0, 0, 0, 0])[0] for e in elements)
                    top = min(e.get("rectangle", [0, 0, 0, 0])[1] for e in elements)
                    right = max(e.get("rectangle", [0, 0, 0, 0])[2] for e in elements)
                    bottom = max(e.get("rectangle", [0, 0, 0, 0])[3] for e in elements)
                    element_data["rectangle"] = [left, top, right, bottom]

                # sort elements by x and y
                element_data["elements"] = sort_elements_by_xy(elements)

        return metadata

    def load_icon_detection_type(self, icon_query):
        """Load the icon detection type - fallback to default since we no longer use local files."""
        # Since we've migrated away from local file storage to Supabase,
        # return default icon detection type
        self.logger.logger.info(f"Using default icon detection type for {icon_query} (no longer using local files)")
        return "rgba"  # Default type
        
    def __call__(
        self,
        uia_data: dict = None,
        screenshot_path: str = None,
        icon_query: str = None,
        mode: str = "teach", # "uia", "ocr", or "teach"
        icon_det_server_mode: str = "remote", # "local" or "remote"
        scaleFactor: str = "1.0x",
        logging_dir: str = "./cache",
    ):
        '''
        '''
        image = Image.open(screenshot_path)
        width, height = image.size

        # Log the input parameters
        self.logger.log_json({
            "uia_data": uia_data,
            "screenshot_path": screenshot_path,
            "icon_query": icon_query,
            "mode": self.mode,
            "ocr_mode": self.ocr_mode,
            "icon_det_server_mode": icon_det_server_mode,
            "scaleFactor": scaleFactor,
            "image_dimensions": f"{width}x{height}"
        }, "gui_parser_inputs.json", logging_dir)
    
        if self.mode == "teach":
            
            ocr = text_detection(screenshot_path, self.ocr_mode, logging_dir=logging_dir)
            
            ocr_elements = []
            if ocr and "texts" in ocr:
                for text_item in ocr["texts"]:
                    ocr_elements.append({
                        "name": text_item["content"],
                        "rectangle": text_item["bbox"],
                        "is_text": True
                    })
            
            # Log OCR results
            self.logger.log_json({"ocr_elements_count": len(ocr_elements)}, 
                              "ocr_results.json", logging_dir)
            
            detected_icon_items = []

            # icon detection (local cpu) - DISABLED: No longer using local file storage
            if icon_query and self.is_image_path(icon_query) and icon_det_server_mode == "local":
                self.logger.logger.warning(f"Local icon detection disabled for {icon_query} - no longer using local files. Switching to remote detection.")
                # Force remote detection instead
                icon_det_server_mode = "remote"
            

            # icon detection (remote server) - MODIFIED: No longer using local file storage
            if icon_query and self.is_image_path(icon_query) and icon_det_server_mode == "remote":
                self.logger.logger.warning(f"Remote icon detection requested for {icon_query}, but icon files are no longer stored locally. Skipping icon detection.")
                
                # Since we no longer have local icon template files and have migrated to Supabase,
                # icon detection functionality is currently disabled
                # TODO: Implement icon storage and retrieval from Supabase if needed
                self.logger.logger.info(f"Icon detection skipped - would need to implement Supabase-based icon storage for: {icon_query}")
                detected_icon_items = []

            self.logger.logger.info(f"Icon detection results: query={icon_query}, detected_icons={len(detected_icon_items)}")

            
            icon_ocr_elements = detected_icon_items + ocr_elements
            
            # 创建主面板
            icon_ocr_parsed_gui = {
                "Screen": [{
                    "name": "Main Content",
                    "rectangle": [0, 0, width, height],
                    "elements": self.merge_elements({"combined_elements": icon_ocr_elements})
                }]
            }
            
            # get uia parsed gui
            uia_parsed_gui = self.get_panel_uia(uia_data)
            uia_parsed_gui = self.postprocess_uia(uia_parsed_gui)
            
            # merge
            parsed_gui = self.merge_uia_and_teach_results(uia_parsed_gui, icon_ocr_parsed_gui, width, height)

            # filtering rule: if the name of the element shorter than min_length
            parsed_gui = self.filter_parsed_elements(parsed_gui, min_length=2)
            
            # Log final parsed UI structure
            self.logger.log_json(
                {"windows": list(parsed_gui.keys()), "elements_count": self._count_elements(parsed_gui)},
                "parsed_gui_summary.json", 
                logging_dir
            )

            return parsed_gui

        else:
            error_msg = f"Invalid mode: {mode}"
            self.logger.logger.error(error_msg)
            self.logger.log_error(ValueError(error_msg), {"mode": mode}, target_dir=logging_dir)
            raise ValueError(error_msg)
    
    def _log_icon_detection_results(self, logging_dir, screenshot_path, icon_name, icon_det_type, detected_icon_items):
        """Log icon detection results for debugging purposes."""
        detection_info = {
            "screenshot_path": screenshot_path,
            "icon_name": icon_name,
            "icon_det_type": icon_det_type,
            "threshold": self.icon_matcher_threshold.get(icon_det_type, self.icon_matcher_threshold['default']),
            "detected_items": detected_icon_items,
            "note": "Icon detection disabled - migrated from local file storage to Supabase"
        }
        
        self.logger.log_json(detection_info, "icon_detection_results.json", logging_dir)
    
    def _count_elements(self, parsed_gui):
        """Count total elements in the parsed GUI structure"""
        total = 0
        for window_name, panels in parsed_gui.items():
            for panel in panels:
                for elements_list in panel.get("elements", []):
                    if isinstance(elements_list, list):
                        total += len(elements_list)
        return total

    @staticmethod
    def format_parsed_gui(gui_data: dict, max_icon_name: int = 125, sep_char: str = "; ") -> str:
        '''
        This function is used to format the parsed GUI data into a string.
        '''
        
        result = []
        unique_names = set()
        duplicate_count_dict = {}
        
        # Loop through the 'teach_mode_GUI' list
        for section_name, section in gui_data.items():
            for panel in section:
                elements = panel.get('elements', [[]])
                for group in elements:
                    row_result = []  # Collect items row-wise
                    for item in group:
                        name = item.get('name', '')
                        # handling Chinese characters
                        if '\\u' in name:  
                            name = decode_chn(name)
                        if len(name)>max_icon_name:
                            continue
                        class_name = item.get('class_name', '')
                        if class_name == "":
                            detailed_name = name
                            if detailed_name in unique_names:
                                duplicate_count_dict[name] = duplicate_count_dict.get(name, 0) + 1
                                detailed_name = f"{name} ({duplicate_count_dict[name]})"
                            else:
                                unique_names.add(detailed_name)
                        else:
                            detailed_name = f"{name} ({class_name})"
                            if detailed_name in unique_names:
                                duplicate_count_dict[name] = duplicate_count_dict.get(name, 0) + 1
                                detailed_name = f"{name} ({class_name}_{duplicate_count_dict[name]})"
                            else:
                                unique_names.add(detailed_name)
                            
                        rectangle = item.get('rectangle', [])
                        # Calculate the midpoint of the bounding box
                        x1, y1, x2, y2 = map(int, rectangle)
                        mid_x = (x1 + x2) // 2
                        mid_y = (y1 + y2) // 2
                        row_result.append(f"{detailed_name} [{mid_x}, {mid_y}]")
                        
                    result.append('; '.join(row_result))  # Join row items with semicolon
        
        # Join all formatted rows into a single string
        return sep_char.join(result)



