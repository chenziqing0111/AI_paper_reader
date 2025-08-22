/**
 * frontend.js - 前端交互逻辑
 * 独立的JavaScript文件，方便维护和修改
 */

// 全局变量
let currentReport = null;
let isAnalyzing = false;
let pdfZoom = 100;
let reportZoom = 100;
let isFullscreen = false;
let analysisSteps = ['extract', 'metadata', 'background', 'methods', 'results', 'complete'];

// 初始化
document.addEventListener('DOMContentLoaded', function() {
    initResizers();
    initEventListeners();
    initKeyboardShortcuts();
});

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

// 初始化事件监听器
function initEventListeners() {
    // 文件上传
    document.getElementById('file-input').addEventListener('change', handleFileUpload);
    
    // 回车发送消息
    document.getElementById('question-input').addEventListener('keypress', (e) => {
        if (e.key === 'Enter' && !e.shiftKey) {
            e.preventDefault();
            sendQuestion();
        }
    });
    
    // 触摸板缩放支持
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
}

// 初始化键盘快捷键
function initKeyboardShortcuts() {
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
}

// PDF 缩放
function adjustPdfZoom(delta) {
    pdfZoom = Math.max(50, Math.min(200, pdfZoom + delta));
    document.getElementById('pdf-zoom-level').textContent = pdfZoom + '%';
    const iframe = document.querySelector('#pdf-viewer iframe');
    if (iframe) {
        iframe.style.transform = `scale(${pdfZoom / 100})`;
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
        document.getElementById('fullscreen-icon').textContent = '⛵';
    } else {
        container.classList.remove('fullscreen-mode');
        document.getElementById('fullscreen-icon').textContent = '⛶';
    }
}

// 切换标签
function switchTab(tabName, button) {
    // 更新标签状态
    document.querySelectorAll('.tab-item').forEach(tab => {
        tab.classList.remove('active');
    });
    button.classList.add('active');
    
    // 更新内容显示
    document.querySelectorAll('.report-section').forEach(section => {
        section.classList.remove('active');
    });
    const section = document.getElementById('section-' + tabName);
    if (section) {
        section.classList.add('active');
    }
}

// 更新分析进度
function updateProgress(step) {
    const progressEl = document.getElementById('analysis-progress');
    progressEl.style.display = 'flex';
    
    const stepIndex = analysisSteps.indexOf(step);
    analysisSteps.forEach((s, i) => {
        const item = progressEl.querySelector(`[data-step="${s}"]`);
        if (item) {
            if (i < stepIndex) {
                item.classList.add('done');
                item.classList.remove('active');
            } else if (i === stepIndex) {
                item.classList.add('active');
                item.classList.remove('done');
            } else {
                item.classList.remove('active', 'done');
            }
        }
    });
}

