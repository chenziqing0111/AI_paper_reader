/**
 * report-renderer.js - 报告渲染模块
 * 负责将分析结果渲染为HTML
 */

class ReportRenderer {
    constructor(data) {
        this.data = data;
    }
    
    render() {
        let html = '';
        
        // 1. 概览部分
        html += this.renderOverview();
        
        // 2. 研究背景
        html += this.renderBackground();
        
        // 3. 研究方法
        html += this.renderMethods();
        
        // 4. 结果分析
        html += this.renderResults();
        
        // 5. 主图解读
        html += this.renderMainFigures();
        
        // 6. 附图解读
        html += this.renderSupplementaryFigures();
        
        // 7. 创新与展望
        html += this.renderDiscussion();
        
        return html;
    }
    
    renderOverview() {
        const data = this.data;
        let html = '<div id="section-overview" class="report-section active">';
        html += '<h2>论文概览</h2>';
        
        html += '<div class="info-card"><div class="info-grid">';
        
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
        html += '</div>';
        
        return html;
    }
    
    renderBackground() {
        const bg = this.data.background;
        if (!bg) return '';
        
        let html = '<div id="section-background" class="report-section">';
        html += '<h2>研究背景</h2>';
        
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
        
        html += '</div>';
        return html;
    }
    
    renderMethods() {
        const methods = this.data.methods;
        if (!methods) return '';
        
        let html = '<div id="section-methods" class="report-section">';
        html += '<h2>研究方法</h2>';
        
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
        
        html += '</div>';
        return html;
    }
    
    renderResults() {
        const results = this.data.results;
        if (!results) return '';
        
        let html = '<div id="section-results" class="report-section">';
        html += '<h2>主要结果</h2>';
        
        // 如果有HTML格式的结果，直接使用
        if (results.html) {
            html += results.html;
        } else {
            // 兼容旧格式
            if (results.key_findings && results.key_findings.length > 0) {
                html += '<h3>关键发现</h3>';
                results.key_findings.forEach((finding, i) => {
                    html += '<div class="info-card">';
                    html += '<strong>发现 ' + (i + 1) + '</strong><br>';
                    html += finding.finding + '<br>';
                    if (finding.evidence) {
                        html += '<small>证据：' + finding.evidence + '</small><br>';
                    }
                    if (finding.significance) {
                        html += '<small>显著性：' + finding.significance + '</small>';
                    }
                    html += '</div>';
                });
            }
            
            if (results.statistical_results) {
                html += '<h3>统计结果</h3>';
                html += '<div class="info-card">';
                if (results.statistical_results.main_metrics) {
                    html += '<p><strong>主要指标：</strong>' + results.statistical_results.main_metrics + '</p>';
                }
                if (results.statistical_results.p_values) {
                    html += '<p><strong>显著性水平：</strong>' + results.statistical_results.p_values + '</p>';
                }
                if (results.statistical_results.effect_sizes) {
                    html += '<p><strong>效应量：</strong>' + results.statistical_results.effect_sizes + '</p>';
                }
                html += '</div>';
            }
            
            if (results.patterns && results.patterns.length > 0) {
                html += '<h3>发现的模式</h3>';
                html += '<ul class="styled-list">';
                results.patterns.forEach(p => {
                    html += '<li>' + p + '</li>';
                });
                html += '</ul>';
            }
        }
        
        html += '</div>';
        return html;
    }
    
    renderFigures() {
        // 渲染主图
        let html = this.renderMainFigures();
        // 渲染附图
        html += this.renderSupplementaryFigures();
        return html;
    }
    
    renderMainFigures() {
        const results = this.data.results;
        if (!results) return '';
        
        let html = '<div id="section-main-figures" class="report-section">';
        html += '<h2>主图详细解读</h2>';
        
        if (results.main_figures_html) {
            html += results.main_figures_html;
        } else if (results.figures_analysis && results.figures_analysis.length > 0) {
            // 兼容旧格式
            const mainFigures = results.figures_analysis.filter(fig => 
                !fig.figure_id.toLowerCase().includes('supp') &&
                !fig.figure_id.toLowerCase().includes('appendix')
            );
            
            mainFigures.forEach(fig => {
                html += '<div class="figure-card">';
                html += '<div class="figure-header">';
                html += '<span class="figure-badge">' + (fig.figure_id || '图表') + '</span>';
                html += '<span>' + (fig.title || '无标题') + '</span>';
                html += '</div>';
                
                if (fig.type) {
                    html += '<p><strong>类型：</strong>' + fig.type + '</p>';
                }
                
                if (fig.main_finding) {
                    html += '<p><strong>主要发现：</strong>' + fig.main_finding + '</p>';
                }
                
                if (fig.interpretation) {
                    html += '<p><strong>解释：</strong>' + fig.interpretation + '</p>';
                }
                html += '</div>';
            });
        } else {
            html += '<p style="color: var(--text-secondary);">暂无主图分析</p>';
        }
        
        html += '</div>';
        return html;
    }
    
    renderSupplementaryFigures() {
        const results = this.data.results;
        if (!results) return '';
        
        let html = '<div id="section-supp-figures" class="report-section">';
        html += '<h2>附图详细解读</h2>';
        
        if (results.supplementary_figures_html) {
            html += results.supplementary_figures_html;
        } else if (results.figures_analysis && results.figures_analysis.length > 0) {
            // 兼容旧格式
            const suppFigures = results.figures_analysis.filter(fig => 
                fig.figure_id.toLowerCase().includes('supp') ||
                fig.figure_id.toLowerCase().includes('appendix')
            );
            
            if (suppFigures.length > 0) {
                suppFigures.forEach(fig => {
                    html += '<div class="figure-card">';
                    html += '<div class="figure-header">';
                    html += '<span class="figure-badge">' + (fig.figure_id || '附图') + '</span>';
                    html += '<span>' + (fig.title || '无标题') + '</span>';
                    html += '</div>';
                    
                    if (fig.main_finding) {
                        html += '<p><strong>主要发现：</strong>' + fig.main_finding + '</p>';
                    }
                    
                    if (fig.interpretation) {
                        html += '<p><strong>解释：</strong>' + fig.interpretation + '</p>';
                    }
                    html += '</div>';
                });
            } else {
                html += '<p style="color: var(--text-secondary);">本文献无附图</p>';
            }
        } else {
            html += '<p style="color: var(--text-secondary);">本文献无附图</p>';
        }
        
        html += '</div>';
        return html;
    }
    
    renderDiscussion() {
        const disc = this.data.discussion;
        if (!disc) return '';
        
        let html = '<div id="section-discussion" class="report-section">';
        html += '<h2>创新与展望</h2>';
        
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
                html += '<strong>⚠️ ' + lim.limitation + '</strong>';
                if (lim.impact) {
                    html += '<p>影响：' + lim.impact + '</p>';
                }
                if (lim.future_work) {
                    html += '<p>改进方向：' + lim.future_work + '</p>';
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
        
        html += '</div>';
        return html;
    }
}