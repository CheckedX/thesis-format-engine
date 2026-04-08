"""
数据模型定义 - Pydantic模型用于LLM输出验证和API响应
"""

from typing import List, Optional, Dict, Any, Literal
from pydantic import BaseModel, Field
from enum import Enum


class HeadingLevel(str, Enum):
    """标题层级"""
    L1 = "L1"  # 章
    L2 = "L2"  # 节
    L3 = "L3"  # 条
    L4 = "L4"  # 款
    BODY = "BODY"  # 正文
    ABSTRACT = "ABSTRACT"  # 摘要
    ABSTRACT_TITLE = "ABSTRACT_TITLE"  # 摘要标题
    KEYWORDS = "KEYWORDS"  # 关键词
    REFERENCE = "REFERENCE"  # 参考文献
    REFERENCE_TITLE = "REFERENCE_TITLE"  # 参考文献标题
    CAPTION = "CAPTION"  # 图表题注
    TOC = "TOC"  # 目录
    TOC_TITLE = "TOC_TITLE"  # 目录标题
    UNCERTAIN = "UNCERTAIN"  # 不确定
    SKIP = "SKIP"  # 跳过（空行等）


class ParagraphType(str, Enum):
    """段落类型"""
    TEXT = "text"
    HEADING = "heading"
    ABSTRACT = "abstract"
    KEYWORDS = "keywords"
    REFERENCE = "reference"
    FIGURE_CAPTION = "figure_caption"
    TABLE_CAPTION = "table_caption"
    TOC_ENTRY = "toc_entry"
    LIST_ITEM = "list_item"
    FORMULA = "formula"
    CODE = "code"
    TABLE_CONTENT = "table_content"
    EMPTY = "empty"


class ParagraphInfo(BaseModel):
    """段落信息"""
    index: int = Field(..., description="段落索引")
    original_text: str = Field(..., description="原始文本")
    cleaned_text: str = Field(..., description="清洗后的文本")
    heading_level: HeadingLevel = Field(..., description="标题层级")
    paragraph_type: ParagraphType = Field(..., description="段落类型")
    confidence: float = Field(1.0, ge=0.0, le=1.0, description="置信度")
    original_style: Optional[Dict[str, Any]] = Field(None, description="原始样式信息")
    is_numbered: bool = Field(False, description="是否有编号")
    number: Optional[str] = Field(None, description="编号内容")
    has_formula: bool = Field(False, description="是否包含公式")
    has_image: bool = Field(False, description="是否包含图片")
    is_uncertain: bool = Field(False, description="是否为不确定段落")
    uncertain_reason: Optional[str] = Field(None, description="不确定原因")


class ReferenceEntry(BaseModel):
    """参考文献条目"""
    index: int = Field(..., description="序号")
    original_text: str = Field(..., description="原始文本")
    cleaned_text: str = Field(..., description="清洗后的文本")
    authors: Optional[str] = Field(None, description="作者")
    title: Optional[str] = Field(None, description="标题")
    source: Optional[str] = Field(None, description="来源/期刊")
    year: Optional[str] = Field(None, description="年份")
    volume: Optional[str] = Field(None, description="卷号")
    issue: Optional[str] = Field(None, description="期号")
    pages: Optional[str] = Field(None, description="页码")
    doi: Optional[str] = Field(None, description="DOI")
    url: Optional[str] = Field(None, description="URL")
    ref_type: Optional[str] = Field(None, description="文献类型")
    is_complete: bool = Field(False, description="是否完整")
    missing_fields: List[str] = Field(default_factory=list, description="缺失字段")
    formatted_text: Optional[str] = Field(None, description="格式化后的文本")


class TOCEntry(BaseModel):
    """目录条目"""
    level: int = Field(..., ge=1, le=4, description="层级")
    text: str = Field(..., description="标题文本")
    original_pos: int = Field(..., description="原文位置索引")
    heading_level: HeadingLevel = Field(..., description="标题层级类型")
    page_number: Optional[int] = Field(None, description="页码")


class StructureAnalysis(BaseModel):
    """文档结构分析结果"""
    title: Optional[str] = Field(None, description="论文标题")
    has_abstract: bool = Field(False, description="是否有摘要")
    has_english_abstract: bool = Field(False, description="是否有英文摘要")
    has_toc: bool = Field(False, description="是否有目录")
    has_references: bool = Field(False, description="是否有参考文献")
    total_paragraphs: int = Field(0, description="总段落数")
    heading_count: Dict[str, int] = Field(default_factory=dict, description="各层级标题数量")
    uncertain_paragraphs: List[int] = Field(default_factory=list, description="不确定段落索引")
    paragraphs: List[ParagraphInfo] = Field(default_factory=list, description="段落列表")
    toc_entries: List[TOCEntry] = Field(default_factory=list, description="目录条目")
    references: List[ReferenceEntry] = Field(default_factory=list, description="参考文献列表")