// 文件上传处理（支持流式更新）
async function handleFileUpload(e) {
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
    
    // 初始化报告结构
    initializeReportStructure();
    
    // 显示标签导航
    document.getElementById('report-tabs').style.display = 'flex';
    
    // 添加系统消息
    addMessage('正在进行深度分析，完成的部分将实时显示...', 'system');
    
    isAnalyzing = true;
    let completedTasks = [];
    const totalTasks = ['metadata', 'background', 'methods', 'results', 'discussion'];
    
    // 使用流式API
    try {
        const response = await fetch('http://localhost:8000/analyze-stream', {
            method: 'POST',
            body: formData
        });
        
        if (!response.ok) throw new Error('分析失败');
        
        const reader = response.body.getReader();
        const decoder = new TextDecoder();
        let buffer = '';
        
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
                        
                        if (data.status === 'partial') {
                            // 更新已完成的部分
                            currentReport = data.data;
                            updateReportSection(data.task, data.data);
                            
                            // 更新进度状态
                            updateSectionStatus(data.task, 'completed');
                            
                            // 记录完成的任务
                            if (!completedTasks.includes(data.task)) {
                                completedTasks.push(data.task);
                                
                                // 显示部分完成消息
                                const taskNames = {
                                    'metadata': '论文概览',
                                    'background': '研究背景',
                                    'methods': '研究方法',
                                    'results': '结果和图表',
                                    'discussion': '创新与展望'
                                };
                                addMessage(`✅ ${taskNames[data.task] || data.task}分析完成`, 'system');
                            }
                            
                            // 如果是第一个完成的任务，切换到该标签
                            if (completedTasks.length === 1) {
                                const tabMap = {
                                    'metadata': 'overview',
                                    'background': 'background',
                                    'methods': 'methods',
                                    'results': 'results',
                                    'discussion': 'discussion'
                                };
                                const tabName = tabMap[data.task];
                                if (tabName) {
                                    const tabButton = document.querySelector(`.tab-item[onclick*="${tabName}"]`);
                                    if (tabButton) {
                                        switchTab(tabName, tabButton);
                                    }
                                }
                            }
                        } else if (data.status === 'completed') {
                            // 所有任务完成
                            currentReport = data.data;
                            renderDetailedReport(data.data);
                            addMessage('🎉 深度分析完成！所有部分已生成', 'system');
                        } else if (data.status === 'task_failed') {
                            updateSectionStatus(data.task, 'failed');
                            addMessage(`❌ ${data.task}分析失败: ${data.error}`, 'system');
                        }
                    } catch (parseError) {
                        console.error('Parse error:', parseError, line);
                    }
                }
            }
        }
        
        // 检查是否所有任务都完成了
        if (completedTasks.length === totalTasks.length) {
            addMessage('🎉 深度分析完成！所有部分已生成', 'system');
        } else {
            addMessage(`分析完成，共完成 ${completedTasks.length}/${totalTasks.length} 个部分`, 'system');
        }
        
    } catch (error) {
        console.error('Error:', error);
        addMessage('分析失败，正在尝试备用方案...', 'system');
        
        // 如果流式失败，回退到普通API
        fallbackToNormalAnalysis(formData);
    } finally {
        isAnalyzing = false;
    }
}

// 获取预计时间（调整时间估算）
function getEstimatedTime(sectionId) {
    const times = {
        'overview': '10-20秒',
        'background': '20-30秒',
        'methods': '20-30秒',
        'results': '30-40秒',
        'main-figures': '60-90秒',  // 增加图表分析时间
        'supp-figures': '60-90秒',  // 增加图表分析时间
        'discussion': '20-30秒'
    };
    return times[sectionId] || '30秒';
}

// 初始化报告结构（显示占位符）
function initializeReportStructure() {
    const sections = [
        { id: 'overview', title: '论文概览', status: 'pending' },
        { id: 'background', title: '研究背景', status: 'pending' },
        { id: 'methods', title: '研究方法', status: 'pending' },
        { id: 'results', title: '结果分析', status: 'pending' },
        { id: 'main-figures', title: '主图解读', status: 'pending' },
        { id: 'supp-figures', title: '附图解读', status: 'pending' },
        { id: 'discussion', title: '创新与展望', status: 'pending' }
    ];
    
    let html = '';
    sections.forEach((section, index) => {
        html += `
            <div id="section-${section.id}" class="report-section ${index === 0 ? 'active' : ''}" style="${index === 0 ? '' : 'display: none;'}">
                <h2>${section.title}</h2>
                <div id="content-${section.id}" class="section-content">
                    <div class="section-loading" style="text-align: center; padding: 60px 20px;">
                        <div class="loading-spinner" style="margin: 0 auto;"></div>
                        <p style="margin-top: 20px; color: var(--text-secondary);">
                            正在分析中，预计 ${getEstimatedTime(section.id)}...
                        </p>
                    </div>
                </div>
            </div>
        `;
    });
    
    document.getElementById('report-content').innerHTML = html;
}

