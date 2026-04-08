"""
LLM 客户端模块
负责调用大语言模型进行文档结构分析和参考文献解析
支持 Kimi/Qwen 等国产大模型
"""

import json
import os
import re
from typing import List, Dict, Any, Optional
import httpx
from dataclasses import dataclass
import asyncio

from models import (
    ParagraphInfo, ReferenceEntry, TOCEntry,
    LLMParagraphAnalysis, LLMReferenceAnalysis, LLMStructureAnalysis,
    HeadingLevel, ParagraphType
)


@dataclass
class LLMConfig:
    """LLM配置"""
    api_key: str
    base_url: str
    model: str
    temperature: float = 0.1
    max_tokens: int = 4096
    timeout: int = 60
    max_retries: int = 2


class LLMClient:
    """LLM客户端"""

    # 支持的平台配置
    PLATFORM_CONFIGS = {
        'kimi': {
            'base_url': 'https://api.moonshot.cn/v1',
            'model': 'moonshot-v1-8k',
        },
        'qwen': {
            'base_url': 'https://dashscope.aliyuncs.com/api/v1',
            'model': 'qwen-turbo',
        },
        'deepseek': {
            'base_url': 'https://api.deepseek.com/v1',
            'model': 'deepseek-chat',
        },
    }

    def __init__(self, config: LLMConfig = None):
        self.config = config or self._create_config_from_env()
        self.client = httpx.AsyncClient(timeout=self.config.timeout)

    def _create_config_from_env(self) -> LLMConfig:
        """从环境变量创建配置"""
        platform = os.getenv('LLM_PLATFORM', 'kimi').lower()
        platform_config = self.PLATFORM_CONFIGS.get(platform, self.PLATFORM_CONFIGS['kimi'])

        api_key = os.getenv('LLM_API_KEY', '')
        if not api_key:
            # 尝试读取各种环境变量名
            for key_name in ['KIMI_API_KEY', 'QWEN_API_KEY', 'DEEPSEEK_API_KEY', 'OPENAI_API_KEY']:
                api_key = os.getenv(key_name, '')
                if api_key:
                    break

        return LLMConfig(
            api_key=api_key,
            base_url=os.getenv('LLM_BASE_URL', platform_config['base_url']),
            model=os.getenv('LLM_MODEL', platform_config['model']),
            temperature=float(os.getenv('LLM_TEMPERATURE', '0.1')),
            max_retries=int(os.getenv('LLM_MAX_RETRIES', '2')),
        )

    async def analyze_structure(self, paragraphs: List[str], config: dict = None) -> Dict[str, Any]:
        """
        分析文档结构
        返回标准化层级JSON
        """
        system_prompt = """你是一位专业的学术论文格式分析专家。你的任务是分析论文段落的结构层级。

请根据以下规则判断每个段落的类型和层级：

1. **L1 (章级)**: 包含"第X章"、"第1章"、"一、"等编号，或居中的大标题
2. **L2 (节级)**: 包含"1.1"、"（1）"等二级编号
3. **L3 (条级)**: 包含"1.1.1"等三级编号
4. **L4 (款级)**: 包含"1.1.1.1"等四级编号
5. **BODY (正文)**: 普通段落，有首行缩进
6. **ABSTRACT_TITLE**: "摘要"或"Abstract"标题
7. **ABSTRACT**: 摘要正文内容
8. **KEYWORDS**: 关键词段落
9. **REFERENCE_TITLE**: "参考文献"标题
10. **REFERENCE**: 参考文献条目（以[数字]开头）
11. **UNCERTAIN**: 无法确定类型的段落

输出必须是严格的JSON格式，不要有任何其他文字：
{
    "paragraphs": [
        {"index": 0, "heading_level": "L1", "paragraph_type": "heading", "confidence": 0.95, "is_uncertain": false, "uncertain_reason": null}
    ],
    "title": "论文标题",
    "has_abstract": true,
    "has_references": true,
    "uncertain_indices": []
}"""

        # 构建输入文本（限制长度，避免token超限）
        max_paragraphs = min(len(paragraphs), 200)  # 最多处理200段
        input_text = self._build_paragraph_input(paragraphs[:max_paragraphs])

        user_prompt = f"""请分析以下论文段落的结构：

{input_text}

请严格按照JSON格式输出分析结果。"""

        response = await self._call_llm(system_prompt, user_prompt)

        try:
            # 提取JSON
            result = self._extract_json(response)
            return self._validate_structure_result(result, paragraphs)
        except Exception as e:
            print(f"LLM结构分析失败: {e}")
            # 返回基于规则的回退结果
            return self._fallback_structure_analysis(paragraphs)

    async def analyze_references(self, ref_texts: List[str]) -> List[Dict[str, Any]]:
        """
        分析参考文献
        仅执行格式标准化，不补全缺失信息
        """
        if not ref_texts:
            return []

        system_prompt = """你是一位专业的参考文献格式分析专家。请分析参考文献条目，提取关键字段。

**重要规则**（严格遵守）：
1. 仅提取文本中已存在的信息，绝不编造或补全缺失字段
2. 如果某个字段在原文中不存在，将其设为null
3. 将缺失的字段名列入 missing_fields 列表
4. is_complete 仅在所有关键字段都存在时才为 true

GB/T 7714-2015 格式示例：
- 期刊：[序号] 作者. 题名[J]. 刊名, 年, 卷(期): 起止页码.
- 专著：[序号] 作者. 书名[M]. 出版地: 出版者, 年: 页码.
- 学位论文：[序号] 作者. 题名[D]. 保存地: 保存单位, 年.

输出JSON格式：
{
    "references": [
        {
            "index": 1,
            "authors": "作者姓名",
            "title": "文章标题",
            "source": "期刊或出版社名称",
            "year": "2024",
            "volume": "卷号",
            "issue": "期号",
            "pages": "页码范围",
            "ref_type": "journal/book/thesis",
            "is_complete": true/false,
            "missing_fields": ["volume", "pages"]
        }
    ]
}"""

        input_text = "\n".join([f"[{i+1}] {text}" for i, text in enumerate(ref_texts[:50])])

        user_prompt = f"""请分析以下参考文献条目（最多50条）：

{input_text}

请严格按照JSON格式输出分析结果。"""

        response = await self._call_llm(system_prompt, user_prompt)

        try:
            result = self._extract_json(response)
            return result.get('references', [])
        except Exception as e:
            print(f"LLM参考文献分析失败: {e}")
            return self._fallback_reference_analysis(ref_texts)

    def _build_paragraph_input(self, paragraphs: List[str]) -> str:
        """构建段落输入文本"""
        lines = []
        for i, para in enumerate(paragraphs):
            text = para.strip()
            if text:
                lines.append(f"[{i}] {text[:200]}")  # 每段最多200字符
        return "\n".join(lines)

    async def _call_llm(self, system_prompt: str, user_prompt: str) -> str:
        """调用LLM API"""
        headers = {
            'Authorization': f'Bearer {self.config.api_key}',
            'Content-Type': 'application/json',
        }

        payload = {
            'model': self.config.model,
            'messages': [
                {'role': 'system', 'content': system_prompt},
                {'role': 'user', 'content': user_prompt}
            ],
            'temperature': self.config.temperature,
            'max_tokens': self.config.max_tokens,
        }

        for attempt in range(self.config.max_retries + 1):
            try:
                response = await self.client.post(
                    f"{self.config.base_url}/chat/completions",
                    headers=headers,
                    json=payload
                )
                response.raise_for_status()
                data = response.json()
                return data['choices'][0]['message']['content']
            except Exception as e:
                if attempt < self.config.max_retries:
                    wait_time = (attempt + 1) * 2
                    print(f"LLM调用失败，{wait_time}秒后重试: {e}")
                    await asyncio.sleep(wait_time)
                else:
                    raise e

        return ""

    def _extract_json(self, text: str) -> Dict[str, Any]:
        """从文本中提取JSON"""
        # 尝试直接解析
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            pass

        # 尝试提取代码块中的JSON
        code_block_pattern = r'```(?:json)?\s*\n?(.*?)\n?```'
        matches = re.findall(code_block_pattern, text, re.DOTALL)
        for match in matches:
            try:
                return json.loads(match.strip())
            except json.JSONDecodeError:
                continue

        # 尝试提取花括号内的内容
        try:
            start = text.find('{')
            end = text.rfind('}')
            if start != -1 and end != -1:
                return json.loads(text[start:end+1])
        except json.JSONDecodeError:
            pass

        raise ValueError(f"无法从文本中提取JSON: {text[:200]}")

    def _validate_structure_result(self, result: Dict, paragraphs: List[str]) -> Dict[str, Any]:
        """验证并修正结构分析结果"""
        validated = {
            'paragraphs': [],
            'title': result.get('title'),
            'has_abstract': result.get('has_abstract', False),
            'has_references': result.get('has_references', False),
            'uncertain_indices': result.get('uncertain_indices', []),
        }

        para_results = result.get('paragraphs', [])

        for i, para in enumerate(paragraphs):
            if i < len(para_results):
                p = para_results[i]
                validated['paragraphs'].append({
                    'index': i,
                    'heading_level': p.get('heading_level', 'BODY'),
                    'paragraph_type': p.get('paragraph_type', 'text'),
                    'confidence': p.get('confidence', 1.0),
                    'is_uncertain': p.get('is_uncertain', False),
                    'uncertain_reason': p.get('uncertain_reason'),
                })
            else:
                # 默认作为正文
                validated['paragraphs'].append({
                    'index': i,
                    'heading_level': 'BODY',
                    'paragraph_type': 'text',
                    'confidence': 1.0,
                    'is_uncertain': False,
                })

        return validated

    def _fallback_structure_analysis(self, paragraphs: List[str]) -> Dict[str, Any]:
        """基于规则的回退结构分析"""
        result = {
            'paragraphs': [],
            'title': None,
            'has_abstract': False,
            'has_references': False,
            'uncertain_indices': [],
        }

        heading_patterns = [
            (r'^第[一二三四五六七八九十百千]+章|^第\d+章|^[一二三四五六七八九十百千]+、', 'L1'),
            (r'^\d+\.\d+\.\d+\.\d+', 'L4'),
            (r'^\d+\.\d+\.\d+', 'L3'),
            (r'^\d+\.\d+', 'L2'),
            (r'^\d+[\.、]', 'L1'),
            (r'^[（(]\d+[)）]', 'L2'),
        ]

        for i, para in enumerate(paragraphs):
            text = para.strip()
            heading_level = 'BODY'
            para_type = 'text'
            is_uncertain = False

            # 检测标题
            for pattern, level in heading_patterns:
                if re.match(pattern, text):
                    heading_level = level
                    para_type = 'heading'
                    break

            # 检测摘要
            if re.match(r'^摘\s*要', text):
                result['has_abstract'] = True
                heading_level = 'ABSTRACT_TITLE'
                para_type = 'abstract'
            elif re.match(r'^Abstract', text, re.IGNORECASE):
                result['has_abstract'] = True
                heading_level = 'ABSTRACT_TITLE'
                para_type = 'abstract'

            # 检测参考文献
            if re.match(r'^参考文献', text):
                result['has_references'] = True
                heading_level = 'REFERENCE_TITLE'
                para_type = 'reference'
            elif re.match(r'^\[\d+\]', text):
                heading_level = 'REFERENCE'
                para_type = 'reference'

            # 检测关键词
            if re.match(r'^关键词', text):
                heading_level = 'KEYWORDS'
                para_type = 'keywords'

            result['paragraphs'].append({
                'index': i,
                'heading_level': heading_level,
                'paragraph_type': para_type,
                'confidence': 0.8,
                'is_uncertain': is_uncertain,
                'uncertain_reason': None,
            })

        return result

    def _fallback_reference_analysis(self, ref_texts: List[str]) -> List[Dict[str, Any]]:
        """基于规则的回退参考文献分析"""
        results = []

        for i, text in enumerate(ref_texts):
            # 基础解析：提取作者、标题、年份等信息
            authors = None
            title = None
            year = None

            # 尝试提取年份
            year_match = re.search(r'(\d{4})', text)
            if year_match:
                year = year_match.group(1)

            # 标记为不完整
            missing = ['authors', 'title', 'source']

            results.append({
                'index': i + 1,
                'authors': authors,
                'title': title,
                'source': None,
                'year': year,
                'volume': None,
                'issue': None,
                'pages': None,
                'ref_type': 'unknown',
                'is_complete': False,
                'missing_fields': missing,
            })

        return results


async def analyze_document_structure(paragraphs: List[str], config: dict = None) -> Dict[str, Any]:
    """便捷函数：分析文档结构"""
    client = LLMClient()
    if not client.config.api_key:
        # 无API key时使用规则分析
        return client._fallback_structure_analysis(paragraphs)
    return await client.analyze_structure(paragraphs, config)


async def analyze_references(ref_texts: List[str]) -> List[Dict[str, Any]]:
    """便捷函数：分析参考文献"""
    client = LLMClient()
    if not client.config.api_key:
        return client._fallback_reference_analysis(ref_texts)
    return await client.analyze_references(ref_texts)
