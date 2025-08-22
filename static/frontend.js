// frontend.js - 修复版前端逻辑（流式分析支持）

let currentReport = null;
let isAnalyzing = false;
let pdfZoom = 100;
let reportZoom = 100;
let isFullscreen = false;

// 初始化
document.addEventListener('DOMContentLoaded', function() {
    initResizers();
    initEventListeners();
    console.log('文献分析工具已初始化');
});

// 初始化拖动调整功能
function initResizers() {
    const vResizer = document.getElementById('vResizer');
    const hResizer = document.getElementById('hResizer');
    const leftContainer = document.getElementById('leftContainer');
    const pdfPanel = document.getElementById('pdfPanel');
    
    let isResizing = false;
    let currentResizer = null;
    
    // 垂直分隔条
    if (vResizer) {
        vResizer.addEventListener('mousedown', (e) => {
            isResizing = true;
            currentResizer = 'vertical';
            document.body.style.cursor = 'col-resize';
            e.preventDefault();
        });
    }
    
    // 水平分隔条
    if (hResizer) {
        hResizer.addEventListener('mousedown', (e) => {
            isResizing = true;
            currentResizer = 'horizontal';
            document.body.style.cursor = 'row-resize';
            e.preventDefault();
        });
    }
    
    document.addEventListener('mousemove', (e) => {
        if (!isResizing) return;
        
        if (currentResizer === 'vertical') {
            const containerWidth = document.querySelector('.container').offsetWidth;
            const newLeftWidth = (e.clientX / containerWidth) * 100;
            
            if (newLeftWidth > 20 && newLeftWidth < 80) {
                leftContainer.style.width = newLeftWidth + '%';
            }
        } else if (currentResizer === 'horizontal') {
            const leftHeight = leftContainer.offsetHeight;
            const newPdfHeight = ((e.clientY - leftContainer.offsetTop) / leftHeight) * 100;
            
            if (newPdfHeight > 20 && newPdfHeight < 80) {
                pdfPanel.style.flex = newPdfHeight / 100;
            }
        }
    });
    
    document.addEventListener('mouseup', () => {
        isResizing = false;
        currentResizer = null;
        document.body.style.cursor = 'default';
    });
}

// 初始化事件监听器
function initEventListeners() {
    // 文件上传
    const fileInput = document.getElementById('file-input');
    if (fileInput) {
        fileInput.addEventListener('change', handleFileUpload);
    }
    
    // 问题输入
    const questionInput = document.getElementById('question-input');
    if (questionInput) {
        questionInput.addEventListener('keypress', (e) => {
            if (e.key === 'Enter' && !e.shiftKey) {
                e.preventDefault();
                sendQuestion();
            }
        });
    }
    
    // 键盘快捷键
    document.addEventListener('keydown', (e) => {
        // Ctrl/Cmd + 加号 放大
        if ((e.ctrlKey || e.metaKey) && (e.key === '=' || e.key === '+')) {
            e.preventDefault();
            adjustReportZoom(10);
        }
        // Ctrl/Cmd + 减号 缩小
        if ((e.ctrlKey || e.metaKey) && e.key === '-') {
            e.preventDefault();
            adjustReportZoom(-10);
        }
        // Ctrl/Cmd + 0 重置
        if ((e.ctrlKey || e.metaKey) && e.key === '0') {
            e.preventDefault();
            reportZoom = 100;
            document.getElementById('report-zoom-level').textContent = '100%';
            document.getElementById('report-content').style.fontSize = '14px';
        }
        // F11 或 Ctrl/Cmd + F 全屏
        if (e.key === 'F11' || ((e.ctrlKey || e.metaKey) && e.key === 'f')) {
            e.preventDefault();
            toggleFullscreen();
        }
    });
}

