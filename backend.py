"""
backend.py - 文献分析后端核心模块
可独立修改的后端逻辑
"""

from typing import List, Dict, Optional, Tuple, AsyncGenerator
import re
import json
import asyncio
from concurrent.futures import ThreadPoolExecutor
import logging
from openai import OpenAI

# 配置
class Config:
    DEEPSEEK_API_KEY = "sk-9b3ad78d6d51431c90091b575072e62f"
    DEEPSEEK_BASE_URL = "https://api.deepseek.com/v1"
    MAX_WORKERS = 5
    MODEL = "deepseek-chat"

# 初始化
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

client = OpenAI(
    api_key=Config.DEEPSEEK_API_KEY,
    base_url=Config.DEEPSEEK_BASE_URL
)

executor = ThreadPoolExecutor(max_workers=Config.MAX_WORKERS)

class PaperSections:
    """论文各部分内容"""
    def __init__(self):
        self.title_page = ""
        self.abstract = ""
        self.introduction = ""
        self.methods = ""
        self.results = ""
        self.discussion = ""
        self.conclusion = ""
        self.references = ""
        self.figures = []

def identify_sections(full_text: str, page_texts: List[str]) -> PaperSections:
    """智能识别论文各部分内容"""
    sections = PaperSections()
    text_lower = full_text.lower()
    
    # 1. 提取标题页（通常是第一页）
    if page_texts:
        sections.title_page = page_texts[0][:3000]
    
    # 2. 提取摘要
    abstract_patterns = [
        r'abstract[\s\n]+(.*?)(?=keywords|introduction|1\.?\s*introduction|\n\s*\n)',
        r'summary[\s\n]+(.*?)(?=keywords|introduction|1\.?\s*introduction|\n\s*\n)',
    ]
    for pattern in abstract_patterns:
        match = re.search(pattern, text_lower, re.DOTALL | re.IGNORECASE)
        if match:
            start = match.start()
            sections.abstract = full_text[start:start+2000]
            break
    
    # 3. 提取引言/介绍
    intro_patterns = [
        r'(1\.?\s*introduction|introduction)(.*?)(?=2\.?\s*|method|material)',
        r'(background)(.*?)(?=method|material|2\.?\s*)',
    ]
    for pattern in intro_patterns:
        match = re.search(pattern, text_lower, re.DOTALL | re.IGNORECASE)
        if match:
            start = match.start()
            sections.introduction = full_text[start:start+5000]
            break
    
    # 4. 提取方法部分
    method_patterns = [
        r'(2\.?\s*method|method|material.*?method)(.*?)(?=3\.?\s*|result|finding)',
        r'(experimental|procedure)(.*?)(?=result|finding|3\.?\s*)',
    ]
    for pattern in method_patterns:
        match = re.search(pattern, text_lower, re.DOTALL | re.IGNORECASE)
        if match:
            start = match.start()
            sections.methods = full_text[start:start+5000]
            break
    
    # 5. 提取结果部分
    result_patterns = [
        r'(3\.?\s*result|result|finding)(.*?)(?=4\.?\s*|discussion|conclusion)',
        r'(experiment.*?result)(.*?)(?=discussion|conclusion|4\.?\s*)',
    ]
    for pattern in result_patterns:
        match = re.search(pattern, text_lower, re.DOTALL | re.IGNORECASE)
        if match:
            start = match.start()
            sections.results = full_text[start:start+8000]
            break
    
    # 6. 提取讨论部分
    discussion_patterns = [
        r'(4\.?\s*discussion|discussion)(.*?)(?=5\.?\s*|conclusion|acknowledgment|reference)',
        r'(implication|limitation)(.*?)(?=conclusion|acknowledgment|reference)',
    ]
    for pattern in discussion_patterns:
        match = re.search(pattern, text_lower, re.DOTALL | re.IGNORECASE)
        if match:
            start = match.start()
            sections.discussion = full_text[start:start+5000]
            break
    
    # 7. 提取结论
    conclusion_patterns = [
        r'(5\.?\s*conclusion|conclusion)(.*?)(?=acknowledgment|reference|bibliography)',
        r'(summary.*?conclusion|concluding.*?remark)(.*?)(?=acknowledgment|reference)',
    ]
    for pattern in conclusion_patterns:
        match = re.search(pattern, text_lower, re.DOTALL | re.IGNORECASE)
        if match:
            start = match.start()
            sections.conclusion = full_text[start:start+2000]
            break
    
    # 8. 识别图表
    figure_patterns = [
        r'(figure|fig\.?)\s*(\d+)[:\.]?\s*([^\n]{0,200})',
        r'(table)\s*(\d+)[:\.]?\s*([^\n]{0,200})',
    ]
    
    figures = []
    for pattern in figure_patterns:
        matches = re.finditer(pattern, text_lower, re.IGNORECASE)
        for match in matches:
            fig_type = match.group(1)
            fig_num = match.group(2)
            fig_caption = match.group(3)
            
            # 提取图表前后文
            start = max(0, match.start() - 500)
            end = min(len(full_text), match.end() + 1500)
            context = full_text[start:end]
            
            figures.append({
                "type": fig_type,
                "number": fig_num,
                "caption": fig_caption,
                "context": context
            })
    
    sections.figures = figures[:10]  # 限制最多10个图表
    
    return sections

