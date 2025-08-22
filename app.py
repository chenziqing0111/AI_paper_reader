"""
文献阅读工具 - 优雅黄金分割版
黑白深蓝配色，极简专业
"""

from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
from typing import List, Dict, Optional
import PyPDF2
import io
import re
from openai import OpenAI
import json

app = FastAPI()

# CORS 设置
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# DeepSeek 客户端
client = OpenAI(
    api_key="sk-9b3ad78d6d51431c90091b575072e62f",
    base_url="https://api.deepseek.com/v1"
)

# 数据模型
class QuestionRequest(BaseModel):
    question: str
    context: Optional[dict] = None

# PDF 文本提取
def extract_text_from_pdf(pdf_file: bytes) -> str:
    """从 PDF 提取文本"""
    try:
        pdf_reader = PyPDF2.PdfReader(io.BytesIO(pdf_file))
        text = ""
        for page in pdf_reader.pages:
            text += page.extract_text() + "\n"
        return text
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"PDF 解析失败: {str(e)}")

# 清理文本
def clean_text(text: str) -> str:
    """清理提取的文本"""
    text = re.sub(r'\s+', ' ', text)
    text = re.sub(r'[^\w\s\u4e00-\u9fff.,;:!?()-]', '', text)
    if len(text) > 30000:
        text = text[:30000] + "..."
    return text

# 分析文献
def analyze_paper_with_deepseek(text: str) -> dict:
    """使用 DeepSeek 分析文献"""
    
    prompt = """你是一位专业的生物医学文献分析专家。请分析以下科研论文，并严格按照JSON格式返回分析结果。

论文内容：
{text}

请返回以下 JSON 格式（确保是有效的 JSON）：
{{
    "title_cn": "论文标题的中文翻译",
    "authors": ["作者1", "作者2"],
    "institution": "第一作者单位",
    "journal": "发表期刊",
    "publication_date": "发表时间",
    "summary": "一句话总结这篇文章做了什么",
    "background": {{
        "motivation": "研究动机（为什么要做这个研究）",
        "problem": "解决了什么问题",
        "significance": "研究意义是什么"
    }},
    "methods": {{
        "description": "方法概述",
        "workflow": "数据来源 → 处理方法 → 分析技术 → 输出结果"
    }},
    "results": [
        {{
            "figure_id": "图1",
            "description": "这个图展示了什么",
            "findings": "主要发现"
        }}
    ],
    "terms": [
        {{
            "term": "专业术语1",
            "explanation": "简要解释"
        }}
    ],
    "innovations": ["创新点1", "创新点2"],
    "significance": "这项研究的意义",
    "limitations": ["局限性1", "局限性2"]
}}

注意：
1. 只提取文中明确提到的信息
2. 专业术语只选择该领域的特殊概念或新方法
3. 如果某些信息找不到，该字段返回 null
4. 确保返回的是有效的 JSON 格式""".format(text=text[:15000])
    
    try:
        response = client.chat.completions.create(
            model="deepseek-chat",
            messages=[
                {"role": "system", "content": "你是专业的科研文献分析助手，总是返回格式化的JSON数据。"},
                {"role": "user", "content": prompt}
            ],
            temperature=0.3,
            max_tokens=3000
        )
        
        result_text = response.choices[0].message.content
        json_match = re.search(r'\{.*\}', result_text, re.DOTALL)
        if json_match:
            result_text = json_match.group()
        
        result = json.loads(result_text)
        return result
        
    except json.JSONDecodeError as e:
        print(f"JSON 解析错误: {e}")
        return {
            "title_cn": "解析失败",
            "summary": "JSON解析出错，请重试",
            "background": {"motivation": result_text[:500]},
            "methods": {"description": "解析失败"},
            "results": [],
            "terms": [],
            "innovations": ["解析失败"],
            "significance": "解析失败",
            "limitations": ["解析失败"]
        }
    except Exception as e:
        print(f"API 调用错误: {e}")
        raise HTTPException(status_code=500, detail=f"分析失败: {str(e)}")

# API 端点
@app.post("/analyze")
async def analyze_pdf(pdf: UploadFile = File(...)):
    """分析上传的 PDF 文献"""
    if not pdf.filename.endswith('.pdf'):
        raise HTTPException(status_code=400, detail="请上传 PDF 文件")
    
    pdf_bytes = await pdf.read()
    text = extract_text_from_pdf(pdf_bytes)
    text = clean_text(text)
    
    if len(text) < 100:
        raise HTTPException(status_code=400, detail="PDF 文本内容过少")
    
    analysis = analyze_paper_with_deepseek(text)
    return analysis

