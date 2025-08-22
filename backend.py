"""
backend.py - 核心分析逻辑（修复版）
解决API超时和数据结构问题
"""

import re
import json
import asyncio
import logging
from typing import Dict, List, Optional, Any
from concurrent.futures import ThreadPoolExecutor
from openai import AsyncOpenAI
import time

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# DeepSeek API 配置 - 增加超时时间
client = AsyncOpenAI(
    api_key="sk-9b3ad78d6d51431c90091b575072e62f",
    base_url="https://api.deepseek.com/v1",
    timeout=120.0,  # 增加到120秒
    max_retries=3   # 增加重试次数
)

# 线程池
executor = ThreadPoolExecutor(max_workers=4)

def clean_text(text: str, max_length: int = 15000) -> str:
    """清理和截断文本，减少长度以避免超时"""
    text = re.sub(r'\s+', ' ', text)
    text = re.sub(r'[^\w\s\u4e00-\u9fff.,;!?()，。；！？（）：、""]', '', text)
    return text[:max_length] if len(text) > max_length else text

def identify_sections(full_text: str, page_texts: List[str]) -> Dict[str, str]:
    """识别论文各部分"""
    sections = {
        "title": "",
        "abstract": "",
        "introduction": "",
        "methods": "",
        "results": "",
        "discussion": "",
        "figures": "",
        "supplementary": "",
        "full_text": clean_text(full_text, 30000)
    }
    
    # 简单的模式匹配
    patterns = {
        "abstract": r"(?i)(abstract|摘要)[:\s]*(.*?)(?=\n(?:introduction|引言|背景|1\.|keywords))",
        "introduction": r"(?i)(introduction|引言|背景|1\.\s*introduction)[:\s]*(.*?)(?=\n(?:methods?|materials|方法|2\.))",
        "methods": r"(?i)(methods?|materials|方法|experimental)[:\s]*(.*?)(?=\n(?:results?|结果|3\.))",
        "results": r"(?i)(results?|结果)[:\s]*(.*?)(?=\n(?:discussion|讨论|结论|4\.))",
        "discussion": r"(?i)(discussion|讨论|conclusion|结论)[:\s]*(.*?)(?=\n(?:references|参考文献|acknowledgments))",
    }
    
    for section, pattern in patterns.items():
        match = re.search(pattern, full_text, re.DOTALL)
        if match:
            sections[section] = clean_text(match.group(2) if match.lastindex >= 2 else match.group(1), 8000)
    
    # 提取标题（通常在前几行）
    lines = full_text.split('\n')[:20]
    for line in lines:
        if len(line) > 10 and len(line) < 200 and not line.startswith('http'):
            sections["title"] = line.strip()
            break
    
    # 识别图表
    figure_pattern = r"(?i)(figure|fig\.?|图)\s*\d+[:\s]*(.*?)(?=\n(?:figure|fig\.?|图|\.|$))"
    figures = re.findall(figure_pattern, full_text, re.DOTALL)
    if figures:
        sections["figures"] = "\n".join([f"{fig[0]} {fig[1][:200]}" for fig in figures[:10]])
    
    return sections

async def analyze_section_with_retry(section_name: str, content: str, max_retries: int = 2) -> Dict:
    """带重试机制的分析函数"""
    for attempt in range(max_retries):
        try:
            result = await analyze_section(section_name, content)
            if result:
                return result
        except Exception as e:
            logger.warning(f"分析 {section_name} 失败 (尝试 {attempt + 1}/{max_retries}): {e}")
            if attempt < max_retries - 1:
                await asyncio.sleep(2 ** attempt)  # 指数退避
    
    # 返回默认结果
    return get_default_result(section_name)

