// report-renderer.js - 修复版报告渲染器

/**
 * 渲染完整的深度分析报告
 * @param {Object} data - 后端返回的分析数据
 */
function renderDetailedReport(data) {
    console.log('开始渲染报告:', data);
    
    // 确保所有必要的容器存在
    const reportContent = document.getElementById('report-content');
    if (!reportContent) {
        console.error('找不到报告容器');
        return;
    }
    
    // 清空现有内容
    reportContent.innerHTML = '';
    
    // 创建所有章节
    const sections = [
        { id: 'overview', title: '论文概览', renderer: renderOverviewSection },
        { id: 'background', title: '研究背景', renderer: renderBackgroundSection },
        { id: 'methods', title: '研究方法', renderer: renderMethodsSection },
        { id: 'results', title: '结果分析', renderer: renderResultsSection },
        { id: 'main-figures', title: '主图解读', renderer: renderMainFiguresSection },
        { id: 'supp-figures', title: '附图解读', renderer: renderSuppFiguresSection },
        { id: 'discussion', title: '创新与展望', renderer: renderDiscussionSection }
    ];
    
    // 渲染每个章节
    sections.forEach(section => {
        const sectionDiv = document.createElement('div');
        sectionDiv.id = `section-${section.id}`;
        sectionDiv.className = 'report-section';
        if (section.id === 'overview') {
            sectionDiv.classList.add('active');
        }
        
        try {
            sectionDiv.innerHTML = section.renderer(data);
        } catch (error) {
            console.error(`渲染 ${section.title} 失败:`, error);
            sectionDiv.innerHTML = `
                <h2>${section.title}</h2>
                <div class="empty-state">
                    <div class="empty-text">该部分暂无数据</div>
                </div>
            `;
        }
        
        reportContent.appendChild(sectionDiv);
    });
    
    // 显示标签导航
    document.getElementById('report-tabs').style.display = 'flex';
}

/**
 * 渲染概览章节
 */
function renderOverviewSection(data) {
    const getValue = (value, defaultValue = '—') => {
        return value || defaultValue;
    };
    
    const getAuthors = () => {
        if (Array.isArray(data.authors) && data.authors.length > 0) {
            return data.authors.join(', ');
        }
        return '—';
    };
    
    let html = `
        <h2>📚 论文概览</h2>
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
    
    return html;
}

/**
 * 渲染研究背景章节
 */
function renderBackgroundSection(data) {
    const bg = data.background || {};
    
    let html = `
        <h2>🎯 研究背景</h2>
    `;
    
    if (bg.motivation) {
        html += `
            <div class="content-section">
                <h3>研究动机</h3>
                <p>${bg.motivation}</p>
            </div>
        `;
    }
    
    if (bg.problem) {
        html += `
            <div class="content-section">
                <h3>核心问题</h3>
                <p>${bg.problem}</p>
            </div>
        `;
    }
    
    if (bg.significance) {
        html += `
            <div class="content-section">
                <h3>研究意义</h3>
                <p>${bg.significance}</p>
            </div>
        `;
    }
    
    if (bg.key_concepts && bg.key_concepts.length > 0) {
        html += `
            <div class="content-section">
                <h3>关键概念</h3>
                <ul class="concept-list">
                    ${bg.key_concepts.map(concept => `<li>${concept}</li>`).join('')}
                </ul>
            </div>
        `;
    }
    
    if (!bg.motivation && !bg.problem && !bg.significance) {
        html += `
            <div class="empty-state">
                <div class="empty-text">研究背景分析中...</div>
            </div>
        `;
    }
    
    return html;
}

/**
 * 渲染研究方法章节
 */
function renderMethodsSection(data) {
    const methods = data.methods || {};
    
    let html = `
        <h2>🔬 研究方法</h2>
    `;
    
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
    
    if (!methods.overview && !methods.steps) {
        html += `
            <div class="empty-state">
                <div class="empty-text">研究方法分析中...</div>
            </div>
        `;
    }
    
    return html;
}

/**
 * 渲染结果分析章节
 */
function renderResultsSection(data) {
    const results = data.results || {};
    
    let html = `
        <h2>📊 结果分析</h2>
    `;
    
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
    
    if (!results.main_findings && !results.summary) {
        html += `
            <div class="empty-state">
                <div class="empty-text">结果分析中...</div>
            </div>
        `;
    }
    
    return html;
}

/**
 * 渲染主图解读章节
 */
function renderMainFiguresSection(data) {
    const figures = data.main_figures || {};
    
    let html = `
        <h2>🖼️ 主图解读</h2>
    `;
    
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
                <h3>图表总结</h3>
                <p>${figures.summary}</p>
            </div>
        `;
    }
    
    if (!figures.figures || figures.figures.length === 0) {
        html += `
            <div class="empty-state">
                <div class="empty-text">图表解析中...</div>
            </div>
        `;
    }
    
    return html;
}

/**
 * 渲染附图解读章节
 */
