"""
文档预处理模块
负责：字符清洗、全半角统一、异常换行合并、中文标点标准化
"""

import re
import unicodedata
from typing import List, Tuple
from dataclasses import dataclass


@dataclass
class TextBlock:
    """文本块"""
    original_text: str
    cleaned_text: str
    block_type: str = "paragraph"
    is_empty: bool = False


class DocumentPreprocessor:
    """文档预处理器"""

    # 全角字符映射
    FULLWIDTH_TO_HALFWIDTH = {
        # 全角数字
        '０': '0', '１': '1', '２': '2', '３': '3', '４': '4',
        '５': '5', '６': '6', '７': '7', '８': '8', '９': '9',
        # 全角英文字母
        'ａ': 'a', 'ｂ': 'b', 'ｃ': 'c', 'ｄ': 'd', 'ｅ': 'e',
        'ｆ': 'f', 'ｇ': 'g', 'ｈ': 'h', 'ｉ': 'i', 'ｊ': 'j',
        'ｋ': 'k', 'ｌ': 'l', 'ｍ': 'm', 'ｎ': 'n', 'ｏ': 'o',
        'ｐ': 'p', 'ｑ': 'q', 'ｒ': 'r', 'ｓ': 's', 'ｔ': 't',
        'ｕ': 'u', 'ｖ': 'v', 'ｗ': 'w', 'ｘ': 'x', 'ｙ': 'y',
        'ｚ': 'z',
        'Ａ': 'A', 'Ｂ': 'B', 'Ｃ': 'C', 'Ｄ': 'D', 'Ｅ': 'E',
        'Ｆ': 'F', 'Ｇ': 'G', 'Ｈ': 'H', 'Ｉ': 'I', 'Ｊ': 'J',
        'Ｋ': 'K', 'Ｌ': 'L', 'Ｍ': 'M', 'Ｎ': 'N', 'Ｏ': 'O',
        'Ｐ': 'P', 'Ｑ': 'Q', 'Ｒ': 'R', 'Ｓ': 'S', 'Ｔ': 'T',
        'Ｕ': 'U', 'Ｖ': 'V', 'Ｗ': 'W', 'Ｘ': 'X', 'Ｙ': 'Y',
        'Ｚ': 'Z',
        # 全角标点（保留中文标点，但统一格式）
        '，': '，', '。': '。', '！': '！', '？': '？',
        '；': '；', '：': '：', '（': '（', '）': '）',
        '【': '【', '】': '】', '「': '「', '」': '」',
        '『': '『', '』': '』', '"': '"', '"': '"',
        "'": "'", "'": "'",
        '—': '——',  # 统一为两个字符的破折号
        '…': '……',  # 统一为两个字符的省略号
        '·': '·',   # 中点
        ' ': ' ',   # 全角空格转半角
    }

    # 中文标点规范化映射
    PUNCTUATION_NORMALIZE = {
        # 英文标点转中文标点（用于中文文本）
        ',': '，',
        '.': '。',
        '!': '！',
        '?': '？',
        ';': '；',
        ':': '：',
        '(': '（',
        ')': '）',
        '[': '【',
        ']': '】',
        '<': '《',
        '>': '》',
        # 多个连续标点规范化
        '。。': '。',
        '，，': '，',
        '！！': '！',
        '？？': '？',
        '；；': '；',
        '：：': '：',
    }

    # 章节编号模式
    CHAPTER_PATTERNS = [
        (r'^第[一二三四五六七八九十百千]+章', 'chinese_chapter'),
        (r'^第\d+章', 'digit_chapter'),
        (r'^[一二三四五六七八九十百千]+、', 'chinese_section'),
        (r'^\d+\.\d+\.\d+\.\d+', 'level4_number'),
        (r'^\d+\.\d+\.\d+', 'level3_number'),
        (r'^\d+\.\d+', 'level2_number'),
        (r'^\d+[\.、]', 'level1_number'),
        (r'^[（(]\d+[)）]', 'bracket_number'),
        (r'^[（(][一二三四五六七八九十][)）]', 'chinese_bracket'),
    ]

    def __init__(self, config: dict = None):
        self.config = config or {}
        self.options = self.config.get('processing_options', {})

    def preprocess(self, text: str) -> str:
        """
        主预处理函数
        """
        if not text or not text.strip():
            return ""

        # 1. 清理隐藏字符
        text = self._clean_hidden_chars(text)

        # 2. 统一换行符
        text = self._normalize_line_endings(text)

        # 3. 全半角统一
        if self.options.get('normalize_fullwidth', True):
            text = self._normalize_fullwidth(text)

        # 4. 中文标点标准化
        if self.options.get('auto_fix_punctuation', True):
            text = self._normalize_punctuation(text)

        # 5. 清理多余空白
        text = self._clean_whitespace(text)

        # 6. 合并异常换行
        if self.options.get('auto_merge_breaks', True):
            text = self._merge_line_breaks(text)

        return text.strip()

    def _clean_hidden_chars(self, text: str) -> str:
        """清理隐藏字符"""
        # 删除控制字符（保留换行符）
        cleaned = []
        for char in text:
            cat = unicodedata.category(char)
            # 保留正常字符、中文、换行符
            if cat.startswith('C') and char not in '\n\r\t':
                continue
            # 删除零宽字符
            if char in '\u200b\u200c\u200d\ufeff\u2060\u180e':
                continue
            cleaned.append(char)
        return ''.join(cleaned)

    def _normalize_line_endings(self, text: str) -> str:
        """统一换行符为\n"""
        return text.replace('\r\n', '\n').replace('\r', '\n')

    def _normalize_fullwidth(self, text: str) -> str:
        """全半角统一"""
        result = []
        for char in text:
            if char in self.FULLWIDTH_TO_HALFWIDTH:
                result.append(self.FULLWIDTH_TO_HALFWIDTH[char])
            else:
                result.append(char)
        return ''.join(result)

    def _normalize_punctuation(self, text: str) -> str:
        """中文标点标准化"""
        # 处理连续标点
        for old, new in self.PUNCTUATION_NORMALIZE.items():
            text = text.replace(old, new)

        # 智能标点转换：根据上下文判断中英文
        result = []
        for i, char in enumerate(text):
            # 检查是否在英文单词中间
            if char in ',.!?;:\'"':
                # 检查前后字符
                prev_char = text[i-1] if i > 0 else ''
                next_char = text[i+1] if i < len(text)-1 else ''

                # 如果周围有英文字母或数字，保留英文标点
                is_english_context = (
                    (prev_char and prev_char.isascii() and prev_char.isalnum()) or
                    (next_char and next_char.isascii() and next_char.isalnum())
                )

                if not is_english_context and char in self.PUNCTUATION_NORMALIZE:
                    result.append(self.PUNCTUATION_NORMALIZE[char])
                else:
                    result.append(char)
            else:
                result.append(char)

        return ''.join(result)

    def _clean_whitespace(self, text: str) -> str:
        """清理多余空白"""
        # 删除行首行尾空白
        lines = text.split('\n')
        cleaned_lines = []
        for line in lines:
            # 将多个连续空格合并为1个
            line = re.sub(r' +', ' ', line)
            cleaned_lines.append(line.strip())
        return '\n'.join(cleaned_lines)

    def _merge_line_breaks(self, text: str) -> str:
        """合并异常换行"""
        lines = text.split('\n')
        merged = []
        buffer = ""

        for i, line in enumerate(lines):
            stripped = line.strip()

            # 空行直接保留
            if not stripped:
                if buffer:
                    merged.append(buffer)
                    buffer = ""
                merged.append("")
                continue

            # 检查是否是章节标题行
            is_heading = any(
                re.match(pattern, stripped)
                for pattern, _ in self.CHAPTER_PATTERNS
            )

            # 检查是否是特殊段落开头
            is_special_start = any([
                stripped.startswith(('关键词', 'Key', '摘要', 'Abstract',
                                     '参考文献', '致谢', '附录')),
                re.match(r'^[图表]\d+', stripped),
            ])

            # 检查是否是列表项
            is_list_item = re.match(r'^[\(\（]?[\d一二三四五六七八九十][\)\）\.、]', stripped)

            if is_heading or is_special_start or is_list_item:
                # 先输出缓冲区
                if buffer:
                    merged.append(buffer)
                    buffer = ""
                merged.append(line)
            else:
                # 检查是否需要合并到前一行
                # 如果当前行很短（可能是断行）且不是新段落
                if buffer:
                    # 检查是否应该合并
                    prev_ends_with_punct = buffer[-1] in '。！？；：.!?;:"'
                    current_starts_with_space = line.startswith(' ')

                    if not prev_ends_with_punct and len(line) < 20 and not current_starts_with_space:
                        # 可能是异常换行，合并
                        buffer = buffer + line
                    else:
                        merged.append(buffer)
                        buffer = line
                else:
                    buffer = line

        # 处理最后的缓冲区
        if buffer:
            merged.append(buffer)

        return '\n'.join(merged)

    def split_paragraphs(self, text: str) -> List[TextBlock]:
        """将文本分割为段落"""
        paragraphs = text.split('\n')
        blocks = []

        for para in paragraphs:
            cleaned = self.preprocess(para)
            block = TextBlock(
                original_text=para,
                cleaned_text=cleaned,
                block_type="paragraph",
                is_empty=not cleaned.strip()
            )
            blocks.append(block)

        return blocks

    def detect_paragraph_type(self, text: str) -> Tuple[str, dict]:
        """
        检测段落类型
        返回: (type, metadata)
        """
        text = text.strip()
        if not text:
            return "empty", {}

        # 检查章节标题
        for pattern, ptype in self.CHAPTER_PATTERNS:
            match = re.match(pattern, text)
            if match:
                return "heading", {
                    "heading_type": ptype,
                    "number": match.group(),
                    "level": self._get_heading_level(ptype)
                }

        # 检查摘要
        if re.match(r'^摘\s*要', text):
            return "abstract_title", {}
        if re.match(r'^Abstract', text, re.IGNORECASE):
            return "abstract_title_en", {}

        # 检查关键词
        if re.match(r'^关键词', text):
            return "keywords", {}
        if re.match(r'^Key\s*words', text, re.IGNORECASE):
            return "keywords_en", {}

        # 检查参考文献
        if re.match(r'^参考文献', text):
            return "reference_title", {}
        if re.match(r'^References', text, re.IGNORECASE):
            return "reference_title_en", {}

        # 检查图表标题
        if re.match(r'^图\d+', text) or re.match(r'^Figure\s*\d+', text, re.IGNORECASE):
            return "figure_caption", {}
        if re.match(r'^表\d+', text) or re.match(r'^Table\s*\d+', text, re.IGNORECASE):
            return "table_caption", {}

        # 检查是否是参考文献条目（以[数字]开头）
        if re.match(r'^\[\d+\]', text):
            return "reference_entry", {}

        # 检查公式
        if self._is_likely_formula(text):
            return "formula", {}

        return "text", {}

    def _get_heading_level(self, ptype: str) -> int:
        """根据标题类型获取层级"""
        level_map = {
            'chinese_chapter': 1,
            'digit_chapter': 1,
            'chinese_section': 1,
            'level1_number': 1,
            'level2_number': 2,
            'level3_number': 3,
            'level4_number': 4,
            'bracket_number': 2,
            'chinese_bracket': 2,
        }
        return level_map.get(ptype, 0)

    def _is_likely_formula(self, text: str) -> bool:
        """判断是否可能是公式"""
        formula_indicators = [
            r'[=+\-*/^_{}]',  # 数学符号
            r'\\[a-zA-Z]+',    # LaTeX命令
            r'\$[^$]+\$',      # 行内公式
            r'[α-ωΑ-Ω]',       # 希腊字母
            r'[∫∑∏√∂∞]',       # 数学符号
        ]
        return any(re.search(pattern, text) for pattern in formula_indicators)


def preprocess_document(text: str, config: dict = None) -> str:
    """
    预处理文档的便捷函数
    """
    preprocessor = DocumentPreprocessor(config)
    return preprocessor.preprocess(text)