// 切换标签（修复显示问题）
function switchTab(tabName, button) {
    // 更新标签状态
    document.querySelectorAll('.tab-item').forEach(tab => {
        tab.classList.remove('active');
    });
    button.classList.add('active');
    
    // 更新内容显示
    document.querySelectorAll('.report-section').forEach(section => {
        section.style.display = 'none';
        section.classList.remove('active');
    });
    
    // 根据tabName映射到正确的section-id
    const sectionMap = {
        'overview': 'overview',
        'background': 'background',
        'methods': 'methods',
        'results': 'results',
        'main-figures': 'main-figures',
        'supp-figures': 'supp-figures',
        'discussion': 'discussion'
    };
    
    const sectionId = sectionMap[tabName] || tabName;
    const section = document.getElementById('section-' + sectionId);
    if (section) {
        section.style.display = 'block';
        section.classList.add('active');
    }
}

// 渲染各部分内容的函数（修复渲染问题）
function renderBackgroundContent(data) {
    const bg = data.background;
    if (!bg || Object.keys(bg).length === 0) return '<p>背景分析中...</p>';
    
    let html = '';
    
    if (bg.research_gap) {
        html += '<h3>研究空白</h3>';
        html += '<p>' + bg.research_gap + '</p>';
    }
    
    if (bg.motivation) {
        html += '<h3>研究动机</h3>';
        html += '<p>' + bg.motivation + '</p>';
    }
    
    if (bg.research_questions && bg.research_questions.length > 0) {
        html += '<h3>研究问题</h3>';
        html += '<ul class="styled-list">';
        bg.research_questions.forEach(q => {
            html += '<li>' + q + '</li>';
        });
        html += '</ul>';
    }
    
    if (bg.hypotheses && bg.hypotheses.length > 0) {
        html += '<h3>研究假设</h3>';
        html += '<ul class="styled-list">';
        bg.hypotheses.forEach(h => {
            html += '<li>' + h + '</li>';
        });
        html += '</ul>';
    }
    
    if (bg.significance) {
        html += '<h3>研究意义</h3>';
        if (bg.significance.theoretical) {
            html += '<h4>理论意义</h4>';
            html += '<p>' + bg.significance.theoretical + '</p>';
        }
        if (bg.significance.practical) {
            html += '<h4>实践意义</h4>';
            html += '<p>' + bg.significance.practical + '</p>';
        }
    }
    
    if (bg.related_works && bg.related_works.length > 0) {
        html += '<h3>相关研究</h3>';
        bg.related_works.forEach(work => {
            html += '<div class="info-card">';
            html += '<strong>' + (work.author || '作者') + ' (' + (work.year || '年份') + ')</strong><br>';
            html += '贡献：' + (work.contribution || '—') + '<br>';
            if (work.limitation) {
                html += '局限：' + work.limitation;
            }
            html += '</div>';
        });
    }
    
    return html || '<p>背景信息生成中...</p>';
}

function renderMethodsContent(data) {
    const methods = data.methods;
    if (!methods || Object.keys(methods).length === 0) return '<p>方法分析中...</p>';
    
    let html = '';
    
    if (methods.study_design) {
        html += '<h3>研究设计</h3>';
        html += '<p>' + methods.study_design + '</p>';
    }
    
    if (methods.methodology) {
        html += '<h3>方法论框架</h3>';
        html += '<p>' + methods.methodology + '</p>';
    }
    
    if (methods.data_source) {
        html += '<h3>数据来源</h3>';
        html += '<div class="info-card"><div class="info-grid">';
        html += '<span class="info-label">数据类型</span>';
        html += '<span class="info-value">' + (methods.data_source.type || '—') + '</span>';
        html += '<span class="info-label">样本量</span>';
        html += '<span class="info-value">' + (methods.data_source.size || '—') + '</span>';
        html += '<span class="info-label">收集方法</span>';
        html += '<span class="info-value">' + (methods.data_source.collection || '—') + '</span>';
        html += '<span class="info-label">时间跨度</span>';
        html += '<span class="info-value">' + (methods.data_source.period || '—') + '</span>';
        html += '</div></div>';
    }
    
    if (methods.workflow) {
        html += '<h3>技术流程</h3>';
        html += '<div class="info-card" style="font-family: monospace;">';
        html += methods.workflow;
        html += '</div>';
    }
    
    if (methods.techniques && methods.techniques.length > 0) {
        html += '<h3>关键技术</h3>';
        methods.techniques.forEach(tech => {
            html += '<div class="info-card">';
            html += '<strong>' + tech.name + '</strong><br>';
            html += '目的：' + tech.purpose + '<br>';
            if (tech.parameters) {
                html += '参数：' + tech.parameters;
            }
            html += '</div>';
        });
    }
    
    if (methods.innovations && methods.innovations.length > 0) {
        html += '<h3>方法创新</h3>';
        methods.innovations.forEach(inn => {
            html += '<div class="innovation-card">';
            html += '<div class="innovation-title">✨ 创新点</div>';
            html += inn;
            html += '</div>';
        });
    }
    
    return html || '<p>方法信息生成中...</p>';
}

