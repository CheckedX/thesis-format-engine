"""
差异报告生成器
生成《格式调整报告》用于人工复核
"""

import json
from typing import List, Dict, Any, Optional
from datetime import datetime
from dataclasses import dataclass, asdict

from models import FormatReport, FormatChange, ProcessingResult


class ReportGenerator:
    """报告生成器"""

    def __init__(self, config: dict = None):
        self.config = config or {}

    def generate_report(self,
                       task_id: str,
                       original_filename: str,
                       structure_analysis: Dict[str, Any],
                       format_changes: List[FormatChange],
                       processing_stats: Dict[str, Any]) -> FormatReport:
        """生成格式调整报告"""

        report = FormatReport(
            task_id=task_id,
            original_filename=original_filename,
            structure_changes=[],
            style_changes=[],
            reference_changes=[],
            uncertain_items=[],
            warnings=[],
            stats=processing_stats,
            needs_review=False,
            review_reasons=[]
        )

        # 分类变更
        for change in format_changes:
            if 'heading' in change.change_type.lower():
                report.structure_changes.append(change)
            elif 'reference' in change.change_type.lower():
                report.reference_changes.append(change)
            elif 'style' in change.change_type.lower() or 'font' in change.change_type.lower():
                report.style_changes.append(change)
            else:
                report.style_changes.append(change)

        # 收集不确定项目
        uncertain_paragraphs = structure_analysis.get('uncertain_paragraphs', [])
        for idx in uncertain_paragraphs:
            report.uncertain_items.append(FormatChange(
                paragraph_index=idx,
                change_type='uncertain',
                description=f'第 {idx+1} 段结构类型不确定，需要人工确认',
                severity='warning'
            ))

        # 生成警告信息
        self._generate_warnings(report, structure_analysis, processing_stats)

        # 判断是否需人工复核
        self._determine_review_needed(report, structure_analysis, processing_stats)

        return report

    def _generate_warnings(self, report: FormatReport, structure_analysis: Dict, stats: Dict):
        """生成警告信息"""
        warnings = []

        # 检查不确定段落数量
        uncertain_count = len(structure_analysis.get('uncertain_paragraphs', []))
        max_uncertain = self.config.get('processing_options', {}).get('max_uncertain_paragraphs', 5)
        if uncertain_count > max_uncertain:
            warnings.append(f"发现 {uncertain_count} 处结构不确定的段落，超过阈值（{max_uncertain}），建议仔细核对")

        # 检查参考文献完整性
        refs = structure_analysis.get('references', [])
        incomplete_refs = [r for r in refs if not r.get('is_complete', False)]
        if incomplete_refs:
            warnings.append(f"发现 {len(incomplete_refs)} 条不完整的参考文献，已标记为[待补充]")

        # 检查标题层级连续性
        heading_count = structure_analysis.get('heading_count', {})
        levels = ['L1', 'L2', 'L3']
        for i in range(len(levels) - 1):
            current = heading_count.get(levels[i], 0)
            next_level = heading_count.get(levels[i+1], 0)
            if current == 0 and next_level > 0:
                warnings.append(f"检测到{levels[i+1]}级标题存在但无{levels[i]}级标题，可能存在层级跳跃")

        # 检查摘要
        if not structure_analysis.get('has_abstract', False):
            warnings.append("未检测到摘要部分，请确认是否需要添加")

        # 检查参考文献
        if not structure_analysis.get('has_references', False):
            warnings.append("未检测到参考文献部分，请确认是否完整")

        report.warnings = warnings

    def _determine_review_needed(self, report: FormatReport, structure_analysis: Dict, stats: Dict):
        """判断是否需要人工复核"""
        review_reasons = []

        # 条件1：不确定段落过多
        uncertain_count = len(structure_analysis.get('uncertain_paragraphs', []))
        max_uncertain = self.config.get('processing_options', {}).get('max_uncertain_paragraphs', 5)
        if uncertain_count > max_uncertain:
            review_reasons.append(f"不确定段落数量({uncertain_count})超过阈值({max_uncertain})")
            report.needs_review = True

        # 条件2：参考文献缺失过多
        refs = structure_analysis.get('references', [])
        incomplete_count = len([r for r in refs if not r.get('is_complete', False)])
        max_missing = self.config.get('processing_options', {}).get('max_missing_refs', 3)
        if incomplete_count > max_missing:
            review_reasons.append(f"不完整参考文献数量({incomplete_count})超过阈值({max_missing})")
            report.needs_review = True

        # 条件3：置信度过低
        confidence = stats.get('avg_confidence', 1.0)
        confidence_threshold = self.config.get('processing_options', {}).get('confidence_threshold', 0.8)
        if confidence < confidence_threshold:
            review_reasons.append(f"平均置信度({confidence:.2f})低于阈值({confidence_threshold})")
            report.needs_review = True

        # 条件4：存在结构层级跳跃
        heading_count = structure_analysis.get('heading_count', {})
        if heading_count.get('L3', 0) > 0 and heading_count.get('L2', 0) == 0:
            review_reasons.append("检测到标题层级跳跃（存在L3但无L2）")
            report.needs_review = True

        report.review_reasons = review_reasons

    def generate_markdown_report(self, report: FormatReport) -> str:
        """生成Markdown格式的报告"""
        lines = []

        # 标题
        lines.append("# 论文格式调整报告")
        lines.append("")
        lines.append(f"**任务ID**: {report.task_id}")
        lines.append(f"**原始文件**: {report.original_filename}")
        lines.append(f"**生成时间**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        lines.append("")

        # 是否需要复核警告
        if report.needs_review:
            lines.append("> ⚠️ **需要人工复核**")
            lines.append(">")
            lines.append("> 本次处理存在以下问题，建议下载后仔细核对：")
            for reason in report.review_reasons:
                lines.append(f"> - {reason}")
            lines.append("")

        # 警告信息
        if report.warnings:
            lines.append("## ⚠️ 警告信息")
            lines.append("")
            for warning in report.warnings:
                lines.append(f"- {warning}")
            lines.append("")

        # 统计信息
        lines.append("## 📊 处理统计")
        lines.append("")
        stats = report.stats
        lines.append(f"- **总段落数**: {stats.get('total_paragraphs', 0)}")
        lines.append(f"- **标题数**: {stats.get('heading_count', 0)}")
        lines.append(f"- **参考文献数**: {stats.get('reference_count', 0)}")
        lines.append(f"- **平均置信度**: {stats.get('avg_confidence', 0):.2f}")
        lines.append(f"- **处理耗时**: {stats.get('processing_time', 0):.2f}秒")
        lines.append("")

        # 结构变更
        if report.structure_changes:
            lines.append("## 📑 结构变更")
            lines.append("")
            lines.append("| 段落 | 变更类型 | 变更描述 | 变更前 | 变更后 |")
            lines.append("|------|----------|----------|--------|--------|")
            for change in report.structure_changes:
                lines.append(f"| {change.paragraph_index+1} | {change.change_type} | {change.description} | {change.before or '-'} | {change.after or '-'} |")
            lines.append("")

        # 样式变更
        if report.style_changes:
            lines.append("## 🎨 样式变更")
            lines.append("")
            for change in report.style_changes:
                lines.append(f"- **段落 {change.paragraph_index+1}**: {change.description}")
            lines.append("")

        # 参考文献变更
        if report.reference_changes:
            lines.append("## 📚 参考文献变更")
            lines.append("")
            for change in report.reference_changes:
                lines.append(f"- **条目 {change.paragraph_index+1}**: {change.description}")
                if change.severity == 'error':
                    lines.append(f"  - ⚠️ {change.after}")
            lines.append("")

        # 不确定项目
        if report.uncertain_items:
            lines.append("## ❓ 需要确认的项目")
            lines.append("")
            lines.append("以下段落结构类型不确定，请人工核对：")
            lines.append("")
            for item in report.uncertain_items:
                lines.append(f"- **段落 {item.paragraph_index+1}**: {item.description}")
            lines.append("")

        # 使用说明
        lines.append("## 📖 使用说明")
        lines.append("")
        lines.append("### 下载后操作步骤：")
        lines.append("")
        lines.append("1. **更新目录**: 打开Word文档后，选中目录区域，按 `F9` 键更新页码")
        lines.append("2. **核对标题**: 检查各级标题的层级关系是否正确")
        lines.append("3. **检查参考文献**: 补充标记为 `[待补充]` 的缺失字段")
        lines.append("4. **确认页眉页脚**: 根据学校要求设置页眉页脚内容")
        lines.append("5. **调整图表**: 检查图表位置和题注是否正确")
        lines.append("6. **最终校对**: 通读全文，确认格式符合学校要求")
        lines.append("")
        lines.append("> ⚠️ **重要提示**: 本系统仅辅助格式标准化，下载后的文档必须经过人工核对才能提交。")
        lines.append("")

        # 格式规范说明
        lines.append("## 📋 应用格式规范")
        lines.append("")
        lines.append("### 页面设置")
        lines.append("- 纸张: A4")
        lines.append("- 页边距: 上下左右各2.54cm")
        lines.append("- 行距: 1.5倍")
        lines.append("")
        lines.append("### 字体设置")
        lines.append("- 中文字体: 宋体")
        lines.append("- 英文字体: Times New Roman")
        lines.append("- 正文字号: 小四（12pt）")
        lines.append("")
        lines.append("### 标题层级")
        lines.append("- **一级标题（章）**: 三号（16pt），黑体，居中")
        lines.append("- **二级标题（节）**: 四号（14pt），黑体，左对齐")
        lines.append("- **三级标题（条）**: 小四（12pt），黑体，左对齐")
        lines.append("- **四级标题（款）**: 小四（12pt），宋体，左对齐")
        lines.append("")
        lines.append("### 参考文献")
        lines.append("- 格式: GB/T 7714-2015")
        lines.append("- 字号: 五号（10.5pt）")
        lines.append("- 缩进: 悬挂缩进0.75cm")
        lines.append("")

        return "\n".join(lines)

    def generate_html_report(self, report: FormatReport) -> str:
        """生成HTML格式的报告（用于前端展示）"""
        md_content = self.generate_markdown_report(report)

        # 简单的Markdown到HTML转换
        html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>格式调整报告 - {report.task_id}</title>
    <style>
        body {{
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            line-height: 1.6;
            max-width: 900px;
            margin: 0 auto;
            padding: 40px 20px;
            color: #333;
            background: #f5f5f5;
        }}
        .container {{
            background: white;
            padding: 40px;
            border-radius: 8px;
            box-shadow: 0 2px 8px rgba(0,0,0,0.1);
        }}
        h1 {{ color: #141413; border-bottom: 2px solid #C15F3C; padding-bottom: 10px; }}
        h2 {{ color: #141413; margin-top: 30px; }}
        h3 {{ color: #6B6B6B; }}
        .warning-box {{
            background: #fff3cd;
            border-left: 4px solid #ffc107;
            padding: 15px;
            margin: 20px 0;
            border-radius: 4px;
        }}
        .error-box {{
            background: #f8d7da;
            border-left: 4px solid #dc3545;
            padding: 15px;
            margin: 20px 0;
            border-radius: 4px;
        }}
        .info-box {{
            background: #d1ecf1;
            border-left: 4px solid #17a2b8;
            padding: 15px;
            margin: 20px 0;
            border-radius: 4px;
        }}
        table {{
            width: 100%;
            border-collapse: collapse;
            margin: 20px 0;
        }}
        th, td {{
            border: 1px solid #e5e5e5;
            padding: 10px;
            text-align: left;
        }}
        th {{
            background: #f4f3ee;
            font-weight: 600;
        }}
        code {{
            background: #f4f3ee;
            padding: 2px 6px;
            border-radius: 3px;
            font-family: 'SF Mono', Monaco, monospace;
            font-size: 0.9em;
        }}
        ul {{ padding-left: 20px; }}
        li {{ margin: 5px 0; }}
        .meta {{
            color: #6B6B6B;
            font-size: 0.9em;
            margin-bottom: 20px;
        }}
    </style>
</head>
<body>
    <div class="container">
        {self._markdown_to_html(md_content)}
    </div>
</body>
</html>"""

        return html

    def _markdown_to_html(self, md: str) -> str:
        """简单的Markdown转HTML"""
        html = md

        # 转换标题
        html = re.sub(r'^# (.+)$', r'<h1>\1</h1>', html, flags=re.MULTILINE)
        html = re.sub(r'^## (.+)$', r'<h2>\1</h2>', html, flags=re.MULTILINE)
        html = re.sub(r'^### (.+)$', r'<h3>\1</h3>', html, flags=re.MULTILINE)

        # 转换引用块
        html = re.sub(r'^> ⚠️ \*\*(.+?)\*\*', r'<div class="error-box"><strong>\1</strong>', html, flags=re.MULTILINE)
        html = re.sub(r'^> (.+)$', r'\1', html, flags=re.MULTILINE)
        html = html.replace('<div class="error-box">', '<div class="error-box">')

        # 转换列表
        html = re.sub(r'^\* (.+)$', r'<li>\1</li>', html, flags=re.MULTILINE)
        html = re.sub(r'^- (.+)$', r'<li>\1</li>', html, flags=re.MULTILINE)

        # 转换加粗
        html = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', html)

        # 转换行内代码
        html = re.sub(r'`(.+?)`', r'<code>\1</code>', html)

        # 包装列表项
        html = re.sub(r'(<li>.+</li>\n?)+', r'<ul>\g<0></ul>', html)

        # 转换换行
        html = html.replace('\n\n', '</p><p>')
        html = html.replace('\n', '<br>')

        # 包裹段落
        html = f'<p>{html}</p>'
        html = html.replace('<p></p>', '')

        return html


def generate_format_report(task_id: str,
                          original_filename: str,
                          structure_analysis: Dict[str, Any],
                          format_changes: List[FormatChange],
                          processing_stats: Dict[str, Any],
                          config: dict = None) -> FormatReport:
    """便捷函数：生成格式报告"""
    generator = ReportGenerator(config)
    return generator.generate_report(
        task_id=task_id,
        original_filename=original_filename,
        structure_analysis=structure_analysis,
        format_changes=format_changes,
        processing_stats=processing_stats
    )
