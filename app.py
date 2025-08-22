"""
app.py - 主应用入口
整合所有模块的FastAPI应用
"""

from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from typing import Optional
import PyPDF2
import io
import os

# 导入后端模块
from backend import (
    identify_sections,
    analyze_sections_parallel,
    analyze_sections_streaming,  # 添加这个导入
    generate_answer,
    merge_analysis_results,  # 添加这个导入
    logger
)

app = FastAPI()

# CORS 设置
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 静态文件服务
if os.path.exists("static"):
    app.mount("/static", StaticFiles(directory="static"), name="static")

# 数据模型
class QuestionRequest(BaseModel):
    question: str
    context: Optional[dict] = None

# PDF 文本提取
def extract_text_from_pdf(pdf_file: bytes):
    """从 PDF 提取文本，返回全文和分页文本"""
    try:
        pdf_reader = PyPDF2.PdfReader(io.BytesIO(pdf_file))
        full_text = ""
        page_texts = []
        
        for page_num, page in enumerate(pdf_reader.pages):
            page_text = page.extract_text()
            page_texts.append(page_text)
            full_text += f"\n--- Page {page_num + 1} ---\n" + page_text
            
        return full_text, page_texts
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"PDF 解析失败: {str(e)}")

# API 端点
@app.post("/analyze-stream")
async def analyze_pdf_stream(pdf: UploadFile = File(...)):
    """分析上传的 PDF 文献 - 流式返回"""
    from fastapi.responses import StreamingResponse
    import json
    
    if not pdf.filename.endswith('.pdf'):
        raise HTTPException(status_code=400, detail="请上传 PDF 文件")
    
    # 先读取PDF内容到内存，避免文件关闭问题
    try:
        pdf_bytes = await pdf.read()
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"读取PDF失败: {str(e)}")
    
    async def generate():
        try:
            # 使用已读取的字节数据
            full_text, page_texts = extract_text_from_pdf(pdf_bytes)
            
            if len(full_text) < 100:
                yield f"data: {json.dumps({'error': 'PDF 文本内容过少'})}\n\n"
                return
            
            # 识别论文各部分
            logger.info("正在识别论文结构...")
            sections = identify_sections(full_text, page_texts)
            
            yield f"data: {json.dumps({'status': 'analyzing', 'message': '正在并行分析各部分...'})}\n\n"
            
            # 流式分析各部分
            partial_results = {}
            async for result in analyze_sections_streaming(sections):
                task_name = result["task"]
                
                if result["status"] == "completed":
                    partial_results[task_name] = result["data"]
                    
                    # 发送部分结果
                    yield f"data: {json.dumps({
                        'status': 'partial',
                        'task': task_name,
                        'completed': list(partial_results.keys()),
                        'data': merge_analysis_results(partial_results)
                    })}\n\n"
                else:
                    yield f"data: {json.dumps({
                        'status': 'task_failed',
                        'task': task_name,
                        'error': result.get('error', 'Unknown error')
                    })}\n\n"
            
            # 发送完整结果
            final_report = merge_analysis_results(partial_results)
            yield f"data: {json.dumps({
                'status': 'completed',
                'data': final_report
            })}\n\n"
            
        except Exception as e:
            logger.error(f"流式分析失败: {e}")
            yield f"data: {json.dumps({'error': str(e)})}\n\n"
    
    return StreamingResponse(generate(), media_type="text/event-stream")