function renderDiscussionContent(data) {
    const disc = data.discussion;
    if (!disc || Object.keys(disc).length === 0) return '<p>讨论分析中...</p>';
    
    let html = '';
    
    if (disc.innovations && disc.innovations.length > 0) {
        html += '<h3>研究创新</h3>';
        disc.innovations.forEach(inn => {
            html += '<div class="innovation-card">';
            html += '<div class="innovation-title">💡 ' + (inn.aspect || '创新') + '</div>';
            html += '<p>' + inn.description + '</p>';
            if (inn.comparison) {
                html += '<p><small>对比：' + inn.comparison + '</small></p>';
            }
            html += '</div>';
        });
    }
    
    if (disc.contributions) {
        html += '<h3>研究贡献</h3>';
        
        if (disc.contributions.theoretical && disc.contributions.theoretical.length > 0) {
            html += '<h4>理论贡献</h4>';
            html += '<ul class="styled-list">';
            disc.contributions.theoretical.forEach(c => {
                html += '<li>' + c + '</li>';
            });
            html += '</ul>';
        }
        
        if (disc.contributions.methodological && disc.contributions.methodological.length > 0) {
            html += '<h4>方法贡献</h4>';
            html += '<ul class="styled-list">';
            disc.contributions.methodological.forEach(c => {
                html += '<li>' + c + '</li>';
            });
            html += '</ul>';
        }
        
        if (disc.contributions.practical && disc.contributions.practical.length > 0) {
            html += '<h4>实践贡献</h4>';
            html += '<ul class="styled-list">';
            disc.contributions.practical.forEach(c => {
                html += '<li>' + c + '</li>';
            });
            html += '</ul>';
        }
    }
    
    if (disc.limitations && disc.limitations.length > 0) {
        html += '<h3>研究局限</h3>';
        disc.limitations.forEach(lim => {
            html += '<div class="limitation-card">';
            html += '<strong>⚠️ ' + (typeof lim === 'string' ? lim : lim.limitation) + '</strong>';
            if (typeof lim === 'object') {
                if (lim.impact) {
                    html += '<p>影响：' + lim.impact + '</p>';
                }
                if (lim.future_work) {
                    html += '<p>改进方向：' + lim.future_work + '</p>';
                }
            }
            html += '</div>';
        });
    }
    
    if (disc.future_directions && disc.future_directions.length > 0) {
        html += '<h3>未来研究方向</h3>';
        html += '<ul class="styled-list">';
        disc.future_directions.forEach(d => {
            html += '<li>' + d + '</li>';
        });
        html += '</ul>';
    }
    
    if (disc.conclusions && disc.conclusions.length > 0) {
        html += '<h3>主要结论</h3>';
        disc.conclusions.forEach((c, i) => {
            html += '<div class="info-card">';
            html += '<strong>结论 ' + (i + 1) + '</strong><br>';
            html += c;
            html += '</div>';
        });
    }
    
    return html || '<p>讨论信息生成中...</p>';
}