@app.post("/ask")
async def ask_question(request: QuestionRequest):
    """回答问题 - 支持有无文献上下文"""
    
    # 如果有文献上下文，基于文献回答
    if request.context:
        prompt = f"""基于以下文献分析结果，回答用户的问题。

文献信息：
标题：{request.context.get('title_cn', '未知')}
摘要：{request.context.get('summary', '未知')}
背景：{json.dumps(request.context.get('background', {}), ensure_ascii=False)}
方法：{json.dumps(request.context.get('methods', {}), ensure_ascii=False)}
结果：{json.dumps(request.context.get('results', []), ensure_ascii=False)}

用户问题：{request.question}

请简洁准确地回答问题。"""
    else:
        # 没有文献上下文，作为通用助手回答
        prompt = f"""你是一个专业的科研助手。用户问题：{request.question}

请友好、专业地回答用户的问题。如果是关于文献分析的问题，可以提供一般性的指导。"""
    
    try:
        response = client.chat.completions.create(
            model="deepseek-chat",
            messages=[
                {"role": "system", "content": "你是专业的科研文献分析助手，友好且专业。"},
                {"role": "user", "content": prompt}
            ],
            temperature=0.5,
            max_tokens=1000
        )
        
        answer = response.choices[0].message.content
        return {"answer": answer}
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"回答失败: {str(e)}")

