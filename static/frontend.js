// frontend.js - 流式分块渲染版本（修复版）

let currentReport = null;
let isAnalyzing = false;
let pdfZoom = 100;
let reportZoom = 100;
let isFullscreen = false;
let startTime = null;
let sectionTimers = {};

// 初始化
document.addEventListener('DOMContentLoaded', function() {
    initResizers();
    initEventListeners();
    console.log('文献分析工具已初始化 - 流式渲染版');
});

// 初始化拖动调整功能
function initResizers() {
    const vResizer = document.getElementById('vResizer');
    const hResizer = document.getElementById('hResizer');
    const leftContainer = document.getElementById('leftContainer');
    const pdfPanel = document.getElementById('pdfPanel');
    
    let isResizing = false;
    let currentResizer = null;
    
    if (vResizer) {
        vResizer.addEventListener('mousedown', (e) => {
            isResizing = true;
            currentResizer = 'vertical';
            document.body.style.cursor = 'col-resize';
            e.preventDefault();
        });
    }
    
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
    const fileInput = document.getElementById('file-input');
    if (fileInput) {
        fileInput.addEventListener('change', handleFileUpload);
    }
    
    const questionInput = document.getElementById('question-input');
    if (questionInput) {
        questionInput.addEventListener('keypress', (e) => {
            if (e.key === 'Enter' && !e.shiftKey) {
                e.preventDefault();
                sendQuestion();
            }
        });
    }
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
    
    // 初始化报告区域和导航标签
    initializeStreamingReport();
    
    // 添加系统消息
    addMessage('正在进行深度分析，报告将逐步生成...', 'system');
    isAnalyzing = true;
    startTime = Date.now();
    
    // 禁用发送按钮
    const sendBtn = document.getElementById('send-btn');
    if (sendBtn) sendBtn.disabled = true;
    
    try {
        // 使用流式端点
        const response = await fetch('/analyze-stream', {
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
        
        // 初始化部分结果
        currentReport = {};
        const completedSections = new Set();
        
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
                            showErrorInSection(data.task || 'unknown', data.error);
                        } else if (data.status === 'analyzing') {
                            // 更新分析状态
                            updateGlobalProgress(data.message);
                        } else if (data.status === 'partial') {
                            // 更新部分结果 - 实时渲染
                            if (data.data) {
                                // 合并新数据到当前报告
                                Object.assign(currentReport, data.data);
                                
                                // 渲染刚完成的部分
                                const taskName = data.task;
                                completedSections.add(taskName);
                                
                                // 记录该部分完成时间
                                if (!sectionTimers[taskName]) {
                                    sectionTimers[taskName] = ((Date.now() - startTime) / 1000).toFixed(1);
                                }
                                
                                // 立即更新对应的章节
                                updateReportSection(taskName, data.data);
                                
                                // 更新进度
                                const progress = data.progress || `${completedSections.size}/7`;
                                updateGlobalProgress(`分析进度: ${progress}`);
                            }
                        } else if (data.status === 'completed') {
                            // 完成所有分析
                            currentReport = data.data;
                            const totalTime = ((Date.now() - startTime) / 1000).toFixed(1);
                            finalizeReport();
                            addMessage(`深度分析完成！总用时 ${totalTime} 秒`, 'system');
                            updateGlobalProgress('分析完成');
                        } else if (data.status === 'task_failed') {
                            // 任务失败，显示错误但继续
                            showErrorInSection(data.task, '该部分分析失败');
                        }
                    } catch (e) {
                        console.error('解析流式数据失败:', e, 'Line:', line);
                    }
                }
            }
        }
        
    } catch (error) {
        console.error('分析失败:', error);
        showGlobalError(error.message);
        addMessage('分析失败，请重试', 'system');
    } finally {
        isAnalyzing = false;
        if (sendBtn) sendBtn.disabled = false;
    }
}