// 更新报告某个部分
function updateReportSection(task, data) {
    const taskToSection = {
        'metadata': 'overview',
        'background': 'background',
        'methods': 'methods',
        'results': 'results',
        'discussion': 'discussion'
    };
    
    const sectionId = taskToSection[task];
    if (!sectionId) return;
    
    const contentDiv = document.getElementById(`content-${sectionId}`);
    if (!contentDiv) return;
    
    // 根据任务类型渲染内容
    let html = '';
    
    switch (task) {
        case 'metadata':
            html = renderOverviewContent(data);
            break;
        case 'background':
            html = renderBackgroundContent(data);
            break;
        case 'methods':
            html = renderMethodsContent(data);
            break;
        case 'results':
            html = renderResultsContent(data);
            // 同时更新图表部分
            updateFigureSections(data);
            break;
        case 'discussion':
            html = renderDiscussionContent(data);
            break;
    }
    
    contentDiv.innerHTML = html;
    
    // 添加完成标记
    const sectionDiv = document.getElementById(`section-${sectionId}`);
    if (sectionDiv) {
        sectionDiv.classList.add('section-completed');
    }
}

// 更新图表部分
function updateFigureSections(data) {
    if (data.results && data.results.main_figures_html) {
        const mainFigContent = document.getElementById('content-main-figures');
        if (mainFigContent) {
            mainFigContent.innerHTML = data.results.main_figures_html || '<p>暂无主图分析</p>';
        }
    }
    
    if (data.results && data.results.supplementary_figures_html) {
        const suppFigContent = document.getElementById('content-supp-figures');
        if (suppFigContent) {
            suppFigContent.innerHTML = data.results.supplementary_figures_html || '<p>本文献无附图</p>';
        }
    }
}

// 渲染各部分内容的函数
function renderOverviewContent(data) {
    let html = '<div class="info-card"><div class="info-grid">';
    
    const fields = [
        { label: '中文标题', value: data.title_cn },
        { label: '英文标题', value: data.title },
        { label: '作者', value: data.authors ? data.authors.join(', ') : null },
        { label: '机构', value: data.affiliations ? data.affiliations.join('; ') : null },
        { label: '期刊', value: data.journal },
        { label: '发表年份', value: data.year },
        { label: '关键词', value: data.keywords ? data.keywords.join(', ') : null },
        { label: 'DOI', value: data.doi }
    ];
    
    fields.forEach(field => {
        html += '<span class="info-label">' + field.label + '</span>';
        html += '<span class="info-value">' + (field.value || '—') + '</span>';
    });
    
    html += '</div></div>';
    return html;
}

function renderBackgroundContent(data) {
    const bg = data.background;
    if (!bg) return '<p>背景分析中...</p>';
    
    let html = '';
    
    if (bg.research_gap) {
        html += '<h3>研究空白</h3>';
        html += '<p>' + bg.research_gap + '</p>';
    }
    
    if (bg.motivation) {
        html += '<h3>研究动机</h3>';
        html += '<p>' + bg.motivation + '</p>';
    }
    
    // ... 其他背景内容
    
    return html || '<p>背景信息生成中...</p>';
}

function renderMethodsContent(data) {
    const methods = data.methods;
    if (!methods) return '<p>方法分析中...</p>';
    
    let html = '';
    
    if (methods.study_design) {
        html += '<h3>研究设计</h3>';
        html += '<p>' + methods.study_design + '</p>';
    }
    
    // ... 其他方法内容
    
    return html || '<p>方法信息生成中...</p>';
}

function renderResultsContent(data) {
    const results = data.results;
    if (!results) return '<p>结果分析中...</p>';
    
    if (results.html) {
        return results.html;
    }
    
    // 兼容旧格式
    return '<p>结果信息生成中...</p>';
}

function renderDiscussionContent(data) {
    const disc = data.discussion;
    if (!disc) return '<p>讨论分析中...</p>';
    
    let html = '';
    
    if (disc.innovations && disc.innovations.length > 0) {
        html += '<h3>研究创新</h3>';
        // ... 渲染创新点
    }
    
    return html || '<p>讨论信息生成中...</p>';
}