def extract_json(text: str) -> str:
    """从文本中提取JSON字符串"""
    json_match = re.search(r'\{.*\}', text, re.DOTALL)
    if json_match:
        return json_match.group()
    return "{}"

def call_llm(system_prompt: str, user_prompt: str, temperature: float = 0.3, max_tokens: int = 2000) -> dict:
    """统一的LLM调用接口"""
    try:
        response = client.chat.completions.create(
            model=Config.MODEL,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            temperature=temperature,
            max_tokens=max_tokens
        )
        
        result = response.choices[0].message.content
        return json.loads(extract_json(result))
    except Exception as e:
        logger.error(f"LLM调用失败: {e}")
        return {}

def analyze_metadata(text: str) -> dict:
    """分析元数据（标题、作者、机构等）"""
    system_prompt = "你是学术论文元数据提取专家，精确提取论文基本信息。"
    
    user_prompt = f"""从以下论文首页和摘要中提取基本信息，返回JSON格式：

{{
    "title": "英文标题",
    "title_cn": "中文标题翻译",
    "authors": ["作者1", "作者2"],
    "affiliations": ["机构1", "机构2"],
    "journal": "期刊名",
    "year": "发表年份",
    "keywords": ["关键词1", "关键词2"],
    "doi": "DOI号"
}}

文本内容：
{text[:3000]}"""
    
    return call_llm(system_prompt, user_prompt, temperature=0.1, max_tokens=1000)

def analyze_background(text: str) -> dict:
    """深度分析研究背景"""
    system_prompt = "你是学术论文背景分析专家，能深入理解研究动机和意义。"
    
    user_prompt = f"""深度分析以下论文的研究背景，返回详细的JSON格式：

{{
    "research_gap": "研究空白（现有研究的不足）",
    "motivation": "研究动机（为什么要做这个研究）",
    "research_questions": ["研究问题1", "研究问题2"],
    "hypotheses": ["假设1", "假设2"],
    "objectives": ["目标1", "目标2"],
    "significance": {{
        "theoretical": "理论意义",
        "practical": "实践意义"
    }},
    "scope": "研究范围和边界",
    "related_works": [
        {{
            "author": "作者",
            "year": "年份",
            "contribution": "主要贡献",
            "limitation": "局限性"
        }}
    ]
}}

文本内容：
{text[:5000]}"""
    
    return call_llm(system_prompt, user_prompt, temperature=0.3, max_tokens=2000)

def analyze_methods(text: str) -> dict:
    """详细分析研究方法"""
    system_prompt = "你是研究方法分析专家，能准确理解各种研究方法和技术细节。"
    
    user_prompt = f"""详细分析以下论文的研究方法，返回JSON格式：

{{
    "study_design": "研究设计类型（实验/观察/理论等）",
    "methodology": "方法论框架",
    "data_source": {{
        "type": "数据类型",
        "size": "样本量",
        "collection": "收集方法",
        "period": "时间跨度"
    }},
    "techniques": [
        {{
            "name": "技术名称",
            "purpose": "使用目的",
            "parameters": "关键参数"
        }}
    ],
    "workflow": "数据获取 → 预处理 → 分析方法 → 验证方式",
    "statistical_analysis": "统计分析方法",
    "validation": "验证方法",
    "tools": ["工具1", "软件2"],
    "innovations": ["方法创新点1", "方法创新点2"]
}}

文本内容：
{text[:5000]}"""
    
    return call_llm(system_prompt, user_prompt, temperature=0.2, max_tokens=2000)

