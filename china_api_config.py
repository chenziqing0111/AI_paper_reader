"""
china_api_config.py - 中国地区API配置
支持多种国内大模型和图像识别服务
"""

import os
from typing import Optional, Dict, Any
import requests
import base64
from pdf2image import convert_from_bytes
import io

class ChinaAPIConfig:
    """中国地区可用的API配置"""
    
    # DeepSeek (已有)
    DEEPSEEK_API_KEY = "sk-9b3ad78d6d51431c90091b575072e62f"
    DEEPSEEK_BASE_URL = "https://api.deepseek.com/v1"
    
    # 通义千问 (阿里云)
    QWEN_API_KEY = os.getenv("QWEN_API_KEY", "")
    QWEN_BASE_URL = "https://dashscope.aliyuncs.com/api/v1"
    
    # 文心一言 (百度)
    ERNIE_API_KEY = os.getenv("ERNIE_API_KEY", "")
    ERNIE_SECRET_KEY = os.getenv("ERNIE_SECRET_KEY", "")
    
    # 智谱AI (GLM)
    ZHIPU_API_KEY = os.getenv("ZHIPU_API_KEY", "")
    
    # 讯飞星火
    SPARK_APP_ID = os.getenv("SPARK_APP_ID", "")
    SPARK_API_KEY = os.getenv("SPARK_API_KEY", "")
    SPARK_API_SECRET = os.getenv("SPARK_API_SECRET", "")
    
    # 选择使用的模型
    DEFAULT_LLM = "deepseek"  # 可选: deepseek, qwen, ernie, glm, spark
    DEFAULT_VISION_MODEL = "qwen-vl"  # 用于图像识别

class PDFImageExtractor:
    """从PDF提取图片用于分析"""
    
    @staticmethod
    def extract_images_from_pdf(pdf_bytes: bytes, page_numbers: Optional[list] = None) -> list:
        """
        从PDF提取图片
        
        Args:
            pdf_bytes: PDF文件字节
            page_numbers: 要提取的页码列表，None表示全部
            
        Returns:
            图片列表，每个元素为 {page: int, image: PIL.Image, bbox: tuple}
        """
        try:
            # 使用pdf2image库转换PDF页面为图片
            images = convert_from_bytes(
                pdf_bytes,
                dpi=150,  # 适中的分辨率
                fmt='PNG',
                first_page=page_numbers[0] if page_numbers else None,
                last_page=page_numbers[-1] if page_numbers else None
            )
            
            extracted_images = []
            for i, img in enumerate(images):
                page_num = page_numbers[i] if page_numbers else i + 1
                
                # 检测图片区域（简单方法：查找非白色区域）
                # 实际项目中可以使用更复杂的图像处理
                extracted_images.append({
                    'page': page_num,
                    'image': img,
                    'type': 'full_page'  # 或者检测是否为图表
                })
            
            return extracted_images
            
        except Exception as e:
            print(f"图片提取失败: {e}")
            return []
    
    @staticmethod
    def image_to_base64(image) -> str:
        """将PIL图片转换为base64"""
        buffer = io.BytesIO()
        image.save(buffer, format='PNG')
        img_str = base64.b64encode(buffer.getvalue()).decode()
        return img_str

class VisionModelAnalyzer:
    """使用视觉模型分析图表"""
    
    def __init__(self, model_type: str = "qwen-vl"):
        self.model_type = model_type
        self.config = ChinaAPIConfig()
    
    def analyze_figure_with_vision(self, image_base64: str, context: str = "") -> dict:
        """
        使用视觉模型分析图表
        
        Args:
            image_base64: 图片的base64编码
            context: 图表的文本上下文
            
        Returns:
            分析结果字典
        """
        
        if self.model_type == "qwen-vl":
            return self._analyze_with_qwen_vl(image_base64, context)
        elif self.model_type == "glm-4v":
            return self._analyze_with_glm_4v(image_base64, context)
        else:
            # 降级到纯文本分析
            return self._analyze_with_text_only(context)
    
    def _analyze_with_qwen_vl(self, image_base64: str, context: str) -> dict:
        """使用通义千问视觉模型分析"""
        
        prompt = f"""请详细分析这个科研图表：

1. 图表类型（柱状图/折线图/散点图/热图等）
2. 坐标轴信息（X轴和Y轴分别表示什么）
3. 图例说明（如果有）
4. 子图分析（如果包含子图a,b,c,d等，请分别说明）
5. 数据趋势和模式
6. 主要发现和结论

上下文信息：{context[:500]}

请返回JSON格式的分析结果。"""
        
        # 这里需要根据实际的API文档调用
        # 示例代码
        try:
            # 实际调用API的代码
            result = {
                "figure_type": "从图像识别",
                "axes": {"x": "X轴", "y": "Y轴"},
                "subfigures": [],
                "trends": [],
                "findings": []
            }
            return result
        except Exception as e:
            print(f"视觉分析失败: {e}")
            return self._analyze_with_text_only(context)
    
    def _analyze_with_glm_4v(self, image_base64: str, context: str) -> dict:
        """使用智谱GLM-4V模型分析"""
        # 类似实现
        pass
    
    def _analyze_with_text_only(self, context: str) -> dict:
        """纯文本分析作为后备方案"""
        return {
            "figure_type": "unknown",
            "description": "基于文本上下文的分析",
            "context_analysis": context[:200]
        }