// 更新部分状态
function updateSectionStatus(task, status) {
    const statusIndicators = {
        'pending': '⏳',
        'completed': '✅',
        'failed': '❌'
    };
    
    // 可以在标签上显示状态
    const taskToTab = {
        'metadata': 'overview',
        'background': 'background',
        'methods': 'methods',
        'results': 'results',
        'discussion': 'discussion'
    };
    
    const tabName = taskToTab[task];
    if (tabName) {
        const tabButton = document.querySelector(`.tab-item[onclick*="${tabName}"]`);
        if (tabButton && !tabButton.querySelector('.status-icon')) {
            const statusIcon = document.createElement('span');
            statusIcon.className = 'status-icon';
            statusIcon.style.marginLeft = '4px';
            statusIcon.textContent = statusIndicators[status];
            tabButton.appendChild(statusIcon);
        } else if (tabButton) {
            const statusIcon = tabButton.querySelector('.status-icon');
            if (statusIcon) {
                statusIcon.textContent = statusIndicators[status];
            }
        }
    }
}

// 获取预计时间
function getEstimatedTime(sectionId) {
    const times = {
        'overview': '10-20秒',
        'background': '20-30秒',
        'methods': '20-30秒',
        'results': '30-40秒',
        'main-figures': '40-50秒',
        'supp-figures': '40-50秒',
        'discussion': '20-30秒'
    };
    return times[sectionId] || '30秒';
}

// 回退到普通分析
async function fallbackToNormalAnalysis(formData) {
    try {
        const response = await fetch('http://localhost:8000/analyze', {
            method: 'POST',
            body: formData
        });
        
        if (!response.ok) throw new Error('分析失败');
        
        const data = await response.json();
        currentReport = data;
        renderDetailedReport(data);
        
    } catch (error) {
        console.error('Fallback analysis failed:', error);
    }
}

// 显示分析进度（在报告区域）
function showAnalysisProgress() {
    const progressHTML = `
        <div class="analysis-progress-container">
            <div class="loading-spinner"></div>
            <h3 style="color: var(--primary); margin: 20px 0 10px;">正在生成深度分析报告</h3>
            <p style="color: var(--text-secondary); font-size: 14px;">预计需要 1-3 分钟</p>
            <div class="progress-steps">
                <div class="progress-step active" data-step="extract">
                    <span class="step-dot"></span>
                    <span class="step-label">提取文本</span>
                </div>
                <div class="progress-step" data-step="metadata">
                    <span class="step-dot"></span>
                    <span class="step-label">分析元数据</span>
                </div>
                <div class="progress-step" data-step="background">
                    <span class="step-dot"></span>
                    <span class="step-label">分析背景</span>
                </div>
                <div class="progress-step" data-step="methods">
                    <span class="step-dot"></span>
                    <span class="step-label">分析方法</span>
                </div>
                <div class="progress-step" data-step="results">
                    <span class="step-dot"></span>
                    <span class="step-label">分析结果</span>
                </div>
                <div class="progress-step" data-step="figures">
                    <span class="step-dot"></span>
                    <span class="step-label">解读图表</span>
                </div>
                <div class="progress-step" data-step="complete">
                    <span class="step-dot"></span>
                    <span class="step-label">生成报告</span>
                </div>
            </div>
        </div>
    `;
    
    document.getElementById('report-content').innerHTML = progressHTML;
    
    // 模拟进度更新
    const steps = ['extract', 'metadata', 'background', 'methods', 'results', 'figures', 'complete'];
    let currentStep = 0;
    
    const updateStep = () => {
        if (currentStep < steps.length && isAnalyzing) {
            const stepElements = document.querySelectorAll('.progress-step');
            stepElements.forEach((el, index) => {
                if (index <= currentStep) {
                    el.classList.add('done');
                    el.classList.remove('active');
                }
                if (index === currentStep + 1) {
                    el.classList.add('active');
                }
            });
            currentStep++;
            setTimeout(updateStep, 8000); // 每8秒更新一个步骤
        }
    };
    
    setTimeout(updateStep, 1000);
}

