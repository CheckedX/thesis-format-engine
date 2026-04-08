"""
格式渲染引擎
根据LLM输出的JSON，调用python-docx逐段应用样式、插入目录域代码
"""

import io
import re
from typing import List, Dict, Any, Optional
from dataclasses import dataclass
from datetime import datetime

try:
    from docx import Document
    from docx.shared import Pt, Inches, Cm, RGBColor
    from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
    from docx.enum.style import WD_STYLE_TYPE
    from docx.oxml.ns import qn, nsdecls
    from docx.oxml import parse_xml
    DOCX_AVAILABLE = True
except ImportError:
    DOCX_AVAILABLE = False

from config import get_config, get_font_size_pt, CHINESE_CHAR_WIDTH
from models import ParagraphInfo, ReferenceEntry, TOCEntry, HeadingLevel


@dataclass
class RenderContext:
    """渲染上下文"""
    config: Dict[str, Any]
    doc: Any  # Document对象
    current_page: int = 1
    toc_entries: List[TOCEntry] = None

    def __post_init__(self):
        if self.toc_entries is None:
            self.toc_entries = []


class DocumentRenderer:
    """文档渲染器"""

    def __init__(self, config: dict = None):
        self.config = config or get_config()
        if not DOCX_AVAILABLE:
            raise ImportError("python-docx 未安装")

    def render(self, paragraphs: List[Dict[str, Any]], title: str = None) -> Document:
        """
        渲染文档
        """
        doc = Document()
        ctx = RenderContext(config=self.config, doc=doc)

        # 1. 设置页面格式
        self._setup_page_format(doc)

        # 2. 设置样式
        self._setup_styles(doc)

        # 3. 插入目录（在文档开头）
        self._insert_toc_placeholder(doc)

        # 4. 渲染各段落
        for para_data in paragraphs:
            self._render_paragraph(doc, para_data, ctx)

        # 5. 添加页眉页脚
        self._setup_header_footer(doc)

        return doc

    def _setup_page_format(self, doc: Document):
        """设置页面格式"""
        page_config = self.config.get('page', {})
        margins = page_config.get('margin', [2.54, 2.54, 2.54, 2.54])

        # 设置页边距
        sections = doc.sections
        for section in sections:
            section.top_margin = Cm(margins[0])
            section.bottom_margin = Cm(margins[1])
            section.left_margin = Cm(margins[2])
            section.right_margin = Cm(margins[3])

            # 设置页眉页脚距离
            header_dist = page_config.get('header_distance', 1.5)
            footer_dist = page_config.get('footer_distance', 1.75)
            section.header_distance = Cm(header_dist)
            section.footer_distance = Cm(footer_dist)

    def _setup_styles(self, doc: Document):
        """设置文档样式"""
        fonts = self.config.get('fonts', {})
        headings = self.config.get('headings', {})

        # 设置Normal样式（正文）
        style = doc.styles['Normal']
        font = style.font
        font.name = fonts.get('english', 'Times New Roman')
        font.size = Pt(fonts.get('default_size', 12))
        style.element.rPr.rFonts.set(qn('w:eastAsia'), fonts.get('chinese', '宋体'))

        # 设置各标题样式
        for level_key, level_config in headings.items():
            style_name = level_config.get('name', f'Heading {level_key[-1]}')
            try:
                style = doc.styles[style_name]
            except KeyError:
                continue

            font = style.font
            font.name = level_config.get('font_en', 'Times New Roman')
            font.size = Pt(level_config.get('size', 12))
            font.bold = level_config.get('bold', False)
            style.element.rPr.rFonts.set(qn('w:eastAsia'), level_config.get('font_cn', '黑体'))

            # 段落格式
            para_format = style.paragraph_format
            para_format.space_before = Pt(level_config.get('spacing_before', 0))
            para_format.space_after = Pt(level_config.get('spacing_after', 0))
            para_format.line_spacing = level_config.get('line_spacing', 1.5)

            # 对齐方式
            align = level_config.get('align', 'left')
            if align == 'center':
                para_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
            elif align == 'right':
                para_format.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            elif align == 'justify':
                para_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            else:
                para_format.alignment = WD_ALIGN_PARAGRAPH.LEFT

    def _insert_toc_placeholder(self, doc: Document):
        """插入目录占位符"""
        toc_config = self.config.get('toc', {})

        # 添加"目录"标题
        toc_title = doc.add_paragraph()
        toc_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = toc_title.add_run('目  录')
        run.font.size = Pt(toc_config.get('title_size', 16))
        run.font.bold = toc_config.get('title_bold', True)
        run.font.name = 'Times New Roman'
        run.element.rPr.rFonts.set(qn('w:eastAsia'), '黑体')

        # 添加空行
        doc.add_paragraph()

        # 插入目录域代码
        # 注意：这里添加的是占位符文本，实际目录需要用户在Word中按F9更新
        para = doc.add_paragraph()
        run = para.add_run('（请在此处按 F9 更新目录）')
        run.font.color.rgb = RGBColor(128, 128, 128)
        run.font.size = Pt(10)

        # 尝试添加真正的TOC域（需要较复杂的OOXML操作）
        self._add_toc_field(doc)

        # 添加分页符
        doc.add_page_break()

    def _add_toc_field(self, doc: Document):
        """添加TOC域代码"""
        try:
            # 创建TOC域的XML
            toc_xml = r'''
            <w:p xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
                <w:pPr>
                    <w:pStyle w:val="TOC1"/>
                </w:pPr>
                <w:r>
                    <w:fldChar w:fldCharType="begin"/>
                </w:r>
                <w:r>
                    <w:instrText xml:space="preserve"> TOC \o "1-3" \h \z \u </w:instrText>
                </w:r>
                <w:r>
                    <w:fldChar w:fldCharType="separate"/>
                </w:r>
                <w:r>
                    <w:t>（请右键点击此处，选择"更新域"生成目录）</w:t>
                </w:r>
                <w:r>
                    <w:fldChar w:fldCharType="end"/>
                </w:r>
            </w:p>
            '''
            # 解析并添加到文档
            element = parse_xml(toc_xml)
            doc.element.body.append(element)
        except Exception as e:
            print(f"添加TOC域失败: {e}")

    def _render_paragraph(self, doc: Document, para_data: Dict[str, Any], ctx: RenderContext):
        """渲染单个段落"""
        heading_level = para_data.get('heading_level', 'BODY')
        text = para_data.get('text', '').strip()

        if not text:
            return

        # 根据层级选择样式
        if heading_level == 'L1':
            self._render_heading(doc, text, 'L1', WD_STYLE_TYPE.PARAGRAPH)
        elif heading_level == 'L2':
            self._render_heading(doc, text, 'L2', WD_STYLE_TYPE.PARAGRAPH)
        elif heading_level == 'L3':
            self._render_heading(doc, text, 'L3', WD_STYLE_TYPE.PARAGRAPH)
        elif heading_level == 'L4':
            self._render_heading(doc, text, 'L4', WD_STYLE_TYPE.PARAGRAPH)
        elif heading_level == 'ABSTRACT_TITLE':
            self._render_abstract_title(doc, text)
        elif heading_level == 'ABSTRACT':
            self._render_abstract_body(doc, text)
        elif heading_level == 'KEYWORDS':
            self._render_keywords(doc, text)
        elif heading_level == 'REFERENCE_TITLE':
            self._render_reference_title(doc, text)
        elif heading_level == 'REFERENCE':
            self._render_reference_entry(doc, text)
        elif heading_level == 'TOC_TITLE':
            self._render_toc_title(doc, text)
        elif heading_level == 'UNCERTAIN':
            # 不确定段落用正文样式，但添加标记
            self._render_uncertain(doc, text)
        else:
            # 默认正文
            self._render_body(doc, text)

    def _render_heading(self, doc: Document, text: str, level: str, style_type):
        """渲染标题"""
        headings_config = self.config.get('headings', {})
        level_config = headings_config.get(level, {})

        # 获取对应Word样式
        style_map = {'L1': 'Heading 1', 'L2': 'Heading 2', 'L3': 'Heading 3', 'L4': 'Heading 4'}
        style_name = style_map.get(level, 'Normal')

        para = doc.add_paragraph(style=style_name)

        # 如果样式应用失败，手动设置格式
        if para.style.name != style_name:
            run = para.add_run(text)
            run.font.size = Pt(level_config.get('size', 12))
            run.font.bold = level_config.get('bold', False)
            run.font.name = level_config.get('font_en', 'Times New Roman')
            run.element.rPr.rFonts.set(qn('w:eastAsia'), level_config.get('font_cn', '黑体'))

            # 对齐
            align = level_config.get('align', 'left')
            if align == 'center':
                para.alignment = WD_ALIGN_PARAGRAPH.CENTER
        else:
            para.add_run(text)

    def _render_body(self, doc: Document, text: str):
        """渲染正文"""
        body_config = self.config.get('body', {})

        para = doc.add_paragraph()

        # 设置首行缩进（2字符）
        indent_chars = body_config.get('indent_first', 2)
        para.paragraph_format.first_line_indent = Cm(indent_chars * CHINESE_CHAR_WIDTH)

        # 行距
        para.paragraph_format.line_spacing = body_config.get('line_spacing', 1.5)

        # 对齐
        align = body_config.get('align', 'justify')
        if align == 'justify':
            para.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        elif align == 'center':
            para.alignment = WD_ALIGN_PARAGRAPH.CENTER

        # 字体
        run = para.add_run(text)
        run.font.size = Pt(body_config.get('size', 12))
        run.font.name = body_config.get('font_en', 'Times New Roman')
        run.element.rPr.rFonts.set(qn('w:eastAsia'), body_config.get('font_cn', '宋体'))

    def _render_abstract_title(self, doc: Document, text: str):
        """渲染摘要标题"""
        abstract_config = self.config.get('abstract', {})

        para = doc.add_paragraph()
        para.alignment = WD_ALIGN_PARAGRAPH.CENTER

        run = para.add_run(text)
        run.font.size = Pt(abstract_config.get('title_size', 16))
        run.font.bold = abstract_config.get('title_bold', True)
        run.font.name = 'Times New Roman'
        run.element.rPr.rFonts.set(qn('w:eastAsia'), '黑体')

    def _render_abstract_body(self, doc: Document, text: str):
        """渲染摘要正文"""
        abstract_config = self.config.get('abstract', {})
        body_config = self.config.get('body', {})

        para = doc.add_paragraph()
        para.paragraph_format.first_line_indent = Cm(
            abstract_config.get('body_indent_first', 2) * CHINESE_CHAR_WIDTH
        )
        para.paragraph_format.line_spacing = abstract_config.get('body_line_spacing', 1.5)

        run = para.add_run(text)
        run.font.size = Pt(abstract_config.get('body_size', 12))
        run.font.name = body_config.get('font_en', 'Times New Roman')
        run.element.rPr.rFonts.set(qn('w:eastAsia'), body_config.get('font_cn', '宋体'))

    def _render_keywords(self, doc: Document, text: str):
        """渲染关键词"""
        abstract_config = self.config.get('abstract', {})
        body_config = self.config.get('body', {})

        para = doc.add_paragraph()
        para.paragraph_format.line_spacing = abstract_config.get('body_line_spacing', 1.5)

        # 关键词前缀
        prefix = abstract_config.get('keywords_prefix', '关键词：')
        run_prefix = para.add_run(prefix)
        run_prefix.font.bold = abstract_config.get('keywords_bold', True)
        run_prefix.font.size = Pt(abstract_config.get('body_size', 12))
        run_prefix.element.rPr.rFonts.set(qn('w:eastAsia'), body_config.get('font_cn', '宋体'))

        # 关键词内容
        keywords_text = text
        if text.startswith(prefix):
            keywords_text = text[len(prefix):]

        run_content = para.add_run(keywords_text)
        run_content.font.size = Pt(abstract_config.get('body_size', 12))
        run_content.element.rPr.rFonts.set(qn('w:eastAsia'), body_config.get('font_cn', '宋体'))

    def _render_reference_title(self, doc: Document, text: str):
        """渲染参考文献标题"""
        ref_config = self.config.get('references', {})

        para = doc.add_paragraph()
        para.alignment = WD_ALIGN_PARAGRAPH.CENTER

        run = para.add_run(text)
        run.font.size = Pt(ref_config.get('title_size', 16))
        run.font.bold = ref_config.get('title_bold', True)
        run.font.name = 'Times New Roman'
        run.element.rPr.rFonts.set(qn('w:eastAsia'), '黑体')

        # 添加分页符（参考文献从新页面开始）
        doc.add_page_break()

    def _render_reference_entry(self, doc: Document, text: str):
        """渲染参考文献条目"""
        ref_config = self.config.get('references', {})
        body_config = self.config.get('body', {})

        para = doc.add_paragraph()

        # 悬挂缩进
        hanging = ref_config.get('indent_hanging', 0.75)
        para.paragraph_format.left_indent = Cm(hanging)
        para.paragraph_format.first_line_indent = Cm(-hanging)

        para.paragraph_format.line_spacing = ref_config.get('body_line_spacing', 1.5)

        run = para.add_run(text)
        run.font.size = Pt(ref_config.get('body_size', 10.5))
        run.font.name = body_config.get('font_en', 'Times New Roman')
        run.element.rPr.rFonts.set(qn('w:eastAsia'), body_config.get('font_cn', '宋体'))

    def _render_toc_title(self, doc: Document, text: str):
        """渲染目录标题"""
        toc_config = self.config.get('toc', {})

        para = doc.add_paragraph()
        para.alignment = WD_ALIGN_PARAGRAPH.CENTER

        run = para.add_run(text)
        run.font.size = Pt(toc_config.get('title_size', 16))
        run.font.bold = toc_config.get('title_bold', True)

    def _render_uncertain(self, doc: Document, text: str):
        """渲染不确定段落（标记为正文但可能有问题）"""
        para = doc.add_paragraph()

        # 添加批注标记（用灰色文字）
        run = para.add_run(text)
        run.font.color.rgb = RGBColor(128, 128, 128)  # 灰色标记

        # 应用正文格式
        body_config = self.config.get('body', {})
        para.paragraph_format.first_line_indent = Cm(
            body_config.get('indent_first', 2) * CHINESE_CHAR_WIDTH
        )
        para.paragraph_format.line_spacing = body_config.get('line_spacing', 1.5)

    def _setup_header_footer(self, doc: Document):
        """设置页眉页脚"""
        header_footer_config = self.config.get('header_footer', {})

        if not header_footer_config.get('header_enabled', False) and \
           not header_footer_config.get('footer_enabled', False):
            return

        sections = doc.sections
        for section in sections:
            # 页眉
            if header_footer_config.get('header_enabled', False):
                header = section.header
                para = header.paragraphs[0] if header.paragraphs else header.add_paragraph()
                para.text = header_footer_config.get('header_content', '')
                para.alignment = WD_ALIGN_PARAGRAPH.CENTER

                # 设置字体
                for run in para.runs:
                    run.font.size = Pt(header_footer_config.get('header_font_size', 10.5))

            # 页脚（页码）
            if header_footer_config.get('footer_enabled', False) and \
               header_footer_config.get('footer_page_number', False):
                footer = section.footer
                para = footer.paragraphs[0] if footer.paragraphs else footer.add_paragraph()
                para.alignment = WD_ALIGN_PARAGRAPH.CENTER

                # 添加页码域
                run = para.add_run()
                run.font.size = Pt(header_footer_config.get('footer_font_size', 10.5))
                # 使用简单的页码文本作为占位符
                para.add_run('（页码）')

    def save_to_bytes(self, doc: Document) -> bytes:
        """将文档保存为字节流"""
        output = io.BytesIO()
        doc.save(output)
        output.seek(0)
        return output.getvalue()


def render_document(paragraphs: List[Dict[str, Any]], title: str = None, config: dict = None) -> bytes:
    """便捷函数：渲染文档并返回字节"""
    renderer = DocumentRenderer(config)
    doc = renderer.render(paragraphs, title)
    return renderer.save_to_bytes(doc)
