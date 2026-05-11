"""
Export Node - 将 Markdown 导出为 Word 文档
支持图片嵌入、表格、标题等格式

输出目录优先级：
1. 如果传入 ProjectManager，输出到 projects/{task_id}/outputs/
2. 否则使用配置的 output_dir（默认 exports/）
"""

import json
import logging
import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, AsyncGenerator, Dict, List, Optional, Union, TYPE_CHECKING

if TYPE_CHECKING:
    from app.services.project import ProjectManager

from app.services.nodes.export_node.utils.screenshot_crop import crop_image

try:
    from docx import Document
    from docx.shared import Inches, Pt, RGBColor
    from docx.enum.text import WD_ALIGN_PARAGRAPH
except ImportError:
    Document = None

logger = logging.getLogger(__name__)


@dataclass
class ExportNodeConfig:
    """Export Node 配置"""
    output_dir: str = "exports"
    filename_template: str = "report_{timestamp}.docx"
    include_images: bool = True
    image_width_inches: float = 6.0
    
    # S3 配置 (优先从环境变量读取)
    @property
    def s3_enabled(self) -> bool:
        return bool(os.getenv("AWS_ACCESS_KEY_ID") and os.getenv("S3_BUCKET_NAME"))

    @property
    def s3_bucket(self) -> str:
        return os.getenv("S3_BUCKET_NAME", "")


