"""
Word Controller for Local Engine Architecture

通过 COM 连接到已打开的 Microsoft Word，支持：
- 获取文档快照（内容 + 截图）
- 执行代码操作文档
- 用户和 AI 协作编辑
"""

from typing import Dict, Any, List, Optional
from pathlib import Path
import asyncio
import logging
import subprocess
import tempfile
import base64
import time

logger = logging.getLogger(__name__)


class WordController:
    """
    Word Controller - Microsoft Word 自动化控制器
    
    通过 COM 连接到已打开的 Word 实例，每次操作独立连接。
    
    Supported Actions:
    - status: 检查 Word 是否运行
    - snapshot: 获取文档快照（内容 + 截图）
    - step: 执行代码并返回更新后的快照
    """
    
    def __init__(self):
        pass
    
    # ==================== 公共方法 ====================
    
    async def get_status(self) -> Dict[str, Any]:
        """
        检查 Word 是否运行，获取当前文档信息
        
        Returns:
            {
                "running": bool,
                "has_document": bool,
                "document_info": {...} or None
            }
        """
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(None, self._get_status_sync)
    
    async def open_document(self, file_path: str, read_only: bool = False) -> Dict[str, Any]:
        """
        打开 Word 文档
        
        如果 Word 未运行，会自动启动 Word。
        
        Args:
            file_path: 文档路径
            read_only: 是否以只读方式打开
        
        Returns:
            {
                "success": bool,
                "document_info": {...} or None,
                "error": str or None
            }
        """
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(
            None,
            self._open_document_sync,
            file_path,
            read_only
        )
    
    async def close_document(self, save: bool = False) -> Dict[str, Any]:
        """
        关闭当前 Word 文档
        
        Args:
            save: 是否保存文档
        
        Returns:
            {
                "success": bool,
                "closed_document": str or None,  # 关闭的文档名
                "error": str or None
            }
        """
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(
            None,
            self._close_document_sync,
            save
        )
    
    async def get_snapshot(
        self,
        include_content: bool = True,
        include_screenshot: bool = True,
        max_paragraphs: Optional[int] = None,
        current_page_only: bool = False
    ) -> Dict[str, Any]:
        """
        获取当前文档快照
        
        Args:
            include_content: 是否包含文档内容
            include_screenshot: 是否包含截图
            max_paragraphs: 最大段落数（None=全部）
            current_page_only: 是否只返回当前显示页面的内容
        
        Returns:
            {
                "document_info": {...},
                "content": {...},      # 如果 include_content=True
                "screenshot": "base64" # 如果 include_screenshot=True
            }
        """
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(
            None,
            self._get_snapshot_sync,
            include_content,
            include_screenshot,
            max_paragraphs,
            current_page_only
        )
    
    async def step(
        self,
        code: str,
        language: str = "PowerShell",
        timeout: int = 120,
        return_screenshot: bool = True,
        current_page_only: bool = True
    ) -> Dict[str, Any]:
        """
        执行代码并返回更新后的快照
        
        Args:
            code: 要执行的代码
            language: "PowerShell" 或 "Python"
            timeout: 超时时间（秒）
            return_screenshot: 是否返回截图
            current_page_only: 快照是否只返回当前页面内容（默认 True，包含丰富样式信息）
        
        Returns:
            {
                "execution": {
                    "success": bool,
                    "output": str,
                    "error": str or None,
                    "return_code": int
                },
                "snapshot": {...}
            }
        """
        loop = asyncio.get_running_loop()
        
        # 0. 先激活 Word 窗口（取消最小化、置于前台）
        await loop.run_in_executor(None, self._activate_word_window_sync)
        
        # 1. 执行代码
        execution_result = await loop.run_in_executor(
            None,
            self._execute_code_sync,
            code,
            language,
            timeout
        )
        
        # 2. 获取更新后的快照（默认只返回当前页面，包含丰富样式信息）
        snapshot = await loop.run_in_executor(
            None,
            self._get_snapshot_sync,
            True,  # include_content
            return_screenshot,
            None,  # max_paragraphs
            current_page_only  # 默认为 True，只返回当前页面内容
        )
        
        return {
            "execution": execution_result,
            "snapshot": snapshot
        }
    
    # ==================== 私有方法 - COM 操作 ====================
    
    def _open_document_sync(self, file_path: str, read_only: bool = False) -> Dict[str, Any]:
        """
        同步打开 Word 文档
        
        如果 Word 未运行，会自动启动。
        如果文件已经打开，会激活该文档而不是重新打开。
        """
        import pythoncom
        import win32com.client
        import time
        import os
        
        # 检查文件是否存在
        path = Path(file_path)
        if not path.exists():
            return {
                "success": False,
                "document_info": None,
                "error": f"File not found: {file_path}"
            }
        
        # 获取文件的绝对路径（规范化）
        abs_path = str(path.absolute())
        normalized_path = os.path.normpath(abs_path).lower()
        
        pythoncom.CoInitialize()
        try:
            # 尝试连接已运行的 Word
            try:
                app = win32com.client.GetActiveObject("Word.Application")
                logger.info("[WordController] Connected to existing Word instance")
                
                # 检查文件是否已经打开
                existing_doc = None
                for i in range(1, app.Documents.Count + 1):
                    doc = app.Documents(i)
                    # 检查 FullName（完整路径）是否匹配
                    # 注意：未保存的文档 Path 为空，FullName 只有文件名
                    try:
                        doc_full_name = doc.FullName
                        if doc_full_name:
                            doc_path = os.path.normpath(doc_full_name).lower()
                            if doc_path == normalized_path:
                                existing_doc = doc
                                logger.info(f"[WordController] Document already open: {doc.Name}")
                                break
                    except Exception as e:
                        logger.warning(f"[WordController] Failed to get FullName for document {i}: {e}")
                        continue
                
                if existing_doc:
                    # 文件已经打开，激活它
                    existing_doc.Activate()
                    
                    document_info = self._extract_document_info(app, existing_doc)
                    return {
                        "success": True,
                        "document_info": document_info,
                        "error": None
                    }
                    
            except Exception:
                # Word 未运行，创建新实例
                logger.info("[WordController] Starting new Word instance")
                app = win32com.client.Dispatch("Word.Application")
            
            # 确保 Word 可见
            app.Visible = True
            
            # 打开文档
            # Documents.Open(FileName, ConfirmConversions, ReadOnly, ...)
            doc = app.Documents.Open(
                abs_path,
                False,  # ConfirmConversions
                read_only  # ReadOnly
            )
            
            # 等待文档加载
            time.sleep(1)
            
            # 激活窗口
            app.Activate()
            
            # 获取文档信息
            document_info = self._extract_document_info(app, doc)
            
            logger.info(f"[WordController] Opened document: {doc.Name}")
            
            return {
                "success": True,
                "document_info": document_info,
                "error": None
            }
            
        except Exception as e:
            logger.error(f"[WordController] Failed to open document: {e}", exc_info=True)
            return {
                "success": False,
                "document_info": None,
                "error": str(e)
            }
        finally:
            pythoncom.CoUninitialize()
    
    def _close_document_sync(self, save: bool = False) -> Dict[str, Any]:
        """
        同步关闭当前 Word 文档
        
        Args:
            save: 是否保存文档
        """
        import pythoncom
        import win32com.client
        
        pythoncom.CoInitialize()
        try:
            app = win32com.client.GetActiveObject("Word.Application")
            
            if app.Documents.Count == 0:
                return {
                    "success": False,
                    "closed_document": None,
                    "error": "No document is open"
                }
            
            doc = app.ActiveDocument
            doc_name = doc.Name
            
            # 关闭文档
            # Close(SaveChanges, OriginalFormat, RouteDocument)
            # wdDoNotSaveChanges = 0, wdSaveChanges = -1
            save_changes = -1 if save else 0
            doc.Close(save_changes)
            
            logger.info(f"[WordController] Closed document: {doc_name}, saved={save}")
            
            return {
                "success": True,
                "closed_document": doc_name,
                "error": None
            }
            
        except Exception as e:
            logger.error(f"[WordController] Failed to close document: {e}", exc_info=True)
            return {
                "success": False,
                "closed_document": None,
                "error": str(e)
            }
        finally:
            pythoncom.CoUninitialize()
    
    def _activate_word_window_sync(self) -> None:
        """
        激活 Word 窗口（取消最小化、置于前台）
        
        在执行代码前调用，确保用户能看到操作过程
        """
        import pythoncom
        import win32com.client
        import time
        
        pythoncom.CoInitialize()
        try:
            app = win32com.client.GetActiveObject("Word.Application")
            
            # 确保 Word 可见
            app.Visible = True
            
            # 取消最小化 (wdWindowStateNormal = 0)
            if app.ActiveWindow.WindowState == 2:  # wdWindowStateMinimize = 2
                app.ActiveWindow.WindowState = 0  # wdWindowStateNormal = 0
            
            # 激活窗口
            app.Activate()
            
            # 等待窗口激活
            time.sleep(0.2)
            
            logger.info("[WordController] Word window activated")
            
        except Exception as e:
            logger.warning(f"[WordController] Failed to activate Word window: {e}")
            # 不抛出异常，继续执行代码
        finally:
            pythoncom.CoUninitialize()
    
    def _with_word_app(self, func):
        """
        包装 COM 操作，自动处理连接和断开
        
        Args:
            func: 接收 word_app 参数的函数
        
        Returns:
            func 的返回值
        """
        import pythoncom
        import win32com.client
        
        pythoncom.CoInitialize()
        try:
            app = win32com.client.GetActiveObject("Word.Application")
            return func(app)
        except Exception as e:
            logger.error(f"[WordController] COM error: {e}")
            raise
        finally:
            pythoncom.CoUninitialize()
    
    def _get_status_sync(self) -> Dict[str, Any]:
        """同步获取 Word 状态"""
        import pythoncom
        import win32com.client
        
        pythoncom.CoInitialize()
        try:
            app = win32com.client.GetActiveObject("Word.Application")
            
            has_document = app.Documents.Count > 0
            document_info = None
            
            if has_document:
                doc = app.ActiveDocument
                document_info = self._extract_document_info(app, doc)
            
            return {
                "running": True,
                "has_document": has_document,
                "document_info": document_info
            }
        except Exception as e:
            logger.info(f"[WordController] Word not running or no access: {e}")
            return {
                "running": False,
                "has_document": False,
                "document_info": None
            }
        finally:
            pythoncom.CoUninitialize()
    
    def _get_snapshot_sync(
        self,
        include_content: bool,
        include_screenshot: bool,
        max_paragraphs: Optional[int],
        current_page_only: bool = False
    ) -> Dict[str, Any]:
        """同步获取文档快照"""
        import pythoncom
        import win32com.client
        
        pythoncom.CoInitialize()
        try:
            app = win32com.client.GetActiveObject("Word.Application")
            
            if app.Documents.Count == 0:
                raise ValueError("No document is open in Word")
            
            doc = app.ActiveDocument
            
            # 1. 文档基本信息（包含当前页码）
            document_info = self._extract_document_info(app, doc)
            
            result = {
                "document_info": document_info
            }
            
            # 2. 文档内容
            if include_content:
                if current_page_only:
                    result["content"] = self._extract_current_page_content(app, doc)
                else:
                    result["content"] = self._extract_content(doc, max_paragraphs)
            
            # 3. 截图
            if include_screenshot:
                screenshot = self._take_screenshot_sync(app, doc)
                if screenshot:
                    result["screenshot"] = screenshot
            
            return result
            
        except Exception as e:
            logger.error(f"[WordController] Snapshot error: {e}", exc_info=True)
            raise
        finally:
            pythoncom.CoUninitialize()
    
    def _extract_document_info(self, app, doc) -> Dict[str, Any]:
        """提取文档基本信息（包含当前页码）"""
        try:
            # 获取文档统计信息
            # wdStatisticPages = 2, wdStatisticWords = 0, wdStatisticCharacters = 3, wdStatisticParagraphs = 4
            page_count = doc.ComputeStatistics(2)  # wdStatisticPages
            word_count = doc.ComputeStatistics(0)  # wdStatisticWords
            character_count = doc.ComputeStatistics(3)  # wdStatisticCharacters
            paragraph_count = doc.ComputeStatistics(4)  # wdStatisticParagraphs
        except Exception as e:
            logger.warning(f"[WordController] Failed to get statistics: {e}")
            page_count = word_count = character_count = paragraph_count = -1
        
        # 获取当前页码
        try:
            # wdActiveEndPageNumber = 3
            current_page = app.Selection.Information(3)
        except Exception as e:
            logger.warning(f"[WordController] Failed to get current page: {e}")
            current_page = -1
        
        return {
            "name": doc.Name,
            "path": doc.FullName if doc.Path else None,
            "saved": doc.Saved,
            "current_page": current_page,
            "page_count": page_count,
            "word_count": word_count,
            "character_count": character_count,
            "paragraph_count": paragraph_count,
        }
    
    def _extract_content(self, doc, max_paragraphs: Optional[int]) -> Dict[str, Any]:
        """提取文档内容"""
        # 获取纯文本
        text = doc.Content.Text
        
        # 获取段落列表
        paragraphs = []
        para_count = doc.Paragraphs.Count
        limit = min(para_count, max_paragraphs) if max_paragraphs else para_count
        
        for i in range(1, limit + 1):
            try:
                para = doc.Paragraphs(i)
                para_text = para.Range.Text.strip()
                if para_text:  # 跳过空段落
                    paragraphs.append({
                        "index": i,
                        "text": para_text,
                        "style": para.Style.NameLocal if para.Style else None
                    })
            except Exception as e:
                logger.warning(f"[WordController] Failed to read paragraph {i}: {e}")
        
        # 获取表格信息
        tables = []
        try:
            for i in range(1, doc.Tables.Count + 1):
                table = doc.Tables(i)
                tables.append({
                    "index": i,
                    "rows": table.Rows.Count,
                    "columns": table.Columns.Count
                })
        except Exception as e:
            logger.warning(f"[WordController] Failed to read tables: {e}")
        
        return {
            "text": text,
            "paragraphs": paragraphs,
            "tables": tables,
            "truncated": max_paragraphs is not None and para_count > max_paragraphs
        }
    
    def _extract_current_page_content(self, app, doc) -> Dict[str, Any]:
        """
        提取当前显示页面的内容（包含丰富的样式信息）
        
        使用 Word 的 Selection 和 Bookmarks 来获取当前可见页面的范围
        
        注意：为避免页面滚动，使用 Range.GoTo 而不是 Selection.GoTo
        """
        try:
            # 获取当前页码
            current_page = app.Selection.Information(3)  # wdActiveEndPageNumber = 3
            total_pages = doc.ComputeStatistics(2)  # wdStatisticPages = 2
            
            # 保存当前光标位置（用于恢复）
            original_start = app.Selection.Start
            original_end = app.Selection.End
            
            # 方法：使用 Range.GoTo 获取当前页的范围（不移动 Selection）
            # 创建临时 Range 来定位页面边界，避免移动 Selection 导致页面滚动
            temp_range = doc.Range(0, 0)
            
            # 跳转到当前页开始
            page_start_range = temp_range.GoTo(1, 1, current_page)  # wdGoToPage=1, wdGoToAbsolute=1
            start_pos = page_start_range.Start
            
            # 跳转到下一页开始（或文档末尾）
            if current_page < total_pages:
                next_page_range = temp_range.GoTo(1, 1, current_page + 1)
                end_pos = next_page_range.Start
            else:
                end_pos = doc.Content.End
            
            # 恢复原始光标位置（防止页面滚动）
            app.Selection.SetRange(original_start, original_end)
            
            # 获取当前页的范围
            page_range = doc.Range(start_pos, end_pos)
            
            # text 字段：返回全文档的文本（方便 AI 理解完整上下文）
            full_text = doc.Content.Text
            
            # 获取当前页包含的段落（包含丰富样式信息）
            paragraphs = []
            para_count = doc.Paragraphs.Count
            
            for i in range(1, para_count + 1):
                try:
                    para = doc.Paragraphs(i)
                    para_start = para.Range.Start
                    para_end = para.Range.End
                    
                    # 检查段落是否在当前页范围内（有交集）
                    if para_end > start_pos and para_start < end_pos:
                        para_text = para.Range.Text.strip()
                        if para_text:
                            # 提取丰富的段落信息
                            para_info = self._extract_paragraph_info(para, i)
                            paragraphs.append(para_info)
                except Exception as e:
                    logger.warning(f"[WordController] Failed to check paragraph {i}: {e}")
            
            # 获取当前页包含的表格（包含更多信息）
            tables = []
            try:
                for i in range(1, doc.Tables.Count + 1):
                    table = doc.Tables(i)
                    table_start = table.Range.Start
                    table_end = table.Range.End
                    
                    # 检查表格是否在当前页范围内
                    if table_end > start_pos and table_start < end_pos:
                        table_info = self._extract_table_info(table, i)
                        tables.append(table_info)
            except Exception as e:
                logger.warning(f"[WordController] Failed to check tables: {e}")
            
            logger.info(f"[WordController] Current page {current_page}/{total_pages}, "
                       f"paragraphs: {len(paragraphs)}, tables: {len(tables)}")
            
            return {
                "text": full_text,  # 全文档文本（方便 AI 理解完整上下文）
                "paragraphs": paragraphs,  # 当前页面段落（含丰富样式信息）
                "tables": tables,  # 当前页面表格
                "current_page": current_page,
                "total_pages": total_pages,
                "page_range": f"{start_pos}-{end_pos}"
            }
            
        except Exception as e:
            logger.error(f"[WordController] Failed to extract current page content: {e}", exc_info=True)
            # 降级到普通内容提取
            return self._extract_content(doc, max_paragraphs=50)
    
    def _extract_paragraph_info(self, para, index: int) -> Dict[str, Any]:
        """
        提取段落的详细信息（包含样式）
        
        Args:
            para: Word Paragraph 对象
            index: 段落索引
        
        Returns:
            包含段落详细信息的字典
        """
        info = {
            "index": index,
            "text": para.Range.Text.strip(),
            "style": None,
            "format": {},
            "font": {},
            "position": {}
        }
        
        try:
            # 段落样式名称
            if para.Style:
                info["style"] = para.Style.NameLocal
        except Exception:
            pass
        
        try:
            # 段落格式
            pf = para.Format
            info["format"] = {
                "alignment": self._get_alignment_name(pf.Alignment),
                "first_line_indent": round(pf.FirstLineIndent, 2) if pf.FirstLineIndent else 0,
                "left_indent": round(pf.LeftIndent, 2) if pf.LeftIndent else 0,
                "right_indent": round(pf.RightIndent, 2) if pf.RightIndent else 0,
                "space_before": round(pf.SpaceBefore, 2) if pf.SpaceBefore else 0,
                "space_after": round(pf.SpaceAfter, 2) if pf.SpaceAfter else 0,
                "line_spacing": round(pf.LineSpacing, 2) if pf.LineSpacing else 0,
                "line_spacing_rule": self._get_line_spacing_rule_name(pf.LineSpacingRule),
                "outline_level": pf.OutlineLevel if pf.OutlineLevel else 10,  # 10 = wdOutlineLevelBodyText
            }
        except Exception as e:
            logger.debug(f"[WordController] Failed to get paragraph format: {e}")
        
        try:
            # 字体信息（段落的默认字体）
            font = para.Range.Font
            info["font"] = {
                "name": font.Name if font.Name else None,
                "name_ascii": font.NameAscii if font.NameAscii else None,
                "name_far_east": font.NameFarEast if font.NameFarEast else None,
                "size": font.Size if font.Size and font.Size != 9999999 else None,
                "bold": self._tri_state_to_bool(font.Bold),
                "italic": self._tri_state_to_bool(font.Italic),
                "underline": font.Underline if font.Underline and font.Underline != 9999999 else None,
                "color": self._color_to_hex(font.Color) if font.Color and font.Color != 9999999 else None,
            }
        except Exception as e:
            logger.debug(f"[WordController] Failed to get font info: {e}")
        
        try:
            # 位置信息
            info["position"] = {
                "start": para.Range.Start,
                "end": para.Range.End,
            }
        except Exception:
            pass
        
        return info
    
    def _extract_table_info(self, table, index: int) -> Dict[str, Any]:
        """
        提取表格的详细信息
        
        Args:
            table: Word Table 对象
            index: 表格索引
        
        Returns:
            包含表格详细信息的字典
        """
        info = {
            "index": index,
            "rows": 0,
            "columns": 0,
            "position": {},
            "style": None,
            "cells_preview": []  # 前几个单元格的预览
        }
        
        try:
            info["rows"] = table.Rows.Count
            info["columns"] = table.Columns.Count
        except Exception:
            pass
        
        try:
            info["position"] = {
                "start": table.Range.Start,
                "end": table.Range.End,
            }
        except Exception:
            pass
        
        try:
            if table.Style:
                info["style"] = str(table.Style)
        except Exception:
            pass
        
        try:
            # 获取前几个单元格的预览（最多 3x3）
            max_preview_rows = min(3, info["rows"])
            max_preview_cols = min(3, info["columns"])
            
            for r in range(1, max_preview_rows + 1):
                for c in range(1, max_preview_cols + 1):
                    try:
                        cell = table.Cell(r, c)
                        cell_text = cell.Range.Text.strip().replace('\r\x07', '').replace('\x07', '')
                        if cell_text:
                            info["cells_preview"].append({
                                "row": r,
                                "col": c,
                                "text": cell_text[:50]  # 限制长度
                            })
                    except Exception:
                        pass
        except Exception:
            pass
        
        return info
    
    def _get_alignment_name(self, alignment) -> str:
        """将对齐方式常量转换为名称"""
        alignment_map = {
            0: "left",       # wdAlignParagraphLeft
            1: "center",     # wdAlignParagraphCenter
            2: "right",      # wdAlignParagraphRight
            3: "justify",    # wdAlignParagraphJustify
            4: "distribute", # wdAlignParagraphDistribute
        }
        return alignment_map.get(alignment, f"unknown({alignment})")
    
    def _get_line_spacing_rule_name(self, rule) -> str:
        """将行距规则常量转换为名称"""
        rule_map = {
            0: "single",       # wdLineSpaceSingle
            1: "1.5_lines",    # wdLineSpace1pt5
            2: "double",       # wdLineSpaceDouble
            3: "at_least",     # wdLineSpaceAtLeast
            4: "exactly",      # wdLineSpaceExactly
            5: "multiple",     # wdLineSpaceMultiple
        }
        return rule_map.get(rule, f"unknown({rule})")
    
    def _tri_state_to_bool(self, value) -> Optional[bool]:
        """将 Word 三态值转换为布尔值"""
        if value is None or value == 9999999:  # wdUndefined
            return None
        return bool(value)
    
    def _color_to_hex(self, color) -> Optional[str]:
        """将 Word 颜色值转换为十六进制"""
        if color is None or color == 9999999 or color < 0:
            return None
        try:
            # Word 颜色是 BGR 格式
            r = color & 0xFF
            g = (color >> 8) & 0xFF
            b = (color >> 16) & 0xFF
            return f"#{r:02x}{g:02x}{b:02x}"
        except Exception:
            return None
    
    def _take_screenshot_sync(self, app, doc) -> Optional[str]:
        """
        截取 Word 窗口截图
        
        使用 PIL.ImageGrab 截取 Word 窗口区域，并压缩到 ~300KB
        """
        try:
            import win32gui
            import ctypes
            from ctypes import wintypes
            from PIL import ImageGrab
            import time
            from controllers.computer_use.win_executor.handlers.image_utils import compress_screenshot_from_pil
            
            # 获取 Word 窗口句柄
            hwnd = app.ActiveWindow.Hwnd
            
            # 将窗口置于前台并等待一下
            try:
                win32gui.SetForegroundWindow(hwnd)
                time.sleep(0.3)  # 等待窗口激活
            except Exception:
                pass  # 可能失败，继续尝试截图
            
            # 使用 DwmGetWindowAttribute 获取不含阴影的窗口区域
            # 这样可以避免 Windows 10/11 的窗口阴影导致的黑边
            try:
                # DWMWA_EXTENDED_FRAME_BOUNDS = 9
                rect = wintypes.RECT()
                DWMWA_EXTENDED_FRAME_BOUNDS = 9
                ctypes.windll.dwmapi.DwmGetWindowAttribute(
                    hwnd,
                    DWMWA_EXTENDED_FRAME_BOUNDS,
                    ctypes.byref(rect),
                    ctypes.sizeof(rect)
                )
                left, top, right, bottom = rect.left, rect.top, rect.right, rect.bottom
            except Exception:
                # 降级到普通方法
                left, top, right, bottom = win32gui.GetWindowRect(hwnd)
            
            # 使用 ImageGrab 截取指定区域
            img = ImageGrab.grab(bbox=(left, top, right, bottom))
            original_size = f"{right-left}x{bottom-top}"
            
            # 压缩截图（长边超过 1568 则缩放到 1400，JPEG 压缩到 ~300KB）
            compressed_bytes = compress_screenshot_from_pil(img)
            base64_str = base64.b64encode(compressed_bytes).decode('utf-8')
            
            logger.info(f"[WordController] Screenshot captured: {original_size}, compressed to {len(compressed_bytes)/1024:.1f}KB")
            return base64_str
            
        except Exception as e:
            logger.warning(f"[WordController] Screenshot failed: {e}", exc_info=True)
            return None
    
    # ==================== 私有方法 - 代码执行 ====================
    
    def _execute_code_sync(
        self,
        code: str,
        language: str,
        timeout: int
    ) -> Dict[str, Any]:
        """
        同步执行代码
        
        Returns:
            {
                "success": bool,
                "output": str,
                "error": str or None,
                "return_code": int
            }
        """
        code_file = None
        
        try:
            # 创建临时文件
            suffix = ".ps1" if language.lower() == "powershell" else ".py"
            encoding = 'utf-8-sig' if language.lower() == "powershell" else 'utf-8'
            
            with tempfile.NamedTemporaryFile(
                mode='w',
                suffix=suffix,
                delete=False,
                encoding=encoding
            ) as f:
                f.write(code)
                code_file = f.name
            
            logger.info(f"[WordController] Code written to: {code_file}")
            
            # 执行代码
            if language.lower() == "powershell":
                cmd = ["powershell", "-ExecutionPolicy", "Bypass", "-File", code_file]
            else:
                cmd = ["python", code_file]
            
            logger.info(f"[WordController] Executing: {' '.join(cmd)}")
            
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=timeout,
                encoding='utf-8',
                errors='replace'
            )
            
            if result.returncode == 0:
                logger.info("[WordController] Code execution successful")
                return {
                    "success": True,
                    "output": result.stdout,
                    "error": None,
                    "return_code": result.returncode
                }
            else:
                logger.error(f"[WordController] Code execution failed: {result.stderr}")
                return {
                    "success": False,
                    "output": result.stdout,
                    "error": result.stderr,
                    "return_code": result.returncode
                }
        
        except subprocess.TimeoutExpired:
            logger.error(f"[WordController] Code execution timeout after {timeout}s")
            return {
                "success": False,
                "output": "",
                "error": f"Execution timeout after {timeout} seconds",
                "return_code": -1
            }
        except Exception as e:
            logger.error(f"[WordController] Code execution error: {e}", exc_info=True)
            return {
                "success": False,
                "output": "",
                "error": str(e),
                "return_code": -1
            }
        finally:
            # 清理临时文件
            if code_file:
                try:
                    Path(code_file).unlink()
                except Exception:
                    pass