// 发送问题（添加思考提示）
async function sendQuestion() {
    const input = document.getElementById('question-input');
    const question = input.value.trim();
    
    if (!question) return;
    
    addMessage(question, 'user');
    input.value = '';
    
    // 显示思考动画和提示
    showThinking();
    addMessage('正在思考您的问题，请稍候...', 'system');
    
    input.disabled = true;
    document.getElementById('send-btn').disabled = true;
    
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
        
        const data = await response.json();
        hideThinking();
        // 移除思考提示
        const messages = document.getElementById('chat-messages');
        const lastSystem = messages.lastElementChild;
        if (lastSystem && lastSystem.classList.contains('system') && 
            lastSystem.textContent.includes('正在思考')) {
            lastSystem.remove();
        }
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

// 添加消息（支持Markdown）
function addMessage(text, type) {
    const messagesDiv = document.getElementById('chat-messages');
    const messageDiv = document.createElement('div');
    messageDiv.className = 'message ' + type;
    
    // 如果是assistant消息，解析Markdown
    if (type === 'assistant') {
        messageDiv.innerHTML = parseMarkdown(text);
    } else {
        messageDiv.textContent = text;
    }
    
    messagesDiv.appendChild(messageDiv);
    messagesDiv.scrollTop = messagesDiv.scrollHeight;
}

// 简单的Markdown解析器
function parseMarkdown(text) {
    // 转义HTML
    let html = text.replace(/</g, '&lt;').replace(/>/g, '&gt;');
    
    // 解析粗体
    html = html.replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>');
    
    // 解析斜体
    html = html.replace(/\*(.*?)\*/g, '<em>$1</em>');
    
    // 解析代码块
    html = html.replace(/```(.*?)```/gs, '<pre><code>$1</code></pre>');
    
    // 解析内联代码
    html = html.replace(/`(.*?)`/g, '<code>$1</code>');
    
    // 解析列表
    html = html.replace(/^- (.*?)$/gm, '<li>$1</li>');
    html = html.replace(/(<li>.*<\/li>)/s, '<ul>$1</ul>');
    
    // 解析数字列表
    html = html.replace(/^\d+\. (.*?)$/gm, '<li>$1</li>');
    
    // 解析换行
    html = html.replace(/\n\n/g, '</p><p>');
    html = html.replace(/\n/g, '<br>');
    
    // 包装段落
    if (!html.startsWith('<')) {
        html = '<p>' + html + '</p>';
    }
    
    return html;
}

// 渲染详细报告
function renderDetailedReport(data) {
    // 如果ReportRenderer类存在，使用它
    if (typeof ReportRenderer !== 'undefined') {
        const reportRenderer = new ReportRenderer(data);
        document.getElementById('report-content').innerHTML = reportRenderer.render();
    } else {
        // 否则使用内联渲染函数
        document.getElementById('report-content').innerHTML = renderReportInline(data);
    }
}

// 内联报告渲染函数（作为后备）
function renderReportInline(data) {
    let html = '';
    
    // 概览部分
    html += '<div id="section-overview" class="report-section active">';
    html += '<h2>论文概览</h2>';
    html += '<div class="info-card"><div class="info-grid">';
    
    const fields = [
        { label: '中文标题', value: data.title_cn },
        { label: '英文标题', value: data.title },
        { label: '作者', value: data.authors ? data.authors.join(', ') : null },
        { label: '机构', value: data.affiliations ? data.affiliations.join('; ') : null },
        { label: '期刊', value: data.journal },
        { label: '发表年份', value: data.year }
    ];
    
    fields.forEach(field => {
        html += '<span class="info-label">' + field.label + '</span>';
        html += '<span class="info-value">' + (field.value || '—') + '</span>';
    });
    
    html += '</div></div></div>';
    
    // 其他部分的基础渲染
    const sections = ['background', 'methods', 'results', 'figures', 'discussion'];
    sections.forEach(section => {
        html += '<div id="section-' + section + '" class="report-section">';
        html += '<h2>' + getSectionTitle(section) + '</h2>';
        html += '<p>详细内容生成中...</p>';
        html += '</div>';
    });
    
    return html;
}

// 获取章节标题
function getSectionTitle(section) {
    const titles = {
        'background': '研究背景',
        'methods': '研究方法',
        'results': '结果分析',
        'figures': '图表解读',
        'discussion': '创新与展望'
    };
    return titles[section] || section;
}