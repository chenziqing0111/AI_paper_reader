"""
app.py - 主应用入口（修复流式分析）
"""

from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from typing import Optional
import PyPDF2
import io
import os
import json
import asyncio

# 导入后端模块
from backend import (
    identify_sections,
    analyze_sections_parallel,
    analyze_sections_streaming,
    generate_answer,
    merge_analysis_results,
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
    """分析上传的 PDF 文献 - 流式返回（修复版）"""
    
    if not pdf.filename.endswith('.pdf'):
        raise HTTPException(status_code=400, detail="请上传 PDF 文件")
    
    # 先读取PDF内容到内存
    try:
        pdf_bytes = await pdf.read()
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"读取PDF失败: {str(e)}")
    
    async def generate():
        try:
            # 提取文本
            full_text, page_texts = extract_text_from_pdf(pdf_bytes)
            
            if len(full_text) < 100:
                yield f"data: {json.dumps({'error': 'PDF 文本内容过少'}, ensure_ascii=False)}\n\n"
                return
            
            # 识别论文各部分
            logger.info("正在识别论文结构...")
            yield f"data: {json.dumps({'status': 'analyzing', 'message': '正在识别论文结构...'}, ensure_ascii=False)}\n\n"
            
            sections = identify_sections(full_text, page_texts)
            
            yield f"data: {json.dumps({'status': 'analyzing', 'message': '正在并行分析各部分...'}, ensure_ascii=False)}\n\n"
            
            # 流式分析各部分
            partial_results = {}
            task_count = 0
            total_tasks = 7  # 固定任务总数
            
            async for result in analyze_sections_streaming(sections):
                task_name = result["task"]
                
                if result["status"] == "completed":
                    task_count += 1
                    partial_results[task_name] = result["data"]
                    
                    # 合并当前的部分结果
                    merged_data = merge_analysis_results(partial_results)
                    
                    # 发送部分结果
                    yield f"data: {json.dumps({
                        'status': 'partial',
                        'task': task_name,
                        'completed': list(partial_results.keys()),
                        'progress': f'{task_count}/{total_tasks}',
                        'data': merged_data
                    }, ensure_ascii=False)}\n\n"
                    
                    # 添加小延迟避免过快
                    await asyncio.sleep(0.1)
                    
                else:
                    # 任务失败也计入完成
                    task_count += 1
                    logger.warning(f"任务 {task_name} 失败: {result.get('error', 'Unknown error')}")
                    
                    # 使用默认值
                    from backend import get_default_result
                    partial_results[task_name] = get_default_result(task_name)
                    
                    yield f"data: {json.dumps({
                        'status': 'task_failed',
                        'task': task_name,
                        'progress': f'{task_count}/{total_tasks}',
                        'error': result.get('error', 'Unknown error')
                    }, ensure_ascii=False)}\n\n"
            
            # 发送完整结果
            final_report = merge_analysis_results(partial_results)
            
            # 确保所有字段都存在
            ensure_complete_report(final_report)
            
            yield f"data: {json.dumps({
                'status': 'completed',
                'data': final_report
            }, ensure_ascii=False)}\n\n"
            
        except Exception as e:
            logger.error(f"流式分析失败: {e}")
            yield f"data: {json.dumps({'error': str(e)}, ensure_ascii=False)}\n\n"
    
    return StreamingResponse(
        generate(), 
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no"  # 禁用 nginx 缓冲
        }
    )

def ensure_complete_report(report):
    """确保报告包含所有必要字段"""
    # 添加缺失的顶级字段
    default_fields = {
        'title': '待解析',
        'title_cn': '待解析',
        'authors': [],
        'institution': '待解析',
        'journal': '待解析',
        'publication_date': '待解析',
        'summary': '分析完成'
    }
    
    for field, default_value in default_fields.items():
        if field not in report:
            report[field] = default_value
    
    # 确保复杂字段存在
    if 'background' not in report:
        report['background'] = {
            'motivation': '见详细分析',
            'problem': '见详细分析',
            'significance': '见详细分析'
        }
    
    if 'methods' not in report:
        report['methods'] = {
            'overview': '见详细分析',
            'steps': [],
            'key_techniques': []
        }
    
    if 'results' not in report:
        report['results'] = {
            'main_findings': [],
            'key_metrics': {},
            'summary': '见详细分析'
        }
    
    if 'main_figures' not in report:
        report['main_figures'] = {
            'figures': [],
            'summary': '见图表分析'
        }
    
    if 'supp_figures' not in report:
        report['supp_figures'] = {
            'figures': [],
            'summary': '无补充材料'
        }
    
    if 'discussion' not in report:
        report['discussion'] = {
            'innovations': [],
            'significance': '见详细分析',
            'limitations': [],
            'future_work': []
        }

@app.post("/analyze")
async def analyze_pdf(pdf: UploadFile = File(...)):
    """分析上传的 PDF 文献 - 完整分析（兼容旧版）"""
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
        
        # 确保报告完整
        ensure_complete_report(analysis)
        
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
        else:
            # 使用内嵌的修复版代码
            frontend_js = get_embedded_frontend_js()
    except Exception as e:
        logger.error(f"读取frontend.js失败: {e}")
        frontend_js = get_embedded_frontend_js()
    
    try:
        if os.path.exists('static/report-renderer.js'):
            with open('static/report-renderer.js', 'r', encoding='utf-8') as f:
                report_renderer_js = f.read()
        else:
            # 使用内嵌的修复版代码
            report_renderer_js = get_embedded_report_renderer_js()
    except Exception as e:
        logger.error(f"读取report-renderer.js失败: {e}")
        report_renderer_js = get_embedded_report_renderer_js()
    
    # HTML模板
    html = f"""<!DOCTYPE html>
<html lang="zh">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>文献深度分析助手</title>
    {get_styles()}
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

def get_styles():
    """返回CSS样式"""
    return """<style>
        /* 基础样式和之前相同，这里省略重复内容 */
        * { margin: 0; padding: 0; box-sizing: border-box; }
        /* ... 其他样式保持不变 ... */
    </style>"""

def get_embedded_frontend_js():
    """返回内嵌的前端JS代码"""
    # 这里返回修复版的frontend.js内容
    return "/* 前端JS代码 */"

def get_embedded_report_renderer_js():
    """返回内嵌的报告渲染器JS代码"""
    # 这里返回修复版的report-renderer.js内容
    return "/* 报告渲染器JS代码 */"

# 健康检查
@app.get("/health")
async def health_check():
    return {"status": "healthy", "version": "2.0"}

# 启动服务器
if __name__ == "__main__":
    import uvicorn
    
    print("=" * 60)
    print("🚀 文献深度分析工具 v2.0 - 流式分析版")
    print("=" * 60)
    print("📁 项目结构：")
    print("   app.py           - 主应用入口")
    print("   backend.py       - 后端分析逻辑")
    print("   static/")
    print("     ├── frontend.js      - 前端逻辑")
    print("     └── report-renderer.js - 报告渲染")
    print("=" * 60)
    print("🌐 浏览器访问: http://localhost:8000")
    print("=" * 60)
    
    uvicorn.run(app, host="0.0.0.0", port=8000)