// 初始化流式报告界面
function initializeStreamingReport() {
    // 显示标签导航
    const reportTabs = document.getElementById('report-tabs');
    if (reportTabs) {
        reportTabs.style.display = 'flex';
        reportTabs.innerHTML = `
            <button class="tab-item active" onclick="switchTab('overview', this)">
                <span class="tab-title">概览</span>
                <span class="tab-status" id="status-overview">⏳</span>
            </button>
            <button class="tab-item" onclick="switchTab('background', this)">
                <span class="tab-title">研究背景</span>
                <span class="tab-status" id="status-background">⏳</span>
            </button>
            <button class="tab-item" onclick="switchTab('methods', this)">
                <span class="tab-title">研究方法</span>
                <span class="tab-status" id="status-methods">⏳</span>
            </button>
            <button class="tab-item" onclick="switchTab('results', this)">
                <span class="tab-title">结果分析</span>
                <span class="tab-status" id="status-results">⏳</span>
            </button>
            <button class="tab-item" onclick="switchTab('main-figures', this)">
                <span class="tab-title">主图解读</span>
                <span class="tab-status" id="status-main-figures">⏳</span>
            </button>
            <button class="tab-item" onclick="switchTab('supp-figures', this)">
                <span class="tab-title">附图解读</span>
                <span class="tab-status" id="status-supp-figures">⏳</span>
            </button>
            <button class="tab-item" onclick="switchTab('discussion', this)">
                <span class="tab-title">创新与展望</span>
                <span class="tab-status" id="status-discussion">⏳</span>
            </button>
        `;
    }
    
    // 创建报告内容区域
    const reportContent = document.getElementById('report-content');
    if (reportContent) {
        // 创建所有章节的骨架
        const sections = [
            { id: 'overview', title: '📚 论文概览' },
            { id: 'background', title: '🎯 研究背景' },
            { id: 'methods', title: '🔬 研究方法' },
            { id: 'results', title: '📊 结果分析' },
            { id: 'main-figures', title: '🖼️ 主图解读' },
            { id: 'supp-figures', title: '📎 补充材料' },
            { id: 'discussion', title: '💡 创新与展望' }
        ];
        
        reportContent.innerHTML = `
            <div class="global-progress" id="global-progress">
                <div class="progress-header">
                    <h3>正在生成深度分析报告</h3>
                    <span class="progress-text" id="progress-text">正在识别论文结构...</span>
                </div>
                <div class="progress-bar-container">
                    <div class="progress-bar" id="progress-bar"></div>
                </div>
            </div>
        `;
        
        // 添加所有章节
        sections.forEach((section, index) => {
            const sectionDiv = document.createElement('div');
            sectionDiv.id = `section-${section.id}`;
            sectionDiv.className = 'report-section';
            if (index === 0) {
                sectionDiv.classList.add('active');
            }
            
            // 初始化为加载状态
            sectionDiv.innerHTML = `
                <div class="section-header">
                    <h2>${section.title}</h2>
                    <span class="section-timer" id="timer-${section.id}" style="display: none;"></span>
                </div>
                <div class="section-loading" id="loading-${section.id}">
                    <div class="loading-spinner"></div>
                    <div class="loading-text">等待分析...</div>
                </div>
                <div class="section-content" id="content-${section.id}" style="display: none;">
                    <!-- 内容将在这里动态填充 -->
                </div>
            `;
            
            reportContent.appendChild(sectionDiv);
        });
    }
}

// 更新全局进度
function updateGlobalProgress(message) {
    const progressText = document.getElementById('progress-text');
    if (progressText) {
        progressText.textContent = message;
    }
    
    // 更新进度条
    if (message.includes('/')) {
        const match = message.match(/(\d+)\/(\d+)/);
        if (match) {
            const current = parseInt(match[1]);
            const total = parseInt(match[2]);
            const percentage = (current / total) * 100;
            const progressBar = document.getElementById('progress-bar');
            if (progressBar) {
                progressBar.style.width = percentage + '%';
            }
        }
    }
    
    // 如果分析完成，隐藏全局进度
    if (message === '分析完成') {
        const globalProgress = document.getElementById('global-progress');
        if (globalProgress) {
            globalProgress.style.display = 'none';
        }
    }
}