def analyze_single_figure(fig: dict) -> dict:
    """分析单个图表"""
    system_prompt = "你是数据可视化解读专家，能从图表描述中提取关键信息。"
    
    user_prompt = f"""详细解读这个{fig['type']}，返回JSON：

{{
    "figure_id": "{fig['type']} {fig['number']}",
    "title": "图表标题",
    "type": "图表类型（柱状图/折线图/散点图等）",
    "variables": {{
        "x_axis": "X轴变量",
        "y_axis": "Y轴变量",
        "groups": "分组变量"
    }},
    "main_finding": "主要发现",
    "trends": ["趋势1", "趋势2"],
    "comparison": "组间比较结果",
    "interpretation": "详细解释",
    "implications": "研究意义"
}}

图表标题：{fig['caption']}
上下文：{fig['context']}"""
    
    return call_llm(system_prompt, user_prompt, temperature=0.2, max_tokens=800)

def analyze_results_html(text: str, figures: List[Dict]) -> dict:
    """深入分析研究结果，返回HTML格式"""
    
    # 分析整体结果
    system_prompt = "你是研究结果分析专家，能准确解读数据和统计结果。请直接生成美观的HTML格式内容。"
    
    user_prompt = f"""分析以下研究结果部分，直接生成HTML格式的分析报告：

文本：
{text[:4000]}

请生成以下HTML结构：
<div class="results-analysis">
    <h3>📊 关键发现</h3>
    <div class="key-findings">
        <div class="finding-card">
            <h4>发现1标题</h4>
            <p>详细描述...</p>
            <div class="evidence">证据：...</div>
        </div>
        <!-- 更多发现 -->
    </div>
    
    <h3>📈 统计结果</h3>
    <div class="stats-grid">
        <div class="stat-item">
            <span class="stat-label">主要指标</span>
            <span class="stat-value">值</span>
        </div>
        <!-- 更多统计 -->
    </div>
    
    <h3>🔍 发现的模式</h3>
    <ul class="pattern-list">
        <li>模式1</li>
        <li>模式2</li>
    </ul>
</div>

使用以下CSS类：
- finding-card: 背景浅蓝，圆角，内边距
- evidence: 小字，灰色
- stats-grid: 网格布局
- pattern-list: 优雅的列表样式
"""
    
    try:
        response = client.chat.completions.create(
            model=Config.MODEL,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            temperature=0.2,
            max_tokens=2000
        )
        
        html_content = response.choices[0].message.content
        
        # 分离主图和附图
        main_figures = []
        supp_figures = []
        
        for fig in figures[:15]:  # 限制最多15个图表
            fig_lower = fig.get('type', '').lower() + ' ' + fig.get('caption', '').lower()
            if 'supplement' in fig_lower or 'appendix' in fig_lower or 'supp' in fig_lower:
                supp_figures.append(fig)
            else:
                main_figures.append(fig)
        
        # 分析主图
        main_figures_html = analyze_figures_html(main_figures, "主图")
        
        # 分析附图
        supp_figures_html = analyze_figures_html(supp_figures, "附图") if supp_figures else ""
        
        return {
            "overall_html": html_content,
            "main_figures_html": main_figures_html,
            "supplementary_figures_html": supp_figures_html,
            "figures_data": {
                "main": main_figures,
                "supplementary": supp_figures
            }
        }
        
    except Exception as e:
        logger.error(f"结果分析失败: {e}")
        return {
            "overall_html": "<p>分析失败</p>",
            "main_figures_html": "",
            "supplementary_figures_html": "",
            "figures_data": {"main": [], "supplementary": []}
        }