class FigureAnalyzerPro:
    """增强的图表分析器"""
    
    def __init__(self, use_vision: bool = False):
        self.use_vision = use_vision
        self.vision_analyzer = VisionModelAnalyzer() if use_vision else None
    
    def analyze_figures_advanced(self, pdf_bytes: bytes, text_figures: list) -> dict:
        """
        高级图表分析，结合文本和图像
        
        Args:
            pdf_bytes: PDF原始字节
            text_figures: 从文本提取的图表信息
            
        Returns:
            分析结果，包含主图和附图
        """
        
        # 分离主图和附图
        main_figures = []
        supplementary_figures = []
        
        for fig in text_figures:
            fig_text = (fig.get('type', '') + ' ' + 
                       fig.get('caption', '') + ' ' + 
                       fig.get('context', '')).lower()
            
            # 判断是否为附图
            if any(keyword in fig_text for keyword in 
                   ['supplement', 'appendix', 'supp', 'additional', 'extended']):
                supplementary_figures.append(fig)
            else:
                main_figures.append(fig)
        
        # 如果启用视觉分析，提取PDF中的图片
        if self.use_vision and pdf_bytes:
            images = PDFImageExtractor.extract_images_from_pdf(pdf_bytes)
            # 匹配图片和文本描述
            # ... 匹配逻辑
        
        # 分析主图
        main_analysis = self._analyze_figure_group(main_figures, "主图")
        
        # 分析附图
        supp_analysis = self._analyze_figure_group(supplementary_figures, "附图")
        
        return {
            "main_figures": main_analysis,
            "supplementary_figures": supp_analysis,
            "total_figures": len(main_figures) + len(supplementary_figures),
            "has_subfigures": self._detect_subfigures(text_figures)
        }
    
    def _analyze_figure_group(self, figures: list, group_type: str) -> list:
        """分析一组图表"""
        analyzed = []
        
        for fig in figures:
            # 检测子图
            subfigures = self._extract_subfigures(fig)
            
            analysis = {
                "id": f"{fig.get('type', 'Figure')} {fig.get('number', '')}",
                "caption": fig.get('caption', ''),
                "type": self._detect_figure_type(fig),
                "subfigures": subfigures,
                "main_analysis": self._analyze_main_figure(fig),
                "subfigure_analysis": [
                    self._analyze_subfigure(fig, sf) for sf in subfigures
                ] if subfigures else []
            }
            
            analyzed.append(analysis)
        
        return analyzed
    
    def _extract_subfigures(self, figure: dict) -> list:
        """提取子图标识"""
        text = (figure.get('caption', '') + ' ' + figure.get('context', '')).lower()
        
        subfigures = []
        
        # 模式1: (a), (b), (c), (d)
        import re
        pattern1 = re.findall(r'\([a-h]\)', text)
        
        # 模式2: panel A, panel B
        pattern2 = re.findall(r'panel\s+[a-h]', text, re.IGNORECASE)
        
        # 模式3: A, B, C, D 在句首
        pattern3 = re.findall(r'^[A-H][,.)]\s', text, re.MULTILINE)
        
        # 合并所有找到的子图标识
        all_markers = pattern1 + pattern2 + pattern3
        
        if all_markers:
            # 标准化为大写字母
            for marker in all_markers:
                letter = re.search(r'[a-hA-H]', marker)
                if letter:
                    subfigures.append(letter.group().upper())
            
            # 去重并排序
            subfigures = sorted(list(set(subfigures)))
        
        return subfigures[:8]  # 最多8个子图
    
    def _detect_figure_type(self, figure: dict) -> str:
        """检测图表类型"""
        text = (figure.get('caption', '') + ' ' + figure.get('context', '')).lower()
        
        # 基于关键词检测
        if 'bar' in text or 'histogram' in text:
            return 'bar_chart'
        elif 'line' in text or 'curve' in text or 'trend' in text:
            return 'line_chart'
        elif 'scatter' in text or 'correlation' in text:
            return 'scatter_plot'
        elif 'heat' in text or 'matrix' in text:
            return 'heatmap'
        elif 'box' in text or 'whisker' in text:
            return 'box_plot'
        elif 'pie' in text or 'donut' in text:
            return 'pie_chart'
        elif 'flow' in text or 'diagram' in text:
            return 'flow_diagram'
        elif 'microscop' in text or 'image' in text or 'photo' in text:
            return 'photograph'
        else:
            return 'unknown'
    
    def _analyze_main_figure(self, figure: dict) -> dict:
        """分析主图"""
        return {
            "overview": "整体图表展示的内容",
            "key_message": "主要传达的信息",
            "data_source": "数据来源"
        }
    
    def _analyze_subfigure(self, figure: dict, subfigure_id: str) -> dict:
        """分析子图"""
        return {
            "id": subfigure_id,
            "description": f"子图{subfigure_id}的具体内容",
            "finding": "这个子图的发现"
        }
    
    def _detect_subfigures(self, figures: list) -> bool:
        """检测是否包含子图"""
        for fig in figures:
            if self._extract_subfigures(fig):
                return True
        return False

# 使用示例
def setup_china_api():
    """设置中国地区API"""
    config = ChinaAPIConfig()
    
    # 选择要使用的模型
    if config.DEFAULT_LLM == "deepseek":
        # 已经在backend.py中配置
        pass
    elif config.DEFAULT_LLM == "qwen":
        # 配置通义千问
        pass
    # ... 其他模型配置
    
    return config

# 导出
__all__ = [
    'ChinaAPIConfig',
    'PDFImageExtractor', 
    'VisionModelAnalyzer',
    'FigureAnalyzerPro',
    'setup_china_api'
]