@app.get("/", response_class=HTMLResponse)
async def root():
    """返回前端页面"""
    return """<!DOCTYPE html>
<html lang="zh">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>文献阅读助手</title>
    <style>
        * {
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }
        
        :root {
            --primary: #1e3a8a;
            --primary-dark: #1e2a5a;
            --primary-light: #3b82f6;
            --bg-main: #f8fafc;
            --bg-white: #ffffff;
            --text-primary: #1e293b;
            --text-secondary: #64748b;
            --border: #e2e8f0;
            --shadow: rgba(0, 0, 0, 0.1);
        }
        
        body {
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', 'PingFang SC', sans-serif;
            height: 100vh;
            display: flex;
            background: var(--bg-main);
            color: var(--text-primary);
            overflow: hidden;
        }
        
        /* 主容器 */
        .container {
            width: 100%;
            height: 100%;
            display: flex;
            padding: 20px;
            gap: 12px;
        }
        
        /* 左侧容器 - 40% */
        .left-container {
            width: 40%;
            min-width: 400px;
            display: flex;
            flex-direction: column;
            gap: 12px;
        }
        
        /* 右侧容器 - 60% */
        .right-container {
            flex: 1;
            min-width: 500px;
            display: flex;
        }
        
        /* 面板通用样式 */
        .panel {
            background: var(--bg-white);
            border-radius: 12px;
            box-shadow: 0 1px 3px var(--shadow);
            display: flex;
            flex-direction: column;
            overflow: hidden;
        }
        
        /* PDF 面板 */
        .pdf-panel {
            flex: 1.2;
        }
        
        /* 聊天面板 */
        .chat-panel {
            flex: 1;
            min-height: 300px;
        }
        
        /* 报告面板 */
        .report-panel {
            flex: 1;
        }
        
        /* 面板头部 */
        .panel-header {
            padding: 16px 20px;
            background: var(--bg-white);
            border-bottom: 1px solid var(--border);
            font-size: 14px;
            font-weight: 600;
            color: var(--text-primary);
            display: flex;
            align-items: center;
            justify-content: space-between;
        }
        
        .panel-header-left {
            display: flex;
            align-items: center;
            gap: 8px;
        }
        
        .panel-header-right {
            display: flex;
            align-items: center;
            gap: 8px;
        }
        
        .panel-header .icon {
            color: var(--primary);
        }
        
        /* 工具按钮 */
        .tool-btn {
            padding: 4px 8px;
            background: transparent;
            border: 1px solid var(--border);
            border-radius: 4px;
            color: var(--text-secondary);
            font-size: 12px;
            cursor: pointer;
            transition: all 0.3s;
        }
        
        .tool-btn:hover {
            background: var(--primary);
            color: white;
            border-color: var(--primary);
        }
        
        .zoom-controls {
            display: flex;
            align-items: center;
            gap: 4px;
            padding: 2px 4px;
            background: var(--bg-main);
            border-radius: 4px;
        }
        
        .zoom-btn {
            width: 24px;
            height: 24px;
            display: flex;
            align-items: center;
            justify-content: center;
            background: transparent;
            border: none;
            color: var(--text-secondary);
            cursor: pointer;
            border-radius: 4px;
            transition: all 0.2s;
        }
        
        .zoom-btn:hover {
            background: var(--primary);
            color: white;
        }
        
        .zoom-level {
            font-size: 11px;
            color: var(--text-secondary);
            min-width: 40px;
            text-align: center;
        }
        
        /* 全屏模式 */
        .fullscreen-mode .left-container,
        .fullscreen-mode .resizer-vertical {
            display: none;
        }
        
        .fullscreen-mode .right-container {
            width: 100% !important;
        }
        
        /* 面板内容 */
        .panel-content {
            flex: 1;
            overflow: hidden;
            display: flex;
            flex-direction: column;
        }
        
        /* 导航栏 */
        .report-nav {
            display: flex;
            gap: 0;
            background: var(--bg-main);
            padding: 0;
            border-bottom: 1px solid var(--border);
        }
        
        .nav-item {
            flex: 1;
            padding: 12px 16px;
            background: transparent;
            border: none;
            color: var(--text-secondary);
            font-size: 13px;
            cursor: pointer;
            transition: all 0.3s;
            border-bottom: 2px solid transparent;
            white-space: nowrap;
            text-align: center;
        }
        
        .nav-item:hover {
            color: var(--primary);
            background: rgba(30, 58, 138, 0.05);
        }
        
        .nav-item.active {
            color: var(--primary);
            border-bottom-color: var(--primary);
            background: var(--bg-white);
        }
        
        /* 报告内容 */
        .report-content {
            flex: 1;
            padding: 24px;
            overflow-y: auto;
        }
        
        #report-content h2 {
            color: var(--primary);
            font-size: 18px;
            margin: 28px 0 16px;
            padding-bottom: 8px;
            border-bottom: 1px solid var(--border);
        }
        
        #report-content h3 {
            color: var(--text-primary);
            font-size: 15px;
            margin: 20px 0 12px;
            font-weight: 600;
        }
        
        #report-content p {
            line-height: 1.7;
            color: var(--text-secondary);
            margin: 12px 0;
        }
        
        #report-content .info-grid {
            display: grid;
            grid-template-columns: 120px 1fr;
            gap: 12px;
            margin: 20px 0;
            padding: 20px;
            background: var(--bg-main);
            border-radius: 8px;
        }
        
        #report-content .info-label {
            font-weight: 600;
            color: var(--text-primary);
            font-size: 13px;
        }
        
        #report-content .info-value {
            color: var(--text-secondary);
            font-size: 13px;
        }
        
        /* PDF 查看器 */
        #pdf-viewer {
            flex: 1;
            display: flex;
            align-items: center;
            justify-content: center;
            padding: 20px;
            color: var(--text-secondary);
        }
        
        #pdf-viewer iframe {
            width: 100%;
            height: 100%;
            border: none;
            border-radius: 8px;
            background: var(--bg-white);
        }
        
        /* 上传区域 */
        .upload-area {
            display: flex;
            flex-direction: column;
            align-items: center;
            justify-content: center;
            gap: 20px;
            padding: 40px;
        }
        
        .upload-icon {
            width: 64px;
            height: 64px;
            color: var(--border);
        }
        
        .upload-btn {
            padding: 10px 24px;
            background: var(--primary);
            color: white;
            border: none;
            border-radius: 8px;
            font-size: 14px;
            font-weight: 500;
            cursor: pointer;
            transition: background 0.3s;
        }
        
        .upload-btn:hover {
            background: var(--primary-dark);
        }
        
        /* 聊天区域 */
        .chat-messages {
            flex: 1;
            padding: 20px;
            overflow-y: auto;
            display: flex;
            flex-direction: column;
            gap: 12px;
        }
        
        .message {
            padding: 10px 14px;
            border-radius: 12px;
            max-width: 85%;
            word-wrap: break-word;
            animation: fadeIn 0.3s;
        }
        
        @keyframes fadeIn {
            from { opacity: 0; transform: translateY(5px); }
            to { opacity: 1; transform: translateY(0); }
        }
        
        .message.user {
            background: var(--primary);
            color: white;
            align-self: flex-end;
            border-bottom-right-radius: 4px;
        }
        
        .message.assistant {
            background: var(--bg-main);
            color: var(--text-primary);
            align-self: flex-start;
            border-bottom-left-radius: 4px;
        }
        
        .message.system {
            background: linear-gradient(135deg, var(--bg-main), rgba(30, 58, 138, 0.05));
            color: var(--text-secondary);
            align-self: center;
            font-size: 13px;
            text-align: center;
            border: 1px solid var(--border);
        }
        
        /* 输入区域 */
        .chat-input {
            display: flex;
            padding: 16px;
            border-top: 1px solid var(--border);
            gap: 10px;
            background: var(--bg-main);
        }
        
        .chat-input input {
            flex: 1;
            padding: 10px 16px;
            border: 1px solid var(--border);
            border-radius: 8px;
            font-size: 14px;
            outline: none;
            transition: border-color 0.3s;
            background: var(--bg-white);
        }
        
        .chat-input input:focus {
            border-color: var(--primary);
        }
        
        .chat-input button {
            padding: 10px 20px;
            background: var(--primary);
            color: white;
            border: none;
            border-radius: 8px;
            font-size: 14px;
            cursor: pointer;
            transition: background 0.3s;
            font-weight: 500;
        }
        
        .chat-input button:hover:not(:disabled) {
            background: var(--primary-dark);
        }
        
        .chat-input button:disabled {
            opacity: 0.5;
            cursor: not-allowed;
        }
        
        /* 分隔条 */
        .resizer-vertical {
            width: 4px;
            background: var(--border);
            cursor: col-resize;
            position: relative;
            transition: background 0.3s;
            flex-shrink: 0;
        }
        
        .resizer-vertical:hover {
            background: var(--primary-light);
        }
        
        .resizer-horizontal {
            height: 4px;
            background: var(--border);
            cursor: row-resize;
            transition: background 0.3s;
            flex-shrink: 0;
        }
        
        .resizer-horizontal:hover {
            background: var(--primary-light);
        }
        
        /* 加载动画 */
        .loading-container {
            display: flex;
            flex-direction: column;
            align-items: center;
            justify-content: center;
            height: 300px;
            gap: 20px;
        }
        
        .loading-spinner {
            width: 40px;
            height: 40px;
            border: 3px solid var(--border);
            border-top-color: var(--primary);
            border-radius: 50%;
            animation: spin 1s linear infinite;
        }
        
        @keyframes spin {
            to { transform: rotate(360deg); }
        }
        
        .loading-text {
            color: var(--text-secondary);
            font-size: 14px;
        }
        
        /* AI 思考动画 */
        .thinking-indicator {
            display: inline-flex;
            align-items: center;
            gap: 4px;
            padding: 8px 12px;
            background: var(--bg-main);
            border-radius: 12px;
            margin: 8px 0;
        }
        
        .thinking-dot {
            width: 8px;
            height: 8px;
            background: var(--primary);
            border-radius: 50%;
            animation: thinking 1.4s ease-in-out infinite;
        }
        
        .thinking-dot:nth-child(1) { animation-delay: -0.32s; }
        .thinking-dot:nth-child(2) { animation-delay: -0.16s; }
        .thinking-dot:nth-child(3) { animation-delay: 0; }
        
        @keyframes thinking {
            0%, 80%, 100% {
                transform: scale(0.8);
                opacity: 0.5;
            }
            40% {
                transform: scale(1.2);
                opacity: 1;
            }
        }
        ::-webkit-scrollbar {
            width: 8px;
            height: 8px;
        }
        
        ::-webkit-scrollbar-track {
            background: var(--bg-main);
            border-radius: 4px;
        }
        
        ::-webkit-scrollbar-thumb {
            background: var(--border);
            border-radius: 4px;
        }
        
        ::-webkit-scrollbar-thumb:hover {
            background: var(--text-secondary);
        }
        
        /* 表格 */
        table {
            width: 100%;
            border-collapse: collapse;
            margin: 20px 0;
            font-size: 14px;
        }
        
        th {
            background: var(--bg-main);
            padding: 12px;
            text-align: left;
            font-weight: 600;
            color: var(--text-primary);
            border-bottom: 2px solid var(--border);
        }
        
        td {
            padding: 12px;
            border-bottom: 1px solid var(--border);
            color: var(--text-secondary);
        }
        
        /* 空状态 */
        .empty-state {
            display: flex;
            flex-direction: column;
            align-items: center;
            justify-content: center;
            height: 100%;
            color: var(--text-secondary);
            gap: 16px;
        }
        
        .empty-icon {
            font-size: 48px;
            opacity: 0.3;
        }
        
        .empty-text {
            font-size: 14px;
        }
    </style>
</head>
<body>
    <div class="container">
        <!-- 左侧容器 40% -->
        <div class="left-container" id="leftContainer">
            <!-- PDF 面板 -->
            <div class="panel pdf-panel" id="pdfPanel">
                <div class="panel-header">
                    <div class="panel-header-left">
                        <span class="icon">📄</span>
                        <span>PDF 原文</span>
                    </div>
                    <div class="panel-header-right">
                        <div class="zoom-controls" id="pdf-zoom-controls" style="display: none;">
                            <button class="zoom-btn" onclick="adjustPdfZoom(-10)">－</button>
                            <span class="zoom-level" id="pdf-zoom-level">100%</span>
                            <button class="zoom-btn" onclick="adjustPdfZoom(10)">＋</button>
                        </div>
                    </div>
                </div>
                <div class="panel-content">
                    <div id="pdf-viewer">
                        <div class="upload-area">
                            <svg class="upload-icon" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5" 
                                    d="M7 21h10a2 2 0 002-2V9.414a1 1 0 00-.293-.707l-5.414-5.414A1 1 0 0012.586 3H7a2 2 0 00-2 2v14a2 2 0 002 2z">
                                </path>
                            </svg>
                            <input type="file" id="file-input" accept=".pdf" style="display: none;">
                            <button class="upload-btn" onclick="document.getElementById('file-input').click()">
                                选择 PDF 文件
                            </button>
                        </div>
                    </div>
                </div>
            </div>
            
            <!-- 水平分隔条 -->
            <div class="resizer-horizontal" id="hResizer"></div>
            
            <!-- 聊天面板 -->
            <div class="panel chat-panel" id="chatPanel">
                <div class="panel-header">
                    <div class="panel-header-left">
                        <span class="icon">💬</span>
                        <span>智能问答</span>
                    </div>
                </div>
                <div class="panel-content">
                    <div class="chat-messages" id="chat-messages">
                        <div class="message system">
                            欢迎使用文献阅读助手，请上传 PDF 开始分析
                        </div>
                    </div>
                    <div class="chat-input">
                        <input type="text" id="question-input" placeholder="输入您的问题...">
                        <button onclick="sendQuestion()" id="send-btn">发送</button>
                    </div>
                </div>
            </div>
        </div>
        
        <!-- 垂直分隔条 -->
        <div class="resizer-vertical" id="vResizer"></div>
        
        <!-- 右侧容器 60% -->
        <div class="right-container" id="rightContainer">
            <div class="panel report-panel">
                <div class="panel-header">
                    <div class="panel-header-left">
                        <span class="icon">📊</span>
                        <span>分析报告</span>
                    </div>
                    <div class="panel-header-right">
                        <div class="zoom-controls">
                            <button class="zoom-btn" onclick="adjustReportZoom(-10)">－</button>
                            <span class="zoom-level" id="report-zoom-level">100%</span>
                            <button class="zoom-btn" onclick="adjustReportZoom(10)">＋</button>
                        </div>
                        <button class="tool-btn" onclick="toggleFullscreen()">
                            <span id="fullscreen-icon">⛶</span> 全屏
                        </button>
                    </div>
                </div>
                <div class="panel-content">
                    <!-- 导航栏 -->
                    <div class="report-nav" id="report-nav" style="display: none;">
                        <button class="nav-item active" onclick="scrollToSection('intro', this)">研究介绍</button>
                        <button class="nav-item" onclick="scrollToSection('background', this)">研究背景</button>
                        <button class="nav-item" onclick="scrollToSection('methods', this)">方法流程</button>
                        <button class="nav-item" onclick="scrollToSection('results', this)">主要结果</button>
                        <button class="nav-item" onclick="scrollToSection('terms', this)">专业术语</button>
                        <button class="nav-item" onclick="scrollToSection('summary', this)">总结</button>
                    </div>
                    <div class="report-content">
                        <div id="report-content">
                            <div class="empty-state">
                                <div class="empty-icon">📚</div>
                                <div class="empty-text">等待上传文献</div>
                                <div class="empty-text" style="font-size: 12px; opacity: 0.7;">
                                    上传 PDF 后将自动生成详细分析报告
                                </div>
                            </div>
                        </div>
                    </div>
                </div>
            </div>
        </div>
    </div>
    
    <script>
        let currentReport = null;
        let isAnalyzing = false;
        let pdfZoom = 100;
        let reportZoom = 100;
        let isFullscreen = false;
        
        // 初始化拖动调整
        function initResizers() {
            // 垂直分隔（左右）
            const vResizer = document.getElementById('vResizer');
            const leftContainer = document.getElementById('leftContainer');
            const rightContainer = document.getElementById('rightContainer');
            
            let isResizingV = false;
            let startX = 0;
            let startLeftWidth = 0;
            
            vResizer.addEventListener('mousedown', (e) => {
                isResizingV = true;
                startX = e.clientX;
                startLeftWidth = leftContainer.offsetWidth;
                document.body.style.cursor = 'col-resize';
                document.body.style.userSelect = 'none';
                e.preventDefault();
            });
            
            // 水平分隔（上下）
            const hResizer = document.getElementById('hResizer');
            const pdfPanel = document.getElementById('pdfPanel');
            const chatPanel = document.getElementById('chatPanel');
            
            let isResizingH = false;
            let startY = 0;
            let startPdfHeight = 0;
            
            hResizer.addEventListener('mousedown', (e) => {
                isResizingH = true;
                startY = e.clientY;
                startPdfHeight = pdfPanel.offsetHeight;
                document.body.style.cursor = 'row-resize';
                document.body.style.userSelect = 'none';
                e.preventDefault();
            });
            
            document.addEventListener('mousemove', (e) => {
                if (isResizingV) {
                    const diff = e.clientX - startX;
                    const newLeftWidth = startLeftWidth + diff;
                    const containerWidth = document.querySelector('.container').offsetWidth;
                    
                    // 限制在 30% - 60% 之间
                    const minWidth = containerWidth * 0.3;
                    const maxWidth = containerWidth * 0.6;
                    
                    if (newLeftWidth > minWidth && newLeftWidth < maxWidth) {
                        leftContainer.style.width = newLeftWidth + 'px';
                        leftContainer.style.flex = 'none';
                    }
                }
                
                if (isResizingH) {
                    const diff = e.clientY - startY;
                    const newPdfHeight = startPdfHeight + diff;
                    const containerHeight = leftContainer.offsetHeight;
                    
                    if (newPdfHeight > 200 && newPdfHeight < containerHeight - 250) {
                        pdfPanel.style.flex = 'none';
                        pdfPanel.style.height = newPdfHeight + 'px';
                        chatPanel.style.flex = '1';
                    }
                }
            });
            
            document.addEventListener('mouseup', () => {
                isResizingV = false;
                isResizingH = false;
                document.body.style.cursor = 'default';
                document.body.style.userSelect = 'auto';
            });
        }
        
        initResizers();
        
        // PDF 缩放
        function adjustPdfZoom(delta) {
            pdfZoom = Math.max(50, Math.min(200, pdfZoom + delta));
            document.getElementById('pdf-zoom-level').textContent = pdfZoom + '%';
            const iframe = document.querySelector('#pdf-viewer iframe');
            if (iframe) {
                iframe.style.transform = `scale(${pdfZoom / 100})`;
                iframe.style.transformOrigin = 'top left';
                iframe.style.width = `${100 * 100 / pdfZoom}%`;
                iframe.style.height = `${100 * 100 / pdfZoom}%`;
            }
        }
        
        // 报告缩放
        function adjustReportZoom(delta) {
            reportZoom = Math.max(50, Math.min(200, reportZoom + delta));
            document.getElementById('report-zoom-level').textContent = reportZoom + '%';
            const reportContent = document.querySelector('.report-content');
            reportContent.style.fontSize = `${14 * reportZoom / 100}px`;
        }
        
        // 全屏切换
        function toggleFullscreen() {
            isFullscreen = !isFullscreen;
            const container = document.querySelector('.container');
            if (isFullscreen) {
                container.classList.add('fullscreen-mode');
                document.getElementById('fullscreen-icon').textContent = '⛶';
            } else {
                container.classList.remove('fullscreen-mode');
                document.getElementById('fullscreen-icon').textContent = '⛶';
            }
        }
        
        // 键盘快捷键
        document.addEventListener('keydown', (e) => {
            // Ctrl/Cmd + 加号 放大
            if ((e.ctrlKey || e.metaKey) && (e.key === '=' || e.key === '+')) {
                e.preventDefault();
                if (document.activeElement.closest('.report-panel')) {
                    adjustReportZoom(10);
                } else if (document.activeElement.closest('.pdf-panel')) {
                    adjustPdfZoom(10);
                }
            }
            // Ctrl/Cmd + 减号 缩小
            if ((e.ctrlKey || e.metaKey) && e.key === '-') {
                e.preventDefault();
                if (document.activeElement.closest('.report-panel')) {
                    adjustReportZoom(-10);
                } else if (document.activeElement.closest('.pdf-panel')) {
                    adjustPdfZoom(-10);
                }
            }
            // Ctrl/Cmd + 0 重置
            if ((e.ctrlKey || e.metaKey) && e.key === '0') {
                e.preventDefault();
                if (document.activeElement.closest('.report-panel')) {
                    reportZoom = 100;
                    adjustReportZoom(0);
                } else if (document.activeElement.closest('.pdf-panel')) {
                    pdfZoom = 100;
                    adjustPdfZoom(0);
                }
            }
            // F11 或 Ctrl/Cmd + F 全屏
            if (e.key === 'F11' || ((e.ctrlKey || e.metaKey) && e.key === 'f')) {
                e.preventDefault();
                toggleFullscreen();
            }
        });
        
        // 触摸板缩放支持
        let lastScale = 1;
        document.addEventListener('wheel', (e) => {
            if (e.ctrlKey || e.metaKey) {
                e.preventDefault();
                const delta = e.deltaY > 0 ? -10 : 10;
                if (e.target.closest('.report-panel')) {
                    adjustReportZoom(delta);
                } else if (e.target.closest('.pdf-panel')) {
                    adjustPdfZoom(delta);
                }
            }
        }, { passive: false });
        
        // 导航滚动
        function scrollToSection(section, button) {
            const element = document.getElementById('section-' + section);
            if (element) {
                element.scrollIntoView({ behavior: 'smooth', block: 'start' });
                
                // 更新活动状态
                document.querySelectorAll('.nav-item').forEach(item => {
                    item.classList.remove('active');
                });
                button.classList.add('active');
            }
        }
        
        // 文件上传
        document.getElementById('file-input').addEventListener('change', async (e) => {
            const file = e.target.files[0];
            if (!file || !file.type.includes('pdf')) {
                alert('请选择 PDF 文件');
                return;
            }
            
            // 显示 PDF
            const fileURL = URL.createObjectURL(file);
            document.getElementById('pdf-viewer').innerHTML = 
                '<iframe src="' + fileURL + '"></iframe>';
            
            // 显示缩放控件
            document.getElementById('pdf-zoom-controls').style.display = 'flex';
            
            // 准备上传
            const formData = new FormData();
            formData.append('pdf', file);
            
            // 显示加载动画
            showLoadingAnimation();
            
            // 添加系统消息
            addMessage('正在分析文献，预计需要 10-30 秒...', 'system');
            addMessage('分析期间您可以随时向我提问，我会尽力帮助您', 'assistant');
            
            isAnalyzing = true;
            
            try {
                const response = await fetch('http://localhost:8000/analyze', {
                    method: 'POST',
                    body: formData
                });
                
                if (!response.ok) throw new Error('分析失败');
                
                const data = await response.json();
                currentReport = data;
                
                // 渲染报告
                renderReport(data);
                
                // 显示导航栏
                document.getElementById('report-nav').style.display = 'flex';
                
                addMessage('分析完成！报告已生成，有任何问题都可以问我', 'system');
                
            } catch (error) {
                console.error('Error:', error);
                document.getElementById('report-content').innerHTML = 
                    '<div class="empty-state">' +
                        '<div style="color: #ef4444;">分析失败</div>' +
                        '<div style="font-size: 13px; margin-top: 8px;">' + error.message + '</div>' +
                    '</div>';
                addMessage('分析失败，请重试', 'system');
            } finally {
                isAnalyzing = false;
            }
        });
        
        // 显示加载动画
        function showLoadingAnimation() {
            document.getElementById('report-content').innerHTML = `
                <div class="loading-container">
                    <div class="loading-spinner"></div>
                    <div class="loading-text">正在分析文献...</div>
                </div>
            `;
        }
        
        // 渲染报告
        function renderReport(data) {
            let html = '';
            
            // 1. 研究介绍
            html += '<div id="section-intro"><h2>1. 研究介绍</h2><div class="info-grid">';
            const fields = [
                { label: '中文标题', value: data.title_cn },
                { label: '作者', value: data.authors ? data.authors.join(', ') : null },
                { label: '机构', value: data.institution },
                { label: '期刊', value: data.journal },
                { label: '发表时间', value: data.publication_date }
            ];
            
            fields.forEach(field => {
                html += '<span class="info-label">' + field.label + '</span>';
                html += '<span class="info-value">' + (field.value || '—') + '</span>';
            });
            html += '</div>';
            if (data.summary) {
                html += '<p>' + data.summary + '</p>';
            }
            html += '</div>';
            
            // 2. 研究背景
            html += '<div id="section-background"><h2>2. 研究背景</h2>';
            if (data.background) {
                if (data.background.motivation) {
                    html += '<h3>研究动机</h3><p>' + data.background.motivation + '</p>';
                }
                if (data.background.problem) {
                    html += '<h3>解决的问题</h3><p>' + data.background.problem + '</p>';
                }
                if (data.background.significance) {
                    html += '<h3>研究意义</h3><p>' + data.background.significance + '</p>';
                }
            }
            html += '</div>';
            
            // 3. 方法流程
            html += '<div id="section-methods"><h2>3. 方法流程</h2>';
            if (data.methods) {
                if (data.methods.description) {
                    html += '<p>' + data.methods.description + '</p>';
                }
                if (data.methods.workflow) {
                    html += '<div style="padding: 16px; background: var(--bg-main); border-radius: 8px; margin: 16px 0;">';
                    html += '<pre style="margin: 0; white-space: pre-wrap; color: var(--text-secondary); font-size: 13px;">' + data.methods.workflow + '</pre>';
                    html += '</div>';
                }
            }
            html += '</div>';
            
            // 4. 主要结果
            html += '<div id="section-results"><h2>4. 主要结果</h2>';
            if (data.results && data.results.length > 0) {
                data.results.forEach(r => {
                    html += '<div style="margin: 16px 0; padding: 16px; background: var(--bg-main); border-radius: 8px;">';
                    html += '<h3>' + r.figure_id + '</h3>';
                    html += '<p>' + r.description + '</p>';
                    if (r.findings) {
                        html += '<p><strong>主要发现：</strong>' + r.findings + '</p>';
                    }
                    html += '</div>';
                });
            }
            html += '</div>';
            
            // 5. 专业术语
            if (data.terms && data.terms.length > 0) {
                html += '<div id="section-terms"><h2>5. 专业术语</h2><ul style="list-style: none; padding: 0;">';
                data.terms.forEach(t => {
                    html += '<li style="margin: 12px 0; padding: 12px; background: var(--bg-main); border-radius: 8px; border-left: 3px solid var(--primary);">';
                    html += '<strong>' + t.term + '：</strong>' + t.explanation;
                    html += '</li>';
                });
                html += '</ul></div>';
            }
            
            // 6. 总结
            html += '<div id="section-summary"><h2>6. 总结</h2><table>';
            html += '<tr><th>创新点</th><td>' + (data.innovations ? data.innovations.join('<br>') : '—') + '</td></tr>';
            html += '<tr><th>意义</th><td>' + (data.significance || '—') + '</td></tr>';
            html += '<tr><th>局限性</th><td>' + (data.limitations ? data.limitations.join('<br>') : '—') + '</td></tr>';
            html += '</table></div>';
            
            document.getElementById('report-content').innerHTML = html;
        }
        
        // 发送问题
        async function sendQuestion() {
            const input = document.getElementById('question-input');
            const question = input.value.trim();
            
            if (!question) return;
            
            addMessage(question, 'user');
            input.value = '';
            
            // 显示思考动画
            showThinking();
            
            input.disabled = true;
            document.getElementById('send-btn').disabled = true;
            
            try {
                // 发送请求，如果有报告就带上，没有就不带
                const response = await fetch('http://localhost:8000/ask', {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                    },
                    body: JSON.stringify({
                        question: question,
                        context: currentReport  // 可能为 null
                    })
                });
                
                const data = await response.json();
                hideThinking();
                addMessage(data.answer, 'assistant');
            } catch (error) {
                hideThinking();
                addMessage('抱歉，回答失败。请重试。', 'assistant');
            } finally {
                input.disabled = false;
                document.getElementById('send-btn').disabled = false;
                input.focus();
            }
        }
        
        // 显示思考动画
        function showThinking() {
            const messagesDiv = document.getElementById('chat-messages');
            const thinkingDiv = document.createElement('div');
            thinkingDiv.id = 'thinking-indicator';
            thinkingDiv.className = 'thinking-indicator';
            thinkingDiv.innerHTML = `
                <div class="thinking-dot"></div>
                <div class="thinking-dot"></div>
                <div class="thinking-dot"></div>
            `;
            messagesDiv.appendChild(thinkingDiv);
            messagesDiv.scrollTop = messagesDiv.scrollHeight;
        }
        
        // 隐藏思考动画
        function hideThinking() {
            const thinkingDiv = document.getElementById('thinking-indicator');
            if (thinkingDiv) {
                thinkingDiv.remove();
            }
        }
        
        // 添加消息
        function addMessage(text, type) {
            const messagesDiv = document.getElementById('chat-messages');
            const messageDiv = document.createElement('div');
            messageDiv.className = 'message ' + type;
            messageDiv.textContent = text;
            messagesDiv.appendChild(messageDiv);
            messagesDiv.scrollTop = messagesDiv.scrollHeight;
        }
        
        // 回车发送
        document.getElementById('question-input').addEventListener('keypress', (e) => {
            if (e.key === 'Enter' && !e.shiftKey) {
                e.preventDefault();
                sendQuestion();
            }
        });
    </script>
</body>
</html>"""

# 启动服务器
if __name__ == "__main__":
    import uvicorn
    print("🚀 文献阅读工具 - 优雅版")
    print("🎨 黑白深蓝配色，专业简洁")
    print("📐 黄金分割布局 (40:60)")
    print("🌐 浏览器访问: http://localhost:8000")
    uvicorn.run(app, host="0.0.0.0", port=8000)