// 更新报告章节 - 实时渲染
function updateReportSection(taskName, data) {
    console.log(`更新章节: ${taskName}`, data);
    
    // 映射任务名到章节ID
    const taskToSection = {
        'overview': 'overview',
        'background': 'background',
        'methods': 'methods',
        'results': 'results',
        'main_figures': 'main-figures',
        'supp_figures': 'supp-figures',
        'discussion': 'discussion'
    };
    
    const sectionId = taskToSection[taskName];
    if (!sectionId) return;
    
    // 隐藏加载状态
    const loadingDiv = document.getElementById(`loading-${sectionId}`);
    if (loadingDiv) {
        loadingDiv.style.display = 'none';
    }
    
    // 显示内容区域
    const contentDiv = document.getElementById(`content-${sectionId}`);
    if (contentDiv) {
        contentDiv.style.display = 'block';
        
        // 根据不同章节渲染内容
        switch (taskName) {
            case 'overview':
                contentDiv.innerHTML = renderOverviewContent(data);
                break;
            case 'background':
                contentDiv.innerHTML = renderBackgroundContent(data.background || {});
                break;
            case 'methods':
                contentDiv.innerHTML = renderMethodsContent(data.methods || {});
                break;
            case 'results':
                contentDiv.innerHTML = renderResultsContent(data.results || {});
                break;
            case 'main_figures':
                contentDiv.innerHTML = renderFiguresContent(data.main_figures || {}, '主图');
                break;
            case 'supp_figures':
                contentDiv.innerHTML = renderFiguresContent(data.supp_figures || {}, '补充');
                break;
            case 'discussion':
                contentDiv.innerHTML = renderDiscussionContent(data.discussion || {});
                break;
        }
        
        // 添加完成动画
        contentDiv.classList.add('fade-in');
    }
    
    // 更新标签状态
    const statusIcon = document.getElementById(`status-${sectionId}`);
    if (statusIcon) {
        statusIcon.textContent = '✓';
        statusIcon.style.color = '#10b981';
    }
    
    // 显示用时
    const timer = document.getElementById(`timer-${sectionId}`);
    if (timer && sectionTimers[taskName]) {
        timer.textContent = `${sectionTimers[taskName]}s`;
        timer.style.display = 'inline';
    }
}

// 渲染概览内容
function renderOverviewContent(data) {
    const getValue = (value, defaultValue = '—') => value || defaultValue;
    const getAuthors = () => {
        if (Array.isArray(data.authors) && data.authors.length > 0) {
            return data.authors.join(', ');
        }
        return '—';
    };
    
    return `
        <div class="info-card">
            <div class="info-grid">
                <span class="info-label">中文标题</span>
                <span class="info-value">${getValue(data.title_cn)}</span>
                
                <span class="info-label">英文标题</span>
                <span class="info-value">${getValue(data.title)}</span>
                
                <span class="info-label">作者</span>
                <span class="info-value">${getAuthors()}</span>
                
                <span class="info-label">机构</span>
                <span class="info-value">${getValue(data.institution)}</span>
                
                <span class="info-label">期刊</span>
                <span class="info-value">${getValue(data.journal)}</span>
                
                <span class="info-label">发表时间</span>
                <span class="info-value">${getValue(data.publication_date)}</span>
            </div>
        </div>
        
        <div class="summary-box">
            <h3>📝 核心摘要</h3>
            <p>${getValue(data.summary, '正在分析论文核心内容...')}</p>
        </div>
    `;
}

// 渲染背景内容
function renderBackgroundContent(background) {
    let html = '';
    
    if (background.motivation) {
        html += `
            <div class="content-section">
                <h3>研究动机</h3>
                <p>${background.motivation}</p>
            </div>
        `;
    }
    
    if (background.problem) {
        html += `
            <div class="content-section">
                <h3>核心问题</h3>
                <p>${background.problem}</p>
            </div>
        `;
    }
    
    if (background.significance) {
        html += `
            <div class="content-section">
                <h3>研究意义</h3>
                <p>${background.significance}</p>
            </div>
        `;
    }
    
    if (background.key_concepts && background.key_concepts.length > 0) {
        html += `
            <div class="content-section">
                <h3>关键概念</h3>
                <ul class="concept-list">
                    ${background.key_concepts.map(concept => `<li>${concept}</li>`).join('')}
                </ul>
            </div>
        `;
    }
    
    return html || '<div class="empty-state"><div class="empty-text">背景分析中...</div></div>';
}