@app.post("/analyze")
async def analyze_pdf(pdf: UploadFile = File(...)):
    """分析上传的 PDF 文献 - 分段深度解析（兼容旧版）"""
    if not pdf.filename.endswith('.pdf'):
        raise HTTPException(status_code=400, detail="请上传 PDF 文件")
    
    try:
        # 读取 PDF
        pdf_bytes = await pdf.read()
        full_text, page_texts = extract_text_from_pdf(pdf_bytes)
        
        if len(full_text) < 100:
            raise HTTPException(status_code=400, detail="PDF 文本内容过少")
        
        # 识别论文各部分
        logger.info("正在识别论文结构...")
        sections = identify_sections(full_text, page_texts)
        
        # 并行分析各部分
        logger.info("正在并行分析各部分...")
        analysis = await analyze_sections_parallel(sections)
        
        logger.info("分析完成")
        return analysis
        
    except Exception as e:
        logger.error(f"分析失败: {e}")
        raise HTTPException(status_code=500, detail=f"分析失败: {str(e)}")

@app.post("/ask")
async def ask_question(request: QuestionRequest):
    """回答问题 - 支持有无文献上下文"""
    try:
        answer = generate_answer(request.question, request.context)
        return {"answer": answer}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"回答失败: {str(e)}")

@app.get("/", response_class=HTMLResponse)
async def root():
    """返回前端页面"""
    # 读取JavaScript文件内容
    frontend_js = ""
    report_renderer_js = ""
    
    try:
        if os.path.exists('static/frontend.js'):
            with open('static/frontend.js', 'r', encoding='utf-8') as f:
                frontend_js = f.read()
    except Exception as e:
        logger.error(f"读取frontend.js失败: {e}")
    
    try:
        if os.path.exists('static/report-renderer.js'):
            with open('static/report-renderer.js', 'r', encoding='utf-8') as f:
                report_renderer_js = f.read()
    except Exception as e:
        logger.error(f"读取report-renderer.js失败: {e}")
    
    # 如果文件不存在，使用基础JavaScript
    if not frontend_js:
        frontend_js = """
        // 基础JavaScript代码
        let currentReport = null;
        let isAnalyzing = false;
        let pdfZoom = 100;
        let reportZoom = 100;
        let isFullscreen = false;
        
        // 初始化
        document.addEventListener('DOMContentLoaded', function() {
            initResizers();
            initEventListeners();
        });
        
        function initResizers() {
            console.log('初始化拖动调整');
        }
        
        function initEventListeners() {
            document.getElementById('file-input').addEventListener('change', handleFileUpload);
            document.getElementById('question-input').addEventListener('keypress', (e) => {
                if (e.key === 'Enter' && !e.shiftKey) {
                    e.preventDefault();
                    sendQuestion();
                }
            });
        }
        
        async function handleFileUpload(e) {
            const file = e.target.files[0];
            if (!file || !file.type.includes('pdf')) {
                alert('请选择 PDF 文件');
                return;
            }
            
            const fileURL = URL.createObjectURL(file);
            document.getElementById('pdf-viewer').innerHTML = '<iframe src="' + fileURL + '"></iframe>';
            document.getElementById('pdf-zoom-controls').style.display = 'flex';
            
            const formData = new FormData();
            formData.append('pdf', file);
            
            showAnalysisProgress();
            addMessage('正在进行深度分析，预计需要 1-3 分钟...', 'system');
            
            try {
                const response = await fetch('http://localhost:8000/analyze', {
                    method: 'POST',
                    body: formData
                });
                
                if (!response.ok) throw new Error('分析失败');
                
                const data = await response.json();
                currentReport = data;
                renderDetailedReport(data);
                document.getElementById('report-tabs').style.display = 'flex';
                addMessage('深度分析完成！', 'system');
            } catch (error) {
                console.error('Error:', error);
                document.getElementById('report-content').innerHTML = 
                    '<div class="empty-state"><div style="color: #ef4444;">分析失败</div></div>';
                addMessage('分析失败，请重试', 'system');
            }
        }
        
        function showAnalysisProgress() {
            const progressHTML = `
                <div class="analysis-progress-container">
                    <div class="loading-spinner"></div>
                    <h3 style="color: #1e3a8a; margin: 20px 0 10px;">正在生成深度分析报告</h3>
                    <p style="color: #64748b; font-size: 14px;">预计需要 1-3 分钟</p>
                </div>
            `;
            document.getElementById('report-content').innerHTML = progressHTML;
        }
        
        function renderDetailedReport(data) {
            let html = '<div id="section-overview" class="report-section active">';
            html += '<h2>论文概览</h2>';
            html += '<div class="info-card"><div class="info-grid">';
            
            const fields = [
                { label: '中文标题', value: data.title_cn },
                { label: '英文标题', value: data.title },
                { label: '作者', value: data.authors ? data.authors.join(', ') : null }
            ];
            
            fields.forEach(field => {
                html += '<span class="info-label">' + field.label + '</span>';
                html += '<span class="info-value">' + (field.value || '—') + '</span>';
            });
            
            html += '</div></div></div>';
            document.getElementById('report-content').innerHTML = html;
        }
        
        async function sendQuestion() {
            const input = document.getElementById('question-input');
            const question = input.value.trim();
            if (!question) return;
            
            addMessage(question, 'user');
            input.value = '';
            
            try {
                const response = await fetch('http://localhost:8000/ask', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({question: question, context: currentReport})
                });
                
                const data = await response.json();
                addMessage(data.answer, 'assistant');
            } catch (error) {
                addMessage('抱歉，回答失败。', 'assistant');
            }
        }
        
        function addMessage(text, type) {
            const messagesDiv = document.getElementById('chat-messages');
            const messageDiv = document.createElement('div');
            messageDiv.className = 'message ' + type;
            
            if (type === 'assistant') {
                messageDiv.innerHTML = parseMarkdown(text);
            } else {
                messageDiv.textContent = text;
            }
            
            messagesDiv.appendChild(messageDiv);
            messagesDiv.scrollTop = messagesDiv.scrollHeight;
        }
        
        function parseMarkdown(text) {
            let html = text.replace(/</g, '&lt;').replace(/>/g, '&gt;');
            html = html.replace(/\\*\\*(.*?)\\*\\*/g, '<strong>$1</strong>');
            html = html.replace(/\\*(.*?)\\*/g, '<em>$1</em>');
            html = html.replace(/`(.*?)`/g, '<code>$1</code>');
            html = html.replace(/\\n/g, '<br>');
            return '<p>' + html + '</p>';
        }
        
        function adjustPdfZoom(delta) {
            pdfZoom = Math.max(50, Math.min(200, pdfZoom + delta));
            document.getElementById('pdf-zoom-level').textContent = pdfZoom + '%';
            const iframe = document.querySelector('#pdf-viewer iframe');
            if (iframe) {
                iframe.style.transform = 'scale(' + (pdfZoom / 100) + ')';
                iframe.style.width = (100 * 100 / pdfZoom) + '%';
                iframe.style.height = (100 * 100 / pdfZoom) + '%';
            }
        }
        
        function adjustReportZoom(delta) {
            reportZoom = Math.max(50, Math.min(200, reportZoom + delta));
            document.getElementById('report-zoom-level').textContent = reportZoom + '%';
        }
        
        function toggleFullscreen() {
            isFullscreen = !isFullscreen;
            const container = document.querySelector('.container');
            if (isFullscreen) {
                container.classList.add('fullscreen-mode');
            } else {
                container.classList.remove('fullscreen-mode');
            }
        }
        
        function switchTab(tabName, button) {
            document.querySelectorAll('.tab-item').forEach(tab => {
                tab.classList.remove('active');
            });
            button.classList.add('active');
            
            document.querySelectorAll('.report-section').forEach(section => {
                section.classList.remove('active');
            });
            const section = document.getElementById('section-' + tabName);
            if (section) {
                section.classList.add('active');
            }
        }
        """
    
    html = f"""<!DOCTYPE html>
<html lang="zh">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>文献深度分析助手</title>
    <style>
        /* 基础样式 - 确保页面始终可用 */
        * {{ margin: 0; padding: 0; box-sizing: border-box; }}
        :root {{
            --primary: #1e3a8a;
            --primary-dark: #1e2a5a;
            --primary-light: #3b82f6;
            --accent: #10b981;
            --success: #10b981;
            --bg-main: #f8fafc;
            --bg-white: #ffffff;
            --text-primary: #1e293b;
            --text-secondary: #64748b;
            --border: #e2e8f0;
            --shadow: rgba(0, 0, 0, 0.1);
            --error: #ef4444;
        }}
        body {{
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', 'PingFang SC', sans-serif;
            height: 100vh;
            display: flex;
            background: var(--bg-main);
            color: var(--text-primary);
            overflow: hidden;
        }}
        .container {{
            width: 100%;
            height: 100%;
            display: flex;
            padding: 20px;
            gap: 12px;
        }}
        .left-container {{
            width: 40%;
            min-width: 400px;
            display: flex;
            flex-direction: column;
            gap: 12px;
        }}
        .right-container {{
            flex: 1;
            min-width: 500px;
            display: flex;
        }}
        .panel {{
            background: var(--bg-white);
            border-radius: 12px;
            box-shadow: 0 1px 3px var(--shadow);
            display: flex;
            flex-direction: column;
            overflow: hidden;
        }}
        .pdf-panel {{ flex: 1.2; }}
        .chat-panel {{ flex: 1; min-height: 300px; }}
        .report-panel {{ flex: 1; }}
        .panel-header {{
            padding: 16px 20px;
            background: var(--bg-white);
            border-bottom: 1px solid var(--border);
            font-size: 14px;
            font-weight: 600;
            color: var(--text-primary);
            display: flex;
            align-items: center;
            justify-content: space-between;
        }}
        .panel-header-left {{
            display: flex;
            align-items: center;
            gap: 8px;
        }}
        .panel-header-right {{
            display: flex;
            align-items: center;
            gap: 8px;
        }}
        .panel-content {{
            flex: 1;
            overflow: hidden;
            display: flex;
            flex-direction: column;
        }}
        .tool-btn {{
            padding: 4px 8px;
            background: transparent;
            border: 1px solid var(--border);
            border-radius: 4px;
            color: var(--text-secondary);
            font-size: 12px;
            cursor: pointer;
            transition: all 0.3s;
        }}
        .tool-btn:hover {{
            background: var(--primary);
            color: white;
            border-color: var(--primary);
        }}
        .zoom-controls {{
            display: flex;
            align-items: center;
            gap: 4px;
            padding: 2px 4px;
            background: var(--bg-main);
            border-radius: 4px;
        }}
        .zoom-btn {{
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
        }}
        .zoom-btn:hover {{
            background: var(--primary);
            color: white;
        }}
        .zoom-level {{
            font-size: 11px;
            color: var(--text-secondary);
            min-width: 40px;
            text-align: center;
        }}
        .fullscreen-mode .left-container,
        .fullscreen-mode .resizer-vertical {{
            display: none;
        }}
        .fullscreen-mode .right-container {{
            width: 100% !important;
        }}
        .report-tabs {{
            display: none;
            background: var(--bg-main);
            border-bottom: 1px solid var(--border);
            overflow-x: auto;
            flex-shrink: 0;
        }}
        .tab-item {{
            padding: 12px 20px;
            background: transparent;
            border: none;
            color: var(--text-secondary);
            font-size: 13px;
            cursor: pointer;
            transition: all 0.3s;
            border-bottom: 2px solid transparent;
            white-space: nowrap;
            flex-shrink: 0;
        }}
        .tab-item:hover {{
            color: var(--primary);
            background: rgba(30, 58, 138, 0.05);
        }}
        .tab-item.active {{
            color: var(--primary);
            border-bottom-color: var(--primary);
            background: var(--bg-white);
        }}
        .report-content-wrapper {{
            flex: 1;
            overflow-y: auto;
            overflow-x: hidden;
        }}
        .report-content {{
            padding: 24px;
        }}
        .report-section {{
            display: none;
        }}
        .report-section.active {{
            display: block;
        }}
        #pdf-viewer {{
            flex: 1;
            display: flex;
            align-items: center;
            justify-content: center;
            padding: 20px;
            color: var(--text-secondary);
            position: relative;
            overflow: hidden;
        }}
        #pdf-viewer iframe {{
            width: 100%;
            height: 100%;
            border: none;
            border-radius: 8px;
            background: var(--bg-white);
            transform-origin: top left;
        }}
        .upload-area {{
            display: flex;
            flex-direction: column;
            align-items: center;
            justify-content: center;
            gap: 20px;
            padding: 40px;
        }}
        .upload-btn {{
            padding: 10px 24px;
            background: var(--primary);
            color: white;
            border: none;
            border-radius: 8px;
            font-size: 14px;
            font-weight: 500;
            cursor: pointer;
            transition: background 0.3s;
        }}
        .upload-btn:hover {{
            background: var(--primary-dark);
        }}
        .chat-messages {{
            flex: 1;
            padding: 16px;
            overflow-y: auto;
            display: flex;
            flex-direction: column;
            gap: 10px;
        }}
        .message {{
            padding: 8px 12px;
            border-radius: 10px;
            max-width: 85%;
            word-wrap: break-word;
            animation: fadeIn 0.3s;
            font-size: 13px;
            line-height: 1.5;
        }}
        .message.user {{
            background: var(--primary);
            color: white;
            align-self: flex-end;
            border-bottom-right-radius: 4px;
        }}
        .message.assistant {{
            background: var(--bg-main);
            color: var(--text-primary);
            align-self: flex-start;
            border-bottom-left-radius: 4px;
        }}
        .message.system {{
            background: linear-gradient(135deg, var(--bg-main), rgba(30, 58, 138, 0.05));
            color: var(--text-secondary);
            align-self: center;
            font-size: 12px;
            text-align: center;
            border: 1px solid var(--border);
        }}
        .chat-input {{
            display: flex;
            padding: 16px;
            border-top: 1px solid var(--border);
            gap: 10px;
            background: var(--bg-main);
            flex-shrink: 0;
        }}
        .chat-input input {{
            flex: 1;
            padding: 10px 16px;
            border: 1px solid var(--border);
            border-radius: 8px;
            font-size: 14px;
            outline: none;
            transition: border-color 0.3s;
            background: var(--bg-white);
        }}
        .chat-input input:focus {{
            border-color: var(--primary);
        }}
        .chat-input button {{
            padding: 10px 20px;
            background: var(--primary);
            color: white;
            border: none;
            border-radius: 8px;
            font-size: 14px;
            cursor: pointer;
            transition: background 0.3s;
            font-weight: 500;
        }}
        .chat-input button:hover:not(:disabled) {{
            background: var(--primary-dark);
        }}
        .chat-input button:disabled {{
            opacity: 0.5;
            cursor: not-allowed;
        }}
        .resizer-vertical {{
            width: 4px;
            background: var(--border);
            cursor: col-resize;
            position: relative;
            transition: background 0.3s;
            flex-shrink: 0;
        }}
        .resizer-vertical:hover {{
            background: var(--primary-light);
        }}
        .resizer-horizontal {{
            height: 4px;
            background: var(--border);
            cursor: row-resize;
            transition: background 0.3s;
            flex-shrink: 0;
        }}
        .resizer-horizontal:hover {{
            background: var(--primary-light);
        }}
        @keyframes fadeIn {{
            from {{ opacity: 0; transform: translateY(5px); }}
            to {{ opacity: 1; transform: translateY(0); }}
        }}
        .empty-state {{
            display: flex;
            flex-direction: column;
            align-items: center;
            justify-content: center;
            height: 100%;
            color: var(--text-secondary);
            gap: 16px;
            padding: 40px;
        }}
        .empty-icon {{
            font-size: 48px;
            opacity: 0.3;
        }}
        .empty-text {{
            font-size: 14px;
        }}
        .loading-spinner {{
            width: 40px;
            height: 40px;
            border: 3px solid var(--border);
            border-top-color: var(--primary);
            border-radius: 50%;
            animation: spin 1s linear infinite;
        }}
        @keyframes spin {{
            to {{ transform: rotate(360deg); }}
        }}
        .analysis-progress-container {{
            display: flex;
            flex-direction: column;
            align-items: center;
            justify-content: center;
            min-height: 400px;
            padding: 40px;
        }}
        .info-card {{
            background: var(--bg-main);
            border-radius: 8px;
            padding: 16px;
            margin: 16px 0;
        }}
        .info-grid {{
            display: grid;
            grid-template-columns: 140px 1fr;
            gap: 12px;
        }}
        .info-label {{
            font-weight: 600;
            color: var(--text-secondary);
            font-size: 13px;
        }}
        .info-value {{
            color: var(--text-primary);
            font-size: 13px;
        }}
    </style>
</head>
<body>
    <div class="container">
        <!-- 左侧容器 -->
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
                            <svg class="upload-icon" fill="none" stroke="currentColor" viewBox="0 0 24 24" style="width: 64px; height: 64px; color: #e2e8f0;">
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
                            欢迎使用深度文献分析助手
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
        
        <!-- 右侧报告面板 -->
        <div class="right-container" id="rightContainer">
            <div class="panel report-panel">
                <div class="panel-header">
                    <div class="panel-header-left">
                        <span class="icon">📊</span>
                        <span>深度分析报告</span>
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
                    <!-- 标签导航 -->
                    <div class="report-tabs" id="report-tabs" style="display: none;">
                        <button class="tab-item active" onclick="switchTab('overview', this)">概览</button>
                        <button class="tab-item" onclick="switchTab('background', this)">研究背景</button>
                        <button class="tab-item" onclick="switchTab('methods', this)">研究方法</button>
                        <button class="tab-item" onclick="switchTab('results', this)">结果分析</button>
                        <button class="tab-item" onclick="switchTab('main-figures', this)">主图解读</button>
                        <button class="tab-item" onclick="switchTab('supp-figures', this)">附图解读</button>
                        <button class="tab-item" onclick="switchTab('discussion', this)">创新与展望</button>
                    </div>
                    
                    <!-- 报告内容容器 -->
                    <div class="report-content-wrapper">
                        <div class="report-content" id="report-content">
                            <div class="empty-state">
                                <div class="empty-icon">📚</div>
                                <div class="empty-text">等待上传文献</div>
                                <div class="empty-text" style="font-size: 12px; opacity: 0.7;">
                                    深度分析将包含：背景动机 • 方法创新 • 逐图解读 • 贡献总结
                                </div>
                            </div>
                        </div>
                    </div>
                </div>
            </div>
        </div>
    </div>
    
    <script>
        {frontend_js}
        
        {report_renderer_js}
    </script>
</body>
</html>"""
    
    return html

# 健康检查
@app.get("/health")
async def health_check():
    return {"status": "healthy", "version": "2.0"}

# 启动服务器
if __name__ == "__main__":
    import uvicorn
    
    print("=" * 60)
    print("🚀 文献深度分析工具 v2.0 - 模块化架构")
    print("=" * 60)
    print("📁 项目结构：")
    print("   app.py           - 主应用入口")
    print("   backend.py       - 后端分析逻辑")
    print("   static/")
    print("     ├── index.html    - 前端页面")
    print("     ├── styles.css    - 样式文件")
    print("     ├── frontend.js   - 前端逻辑")
    print("     └── report-renderer.js - 报告渲染")
    print("=" * 60)
    print("🌐 浏览器访问: http://localhost:8000")
    print("=" * 60)
    
    uvicorn.run(app, host="0.0.0.0", port=8000)