class ProcessingStage(str, Enum):
    """处理阶段"""
    UPLOADED = "uploaded"
    PARSING = "parsing"
    CLEANING = "cleaning"
    ANALYZING = "analyzing"
    FORMATTING = "formatting"
    GENERATING = "generating"
    COMPLETED = "completed"
    FAILED = "failed"


class ProcessingStatus(BaseModel):
    """处理状态"""
    task_id: str = Field(..., description="任务ID")
    stage: ProcessingStage = Field(..., description="当前阶段")
    progress: float = Field(0.0, ge=0.0, le=100.0, description="进度百分比")
    message: str = Field("", description="状态消息")
    detail_log: List[str] = Field(default_factory=list, description="详细日志")
    created_at: str = Field(..., description="创建时间")
    updated_at: str = Field(..., description="更新时间")
    error_message: Optional[str] = Field(None, description="错误信息")


class FormatChange(BaseModel):
    """格式变更记录"""
    paragraph_index: int = Field(..., description="段落索引")
    change_type: str = Field(..., description="变更类型")
    description: str = Field(..., description="变更描述")
    before: Optional[str] = Field(None, description="变更前")
    after: Optional[str] = Field(None, description="变更后")
    severity: Literal["info", "warning", "error"] = Field("info", description="严重程度")


class FormatReport(BaseModel):
    """格式调整报告"""
    task_id: str = Field(..., description="任务ID")
    original_filename: str = Field(..., description="原始文件名")
    structure_changes: List[FormatChange] = Field(default_factory=list, description="结构变更")
    style_changes: List[FormatChange] = Field(default_factory=list, description="样式变更")
    reference_changes: List[FormatChange] = Field(default_factory=list, description="参考文献变更")
    uncertain_items: List[FormatChange] = Field(default_factory=list, description="不确定项目")
    warnings: List[str] = Field(default_factory=list, description="警告信息")
    stats: Dict[str, Any] = Field(default_factory=dict, description="统计信息")
    needs_review: bool = Field(False, description="是否需要人工复核")
    review_reasons: List[str] = Field(default_factory=list, description="需要复核的原因")


class ProcessingResult(BaseModel):
    """处理结果"""
    task_id: str = Field(..., description="任务ID")
    success: bool = Field(..., description="是否成功")
    message: str = Field(..., description="结果消息")
    output_filename: Optional[str] = Field(None, description="输出文件名")
    report_filename: Optional[str] = Field(None, description="报告文件名")
    structure_analysis: Optional[StructureAnalysis] = Field(None, description="结构分析结果")
    format_report: Optional[FormatReport] = Field(None, description="格式报告")
    download_urls: Optional[Dict[str, str]] = Field(None, description="下载链接")


class LLMParagraphAnalysis(BaseModel):
    """LLM段落分析输出格式"""
    paragraphs: List[Dict[str, Any]] = Field(
        ...,
        description="段落分析列表",
        json_schema_extra={
            "example": [
                {
                    "index": 0,
                    "heading_level": "L1",
                    "paragraph_type": "heading",
                    "confidence": 0.95,
                    "is_uncertain": False,
                    "uncertain_reason": None
                }
            ]
        }
    )


class LLMReferenceAnalysis(BaseModel):
    """LLM参考文献分析输出格式"""
    references: List[Dict[str, Any]] = Field(
        ...,
        description="参考文献分析列表",
        json_schema_extra={
            "example": [
                {
                    "index": 1,
                    "authors": "张三, 李四",
                    "title": "论文标题",
                    "source": "期刊名称",
                    "year": "2024",
                    "volume": "10",
                    "issue": "2",
                    "pages": "100-110",
                    "ref_type": "journal",
                    "is_complete": True,
                    "missing_fields": []
                }
            ]
        }
    )


class LLMStructureAnalysis(BaseModel):
    """LLM文档结构分析输出格式"""
    title: Optional[str] = Field(None, description="论文标题")
    has_abstract: bool = Field(False, description="是否有摘要")
    has_english_abstract: bool = Field(False, description="是否有英文摘要")
    has_toc: bool = Field(False, description="是否有目录")
    has_references: bool = Field(False, description="是否有参考文献")
    total_headings: int = Field(0, description="标题总数")
    toc_entries: List[Dict[str, Any]] = Field(default_factory=list, description="目录条目")
    uncertain_indices: List[int] = Field(default_factory=list, description="不确定段落索引")