// 渲染方法内容
function renderMethodsContent(methods) {
    let html = '';
    
    if (methods.overview) {
        html += `
            <div class="content-section">
                <h3>方法概述</h3>
                <p>${methods.overview}</p>
            </div>
        `;
    }
    
    if (methods.steps && methods.steps.length > 0) {
        html += `
            <div class="content-section">
                <h3>实验步骤</h3>
                <ol class="steps-list">
                    ${methods.steps.map(step => `<li>${step}</li>`).join('')}
                </ol>
            </div>
        `;
    }
    
    if (methods.key_techniques && methods.key_techniques.length > 0) {
        html += `
            <div class="content-section">
                <h3>关键技术</h3>
                <div class="tech-tags">
                    ${methods.key_techniques.map(tech => `<span class="tech-tag">${tech}</span>`).join('')}
                </div>
            </div>
        `;
    }
    
    return html || '<div class="empty-state"><div class="empty-text">方法分析中...</div></div>';
}

// 渲染结果内容
function renderResultsContent(results) {
    let html = '';
    
    if (results.main_findings && results.main_findings.length > 0) {
        html += `
            <div class="content-section">
                <h3>主要发现</h3>
                <ul class="findings-list">
                    ${results.main_findings.map(finding => `<li>${finding}</li>`).join('')}
                </ul>
            </div>
        `;
    }
    
    if (results.key_metrics && Object.keys(results.key_metrics).length > 0) {
        html += `
            <div class="content-section">
                <h3>关键指标</h3>
                <div class="metrics-grid">
                    ${Object.entries(results.key_metrics).map(([key, value]) => `
                        <div class="metric-item">
                            <span class="metric-label">${key}</span>
                            <span class="metric-value">${value}</span>
                        </div>
                    `).join('')}
                </div>
            </div>
        `;
    }
    
    if (results.summary) {
        html += `
            <div class="content-section">
                <h3>结果总结</h3>
                <p>${results.summary}</p>
            </div>
        `;
    }
    
    return html || '<div class="empty-state"><div class="empty-text">结果分析中...</div></div>';
}

// 渲染图表内容
function renderFiguresContent(figures, type) {
    let html = '';
    
    if (figures.figures && figures.figures.length > 0) {
        figures.figures.forEach(fig => {
            html += `
                <div class="figure-card">
                    <h3>${fig.id}: ${fig.title || '图表'}</h3>
                    <div class="figure-content">
                        <p><strong>描述：</strong>${fig.description || '—'}</p>
                        ${fig.findings ? `<p><strong>发现：</strong>${fig.findings}</p>` : ''}
                    </div>
                </div>
            `;
        });
    }
    
    if (figures.summary) {
        html += `
            <div class="content-section">
                <h3>总结</h3>
                <p>${figures.summary}</p>
            </div>
        `;
    }
    
    return html || `<div class="empty-state"><div class="empty-text">${type}分析中...</div></div>`;
}

// 渲染讨论内容
function renderDiscussionContent(discussion) {
    let html = '';
    
    if (discussion.innovations && discussion.innovations.length > 0) {
        html += `
            <div class="content-section">
                <h3>创新点</h3>
                <ul class="innovation-list">
                    ${discussion.innovations.map(item => `<li>✨ ${item}</li>`).join('')}
                </ul>
            </div>
        `;
    }
    
    if (discussion.significance) {
        html += `
            <div class="content-section">
                <h3>研究意义</h3>
                <p>${discussion.significance}</p>
            </div>
        `;
    }
    
    if (discussion.limitations && discussion.limitations.length > 0) {
        html += `
            <div class="content-section">
                <h3>研究局限</h3>
                <ul class="limitation-list">
                    ${discussion.limitations.map(item => `<li>⚠️ ${item}</li>`).join('')}
                </ul>
            </div>
        `;
    }
    
    if (discussion.future_work && discussion.future_work.length > 0) {
        html += `
            <div class="content-section">
                <h3>未来方向</h3>
                <ul class="future-list">
                    ${discussion.future_work.map(item => `<li>🔮 ${item}</li>`).join('')}
                </ul>
            </div>
        `;
    }
    
    return html || '<div class="empty-state"><div class="empty-text">讨论分析中...</div></div>';
}