class ExportNode:
    """
    导出节点
    将 Markdown 内容（字符串或文件）转换为 Word 文档
    
    输出目录：
    - 如果传入 ProjectManager，输出到 projects/{task_id}/outputs/
    - 否则使用配置的 output_dir
    """
    
    def __init__(self, config: Optional[ExportNodeConfig] = None, project: Optional["ProjectManager"] = None):
        if Document is None:
            raise ImportError(
                "ExportNode 需要安装 python-docx 库。\n"
                "请运行: pip install python-docx"
            )
        
        self.config = config or ExportNodeConfig()
        self._project = project
        
        # 默认输出目录（如果没有 ProjectManager）
        self._default_output_dir = Path(os.getcwd()) / self.config.output_dir
        self._default_output_dir.mkdir(parents=True, exist_ok=True)
    
    def set_project(self, project: "ProjectManager"):
        """设置 ProjectManager（用于工作流中动态传入）"""
        self._project = project
    
    def _get_output_dir(self) -> Path:
        """获取输出目录"""
        if self._project:
            output_dir = Path(self._project.get_outputs_dir())
            output_dir.mkdir(parents=True, exist_ok=True)
            return output_dir
        return self._default_output_dir
    
    async def run(
        self,
        input_data: str,
        filename: Optional[str] = None,
        project: Optional["ProjectManager"] = None,
        **kwargs
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """
        执行导出任务
        
        Args:
            input_data: Markdown 字符串，或 Markdown 文件路径，或包含 markdown 字段的 JSON 字符串
            filename: 指定输出文件名（可选）
            project: ProjectManager 实例（可选），如果提供则输出到 project 的 outputs 目录
        """
        # 设置 ProjectManager（如果传入）
        if project:
            self._project = project
        
        yield {"type": "status", "content": "正在准备导出..."}
        
        try:
            # 1. 解析输入
            markdown_content = ""
            base_dir = os.getcwd()
            
            # 尝试解析 JSON
            try:
                data = json.loads(input_data)
                if isinstance(data, dict):
                    if "markdown" in data:
                        markdown_content = data["markdown"]
                    elif "content" in data:
                        markdown_content = data["content"]
                    else:
                        # 可能是 JSON 格式的某个复杂结构，尝试转成字符串
                        markdown_content = str(data)
                else:
                    # JSON 列表等
                    markdown_content = input_data
            except json.JSONDecodeError:
                # 不是 JSON，检查是否是文件路径
                maybe_path = Path(input_data.strip())
                # 限制路径长度，避免把长文本误判为路径
                if len(str(maybe_path)) < 260 and maybe_path.exists() and maybe_path.suffix.lower() == '.md':
                    logger.info(f"[ExportNode] 读取文件: {maybe_path}")
                    with open(maybe_path, 'r', encoding='utf-8') as f:
                        markdown_content = f.read()
                    base_dir = str(maybe_path.parent)
                else:
                    # 视为纯文本
                    markdown_content = input_data
            
            if not markdown_content:
                yield {"type": "error", "content": "输入内容为空"}
                return

            # 2. 生成 Word 文档
            yield {"type": "status", "content": "正在生成 Word 文档..."}
            
            # 确定输出文件名
            from datetime import datetime
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            
            if not filename:
                filename = self.config.filename_template
            
            # 支持 {timestamp} 占位符
            if "{timestamp}" in filename:
                filename = filename.format(timestamp=timestamp)
            
            if not filename.endswith('.docx'):
                filename += '.docx'
            
            # 获取输出目录（优先使用 ProjectManager）
            output_dir = self._get_output_dir()
            output_path = output_dir / filename
            
            logger.info(f"[ExportNode] 输出目录: {output_dir}")
            
            # 转换逻辑
            self._markdown_to_docx(markdown_content, str(output_path), base_dir)
            
            # 尝试上传到 S3
            download_url = None
            if self.config.s3_enabled:
                yield {"type": "status", "content": "正在上传到云存储..."}
                download_url = self._upload_to_s3(str(output_path), filename)
            
            if download_url:
                # 如果上传成功，只显示下载链接，更像是一个现代 Web 应用
                yield {"type": "token", "content": f"\n\n📄 **文档已生成**\n\n[点击下载 Word 文档]({download_url})\n(链接有效期 1 小时)\n"}
                
                # 隐藏详细的本地路径，仅在 export_result 中保留以便后续可能的程序调用
                yield {
                    "type": "export_result",
                    "content": {
                        "file_path": str(output_path),
                        "filename": filename,
                        "download_url": download_url
                    }
                }
            else:
                # 回退到本地路径显示 (之前的逻辑)
                # 简化显示，只显示文件名
                yield {"type": "token", "content": f"\n📄 文档已生成: {filename}\n"}
                
                yield {
                    "type": "export_result",
                    "content": {
                        "file_path": str(output_path),
                        "filename": filename
                    }
                }
            
            # yield {"type": "status", "content": "Done"}
            
        except Exception as e:
            logger.error(f"[ExportNode] 导出失败: {e}", exc_info=True)
            yield {"type": "error", "content": f"导出失败: {str(e)}"}

    def _upload_to_s3(self, file_path: str, filename: str) -> Optional[str]:
        """上传文件到 S3 并生成预签名链接"""
        try:
            import boto3
            from botocore.exceptions import NoCredentialsError
        except ImportError:
            logger.warning("[ExportNode] 未安装 boto3，无法上传到 S3")
            return None

        try:
            s3 = boto3.client(
                's3',
                aws_access_key_id=os.getenv("AWS_ACCESS_KEY_ID"),
                aws_secret_access_key=os.getenv("AWS_SECRET_ACCESS_KEY"),
                region_name=os.getenv("AWS_REGION", "us-east-1"),
                endpoint_url=os.getenv("S3_ENDPOINT_URL") # 兼容其他 S3 服务
            )
            
            bucket = self.config.s3_bucket
            
            # 构建 S3 Key (路径)
            # 使用 task_id 或日期作为前缀，避免文件名冲突
            prefix = "exports"
            if self._project:
                prefix = f"exports/{self._project.task_id}"
            else:
                from datetime import datetime
                prefix = f"exports/{datetime.now().strftime('%Y%m%d')}"
                
            s3_key = f"{prefix}/{filename}"
            
            logger.info(f"[ExportNode] 正在上传到 S3: {bucket}/{s3_key}")
            
            s3.upload_file(file_path, bucket, s3_key)
            
            # 生成预签名 URL (有效期 1 小时)
            try:
                url = s3.generate_presigned_url(
                    'get_object',
                    Params={'Bucket': bucket, 'Key': s3_key},
                    ExpiresIn=3600
                )
                return url
            except Exception as e:
                logger.error(f"[ExportNode] 生成预签名 URL 失败: {e}")
                # 如果生成预签名 URL 失败（例如权限不足），尝试构建公共 URL（假设 bucket 是 public read）
                # return f"https://{bucket}.s3.amazonaws.com/{s3_key}"
                return None
            
        except Exception as e:
            logger.error(f"[ExportNode] S3 上传失败: {e}")
            return None

    def _markdown_to_docx(self, markdown_text: str, output_path: str, base_dir: str, requirement: str = None):
        """将 Markdown 转换为 Docx"""
        doc = Document()
        
        # 设置默认字体（针对中文优化）
        from docx.oxml.ns import qn
        from docx.shared import Cm
        # 正文样式：宋体，12号，黑色，首行缩进两个字符
        style = doc.styles['Normal']
        style.font.name = '宋体'
        style.font.size = Pt(12)
        style.font.color.rgb = RGBColor(0, 0, 0)
        style._element.rPr.rFonts.set(qn('w:eastAsia'), '宋体')
        style.paragraph_format.first_line_indent = Cm(0.74)  # 约两个字符宽度
        
        # 设置所有标题样式：宋体，黑色
        heading_sizes = {1: 18, 2: 14, 3: 12, 4: 12, 5: 12, 6: 12}
        for level in range(1, 7):
            heading_style = doc.styles[f'Heading {level}']
            heading_style.font.name = '宋体'
            heading_style.font.size = Pt(heading_sizes.get(level, 12))
            heading_style.font.bold = True
            heading_style.font.color.rgb = RGBColor(0, 0, 0)
            heading_style._element.rPr.rFonts.set(qn('w:eastAsia'), '宋体')
            heading_style.paragraph_format.first_line_indent = Cm(0)  # 标题不缩进
        
        # 列表样式：取消首行缩进
        for list_style_name in ['List Bullet', 'List Number']:
            try:
                list_style = doc.styles[list_style_name]
                list_style.font.name = '宋体'
                list_style.font.size = Pt(12)
                list_style.font.color.rgb = RGBColor(0, 0, 0)
                list_style._element.rPr.rFonts.set(qn('w:eastAsia'), '宋体')
                list_style.paragraph_format.first_line_indent = Cm(0)
            except KeyError:
                pass
        
        # Caption 样式：宋体，黑色，居中，无首行缩进
        try:
            caption_style = doc.styles['Caption']
            caption_style.font.name = '宋体'
            caption_style.font.size = Pt(10)
            caption_style.font.color.rgb = RGBColor(0, 0, 0)
            caption_style._element.rPr.rFonts.set(qn('w:eastAsia'), '宋体')
            caption_style.paragraph_format.first_line_indent = Cm(0)
        except KeyError:
            pass
        
        # 简单的逐行解析
        lines = markdown_text.split('\n')
        
        in_code_block = False
        code_block_content = []
        
        # 表格处理
        in_table = False
        table_lines = []
        for line in lines:
            line = line.rstrip()
            
            # 处理代码块
            if line.strip().startswith('```'):
                if in_code_block:
                    # 结束代码块
                    self._add_code_block(doc, '\n'.join(code_block_content))
                    code_block_content = []
                    in_code_block = False
                else:
                    # 开始代码块
                    in_code_block = True
                continue
            
            if in_code_block:
                code_block_content.append(line)
                continue
                
            # 处理表格
            if line.strip().startswith('|'):
                in_table = True
                table_lines.append(line)
                continue
            else:
                if in_table:
                    # 表格结束，处理表格
                    self._add_table(doc, table_lines)
                    table_lines = []
                    in_table = False
            
            # 跳过空行（但在某些情况下可能需要保留）
            if not line.strip():
                # doc.add_paragraph("")
                continue
            
            # 标题
            if line.startswith('#'):
                level = len(line.split()[0])
                text = line.lstrip('#').strip()
                # Docx 只支持 1-9 级标题
                level = min(level, 9)
                doc.add_heading(text, level=level)
                continue
            # 列表
            if line.strip().startswith('- ') or line.strip().startswith('* '):
                text = line.strip()[2:]
                # 检查列表项是否只包含图片
                img_match = re.match(r'^!\[(.*?)\]\((.*?)\)$', text.strip())
                if img_match:
                    # 如果是图片，当做独立图片处理，但可能缩进一点
                    # 为了简单，直接作为图片段落
                    alt_text = img_match.group(1)
                    img_path = img_match.group(2)
                    #TODO: add a function to crop the image
                    requirements = "crop the image to a square"
                    cropped_image_path = self._crop_image(img_path, requirements, base_dir)
                    self._add_image(doc, cropped_image_path, base_dir, caption=alt_text)
                else:
                    print(f">>> 6")
                    # 创建空段落，避免重复添加文本
                    p = doc.add_paragraph('', style='List Bullet')
                    self._process_inline_formatting(p, text, base_dir)
                continue
            
            if re.match(r'^\d+\.\s', line.strip()):
                # 有序列表
                text = re.sub(r'^\d+\.\s', '', line.strip())
                
                # 检查列表项是否只包含图片
                img_match = re.match(r'^!\[(.*?)\]\((.*?)\)$', text.strip())
                if img_match:
                    print(f"找到有序列表项的图片")
                    alt_text = img_match.group(1)
                    img_path = img_match.group(2)
                    requirements = "crop the image to a square"
                    cropped_image_path = self._crop_image(img_path, requirements, base_dir)
                    self._add_image(doc, cropped_image_path, base_dir, caption=alt_text)
                else:
                    # 创建空段落，避免重复添加文本
                    p = doc.add_paragraph('', style='List Number')
                    self._process_inline_formatting(p, text, base_dir)
                continue
            
            # 引用
            if line.startswith('> '):
                text = line[2:]
                # 引用也需要处理格式
                p = doc.add_paragraph('', style='Quote')
                # 如果没有 Quote 样式，回退到 Normal
                if 'Quote' not in doc.styles:
                    p.style = 'Normal'
                self._process_inline_formatting(p, text, base_dir)
                continue
                
            # 图片 (单独一行的图片)
            img_match = re.match(r'^!\[(.*?)\]\((.*?)\)$', line.strip())
            
            if img_match:
                alt_text = img_match.group(1)
                img_path = img_match.group(2)
                requirements = "crop the image to a square"
                cropped_image_path = self._crop_image(img_path, requirements, base_dir)
                self._add_image(doc, cropped_image_path, base_dir, caption=alt_text)
                continue
            
            # 普通段落
            p = doc.add_paragraph()
            self._process_inline_formatting(p, line, base_dir)
            
        # 处理文件末尾的表格
        if in_table:
            self._add_table(doc, table_lines)

        doc.save(output_path)
    
    def _add_code_block(self, doc, code_text):
        """添加代码块"""
        from docx.oxml.ns import qn
        from docx.shared import Cm
        
        p = doc.add_paragraph()
        p.paragraph_format.first_line_indent = Cm(0)  # 代码块不缩进
        runner = p.add_run(code_text)
        runner.font.name = 'Courier New'
        runner.font.size = Pt(9)
        runner.font.color.rgb = RGBColor(0, 0, 0)
        runner._element.rPr.rFonts.set(qn('w:eastAsia'), '宋体')
        # 可以设置背景色，但 python-docx 原生支持有限
    
    def _add_table(self, doc, table_lines):
        """添加表格"""
        if len(table_lines) < 2:
            return
            
        # 过滤分隔行 (---|---|---)
        content_lines = [l for l in table_lines if not re.match(r'^\s*\|?[-:| ]+\|?\s*$', l)]
        
        if not content_lines:
            return
            
        rows = len(content_lines)
        # 计算列数
        cols = max(len(l.strip('|').split('|')) for l in content_lines)
        
        table = doc.add_table(rows=rows, cols=cols)
        table.style = 'Table Grid'
        
        from docx.oxml.ns import qn
        
        for i, line in enumerate(content_lines):
            cells = line.strip('|').split('|')
            row_cells = table.rows[i].cells
            for j, cell_text in enumerate(cells):
                if j < len(row_cells):
                    cell_text = cell_text.strip()
                    # 处理单元格内的格式（加粗等）
                    self._process_table_cell(row_cells[j], cell_text)
    
    def _process_table_cell(self, cell, text: str):
        """处理表格单元格内容，支持加粗格式，斜体转为普通文本"""
        from docx.oxml.ns import qn
        
        # 清空单元格默认内容
        cell.text = ""
        paragraph = cell.paragraphs[0]
        paragraph.paragraph_format.first_line_indent = Pt(0)  # 表格单元格不缩进
        
        # 解析加粗格式 **text**、斜体 *text* 或 _text_
        pattern = r'(\*\*.*?\*\*)|(?<!\*)(\*[^*]+\*)|(_[^_]+_)'
        parts = re.split(pattern, text)
        parts = [p for p in parts if p]
        
        for part in parts:
            if part.startswith('**') and part.endswith('**'):
                # 加粗文本
                run = paragraph.add_run(part[2:-2])
                run.bold = True
                run.font.name = '宋体'
                run.font.color.rgb = RGBColor(0, 0, 0)
                run._element.rPr.rFonts.set(qn('w:eastAsia'), '宋体')
            elif (part.startswith('*') and part.endswith('*') and len(part) > 2) or \
                 (part.startswith('_') and part.endswith('_') and len(part) > 2):
                # 斜体转为普通文本（不设置斜体）
                run = paragraph.add_run(part[1:-1])
                run.font.name = '宋体'
                run.font.color.rgb = RGBColor(0, 0, 0)
                run._element.rPr.rFonts.set(qn('w:eastAsia'), '宋体')
            else:
                # 普通文本
                run = paragraph.add_run(part)
                run.font.name = '宋体'
                run.font.color.rgb = RGBColor(0, 0, 0)
                run._element.rPr.rFonts.set(qn('w:eastAsia'), '宋体')
    
    def _process_inline_formatting(self, paragraph, text: str, base_dir: str):
        """处理行内格式（粗体、图片嵌入等，斜体转为普通文本）"""
        from docx.oxml.ns import qn
        
        # 1. 拆分粗体 **text**、斜体 *text* 或 _text_、图片
        # pattern: (图片) | (粗体) | (斜体*) | (斜体_)
        pattern = r'(!\[.*?\]\(.*?\))|(\*\*.*?\*\*)|(?<!\*)(\*[^*]+\*)|(_[^_]+_)'
        parts = re.split(pattern, text)
        # filter None (re.split 会返回 None 给捕获组)
        parts = [p for p in parts if p]
        
        for part in parts:
            # 图片处理
            img_match = re.match(r'^!\[(.*?)\]\((.*?)\)$', part)
            if img_match:
                alt_text = img_match.group(1)
                img_path = img_match.group(2)
                # 在段落中插入图片
                self._add_inline_image(paragraph, img_path, base_dir)
                continue
                
            # 粗体处理
            if part.startswith('**') and part.endswith('**'):
                run = paragraph.add_run(part[2:-2])
                run.bold = True
                run.font.name = '宋体'
                run.font.color.rgb = RGBColor(0, 0, 0)
                run._element.rPr.rFonts.set(qn('w:eastAsia'), '宋体')
                continue
            
            # 斜体处理 - 转为普通文本（不设置斜体）
            if (part.startswith('*') and part.endswith('*') and len(part) > 2) or \
               (part.startswith('_') and part.endswith('_') and len(part) > 2):
                run = paragraph.add_run(part[1:-1])
                run.font.name = '宋体'
                run.font.color.rgb = RGBColor(0, 0, 0)
                run._element.rPr.rFonts.set(qn('w:eastAsia'), '宋体')
                continue
                
            # 普通文本
            run = paragraph.add_run(part)
            run.font.name = '宋体'
            run.font.color.rgb = RGBColor(0, 0, 0)
            run._element.rPr.rFonts.set(qn('w:eastAsia'), '宋体')

    def _add_inline_image(self, paragraph, img_path: str, base_dir: str):
        """在段落中添加行内图片"""
        from docx.oxml.ns import qn
        
        if not self.config.include_images:
            return
            
        full_path = self._resolve_image_path(img_path, base_dir)
        
        try:
            if os.path.exists(full_path):
                # 行内图片通常小一点
                run = paragraph.add_run()
                run.add_picture(full_path, width=Inches(3.0)) 
            else:
                run = paragraph.add_run("[图片丢失]")
                run.font.name = '宋体'
                run.font.color.rgb = RGBColor(0, 0, 0)
                run._element.rPr.rFonts.set(qn('w:eastAsia'), '宋体')
        except Exception as e:
            logger.warning(f"添加行内图片失败: {img_path}, error: {e}")
            run = paragraph.add_run("[图片错误]")
            run.font.name = '宋体'
            run.font.color.rgb = RGBColor(0, 0, 0)
            run._element.rPr.rFonts.set(qn('w:eastAsia'), '宋体')

    def _resolve_image_path(self, img_path: str, base_dir: str) -> str:
        """解析图片路径"""
        full_path = img_path
        
        # 1. 处理 attachment 协议 (支持 attachment:// 和 attachment:)
        if img_path.startswith('attachment:'):
            # 移除前缀
            if img_path.startswith('attachment://'):
                rel_path = img_path[13:]
            else:
                rel_path = img_path[11:]
            
            backend_root = Path(os.getcwd())
            
            # 尝试直接拼接
            candidate = backend_root / rel_path
            if candidate.exists():
                return str(candidate)
                
            # 如果路径以 app/ 开头，尝试直接拼接
            if rel_path.startswith('app/'):
                candidate = backend_root / rel_path
                if candidate.exists():
                    return str(candidate)
            
            # 尝试在 app/.cache 中查找 (常见位置)
            # 如果 rel_path 只是文件名
            filename = Path(rel_path).name
            cache_dir = backend_root / "app" / ".cache"
            
            # 递归查找
            if cache_dir.exists():
                for file in cache_dir.rglob(filename):
                    if file.is_file():
                        return str(file)
            
            # 如果还没找到，返回原始拼接路径（即便不存在）
            return str(backend_root / rel_path)
                
        # 2. 处理相对路径
        elif not os.path.isabs(img_path) and not img_path.startswith(('http', 'data:')):
            full_path = os.path.join(base_dir, img_path)
            
        return full_path

    def _crop_image(self, img_path: str, requirements: str, base_dir: str) -> str:
        """根据需求裁剪图片，失败时回退到原路径"""
        if not requirements:
            return img_path

        full_path = self._resolve_image_path(img_path, base_dir)
        try:
            return crop_image(full_path, requirements)
        except Exception as exc:
            logger.warning("裁剪图片失败: %s, error: %s", img_path, exc)
            return img_path

    def _add_image(self, doc, img_path: str, base_dir: str, caption: str = ""):
        """添加独立图片段落"""
        from docx.oxml.ns import qn
        from docx.shared import Cm
        
        if not self.config.include_images:
            return
            
        full_path = self._resolve_image_path(img_path, base_dir)
        
        try:
            if os.path.exists(full_path):
                doc.add_picture(full_path, width=Inches(self.config.image_width_inches))
                # 图片段落居中，无首行缩进
                img_paragraph = doc.paragraphs[-1]
                img_paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
                img_paragraph.paragraph_format.first_line_indent = Cm(0)
                
                if caption:
                    # 标注段落居中，无首行缩进
                    caption_p = doc.add_paragraph(caption)
                    caption_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                    caption_p.paragraph_format.first_line_indent = Cm(0)
                    caption_p.style = 'Caption'
                    # 设置标注字体
                    for run in caption_p.runs:
                        run.font.name = '宋体'
                        run.font.color.rgb = RGBColor(0, 0, 0)
                        run._element.rPr.rFonts.set(qn('w:eastAsia'), '宋体')
            else:
                p = doc.add_paragraph()
                p.paragraph_format.first_line_indent = Cm(0)
                run = p.add_run(f"[图片丢失: {img_path}]")
                run.font.name = '宋体'
                run.font.color.rgb = RGBColor(0, 0, 0)
                run._element.rPr.rFonts.set(qn('w:eastAsia'), '宋体')
        except Exception as e:
            logger.warning(f"添加图片失败: {img_path}, error: {e}")
            p = doc.add_paragraph()
            p.paragraph_format.first_line_indent = Cm(0)
            run = p.add_run(f"[图片加载失败: {img_path}]")
            run.font.name = '宋体'
            run.font.color.rgb = RGBColor(0, 0, 0)
            run._element.rPr.rFonts.set(qn('w:eastAsia'), '宋体')