def analyze_figures_html(figures: List[Dict], figure_type: str = "主图") -> str:
    """分析图表，返回HTML格式"""
    if not figures:
        return f"<p>暂无{figure_type}分析</p>"
    
    html_parts = []
    
    # 限制分析的图表数量，主图最多10个，附图最多5个
    max_figures = 10 if figure_type == "主图" else 5
    figures_to_analyze = figures[:max_figures]
    
    for i, fig in enumerate(figures_to_analyze):
        # 检测子图
        subfigures = detect_subfigures(fig)
        
        # 对于后面的图表，使用更简短的prompt以节省时间
        if i < 3:  # 前3个图表详细分析
            max_tokens = 1000
            analysis_detail = "详细"
        else:  # 后面的图表简要分析
            max_tokens = 500
            analysis_detail = "简要"
        
        fig_prompt = f"""{analysis_detail}分析这个图表，生成美观的HTML展示：

图表信息：
- 类型：{fig.get('type', 'figure')} {fig.get('number', '')}
- 标题：{fig.get('caption', '无标题')[:200]}  # 限制标题长度
- 上下文：{fig.get('context', '')[:500]}  # 限制上下文长度

{"检测到子图：" + ', '.join(subfigures[:4]) if subfigures else ""}  # 最多4个子图

请生成以下HTML结构（{analysis_detail}版本）：
<div class="figure-analysis">
    <div class="figure-header">
        <span class="figure-badge">{fig.get('type', 'Figure')} {fig.get('number', '')}</span>
        <h4>图表标题</h4>
    </div>
    
    <div class="figure-overview">
        <h5>📊 整体概览</h5>
        <p>这个图表展示了什么...</p>
    </div>
    
    {f'''<div class="subfigures">
        <h5>📈 子图分析</h5>
        <div class="subfigure-grid">
            {"".join([f'<div class="subfigure-item"><strong>{sf}:</strong> 描述...</div>' for sf in subfigures[:4]])}
        </div>
    </div>''' if subfigures and i < 3 else ''}
    
    <div class="figure-findings">
        <h5>💡 主要发现</h5>
        <ul>
            <li>发现1</li>
            {f'<li>发现2</li>' if i < 3 else ''}
        </ul>
    </div>
</div>
"""
        
        try:
            response = client.chat.completions.create(
                model=Config.MODEL,
                messages=[
                    {"role": "system", "content": "你是数据可视化解读专家，生成美观简洁的HTML分析报告。"},
                    {"role": "user", "content": fig_prompt}
                ],
                temperature=0.2,
                max_tokens=max_tokens,
                timeout=15  # 设置超时时间为15秒
            )
            
            html_parts.append(response.choices[0].message.content)
            
        except Exception as e:
            logger.error(f"图表分析失败: {e}")
            html_parts.append(f"<div class='figure-analysis'><p>图表 {fig.get('number', '')} 分析失败</p></div>")
    
    # 如果还有更多图表未分析
    if len(figures) > max_figures:
        html_parts.append(f"""
        <div class="info-card" style="text-align: center; margin-top: 20px;">
            <p style="color: var(--text-secondary);">
                还有 {len(figures) - max_figures} 个{figure_type}未详细分析
            </p>
        </div>
        """)
    
    return '\n'.join(html_parts)

def detect_subfigures(fig: Dict) -> List[str]:
    """检测图表中的子图"""
    subfigures = []
    context = fig.get('context', '').lower() + ' ' + fig.get('caption', '').lower()
    
    # 检测常见的子图标记
    # 模式1: (a), (b), (c) 或 a), b), c)
    pattern1 = re.findall(r'\([a-h]\)|\b[a-h]\)', context)
    
    # 模式2: panel a, panel b 或 A, B, C
    pattern2 = re.findall(r'panel [a-h]|[A-H][,\s]', context)
    
    # 模式3: 明确提到的子图
    if 'subfigure' in context or 'panel' in context:
        # 提取所有可能的子图标记
        all_markers = pattern1 + pattern2
        subfigures = list(set([m.strip('()').strip().upper() for m in all_markers]))
        subfigures.sort()
    
    return subfigures[:8]  # 最多返回8个子图

