"""
学术论文格式配置 - 北京第二外国语学院本科生毕业论文格式规范
所有排版规则模板化配置，后续修改只需更新此JSON
"""

# 学校论文格式配置
THESIS_FORMAT_CONFIG = {
    "school": "北京第二外国语学院",
    "document_type": "本科生毕业论文",
    "version": "1.0.0",

    # 页面设置
    "page": {
        "margin": [2.54, 2.54, 2.54, 2.54],  # 上下左右边距（厘米）
        "paper": "A4",
        "orientation": "portrait",
        "header_distance": 1.5,  # 页眉距边界
        "footer_distance": 1.75,  # 页脚距边界
    },

    # 字体设置
    "fonts": {
        "chinese": "宋体",
        "english": "Times New Roman",
        "default_size": 12,  # 小四号
        "default_size_pt": 12,  # 磅值
    },

    # 标题层级格式（章、节、条、款）
    "headings": {
        "L1": {  # 一级标题：章
            "name": "Heading 1",
            "size": 16,  # 三号
            "bold": True,
            "align": "center",
            "spacing_before": 24,  # 段前间距（磅）
            "spacing_after": 12,  # 段后间距（磅）
            "line_spacing": 1.5,
            "font_cn": "黑体",
            "font_en": "Times New Roman",
            "keep_with_next": True,
            "page_break_before": False,
        },
        "L2": {  # 二级标题：节
            "name": "Heading 2",
            "size": 14,  # 四号
            "bold": True,
            "align": "left",
            "spacing_before": 18,
            "spacing_after": 12,
            "line_spacing": 1.5,
            "font_cn": "黑体",
            "font_en": "Times New Roman",
            "keep_with_next": True,
        },
        "L3": {  # 三级标题：条
            "name": "Heading 3",
            "size": 12,  # 小四
            "bold": True,
            "align": "left",
            "spacing_before": 12,
            "spacing_after": 6,
            "line_spacing": 1.5,
            "font_cn": "黑体",
            "font_en": "Times New Roman",
            "keep_with_next": True,
        },
        "L4": {  # 四级标题：款
            "name": "Heading 4",
            "size": 12,
            "bold": False,
            "align": "left",
            "spacing_before": 6,
            "spacing_after": 6,
            "line_spacing": 1.5,
            "font_cn": "宋体",
            "font_en": "Times New Roman",
        },
    },

    # 正文格式
    "body": {
        "size": 12,
        "line_spacing": 1.5,  # 1.5倍行距
        "align": "justify",  # 两端对齐
        "indent_first": 2,  # 首行缩进2字符
        "spacing_before": 0,
        "spacing_after": 0,
        "font_cn": "宋体",
        "font_en": "Times New Roman",
    },

    # 摘要格式
    "abstract": {
        "title_size": 16,
        "title_bold": True,
        "title_align": "center",
        "body_size": 12,
        "body_line_spacing": 1.5,
        "body_indent_first": 2,
        "keywords_prefix": "关键词：",
        "keywords_bold": True,
    },

    # 目录格式
    "toc": {
        "title_size": 16,
        "title_bold": True,
        "title_align": "center",
        "levels": 3,  # 目录显示层级
        "leader": "....",  # 引导符
        "toc_code": r'TOC \o "1-3" \h \z \u',  # Word目录域代码
    },

    # 页眉页脚
    "header_footer": {
        "header_enabled": True,
        "header_content": "北京第二外国语学院本科生毕业论文",
        "header_align": "center",
        "header_font_size": 10.5,  # 五号
        "footer_enabled": True,
        "footer_page_number": True,
        "footer_align": "center",
        "footer_font_size": 10.5,
        "different_first_page": True,  # 首页不同
    },

    # 图表格式
    "figures_tables": {
        "caption_position": "bottom",  # 图题在下方
        "table_caption_position": "top",  # 表题在上方
        "caption_size": 10.5,  # 五号
        "caption_align": "center",
        "caption_prefix_figure": "图",
        "caption_prefix_table": "表",
        "number_style": "chapter-sequential",  # 如：图1-1
    },

    # 参考文献格式
    "references": {
        "format": "GB/T 7714-2015",
        "title_size": 16,
        "title_align": "center",
        "title_bold": True,
        "body_size": 10.5,  # 五号
        "body_line_spacing": 1.5,
        "indent_hanging": 0.75,  # 悬挂缩进（厘米）
        "number_style": "bracket",  # [1] 格式
    },

    # 封面信息（留空，由用户填写）
    "cover": {
        "enabled": False,  # 不自动处理封面
        "fields": ["论文题目", "学院", "专业", "学号", "姓名", "指导教师", "完成日期"],
    },

    # 特殊段落识别规则
    "recognition_rules": {
        "chapter_patterns": [
            r"^第[一二三四五六七八九十百千]+章",  # 第一章
            r"^第\d+章",  # 第1章
            r"^[\d一二三四五六七八九十百千]+、",  # 一、
            r"^\d+\s+[\u4e00-\u9fa5]",  # 1 绪论
        ],
        "section_patterns": [
            r"^\d+\.\d+",  # 1.1
            r"^[（(]\d+[)）]",  # （1）
        ],
        "subsection_patterns": [
            r"^\d+\.\d+\.\d+",  # 1.1.1
        ],
        "abstract_patterns": [
            r"^摘\s*要",
            r"^Abstract",
            r"^关键词",
            r"^Key\s*words",
        ],
        "reference_patterns": [
            r"^参考文献",
            r"^References",
        ],
        "appendix_patterns": [
            r"^附录",
            r"^Appendix",
        ],
        "acknowledgement_patterns": [
            r"^致谢",
            r"^Acknowledgements",
        ],
    },

    # 处理选项
    "processing_options": {
        "auto_fix_punctuation": True,  # 自动修正标点符号
        "auto_fix_whitespace": True,  # 自动修正空白字符
        "auto_merge_breaks": True,  # 自动合并异常换行
        "normalize_fullwidth": True,  # 全半角统一
        "preserve_original_images": True,  # 保留原始图片
        "ocr_for_formulas": True,  # 公式OCR识别（仅提示）
        "confidence_threshold": 0.8,  # LLM置信度阈值
        "max_uncertain_paragraphs": 5,  # 最大允许歧义段落数
        "max_missing_refs": 3,  # 最大允许缺失参考文献数
    },
}

# 字号对照表（磅值）
FONT_SIZE_MAP = {
    "初号": 42,
    "小初": 36,
    "一号": 26,
    "小一": 24,
    "二号": 22,
    "小二": 18,
    "三号": 16,
    "小三": 15,
    "四号": 14,
    "小四": 12,
    "五号": 10.5,
    "小五": 9,
    "六号": 7.5,
    "小六": 6.5,
}

# 中文字符宽度系数（用于缩进计算）
CHINESE_CHAR_WIDTH = 0.5  # 厘米/字符（宋体12磅时约0.5cm）


def get_config():
    """获取格式配置"""
    return THESIS_FORMAT_CONFIG


def get_font_size_pt(size_name_or_pt):
    """获取字体磅值"""
    if isinstance(size_name_or_pt, (int, float)):
        return float(size_name_or_pt)
    return FONT_SIZE_MAP.get(size_name_or_pt, 12)