function renderSuppFiguresSection(data) {
    const figures = data.supp_figures || {};
    
    let html = `
        <h2>📎 补充材料</h2>
    `;
    
    if (figures.figures && figures.figures.length > 0) {
        figures.figures.forEach(fig => {
            html += `
                <div class="figure-card">
                    <h3>${fig.id}: ${fig.title || '补充图表'}</h3>
                    <div class="figure-content">
                        <p>${fig.description || '—'}</p>
                    </div>
                </div>
            `;
        });
    }
    
    if (figures.summary) {
        html += `
            <div class="content-section">
                <p>${figures.summary}</p>
            </div>
        `;
    }
    
    if (!figures.figures || figures.figures.length === 0) {
        html += `
            <div class="empty-state">
                <div class="empty-text">暂无补充材料</div>
            </div>
        `;
    }
    
    return html;
}

/**
 * 渲染创新与展望章节
 */
function renderDiscussionSection(data) {
    const discussion = data.discussion || {};
    
    let html = `
        <h2>💡 创新与展望</h2>
    `;
    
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
    
    if (!discussion.innovations && !discussion.significance) {
        html += `
            <div class="empty-state">
                <div class="empty-text">讨论分析中...</div>
            </div>
        `;
    }
    
    return html;
}

// 添加必要的样式
const reportStyles = `
<style>
    /* 报告内容样式 */
    .report-section h2 {
        color: var(--primary);
        font-size: 20px;
        margin-bottom: 20px;
        padding-bottom: 10px;
        border-bottom: 2px solid var(--border);
    }
    
    .report-section h3 {
        color: var(--text-primary);
        font-size: 16px;
        margin: 20px 0 12px;
        font-weight: 600;
    }
    
    .info-card {
        background: var(--bg-main);
        border-radius: 8px;
        padding: 20px;
        margin: 16px 0;
    }
    
    .info-grid {
        display: grid;
        grid-template-columns: 140px 1fr;
        gap: 16px;
        align-items: start;
    }
    
    .info-label {
        font-weight: 600;
        color: var(--text-secondary);
        font-size: 13px;
    }
    
    .info-value {
        color: var(--text-primary);
        font-size: 14px;
        line-height: 1.6;
    }
    
    .summary-box {
        background: linear-gradient(135deg, #f0f9ff, #e0f2fe);
        border-left: 4px solid var(--primary);
        padding: 20px;
        margin: 20px 0;
        border-radius: 4px;
    }
    
    .summary-box h3 {
        color: var(--primary);
        margin-top: 0;
    }
    
    .content-section {
        margin: 24px 0;
        padding: 16px;
        background: var(--bg-main);
        border-radius: 8px;
    }
    
    .content-section h3 {
        margin-top: 0;
        color: var(--primary);
    }
    
    .content-section p {
        line-height: 1.8;
        color: var(--text-primary);
        margin: 12px 0;
    }
    
    .concept-list, .findings-list, .innovation-list, 
    .limitation-list, .future-list {
        list-style: none;
        padding: 0;
        margin: 12px 0;
    }
    
    .concept-list li, .findings-list li, .innovation-list li,
    .limitation-list li, .future-list li {
        padding: 8px 0;
        line-height: 1.6;
        color: var(--text-primary);
    }
    
    .steps-list {
        padding-left: 20px;
        margin: 12px 0;
    }
    
    .steps-list li {
        padding: 8px 0;
        line-height: 1.6;
        color: var(--text-primary);
    }
    
    .tech-tags {
        display: flex;
        flex-wrap: wrap;
        gap: 8px;
        margin: 12px 0;
    }
    
    .tech-tag {
        display: inline-block;
        padding: 4px 12px;
        background: var(--primary);
        color: white;
        border-radius: 16px;
        font-size: 13px;
    }
    
    .metrics-grid {
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
        gap: 16px;
        margin: 16px 0;
    }
    
    .metric-item {
        background: white;
        padding: 12px;
        border-radius: 8px;
        border: 1px solid var(--border);
    }
    
    .metric-label {
        display: block;
        font-size: 12px;
        color: var(--text-secondary);
        margin-bottom: 4px;
    }
    
    .metric-value {
        display: block;
        font-size: 18px;
        font-weight: 600;
        color: var(--primary);
    }
    
    .figure-card {
        background: white;
        border: 1px solid var(--border);
        border-radius: 8px;
        padding: 16px;
        margin: 16px 0;
    }
    
    .figure-card h3 {
        margin-top: 0;
        color: var(--primary);
        font-size: 14px;
    }
    
    .figure-content {
        margin-top: 12px;
    }
    
    .figure-content p {
        margin: 8px 0;
        line-height: 1.6;
        font-size: 13px;
    }
    
    .empty-state {
        display: flex;
        flex-direction: column;
        align-items: center;
        justify-content: center;
        min-height: 200px;
        color: var(--text-secondary);
    }
    
    .empty-text {
        font-size: 14px;
        opacity: 0.7;
    }
</style>
`;

// 自动插入样式
if (!document.getElementById('report-styles')) {
    const styleElement = document.createElement('div');
    styleElement.id = 'report-styles';
    styleElement.innerHTML = reportStyles;
    document.head.appendChild(styleElement.firstElementChild);
}