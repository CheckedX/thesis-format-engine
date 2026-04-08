"""
文档解析模块
支持 DOCX 和 PDF 格式解析
"""

import io
import re
from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass, field
from pathlib import Path

try:
    from docx import Document
    from docx.shared import Pt, Inches
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    DOCX_AVAILABLE = True
except ImportError:
    DOCX_AVAILABLE = False

try:
    import pdfplumber
    PDFPLUMBER_AVAILABLE = True
except ImportError:
    PDFPLUMBER_AVAILABLE = False

try:
    from PyPDF2 import PdfReader
    PYPDF2_AVAILABLE = True
except ImportError:
    PYPDF2_AVAILABLE = False

from preprocessor import DocumentPreprocessor, TextBlock


@dataclass
class ParsedDocument:
    """解析后的文档"""
    filename: str
    file_type: str  # 'docx' or 'pdf'
    title: Optional[str] = None
    paragraphs: List[Dict[str, Any]] = field(default_factory=list)
    images: List[Dict[str, Any]] = field(default_factory=list)
    tables: List[Dict[str, Any]] = field(default_factory=list)
    raw_text: str = ""
    metadata: Dict[str, Any] = field(default_factory=dict)
    has_structure: bool = False  # 是否已有Word样式结构


@dataclass
class ParsedParagraph:
    """解析的段落"""
    text: str
    style_name: Optional[str] = None
    is_heading: bool = False
    heading_level: Optional[int] = None
    alignment: Optional[str] = None
    font_name: Optional[str] = None
    font_size: Optional[float] = None
    is_bold: bool = False
    is_italic: bool = False
    space_before: float = 0
    space_after: float = 0
    line_spacing: Optional[float] = None
    first_line_indent: Optional[float] = None
    page_number: Optional[int] = None