def generate_html_report(analysis_results: dict) -> str:
    """生成完整的HTML报告"""
    
    # 使用HTML模板而不是JSON转换
    html_template = f"""
    <style>
        .finding-card {{
            background: #f0f9ff;
            border-left: 4px solid #3b82f6;
            padding: 16px;
            margin: 16px 0;
            border-radius: 8px;
        }}
        .finding-card h4 {{
            color: #1e3a8a;
            margin-bottom: 8px;
        }}
        .evidence {{
            font-size: 12px;
            color: #64748b;
            margin-top: 8px;
            font-style: italic;
        }}
        .stats-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 16px;
            margin: 16px 0;
        }}
        .stat-item {{
            background: #f8fafc;
            padding: 12px;
            border-radius: 8px;
            display: flex;
            flex-direction: column;
        }}
        .stat-label {{
            font-size: 12px;
            color: #64748b;
            margin-bottom: 4px;
        }}
        .stat-value {{
            font-size: 18px;
            font-weight: bold;
            color: #1e3a8a;
        }}
        .figure-analysis {{
            background: white;
            border: 1px solid #e2e8f0;
            border-radius: 12px;
            padding: 20px;
            margin: 20px 0;
            box-shadow: 0 2px 4px rgba(0,0,0,0.05);
        }}
        .figure-header {{
            display: flex;
            align-items: center;
            gap: 12px;
            margin-bottom: 16px;
            padding-bottom: 12px;
            border-bottom: 2px solid #e2e8f0;
        }}
        .figure-badge {{
            background: #1e3a8a;
            color: white;
            padding: 4px 12px;
            border-radius: 20px;
            font-size: 12px;
            font-weight: 600;
        }}
        .subfigure-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(250px, 1fr));
            gap: 12px;
            margin: 12px 0;
        }}
        .subfigure-item {{
            background: #f8fafc;
            padding: 12px;
            border-radius: 8px;
            border-left: 3px solid #10b981;
        }}
        .figure-overview, .figure-findings, .figure-interpretation, .subfigures {{
            margin: 20px 0;
        }}
        .figure-overview h5, .figure-findings h5, .figure-interpretation h5, .subfigures h5 {{
            color: #1e3a8a;
            margin-bottom: 12px;
            font-size: 14px;
            font-weight: 600;
        }}
        .pattern-list {{
            list-style: none;
            padding: 0;
        }}
        .pattern-list li {{
            padding: 8px 0;
            padding-left: 24px;
            position: relative;
        }}
        .pattern-list li:before {{
            content: "→";
            position: absolute;
            left: 0;
            color: #3b82f6;
            font-weight: bold;
        }}
    </style>
    """
    
    return html_template

def analyze_discussion(text: str) -> dict:
    """分析讨论部分，提取创新点和局限性"""
    system_prompt = "你是学术论文讨论分析专家，能准确识别创新点、贡献和局限性。"
    
    user_prompt = f"""深入分析论文的讨论和结论部分，返回JSON：

{{
    "innovations": [
        {{
            "aspect": "创新方面",
            "description": "具体描述",
            "comparison": "与现有方法的对比"
        }}
    ],
    "contributions": {{
        "theoretical": ["理论贡献1", "理论贡献2"],
        "methodological": ["方法贡献1", "方法贡献2"],
        "practical": ["实践贡献1", "实践贡献2"]
    }},
    "limitations": [
        {{
            "limitation": "局限性描述",
            "impact": "对结果的影响",
            "future_work": "未来改进方向"
        }}
    ],
    "future_directions": ["未来研究方向1", "未来研究方向2"],
    "conclusions": ["主要结论1", "主要结论2"]
}}

文本内容：
{text[:5000]}"""
    
    return call_llm(system_prompt, user_prompt, temperature=0.3, max_tokens=2000)

async def analyze_sections_streaming(sections: PaperSections):
    """流式分析论文各部分，支持增量返回结果"""
    import asyncio
    from typing import AsyncGenerator
    
    async def analyze_with_callback(task_name: str, task_func, *args):
        """执行分析任务并返回结果"""
        try:
            loop = asyncio.get_event_loop()
            result = await loop.run_in_executor(executor, task_func, *args)
            return {"task": task_name, "status": "completed", "data": result}
        except Exception as e:
            logger.error(f"分析 {task_name} 失败: {e}")
            return {"task": task_name, "status": "failed", "error": str(e)}
    
    # 创建所有分析任务
    tasks = [
        analyze_with_callback("metadata", analyze_metadata, 
                            sections.title_page + "\n" + sections.abstract),
        analyze_with_callback("background", analyze_background,
                            sections.abstract + "\n" + sections.introduction),
        analyze_with_callback("methods", analyze_methods,
                            sections.abstract + "\n" + sections.methods),
        analyze_with_callback("results", analyze_results_html,
                            sections.results, sections.figures),
        analyze_with_callback("discussion", analyze_discussion,
                            sections.discussion + "\n" + sections.conclusion)
    ]
    
    # 使用 asyncio.as_completed 来获取完成的任务
    for completed_task in asyncio.as_completed(tasks):
        result = await completed_task
        yield result

async def analyze_sections_parallel(sections: PaperSections) -> dict:
    """并行分析论文各部分（保留原有功能）"""
    results = {}
    
    # 使用流式分析收集所有结果
    async for result in analyze_sections_streaming(sections):
        if result["status"] == "completed":
            results[result["task"]] = result["data"]
        else:
            results[result["task"]] = None
    
    # 合并结果
    return merge_analysis_results(results)