def get_default_result(section_name: str) -> Dict:
    """获取默认结果结构"""
    defaults = {
        "overview": {
            "title": "待解析",
            "title_cn": "待解析",
            "authors": [],
            "institution": "待解析",
            "journal": "待解析",
            "publication_date": "待解析",
            "summary": "正在分析中..."
        },
        "background": {
            "motivation": "正在分析研究动机...",
            "problem": "正在识别研究问题...",
            "significance": "正在评估研究意义...",
            "key_concepts": []
        },
        "methods": {
            "overview": "正在分析研究方法...",
            "steps": [],
            "key_techniques": []
        },
        "results": {
            "main_findings": [],
            "key_metrics": {},
            "summary": "正在分析实验结果..."
        },
        "main_figures": {
            "figures": [],
            "summary": "正在解析图表..."
        },
        "supp_figures": {
            "figures": [],
            "summary": "正在解析补充材料..."
        },
        "discussion": {
            "innovations": [],
            "significance": "正在评估研究贡献...",
            "limitations": [],
            "future_work": []
        }
    }
    return defaults.get(section_name, {})

async def analyze_section(section_name: str, content: str) -> Dict:
    """分析单个部分 - 简化版本避免超时"""
    if not content or len(content) < 50:
        return get_default_result(section_name)
    
    # 限制内容长度
    content = content[:5000]
    
    prompts = {
        "overview": f"""分析以下论文内容，提取基本信息。内容：{content[:3000]}
请返回JSON格式：
{{
    "title": "英文标题",
    "title_cn": "中文标题翻译",
    "authors": ["作者列表"],
    "institution": "机构",
    "journal": "期刊",
    "publication_date": "发表时间",
    "summary": "一句话总结研究内容"
}}""",

        "background": f"""分析研究背景：{content[:3000]}
返回JSON：
{{
    "motivation": "研究动机（100字内）",
    "problem": "解决的核心问题（100字内）",
    "significance": "研究意义（100字内）",
    "key_concepts": ["关键概念1", "关键概念2"]
}}""",

        "methods": f"""分析研究方法：{content[:3000]}
返回JSON：
{{
    "overview": "方法概述（150字内）",
    "steps": ["步骤1（50字内）", "步骤2（50字内）"],
    "key_techniques": ["关键技术1", "关键技术2"]
}}""",

        "results": f"""分析实验结果：{content[:3000]}
返回JSON：
{{
    "main_findings": ["主要发现1（80字内）", "主要发现2（80字内）"],
    "key_metrics": {{"指标1": "数值1", "指标2": "数值2"}},
    "summary": "结果总结（100字内）"
}}""",

        "main_figures": f"""分析论文图表：{content[:2000]}
返回JSON：
{{
    "figures": [
        {{"id": "Fig 1", "title": "标题", "description": "描述（100字内）", "findings": "发现（80字内）"}}
    ],
    "summary": "图表总体说明（100字内）"
}}""",

        "supp_figures": f"""分析补充材料：{content[:2000]}
返回JSON：
{{
    "figures": [
        {{"id": "Supp Fig 1", "title": "标题", "description": "描述（80字内）"}}
    ],
    "summary": "补充材料说明（80字内）"
}}""",

        "discussion": f"""分析讨论与结论：{content[:3000]}
返回JSON：
{{
    "innovations": ["创新点1（60字内）", "创新点2（60字内）"],
    "significance": "研究意义（100字内）",
    "limitations": ["局限1（50字内）", "局限2（50字内）"],
    "future_work": ["未来方向1（50字内）", "未来方向2（50字内）"]
}}"""
    }
    
    prompt = prompts.get(section_name)
    if not prompt:
        return get_default_result(section_name)
    
    try:
        response = await asyncio.wait_for(
            client.chat.completions.create(
                model="deepseek-chat",
                messages=[
                    {"role": "system", "content": "你是一个学术论文分析专家。请用中文回答，返回纯JSON格式，不要包含markdown标记。"},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.3,
                max_tokens=1000  # 限制输出长度
            ),
            timeout=30.0  # 30秒超时
        )
        
        result_text = response.choices[0].message.content.strip()
        # 清理可能的markdown标记
        result_text = result_text.replace('```json', '').replace('```', '').strip()
        
        try:
            return json.loads(result_text)
        except json.JSONDecodeError:
            logger.error(f"JSON解析失败 for {section_name}: {result_text[:200]}")
            return get_default_result(section_name)
            
    except asyncio.TimeoutError:
        logger.error(f"{section_name} 分析超时")
        return get_default_result(section_name)
    except Exception as e:
        logger.error(f"{section_name} 分析失败: {e}")
        return get_default_result(section_name)

async def analyze_sections_parallel(sections: Dict[str, str]) -> Dict:
    """并行分析各部分 - 优化版本"""
    tasks = []
    
    # 定义要分析的部分及其对应的内容
    analysis_map = {
        "overview": sections.get("abstract", "") + "\n" + sections.get("title", ""),
        "background": sections.get("introduction", ""),
        "methods": sections.get("methods", ""),
        "results": sections.get("results", ""),
        "main_figures": sections.get("figures", ""),
        "supp_figures": sections.get("supplementary", ""),
        "discussion": sections.get("discussion", "")
    }
    
    # 创建分析任务
    for section_name, content in analysis_map.items():
        if content:  # 只分析有内容的部分
            tasks.append(analyze_section_with_retry(section_name, content))
        else:
            tasks.append(asyncio.create_task(asyncio.coroutine(lambda: get_default_result(section_name))()))
    
    # 等待所有任务完成
    results = await asyncio.gather(*tasks, return_exceptions=True)
    
    # 合并结果
    final_report = {}
    section_names = list(analysis_map.keys())
    
    for i, result in enumerate(results):
        section_name = section_names[i]
        if isinstance(result, Exception):
            logger.error(f"Section {section_name} failed: {result}")
            final_report.update(get_default_result(section_name))
        elif isinstance(result, dict):
            final_report.update(result)
        else:
            final_report.update(get_default_result(section_name))
    
    return final_report

async def analyze_sections_streaming(sections: Dict[str, str]):
    """流式分析各部分"""
    analysis_map = {
        "overview": sections.get("abstract", "") + "\n" + sections.get("title", ""),
        "background": sections.get("introduction", ""),
        "methods": sections.get("methods", ""),
        "results": sections.get("results", ""),
        "main_figures": sections.get("figures", ""),
        "supp_figures": sections.get("supplementary", ""),
        "discussion": sections.get("discussion", "")
    }
    
    for section_name, content in analysis_map.items():
        try:
            if content:
                result = await analyze_section_with_retry(section_name, content)
                yield {"task": section_name, "status": "completed", "data": result}
            else:
                yield {"task": section_name, "status": "completed", "data": get_default_result(section_name)}
        except Exception as e:
            logger.error(f"流式分析 {section_name} 失败: {e}")
            yield {"task": section_name, "status": "failed", "error": str(e)}

def merge_analysis_results(partial_results: Dict) -> Dict:
    """合并部分分析结果"""
    merged = {}
    for section_data in partial_results.values():
        if isinstance(section_data, dict):
            merged.update(section_data)
    return merged

def generate_answer(question: str, context: Optional[Dict] = None) -> str:
    """生成问题答案 - 同步版本"""
    try:
        if context:
            context_str = json.dumps(context, ensure_ascii=False, indent=2)[:3000]
            prompt = f"基于以下论文分析结果回答问题：\n\n{context_str}\n\n问题：{question}"
        else:
            prompt = question
        
        # 使用同步客户端
        from openai import OpenAI
        sync_client = OpenAI(
            api_key="sk-9b3ad78d6d51431c90091b575072e62f",
            base_url="https://api.deepseek.com/v1",
            timeout=30.0
        )
        
        response = sync_client.chat.completions.create(
            model="deepseek-chat",
            messages=[
                {"role": "system", "content": "你是一个专业的学术助手，请用中文简洁地回答问题。"},
                {"role": "user", "content": prompt}
            ],
            temperature=0.5,
            max_tokens=800
        )
        
        return response.choices[0].message.content
        
    except Exception as e:
        logger.error(f"生成答案失败: {e}")
        return f"抱歉，生成答案时出错：{str(e)}"