// 处理文件上传 - 使用流式分析
async function handleFileUpload(e) {
    const file = e.target.files[0];
    if (!file || !file.type.includes('pdf')) {
        alert('请选择 PDF 文件');
        return;
    }
    
    // 显示 PDF
    const fileURL = URL.createObjectURL(file);
    const pdfViewer = document.getElementById('pdf-viewer');
    pdfViewer.innerHTML = `
        <iframe src="${fileURL}#toolbar=1&navpanes=0&scrollbar=1" 
                style="width: 100%; height: 100%; border: none; border-radius: 8px;">
        </iframe>
    `;
    document.getElementById('pdf-zoom-controls').style.display = 'flex';
    
    // 准备表单数据
    const formData = new FormData();
    formData.append('pdf', file);
    
    // 显示分析进度
    showAnalysisProgress();
    addMessage('正在进行深度分析，请稍候...', 'system');
    isAnalyzing = true;
    
    // 禁用发送按钮
    const sendBtn = document.getElementById('send-btn');
    if (sendBtn) sendBtn.disabled = true;
    
    try {
        // 使用流式端点
        const response = await fetch('http://localhost:8000/analyze-stream', {
            method: 'POST',
            body: formData
        });
        
        if (!response.ok) {
            throw new Error(`HTTP error! status: ${response.status}`);
        }
        
        // 处理流式响应
        const reader = response.body.getReader();
        const decoder = new TextDecoder();
        let buffer = '';
        let completedTasks = new Set();
        let partialReport = {};
        
        while (true) {
            const { done, value } = await reader.read();
            if (done) break;
            
            buffer += decoder.decode(value, { stream: true });
            const lines = buffer.split('\n');
            buffer = lines.pop() || '';
            
            for (const line of lines) {
                if (line.startsWith('data: ')) {
                    try {
                        const data = JSON.parse(line.slice(6));
                        console.log('收到流式数据:', data);
                        
                        if (data.error) {
                            console.error('分析错误:', data.error);
                            addMessage('分析出错: ' + data.error, 'system');
                        } else if (data.status === 'analyzing') {
                            updateProgressMessage(data.message);
                        } else if (data.status === 'partial') {
                            // 更新部分结果
                            completedTasks.add(data.task);
                            if (data.data) {
                                Object.assign(partialReport, data.data);
                                currentReport = partialReport;
                                renderDetailedReport(partialReport);
                            }
                            updateProgressMessage(`已完成 ${completedTasks.size}/7 个分析任务`);
                        } else if (data.status === 'completed') {
                            // 完成所有分析
                            currentReport = data.data;
                            renderDetailedReport(data.data);
                            addMessage('深度分析完成！', 'system');
                            hideProgress();
                        } else if (data.status === 'task_failed') {
                            addMessage(`任务 ${data.task} 分析失败，继续其他部分...`, 'system');
                        }
                    } catch (e) {
                        console.error('解析流式数据失败:', e, 'Line:', line);
                    }
                }
            }
        }
        
    } catch (error) {
        console.error('分析失败:', error);
        document.getElementById('report-content').innerHTML = `
            <div class="empty-state">
                <div style="color: #ef4444;">❌ 分析失败</div>
                <div class="empty-text">${error.message}</div>
            </div>
        `;
        addMessage('分析失败，请重试', 'system');
    } finally {
        isAnalyzing = false;
        if (sendBtn) sendBtn.disabled = false;
    }
}

// 显示分析进度
function showAnalysisProgress() {
    const progressHTML = `
        <div class="analysis-progress-container" id="progress-container">
            <div class="loading-spinner"></div>
            <h3 style="color: #1e3a8a; margin: 20px 0 10px;">正在生成深度分析报告</h3>
            <p id="progress-message" style="color: #64748b; font-size: 14px;">正在识别论文结构...</p>
            <div class="progress-bar-container" style="width: 300px; margin: 20px auto;">
                <div class="progress-bar" id="progress-bar"></div>
            </div>
        </div>
    `;
    document.getElementById('report-content').innerHTML = progressHTML;
    
    // 添加进度条样式
    if (!document.getElementById('progress-styles')) {
        const style = document.createElement('style');
        style.id = 'progress-styles';
        style.innerHTML = `
            .progress-bar-container {
                height: 4px;
                background: #e2e8f0;
                border-radius: 2px;
                overflow: hidden;
            }
            .progress-bar {
                height: 100%;
                background: linear-gradient(90deg, #3b82f6, #1e3a8a);
                border-radius: 2px;
                width: 0%;
                transition: width 0.3s ease;
                animation: shimmer 1.5s infinite;
            }
            @keyframes shimmer {
                0% { opacity: 0.8; }
                50% { opacity: 1; }
                100% { opacity: 0.8; }
            }
        `;
        document.head.appendChild(style);
    }
}

// 更新进度消息
function updateProgressMessage(message) {
    const msgElement = document.getElementById('progress-message');
    const progressBar = document.getElementById('progress-bar');
    
    if (msgElement) {
        msgElement.textContent = message;
    }
    
    // 更新进度条
    if (progressBar && message.includes('/')) {
        const match = message.match(/(\d+)\/(\d+)/);
        if (match) {
            const current = parseInt(match[1]);
            const total = parseInt(match[2]);
            const percentage = Math.min((current / total) * 100, 100);
            progressBar.style.width = percentage + '%';
        }
    }
}

// 隐藏进度
function hideProgress() {
    const progressContainer = document.getElementById('progress-container');
    if (progressContainer) {
        progressContainer.style.display = 'none';
    }
}