def merge_analysis_results(results: dict) -> dict:
    """合并各部分分析结果为完整报告"""
    
    # 处理results部分的新格式
    results_data = results.get("results", {})
    if isinstance(results_data, dict):
        # 新的HTML格式
        results_html = results_data.get("overall_html", "")
        main_figures_html = results_data.get("main_figures_html", "")
        supp_figures_html = results_data.get("supplementary_figures_html", "")
        figures_data = results_data.get("figures_data", {"main": [], "supplementary": []})
    else:
        # 兼容旧格式
        results_html = ""
        main_figures_html = ""
        supp_figures_html = ""
        figures_data = {"main": [], "supplementary": []}
    
    report = {
        # 基本信息
        "title": results.get("metadata", {}).get("title", ""),
        "title_cn": results.get("metadata", {}).get("title_cn", ""),
        "authors": results.get("metadata", {}).get("authors", []),
        "affiliations": results.get("metadata", {}).get("affiliations", []),
        "journal": results.get("metadata", {}).get("journal", ""),
        "year": results.get("metadata", {}).get("year", ""),
        "keywords": results.get("metadata", {}).get("keywords", []),
        "doi": results.get("metadata", {}).get("doi", ""),
        
        # 研究背景
        "background": results.get("background", {}),
        
        # 方法
        "methods": results.get("methods", {}),
        
        # 结果（新格式）
        "results": {
            "html": results_html,
            "main_figures_html": main_figures_html,
            "supplementary_figures_html": supp_figures_html,
            "figures_data": figures_data
        },
        
        # 讨论
        "discussion": results.get("discussion", {}),
    }
    
    return report

def generate_answer(question: str, context: Optional[dict] = None) -> str:
    """生成问题回答"""
    if context:
        # 构建详细的上下文
        context_parts = []
        
        # 添加基本信息
        if context.get('title_cn'):
            context_parts.append(f"标题：{context['title_cn']}")
        
        # 添加背景信息
        if context.get('background'):
            bg = context['background']
            if bg.get('motivation'):
                context_parts.append(f"研究动机：{bg['motivation']}")
            if bg.get('research_questions'):
                context_parts.append(f"研究问题：{', '.join(bg['research_questions'])}")
        
        # 添加方法信息
        if context.get('methods'):
            methods = context['methods']
            if methods.get('methodology'):
                context_parts.append(f"方法论：{methods['methodology']}")
            if methods.get('workflow'):
                context_parts.append(f"流程：{methods['workflow']}")
        
        # 添加结果信息
        if context.get('results'):
            results = context['results']
            if results.get('key_findings'):
                findings = [f['finding'] for f in results['key_findings'][:3]]
                context_parts.append(f"主要发现：{'; '.join(findings)}")
        
        # 添加创新点
        if context.get('discussion'):
            disc = context['discussion']
            if disc.get('innovations'):
                innovations = [i['description'] for i in disc['innovations'][:2]]
                context_parts.append(f"创新点：{'; '.join(innovations)}")
        
        context_str = '\n'.join(context_parts)
        
        system_prompt = "你是专业的科研文献分析助手，提供准确、有见地的回答。"
        user_prompt = f"""基于以下文献信息回答问题：

{context_str}

用户问题：{question}

请提供准确、详细的回答。如果问题涉及文献中没有的信息，请明确说明。"""
    else:
        system_prompt = "你是专业的科研助手，友好且专业。"
        user_prompt = f"用户问题：{question}\n\n请友好、专业地回答用户的问题。"
    
    try:
        response = client.chat.completions.create(
            model=Config.MODEL,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            temperature=0.5,
            max_tokens=1500
        )
        
        return response.choices[0].message.content
    except Exception as e:
        logger.error(f"生成回答失败: {e}")
        return "抱歉，回答生成失败，请重试。"

# 导出所有需要的函数
__all__ = [
    'Config',
    'PaperSections',
    'identify_sections',
    'analyze_sections_parallel',
    'analyze_sections_streaming',
    'merge_analysis_results',
    'generate_answer',
    'logger',
    'extract_json',
    'call_llm',
    'analyze_metadata',
    'analyze_background',
    'analyze_methods',
    'analyze_results_html',
    'analyze_discussion',
    'detect_subfigures',
    'analyze_figures_html',
    'generate_html_report'
]