// 显示章节错误
function showErrorInSection(taskName, error) {
    const taskToSection = {
        'overview': 'overview',
        'background': 'background',
        'methods': 'methods',
        'results': 'results',
        'main_figures': 'main-figures',
        'supp_figures': 'supp-figures',
        'discussion': 'discussion'
    };
    
    const sectionId = taskToSection[taskName];
    if (!sectionId) return;
    
    const loadingDiv = document.getElementById(`loading-${sectionId}`);
    const contentDiv = document.getElementById(`content-${sectionId}`);
    
    if (loadingDiv) {
        loadingDiv.style.display = 'none';
    }
    
    if (contentDiv) {
        contentDiv.style.display = 'block';
        contentDiv.innerHTML = `
            <div class="error-state">
                <div class="error-icon">⚠️</div>
                <div class="error-text">该部分分析失败</div>
                <div class="error-detail">${error}</div>
            </div>
        `;
    }
    
    // 更新标签状态
    const statusIcon = document.getElementById(`status-${sectionId}`);
    if (statusIcon) {
        statusIcon.textContent = '✗';
        statusIcon.style.color = '#ef4444';
    }
}

// 显示全局错误
function showGlobalError(error) {
    const reportContent = document.getElementById('report-content');
    reportContent.innerHTML = `
        <div class="empty-state">
            <div style="color: #ef4444;">❌ 分析失败</div>
            <div class="empty-text">${error}</div>
        </div>
    `;
}

// 完成报告
function finalizeReport() {
    // 移除所有加载状态
    document.querySelectorAll('.section-loading').forEach(el => {
        if (el.style.display !== 'none') {
            el.style.display = 'none';
            // 对于未完成的部分，显示默认内容
            const sectionId = el.id.replace('loading-', '');
            const contentDiv = document.getElementById(`content-${sectionId}`);
            if (contentDiv && contentDiv.style.display === 'none') {
                contentDiv.style.display = 'block';
                contentDiv.innerHTML = '<div class="empty-state"><div class="empty-text">该部分暂无数据</div></div>';
            }
        }
    });
    
    // 隐藏全局进度
    const globalProgress = document.getElementById('global-progress');
    if (globalProgress) {
        globalProgress.style.display = 'none';
    }
}

// 其他辅助函数保持不变...
// (sendQuestion, addMessage, showThinking, removeThinking, parseMarkdown, 
//  adjustPdfZoom, adjustReportZoom, toggleFullscreen, switchTab)

// 发送问题
async function sendQuestion() {
    const input = document.getElementById('question-input');
    const question = input.value.trim();
    
    if (!question) return;
    
    addMessage(question, 'user');
    input.value = '';
    
    const thinkingId = showThinking();
    
    try {
        const response = await fetch('/ask', {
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
        removeThinking(thinkingId);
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
    thinkingDiv.className = 'message assistant';
    thinkingDiv.innerHTML = `
        <div class="thinking-indicator">
            <div class="thinking-dot"></div>
            <div class="thinking-dot"></div>
            <div class="thinking-dot"></div>
        </div>
    `;
    messagesDiv.appendChild(thinkingDiv);
    messagesDiv.scrollTop = messagesDiv.scrollHeight;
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
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
        .replace(/\*(.*?)\*/g, '<em>$1</em>')
        .replace(/`(.*?)`/g, '<code>$1</code>')
        .replace(/\n/g, '<br>')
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
    document.querySelectorAll('.tab-item').forEach(tab => {
        tab.classList.remove('active');
    });
    button.classList.add('active');
    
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