// 发送问题
async function sendQuestion() {
    const input = document.getElementById('question-input');
    const question = input.value.trim();
    
    if (!question) return;
    
    // 添加用户消息
    addMessage(question, 'user');
    input.value = '';
    
    // 显示思考动画
    const thinkingId = showThinking();
    
    try {
        const response = await fetch('http://localhost:8000/ask', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({
                question: question,
                context: currentReport
            })
        });
        
        if (!response.ok) {
            throw new Error('回答失败');
        }
        
        const data = await response.json();
        
        // 移除思考动画
        removeThinking(thinkingId);
        
        // 添加助手回答
        addMessage(data.answer, 'assistant');
        
    } catch (error) {
        console.error('问答错误:', error);
        removeThinking(thinkingId);
        addMessage('抱歉，回答失败。请检查网络连接后重试。', 'assistant');
    }
}

// 添加消息到聊天界面
function addMessage(text, type) {
    const messagesDiv = document.getElementById('chat-messages');
    const messageDiv = document.createElement('div');
    messageDiv.className = `message ${type}`;
    
    if (type === 'assistant') {
        // 解析 Markdown 格式
        messageDiv.innerHTML = parseMarkdown(text);
    } else {
        messageDiv.textContent = text;
    }
    
    messagesDiv.appendChild(messageDiv);
    messagesDiv.scrollTop = messagesDiv.scrollHeight;
}

// 显示思考动画
function showThinking() {
    const messagesDiv = document.getElementById('chat-messages');
    const thinkingDiv = document.createElement('div');
    const thinkingId = 'thinking-' + Date.now();
    thinkingDiv.id = thinkingId;
    thinkingDiv.className = 'message assistant thinking';
    thinkingDiv.innerHTML = '<span class="thinking-dots"><span>.</span><span>.</span><span>.</span></span>';
    messagesDiv.appendChild(thinkingDiv);
    messagesDiv.scrollTop = messagesDiv.scrollHeight;
    
    // 添加思考动画样式
    if (!document.getElementById('thinking-styles')) {
        const style = document.createElement('style');
        style.id = 'thinking-styles';
        style.innerHTML = `
            .thinking-dots span {
                animation: thinking 1.4s infinite;
                opacity: 0;
            }
            .thinking-dots span:nth-child(1) { animation-delay: 0s; }
            .thinking-dots span:nth-child(2) { animation-delay: 0.2s; }
            .thinking-dots span:nth-child(3) { animation-delay: 0.4s; }
            @keyframes thinking {
                0%, 60%, 100% { opacity: 0; }
                30% { opacity: 1; }
            }
        `;
        document.head.appendChild(style);
    }
    
    return thinkingId;
}

// 移除思考动画
function removeThinking(thinkingId) {
    const thinkingDiv = document.getElementById(thinkingId);
    if (thinkingDiv) {
        thinkingDiv.remove();
    }
}

// 解析 Markdown
function parseMarkdown(text) {
    let html = text
        // 转义 HTML
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        // 粗体
        .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
        // 斜体
        .replace(/\*(.*?)\*/g, '<em>$1</em>')
        // 行内代码
        .replace(/`(.*?)`/g, '<code>$1</code>')
        // 换行
        .replace(/\n/g, '<br>')
        // 列表项
        .replace(/^- (.+)$/gm, '• $1')
        .replace(/^\d+\. (.+)$/gm, '• $1');
    
    return `<div>${html}</div>`;
}

// 缩放控制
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

function adjustReportZoom(delta) {
    reportZoom = Math.max(50, Math.min(200, reportZoom + delta));
    document.getElementById('report-zoom-level').textContent = reportZoom + '%';
    
    const reportContent = document.getElementById('report-content');
    if (reportContent) {
        const baseFontSize = 14;
        reportContent.style.fontSize = `${baseFontSize * reportZoom / 100}px`;
    }
}

// 全屏切换
function toggleFullscreen() {
    isFullscreen = !isFullscreen;
    const container = document.querySelector('.container');
    const fullscreenIcon = document.getElementById('fullscreen-icon');
    
    if (isFullscreen) {
        container.classList.add('fullscreen-mode');
        if (fullscreenIcon) fullscreenIcon.textContent = '⛶';
    } else {
        container.classList.remove('fullscreen-mode');
        if (fullscreenIcon) fullscreenIcon.textContent = '⛶';
    }
}

// 切换标签页
function switchTab(tabName, button) {
    // 更新标签按钮状态
    document.querySelectorAll('.tab-item').forEach(tab => {
        tab.classList.remove('active');
    });
    button.classList.add('active');
    
    // 切换内容显示
    document.querySelectorAll('.report-section').forEach(section => {
        section.classList.remove('active');
    });
    
    const targetSection = document.getElementById(`section-${tabName}`);
    if (targetSection) {
        targetSection.classList.add('active');
    }
}

// 导出为全局函数
window.handleFileUpload = handleFileUpload;
window.sendQuestion = sendQuestion;
window.adjustPdfZoom = adjustPdfZoom;
window.adjustReportZoom = adjustReportZoom;
window.toggleFullscreen = toggleFullscreen;
window.switchTab = switchTab;