class DocumentParser:
    """文档解析器"""

    # Word标题样式名映射
    HEADING_STYLES = {
        'Heading 1': 1, '标题 1': 1, 'Heading1': 1,
        'Heading 2': 2, '标题 2': 2, 'Heading2': 2,
        'Heading 3': 3, '标题 3': 3, 'Heading3': 3,
        'Heading 4': 4, '标题 4': 4, 'Heading4': 4,
        'Heading 5': 5, '标题 5': 5, 'Heading5': 5,
        'Heading 6': 6, '标题 6': 6, 'Heading6': 6,
    }

    def __init__(self, config: dict = None):
        self.config = config or {}
        self.preprocessor = DocumentPreprocessor(config)

    def parse(self, file_content: bytes, filename: str) -> ParsedDocument:
        """
        解析文档
        """
        file_ext = Path(filename).suffix.lower()

        if file_ext == '.docx':
            return self._parse_docx(file_content, filename)
        elif file_ext == '.pdf':
            return self._parse_pdf(file_content, filename)
        else:
            raise ValueError(f"不支持的文件格式: {file_ext}")

    def _parse_docx(self, content: bytes, filename: str) -> ParsedDocument:
        """
        解析 DOCX 文件
        """
        if not DOCX_AVAILABLE:
            raise ImportError("python-docx 未安装，无法解析DOCX文件")

        doc = Document(io.BytesIO(content))
        paragraphs = []
        raw_text_lines = []
        has_heading_styles = False

        for para in doc.paragraphs:
            parsed_para = self._parse_docx_paragraph(para)

            if parsed_para.style_name in self.HEADING_STYLES:
                has_heading_styles = True

            para_dict = {
                'text': parsed_para.text,
                'style_name': parsed_para.style_name,
                'is_heading': parsed_para.is_heading,
                'heading_level': parsed_para.heading_level,
                'alignment': parsed_para.alignment,
                'font_name': parsed_para.font_name,
                'font_size': parsed_para.font_size,
                'is_bold': parsed_para.is_bold,
                'is_italic': parsed_para.is_italic,
                'space_before': parsed_para.space_before,
                'space_after': parsed_para.space_after,
                'line_spacing': parsed_para.line_spacing,
                'first_line_indent': parsed_para.first_line_indent,
            }

            paragraphs.append(para_dict)
            raw_text_lines.append(parsed_para.text)

        # 提取图片信息
        images = self._extract_docx_images(doc)

        # 提取表格信息
        tables = self._extract_docx_tables(doc)

        # 尝试获取文档标题
        title = self._extract_title(doc, paragraphs)

        raw_text = '\n'.join(raw_text_lines)

        return ParsedDocument(
            filename=filename,
            file_type='docx',
            title=title,
            paragraphs=paragraphs,
            images=images,
            tables=tables,
            raw_text=raw_text,
            has_structure=has_heading_styles,
            metadata={
                'paragraph_count': len(paragraphs),
                'has_heading_styles': has_heading_styles,
            }
        )

    def _parse_docx_paragraph(self, para) -> ParsedParagraph:
        """解析单个Word段落"""
        text = para.text.strip()
        style_name = para.style.name if para.style else None

        # 判断是否是标题
        is_heading = style_name in self.HEADING_STYLES
        heading_level = self.HEADING_STYLES.get(style_name) if is_heading else None

        # 提取格式信息
        font_name = None
        font_size = None
        is_bold = False
        is_italic = False

        if para.runs:
            first_run = para.runs[0]
            if first_run.font:
                font_name = first_run.font.name
                if first_run.font.size:
                    font_size = first_run.font.size.pt
                is_bold = first_run.font.bold or False
                is_italic = first_run.font.italic or False

        # 段落对齐
        alignment_map = {
            0: 'left',
            1: 'center',
            2: 'right',
            3: 'justify',
        }
        alignment = alignment_map.get(para.alignment)

        # 段落间距
        space_before = para.paragraph_format.space_before.pt if para.paragraph_format.space_before else 0
        space_after = para.paragraph_format.space_after.pt if para.paragraph_format.space_after else 0

        # 行距
        line_spacing = None
        if para.paragraph_format.line_spacing:
            line_spacing = para.paragraph_format.line_spacing

        # 首行缩进
        first_line_indent = None
        if para.paragraph_format.first_line_indent:
            first_line_indent = para.paragraph_format.first_line_indent.pt

        return ParsedParagraph(
            text=text,
            style_name=style_name,
            is_heading=is_heading,
            heading_level=heading_level,
            alignment=alignment,
            font_name=font_name,
            font_size=font_size,
            is_bold=is_bold,
            is_italic=is_italic,
            space_before=space_before,
            space_after=space_after,
            line_spacing=line_spacing,
            first_line_indent=first_line_indent,
        )

    def _extract_docx_images(self, doc) -> List[Dict[str, Any]]:
        """提取DOCX中的图片"""
        images = []
        # 这里简化处理，实际可能需要更复杂的图片提取逻辑
        return images

    def _extract_docx_tables(self, doc) -> List[Dict[str, Any]]:
        """提取DOCX中的表格"""
        tables = []
        for i, table in enumerate(doc.tables):
            table_data = {
                'index': i,
                'rows': len(table.rows),
                'cols': len(table.columns),
                'content': [],
            }
            for row in table.rows:
                row_data = [cell.text for cell in row.cells]
                table_data['content'].append(row_data)
            tables.append(table_data)
        return tables

    def _extract_title(self, doc, paragraphs: List[Dict]) -> Optional[str]:
        """尝试提取文档标题"""
        # 优先从段落中找可能是标题的文本
        for para in paragraphs[:10]:  # 只看前10段
            text = para['text'].strip()
            # 如果是居中的短文本，可能是标题
            if para['alignment'] == 'center' and 10 < len(text) < 100:
                if not any(keyword in text for keyword in ['摘要', '关键词', '目录', '第一章']):
                    return text
        return None

    def _parse_pdf(self, content: bytes, filename: str) -> ParsedDocument:
        """
        解析 PDF 文件
        优先使用 pdfplumber，回退到 PyPDF2
        """
        if PDFPLUMBER_AVAILABLE:
            return self._parse_pdf_with_pdfplumber(content, filename)
        elif PYPDF2_AVAILABLE:
            return self._parse_pdf_with_pypdf2(content, filename)
        else:
            raise ImportError("pdfplumber 或 PyPDF2 未安装，无法解析PDF文件")

    def _parse_pdf_with_pdfplumber(self, content: bytes, filename: str) -> ParsedDocument:
        """使用 pdfplumber 解析 PDF"""
        paragraphs = []
        raw_text_lines = []

        with pdfplumber.open(io.BytesIO(content)) as pdf:
            for page_num, page in enumerate(pdf.pages, 1):
                text = page.extract_text()
                if not text:
                    continue

                # 按行分割，保留段落边界
                lines = text.split('\n')

                for line in lines:
                    line = line.strip()
                    if not line:
                        continue

                    para_dict = {
                        'text': line,
                        'style_name': None,
                        'is_heading': False,
                        'heading_level': None,
                        'alignment': None,
                        'font_name': None,
                        'font_size': None,
                        'is_bold': False,
                        'is_italic': False,
                        'space_before': 0,
                        'space_after': 0,
                        'line_spacing': None,
                        'first_line_indent': None,
                        'page_number': page_num,
                    }

                    # 尝试检测标题（基于格式特征）
                    if self._is_likely_heading(line):
                        para_dict['is_heading'] = True
                        para_dict['heading_level'] = self._detect_heading_level(line)

                    paragraphs.append(para_dict)
                    raw_text_lines.append(line)

        # 尝试提取标题
        title = None
        for para in paragraphs[:5]:
            text = para['text']
            if len(text) > 10 and len(text) < 100:
                title = text
                break

        raw_text = '\n'.join(raw_text_lines)

        return ParsedDocument(
            filename=filename,
            file_type='pdf',
            title=title,
            paragraphs=paragraphs,
            images=[],
            tables=[],
            raw_text=raw_text,
            has_structure=False,
            metadata={
                'paragraph_count': len(paragraphs),
                'page_count': len(pdf.pages) if 'pdf' in locals() else 0,
            }
        )

    def _parse_pdf_with_pypdf2(self, content: bytes, filename: str) -> ParsedDocument:
        """使用 PyPDF2 解析 PDF（备用）"""
        reader = PdfReader(io.BytesIO(content))
        paragraphs = []
        raw_text_lines = []

        for page_num, page in enumerate(reader.pages, 1):
            text = page.extract_text()
            if not text:
                continue

            lines = text.split('\n')
            for line in lines:
                line = line.strip()
                if not line:
                    continue

                para_dict = {
                    'text': line,
                    'style_name': None,
                    'is_heading': False,
                    'heading_level': None,
                    'page_number': page_num,
                }
                paragraphs.append(para_dict)
                raw_text_lines.append(line)

        raw_text = '\n'.join(raw_text_lines)

        return ParsedDocument(
            filename=filename,
            file_type='pdf',
            title=None,
            paragraphs=paragraphs,
            images=[],
            tables=[],
            raw_text=raw_text,
            has_structure=False,
            metadata={'paragraph_count': len(paragraphs)}
        )

    def _is_likely_heading(self, text: str) -> bool:
        """判断文本是否可能是标题"""
        # 基于编号模式判断
        heading_patterns = [
            r'^第[一二三四五六七八九十百千]+章',
            r'^第\d+章',
            r'^[一二三四五六七八九十百千]+、',
            r'^\d+\.\d+\.\d+\.\d+',
            r'^\d+\.\d+\.\d+',
            r'^\d+\.\d+',
            r'^\d+[\.、]',
        ]
        return any(re.match(pattern, text) for pattern in heading_patterns)

    def _detect_heading_level(self, text: str) -> int:
        """检测标题层级"""
        if re.match(r'^第[一二三四五六七八九十百千]+章|^第\d+章|^[一二三四五六七八九十百千]+、', text):
            return 1
        elif re.match(r'^\d+\.\d+\.\d+\.\d+', text):
            return 4
        elif re.match(r'^\d+\.\d+\.\d+', text):
            return 3
        elif re.match(r'^\d+\.\d+', text):
            return 2
        elif re.match(r'^\d+[\.、]', text):
            return 1
        return 0


def parse_document(file_content: bytes, filename: str, config: dict = None) -> ParsedDocument:
    """便捷函数：解析文档"""
    parser = DocumentParser(config)
    return parser.parse(file_content, filename)
