"""
HTML可视化报告生成器模块：生成包含统计卡片、断点分布图、患者时间线和断点详情的HTML报告
"""

import logging
from datetime import datetime
from typing import Dict, List, Optional, Any, Tuple

from .breakpoint_detector import DetectionReport, SuspiciousEvent, BreakpointType
from .timeline_engine import TimelineEngine, TimelineEvent, PatientSummary, RiskLevel

logger = logging.getLogger(__name__)


class ReportGenerator:
    """
    HTML报告生成器

    生成独立的HTML可视化报告，包含：
    - 摘要统计卡片
    - 断点类型分布饼图（Chart.js）
    - 患者时间线可视化
    - 断点详情表格（可排序、可筛选）
    """

    def __init__(
        self,
        report: DetectionReport,
        explanations: Optional[Dict[str, str]] = None,
        hospital_name: str = "医院",
        output_path: Optional[str] = None,
    ):
        """
        初始化报告生成器

        Args:
            report: 断点检测报告
            explanations: 断点解释字典 {key: explanation_text}
            hospital_name: 医院名称（显示在报告标题）
            output_path: 输出文件路径
        """
        self.report = report
        self.explanations = explanations or {}
        self.hospital_name = hospital_name
        self.output_path = output_path
        self._template_cache: Optional[str] = None

    def generate_summary_cards(self) -> str:
        """
        生成统计摘要卡片HTML

        Returns:
            HTML字符串
        """
        summary = self.report.get_summary()
        stats = self.report.timeline_engine.get_timeline_stats()

        # 计算高风险金额（仅计费相关断点）
        total_suspicious_amount = 0.0
        for event in self.report.breakpoints_by_type.get(BreakpointType.BILLING_WITHOUT_ORDER, []):
            if event.amount:
                total_suspicious_amount += event.amount

        cards_html = f"""
        <div class="summary-cards">
            <div class="card">
                <div class="card-icon orders-icon">📋</div>
                <div class="card-content">
                    <div class="card-value">{stats.total_patients}</div>
                    <div class="card-label">被检查患者数</div>
                </div>
            </div>
            <div class="card">
                <div class="card-icon events-icon">📊</div>
                <div class="card-content">
                    <div class="card-value">{stats.total_events}</div>
                    <div class="card-label">总事件数</div>
                </div>
            </div>
            <div class="card">
                <div class="card-icon breakpoint-icon">⚠️</div>
                <div class="card-content">
                    <div class="card-value">{summary['total_breakpoints']}</div>
                    <div class="card-label">检测到断点数</div>
                </div>
            </div>
            <div class="card">
                <div class="card-icon high-risk-icon">🔴</div>
                <div class="card-content">
                    <div class="card-value">{summary['high_confidence_count']}</div>
                    <div class="card-label">高置信度断点</div>
                </div>
            </div>
            <div class="card">
                <div class="card-icon amount-icon">💰</div>
                <div class="card-content">
                    <div class="card-value">¥{total_suspicious_amount:,.2f}</div>
                    <div class="card-label">可疑涉及金额</div>
                </div>
            </div>
            <div class="card">
                <div class="card-icon time-icon">⏱️</div>
                <div class="card-content">
                    <div class="card-value">{self.report.detection_time:.2f}s</div>
                    <div class="card-label">检测耗时</div>
                </div>
            </div>
        </div>
        """
        return cards_html

    def generate_timeline_chart(self) -> str:
        """
        生成Chart.js断点类型分布图HTML

        Returns:
            HTML字符串
        """
        summary = self.report.get_summary()
        type_counts = summary['breakpoint_counts_by_type']

        # 准备Chart.js数据
        labels = []
        data = []
        colors = [
            '#e74c3c',  # BILLING_WITHOUT_ORDER - 红色
            '#f39c12',  # ORDER_WITHOUT_EXECUTION - 橙色
            '#9b59b6',  # ORDER_WITHOUT_MEDICAL_RECORD - 紫色
            '#3498db',  # TIME_INCONSISTENCY - 蓝色
        ]

        type_labels = {
            '计费无对应医嘱': '计费无对应医嘱',
            '医嘱无计费执行': '医嘱无计费执行',
            '医嘱无病历记录': '医嘱无病历记录',
            '时间顺序矛盾': '时间顺序矛盾',
        }

        for bp_type, count in type_counts.items():
            labels.append(type_labels.get(bp_type, bp_type))
            data.append(count)

        # 饼图HTML
        chart_html = f"""
        <div class="chart-container">
            <h3>断点类型分布</h3>
            <div class="chart-wrapper">
                <canvas id="breakpointPieChart"></canvas>
            </div>
        </div>

        <script>
        document.addEventListener('DOMContentLoaded', function() {{
            const ctx = document.getElementById('breakpointPieChart').getContext('2d');
            new Chart(ctx, {{
                type: 'pie',
                data: {{
                    labels: {labels},
                    datasets: [{{
                        data: {data},
                        backgroundColor: {colors[:len(labels)]},
                        borderWidth: 2,
                        borderColor: '#ffffff'
                    }}]
                }},
                options: {{
                    responsive: true,
                    maintainAspectRatio: true,
                    plugins: {{
                        legend: {{
                            position: 'bottom',
                            labels: {{
                                padding: 20,
                                font: {{ size: 12 }}
                            }}
                        }},
                        tooltip: {{
                            callbacks: {{
                                label: function(context) {{
                                    const total = context.dataset.data.reduce((a, b) => a + b, 0);
                                    const value = context.raw;
                                    const percentage = ((value / total) * 100).toFixed(1);
                                    return context.label + ': ' + value + ' (' + percentage + '%)';
                                }}
                            }}
                        }}
                    }}
                }}
            }});
        }});
        </script>
        """
        return chart_html

    def _get_event_type_icon(self, source_system: str, event_type: str) -> str:
        """获取事件类型图标"""
        icons = {
            'orders': '📋',
            'billing': '💵',
            'medical_records': '📝',
        }
        return icons.get(source_system, '📄')

    def _is_breakpoint_event(self, event: TimelineEvent) -> bool:
        """检查事件是否为断点相关"""
        for events in self.report.breakpoints_by_patient.values():
            for bp in events:
                if bp.event_a and bp.event_a.record_id == event.record_id:
                    return True
                if bp.event_b and bp.event_b.record_id == event.record_id:
                    return True
        return False

    def _get_breakpoint_for_event(self, event: TimelineEvent) -> Optional[SuspiciousEvent]:
        """获取事件关联的断点"""
        for events in self.report.breakpoints_by_patient.values():
            for bp in events:
                if (bp.event_a and bp.event_a.record_id == event.record_id) or \
                   (bp.event_b and bp.event_b.record_id == event.record_id):
                    return bp
        return None

    def generate_patient_timelines(self) -> str:
        """
        为有断点的患者生成时间线HTML

        Returns:
            HTML字符串
        """
        patients_with_breakpoints = self.report.get_patients_with_breakpoints()

        if not patients_with_breakpoints:
            return "<p class='no-data'>未检测到断点，无时间线可视化。</p>"

        timelines_html = '<div class="patient-timelines">'

        for patient_id in patients_with_breakpoints:
            timeline = self.report.timeline_engine.get_patient_timeline(patient_id)
            patient_breakpoints = self.report.breakpoints_by_patient.get(patient_id, [])

            if not timeline:
                continue

            # 患者卡片
            timelines_html += f'''
            <div class="patient-timeline-card">
                <div class="patient-header">
                    <span class="patient-id">患者ID: {patient_id}</span>
                    <span class="breakpoint-count">断点数: {len(patient_breakpoints)}</span>
                </div>
                <div class="timeline-container">
            '''

            # 渲染时间线事件
            for event in timeline:
                bp = self._get_breakpoint_for_event(event)
                is_breakpoint = bp is not None
                breakpoint_class = ' breakpoint-event' if is_breakpoint else ''
                breakpoint_badge = ''

                if is_breakpoint:
                    bp_type_short = bp.breakpoint_type.value.replace('计费无对应医嘱', '无医嘱计费') \
                        .replace('医嘱无计费执行', '无执行医嘱') \
                        .replace('医嘱无病历记录', '无病历记录') \
                        .replace('时间顺序矛盾', '时间矛盾')
                    breakpoint_badge = f'<span class="breakpoint-badge" title="{bp.breakpoint_type.value}">{bp_type_short}</span>'

                icon = self._get_event_type_icon(event.source_system, event.event_type)
                time_str = event.time.strftime('%m-%d %H:%M')

                # 事件详情悬浮
                key_data_items = []
                for k, v in event.key_data.items():
                    if v is not None and k not in ['content_preview']:
                        key_data_items.append(f"{k}: {v}")

                tooltip = ' | '.join(key_data_items[:4]) if key_data_items else ''

                timelines_html += f'''
                    <div class="timeline-event{breakpoint_class}" title="{tooltip}">
                        <div class="event-time">{time_str}</div>
                        <div class="event-icon">{icon}</div>
                        <div class="event-content">
                            <div class="event-type">{event.event_type}</div>
                            {breakpoint_badge}
                        </div>
                    </div>
                '''

            timelines_html += '''
                </div>
            </div>
            '''

        timelines_html += '</div>'
        return timelines_html

    def generate_patient_summaries(self) -> str:
        """
        为每个患者生成摘要卡片HTML

        Returns:
            HTML字符串
        """
        all_patient_ids = self.report.timeline_engine.get_all_patient_ids()

        if not all_patient_ids:
            return "<p class='no-data'>无患者数据。</p>"

        # 为每个患者计算摘要
        summaries: List[PatientSummary] = []
        for patient_id in all_patient_ids:
            patient_breakpoints = self.report.breakpoints_by_patient.get(patient_id, [])

            # 计算该患者涉及的可疑计费金额
            suspicious_amount = 0.0
            for bp in patient_breakpoints:
                if bp.amount:
                    suspicious_amount += bp.amount

            summary = self.report.timeline_engine.get_patient_summary(
                patient_id=patient_id,
                breakpoint_count=len(patient_breakpoints),
                suspicious_billing_amount=suspicious_amount,
            )
            summaries.append(summary)

        # 按风险等级和断点数排序（高风险在前）
        summaries.sort(key=lambda s: (
            0 if s.risk_level == RiskLevel.HIGH else 1 if s.risk_level == RiskLevel.MEDIUM else 2,
            -s.breakpoint_count
        ))

        # 生成HTML
        summaries_html = '<div class="patient-summaries">'

        for summary in summaries:
            # 风险等级样式
            risk_class = {
                RiskLevel.HIGH: 'high',
                RiskLevel.MEDIUM: 'medium',
                RiskLevel.LOW: 'low'
            }.get(summary.risk_level, 'low')

            risk_icon = {
                RiskLevel.HIGH: '🔴',
                RiskLevel.MEDIUM: '🟡',
                RiskLevel.LOW: '🟢'
            }.get(summary.risk_level, '🟢')

            summaries_html += f'''
            <div class="patient-summary-card risk-{risk_class}">
                <div class="summary-header">
                    <span class="patient-id">患者ID: {summary.patient_id}</span>
                    <span class="risk-badge {risk_class}">{risk_icon} {summary.risk_level.value}</span>
                </div>
                <div class="summary-stats">
                    <div class="stat-item">
                        <span class="stat-value">{summary.hospital_days}</span>
                        <span class="stat-label">住院天数</span>
                    </div>
                    <div class="stat-item">
                        <span class="stat-value">{summary.order_count}</span>
                        <span class="stat-label">医嘱数</span>
                    </div>
                    <div class="stat-item">
                        <span class="stat-value">{summary.billing_count}</span>
                        <span class="stat-label">计费笔数</span>
                    </div>
                    <div class="stat-item">
                        <span class="stat-value">{summary.medical_record_count}</span>
                        <span class="stat-label">病历记录</span>
                    </div>
                    <div class="stat-item">
                        <span class="stat-value">{summary.breakpoint_count}</span>
                        <span class="stat-label">断点数</span>
                    </div>
                </div>
                <div class="summary-amounts">
                    <div class="amount-item">
                        <span class="amount-label">总计费金额:</span>
                        <span class="amount-value">¥{summary.total_billing_amount:,.2f}</span>
                    </div>
                    <div class="amount-item suspicious">
                        <span class="amount-label">可疑金额:</span>
                        <span class="amount-value">¥{summary.suspicious_billing_amount:,.2f}</span>
                    </div>
                </div>
            </div>
            '''

        summaries_html += '</div>'
        return summaries_html

    def generate_breakpoint_table(self) -> str:
        """
        生成可排序、可筛选的断点详情表格HTML

        Returns:
            HTML字符串
        """
        all_events: List[Tuple[SuspiciousEvent, str]] = []
        for events in self.report.breakpoints_by_type.values():
            for event in events:
                explanation_key = f"{event.breakpoint_type.value}_{event.related_patient_id}_{event.related_order_id or event.related_billing_id}"
                explanation = self.explanations.get(explanation_key, '')
                all_events.append((event, explanation))

        if not all_events:
            return "<p class='no-data'>未检测到断点。</p>"

        # 表头
        table_html = '''
        <div class="breakpoint-table-container">
            <div class="table-controls">
                <input type="text" id="breakpointSearch" placeholder="搜索患者ID、描述..." class="search-input">
                <select id="breakpointFilter" class="filter-select">
                    <option value="">全部类型</option>
                    <option value="BILLING_WITHOUT_ORDER">计费无对应医嘱</option>
                    <option value="ORDER_WITHOUT_EXECUTION">医嘱无计费执行</option>
                    <option value="ORDER_WITHOUT_MEDICAL_RECORD">医嘱无病历记录</option>
                    <option value="TIME_INCONSISTENCY">时间顺序矛盾</option>
                </select>
                <select id="confidenceFilter" class="filter-select">
                    <option value="">全部置信度</option>
                    <option value="high">高 (≥80%)</option>
                    <option value="medium">中 (50%-80%)</option>
                    <option value="low">低 (&lt;50%)</option>
                </select>
                <select id="priorityFilter" class="filter-select">
                    <option value="">全部优先级</option>
                    <option value="critical">紧急 (≥80)</option>
                    <option value="high">高 (60-80)</option>
                    <option value="medium">中 (40-60)</option>
                    <option value="low">低 (&lt;40)</option>
                </select>
            </div>
            <div class="table-wrapper">
                <table id="breakpointTable" class="breakpoint-table">
                    <thead>
                        <tr>
                            <th data-sort="type">断点类型</th>
                            <th data-sort="patient">患者ID</th>
                            <th data-sort="priority">优先级</th>
                            <th data-sort="time">发生时间</th>
                            <th data-sort="confidence">置信度</th>
                            <th data-sort="amount">涉及金额</th>
                            <th>描述</th>
                            <th>解释</th>
                        </tr>
                    </thead>
                    <tbody>
        '''

        for event, explanation in all_events:
            # 置信度样式
            if event.confidence >= 0.8:
                confidence_class = 'high'
            elif event.confidence >= 0.5:
                confidence_class = 'medium'
            else:
                confidence_class = 'low'

            # 优先级样式
            priority = event.priority_score
            if priority >= 80:
                priority_class = 'critical'
                priority_label = '紧急'
            elif priority >= 60:
                priority_class = 'high'
                priority_label = '高'
            elif priority >= 40:
                priority_class = 'medium'
                priority_label = '中'
            else:
                priority_class = 'low'
                priority_label = '低'

            # 高优先级行标记
            is_high_priority = priority >= 60
            row_class = 'high-priority-row' if is_high_priority else ''

            # 金额
            amount_str = f"¥{event.amount:,.2f}" if event.amount else '-'

            # 发生时间
            time_str = ''
            if event.event_a:
                time_str = event.event_a.time.strftime('%Y-%m-%d %H:%M')

            # 断点类型简称
            type_short = event.breakpoint_type.value

            # 截取描述（过长时）
            desc = event.description
            if len(desc) > 100:
                desc = desc[:100] + '...'

            # 截取解释
            exp = explanation[:200] + '...' if len(explanation) > 200 else explanation

            # 行的过滤属性
            row_attrs = f'data-type="{event.breakpoint_type.name}" data-confidence="{confidence_class}" data-priority="{priority_class}"'

            table_html += f'''
                        <tr {row_attrs} class="{row_class}">
                            <td><span class="bp-type {event.breakpoint_type.name.lower()}">{type_short}</span></td>
                            <td class="patient-cell">{event.related_patient_id}</td>
                            <td><span class="priority-badge {priority_class}">{priority:.1f} ({priority_label})</span></td>
                            <td>{time_str}</td>
                            <td><span class="confidence-badge {confidence_class}">{event.confidence:.0%}</span></td>
                            <td class="amount-cell">{amount_str}</td>
                            <td class="desc-cell" title="{event.description}">{desc}</td>
                            <td class="explanation-cell" title="{explanation}">{exp}</td>
                        </tr>
            '''

        table_html += '''
                    </tbody>
                </table>
            </div>
        </div>

        <script>
        document.addEventListener('DOMContentLoaded', function() {
            const table = document.getElementById('breakpointTable');
            const searchInput = document.getElementById('breakpointSearch');
            const typeFilter = document.getElementById('breakpointFilter');
            const confidenceFilter = document.getElementById('confidenceFilter');
            const priorityFilter = document.getElementById('priorityFilter');
            const ths = table.querySelectorAll('th[data-sort]');
            let sortColumn = null;
            let sortAsc = true;

            // 搜索和筛选
            function filterRows() {
                const search = searchInput.value.toLowerCase();
                const typeVal = typeFilter.value;
                const confVal = confidenceFilter.value;
                const priVal = priorityFilter.value;
                const rows = table.querySelectorAll('tbody tr');

                rows.forEach(row => {
                    const text = row.textContent.toLowerCase();
                    const matchType = !typeVal || row.dataset.type === typeVal;
                    const matchConf = !confVal || row.dataset.confidence === confVal;
                    const matchPri = !priVal || row.dataset.priority === priVal;
                    const matchSearch = !search || text.includes(search);

                    row.style.display = (matchType && matchConf && matchPri && matchSearch) ? '' : 'none';
                });
            }

            searchInput.addEventListener('input', filterRows);
            typeFilter.addEventListener('change', filterRows);
            confidenceFilter.addEventListener('change', filterRows);
            priorityFilter.addEventListener('change', filterRows);

            // 列排序
            ths.forEach(th => {
                th.style.cursor = 'pointer';
                th.addEventListener('click', () => {
                    const col = th.dataset.sort;
                    if (sortColumn === col) {
                        sortAsc = !sortAsc;
                    } else {
                        sortColumn = col;
                        sortAsc = true;
                    }
                    sortTable(col, sortAsc);
                    ths.forEach(t => t.classList.remove('sort-asc', 'sort-desc'));
                    th.classList.add(sortAsc ? 'sort-asc' : 'sort-desc');
                });
            });

            function sortTable(column, asc) {
                const tbody = table.querySelector('tbody');
                const rows = Array.from(tbody.querySelectorAll('tr'));
                const colIndex = Array.from(ths).findIndex(t => t.dataset.sort === column) + 1;

                rows.sort((a, b) => {
                    const aVal = a.cells[colIndex].textContent.trim();
                    const bVal = b.cells[colIndex].textContent.trim();

                    // 数字排序
                    if (column === 'confidence') {
                        return asc ? parseFloat(aVal) - parseFloat(bVal) : parseFloat(bVal) - parseFloat(aVal);
                    }
                    if (column === 'amount') {
                        const aNum = parseFloat(aVal.replace(/[^0-9.-]/g, '')) || 0;
                        const bNum = parseFloat(bVal.replace(/[^0-9.-]/g, '')) || 0;
                        return asc ? aNum - bNum : bNum - aNum;
                    }
                    // 优先级排序：提取数字部分
                    if (column === 'priority') {
                        const aNum = parseFloat(aVal.match(/[0-9.]+/)) || 0;
                        const bNum = parseFloat(bVal.match(/[0-9.]+/)) || 0;
                        return asc ? aNum - bNum : bNum - aNum;
                    }
                    return asc ? aVal.localeCompare(bVal) : bVal.localeCompare(aVal);
                });

                rows.forEach(row => tbody.appendChild(row));
            }
        });
        </script>
        '''
        return table_html

    def render(self) -> str:
        """
        渲染完整HTML报告

        Returns:
            完整HTML字符串
        """
        import os
        template_path = os.path.join(
            os.path.dirname(__file__),
            '..',
            'templates',
            'report_template.html'
        )

        # 如果模板文件存在，使用模板；否则使用内置HTML
        if os.path.exists(template_path):
            try:
                from jinja2 import Template
                with open(template_path, 'r', encoding='utf-8') as f:
                    template_content = f.read()
                template = Template(template_content)
                return template.render(
                    hospital_name=self.hospital_name,
                    report=self.report,
                    summary_cards=self.generate_summary_cards(),
                    timeline_chart=self.generate_timeline_chart(),
                    patient_summaries=self.generate_patient_summaries(),
                    patient_timelines=self.generate_patient_timelines(),
                    breakpoint_table=self.generate_breakpoint_table(),
                    generated_time=datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                )
            except Exception as e:
                logger.warning(f"模板渲染失败，使用内置HTML: {e}")

        # 内置完整HTML（当模板不可用时）
        return self._render_standalone_html()

    def _render_standalone_html(self) -> str:
        """渲染独立HTML报告（不依赖外部模板文件）"""
        summary = self.report.get_summary()

        return f'''<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>医嘱计费病历时间线断点检测报告 - {self.hospital_name}</title>
    <script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.0/dist/chart.umd.min.js"></script>
    <style>
        * {{ box-sizing: border-box; margin: 0; padding: 0; }}
        body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif; background: #f5f6fa; color: #2c3e50; line-height: 1.6; }}
        .container {{ max-width: 1400px; margin: 0 auto; padding: 20px; }}
        .report-header {{ background: linear-gradient(135deg, #1a5276, #2980b9); color: white; padding: 30px; border-radius: 12px; margin-bottom: 24px; box-shadow: 0 4px 12px rgba(0,0,0,0.15); }}
        .report-header h1 {{ font-size: 1.8em; margin-bottom: 8px; }}
        .report-header .meta {{ opacity: 0.85; font-size: 0.9em; }}
        .section {{ background: white; border-radius: 12px; padding: 24px; margin-bottom: 24px; box-shadow: 0 2px 8px rgba(0,0,0,0.08); }}
        .section h2 {{ color: #1a5276; border-bottom: 2px solid #3498db; padding-bottom: 10px; margin-bottom: 20px; font-size: 1.3em; }}
        .section h3 {{ color: #2c3e50; margin: 16px 0 10px; font-size: 1.1em; }}
        .summary-cards {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 16px; margin-bottom: 20px; }}
        .card {{ background: linear-gradient(135deg, #ffffff, #f8f9fa); border-radius: 10px; padding: 20px; display: flex; align-items: center; gap: 16px; box-shadow: 0 2px 8px rgba(0,0,0,0.06); border: 1px solid #e9ecef; }}
        .card-icon {{ font-size: 2.2em; }}
        .card-value {{ font-size: 1.8em; font-weight: bold; color: #2c3e50; }}
        .card-label {{ font-size: 0.85em; color: #7f8c8d; }}
        .chart-container {{ max-width: 400px; margin: 0 auto; }}
        .chart-wrapper {{ position: relative; height: 300px; }}
        .patient-summaries {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 16px; }}
        .patient-summary-card {{ background: #f8f9fa; border-radius: 10px; padding: 16px; border: 2px solid #e9ecef; }}
        .patient-summary-card.risk-high {{ border-color: #e74c3c; background: #fdf2f2; }}
        .patient-summary-card.risk-medium {{ border-color: #f39c12; background: #fef9e7; }}
        .patient-summary-card.risk-low {{ border-color: #27ae60; background: #eafaf1; }}
        .summary-header {{ display: flex; justify-content: space-between; align-items: center; margin-bottom: 12px; padding-bottom: 10px; border-bottom: 1px solid #dee2e6; }}
        .summary-header .patient-id {{ font-weight: bold; color: #1a5276; }}
        .risk-badge {{ padding: 4px 12px; border-radius: 12px; font-size: 0.85em; font-weight: 500; }}
        .risk-badge.high {{ background: #e74c3c; color: white; }}
        .risk-badge.medium {{ background: #f39c12; color: white; }}
        .risk-badge.low {{ background: #27ae60; color: white; }}
        .summary-stats {{ display: flex; flex-wrap: wrap; gap: 12px; margin-bottom: 12px; }}
        .stat-item {{ display: flex; flex-direction: column; align-items: center; min-width: 50px; }}
        .stat-value {{ font-size: 1.4em; font-weight: bold; color: #2c3e50; }}
        .stat-label {{ font-size: 0.75em; color: #7f8c8d; }}
        .summary-amounts {{ display: flex; flex-direction: column; gap: 4px; font-size: 0.9em; }}
        .amount-item {{ display: flex; justify-content: space-between; }}
        .amount-label {{ color: #7f8c8d; }}
        .amount-value {{ font-weight: 500; font-family: monospace; }}
        .amount-item.suspicious .amount-value {{ color: #e74c3c; }}
        .patient-timelines {{ display: flex; flex-direction: column; gap: 20px; }}
        .patient-timeline-card {{ background: #f8f9fa; border-radius: 10px; padding: 16px; border: 1px solid #e9ecef; }}
        .patient-header {{ display: flex; justify-content: space-between; align-items: center; margin-bottom: 16px; padding-bottom: 10px; border-bottom: 1px solid #dee2e6; }}
        .patient-id {{ font-weight: bold; color: #1a5276; }}
        .breakpoint-count {{ background: #e74c3c; color: white; padding: 2px 10px; border-radius: 12px; font-size: 0.85em; }}
        .timeline-container {{ display: flex; flex-direction: column; gap: 8px; padding-left: 20px; border-left: 3px solid #3498db; margin-left: 10px; }}
        .timeline-event {{ display: flex; align-items: center; gap: 12px; padding: 8px 12px; background: white; border-radius: 6px; font-size: 0.9em; position: relative; }}
        .timeline-event:hover {{ background: #eaf2f8; }}
        .timeline-event.breakpoint-event {{ background: #fdf2f2; border: 1px solid #e74c3c; }}
        .timeline-event.breakpoint-event:hover {{ background: #fdedec; }}
        .event-time {{ font-size: 0.8em; color: #7f8c8d; min-width: 70px; font-family: monospace; }}
        .event-icon {{ font-size: 1.2em; }}
        .event-type {{ flex: 1; color: #2c3e50; }}
        .breakpoint-badge {{ background: #e74c3c; color: white; padding: 2px 8px; border-radius: 4px; font-size: 0.75em; }}
        .breakpoint-table-container {{ overflow-x: auto; }}
        .table-controls {{ display: flex; gap: 12px; margin-bottom: 16px; flex-wrap: wrap; }}
        .search-input, .filter-select {{ padding: 8px 12px; border: 1px solid #ced4da; border-radius: 6px; font-size: 0.9em; }}
        .search-input {{ flex: 1; min-width: 200px; }}
        .table-wrapper {{ overflow-x: auto; }}
        .breakpoint-table {{ width: 100%; border-collapse: collapse; font-size: 0.9em; }}
        .breakpoint-table th, .breakpoint-table td {{ padding: 12px; text-align: left; border-bottom: 1px solid #dee2e6; }}
        .breakpoint-table th {{ background: #f8f9fa; font-weight: 600; color: #495057; cursor: pointer; user-select: none; }}
        .breakpoint-table th:hover {{ background: #e9ecef; }}
        .breakpoint-table th.sort-asc::after {{ content: " ▲"; color: #3498db; }}
        .breakpoint-table th.sort-desc::after {{ content: " ▼"; color: #3498db; }}
        .breakpoint-table tr:hover {{ background: #f8f9fa; }}
        .bp-type {{ display: inline-block; padding: 3px 8px; border-radius: 4px; font-size: 0.85em; font-weight: 500; }}
        .bp-type.billing_without_order {{ background: #fdedec; color: #c0392b; }}
        .bp-type.order_without_execution {{ background: #fef5e7; color: #d35400; }}
        .bp-type.order_without_medical_record {{ background: #f5eef8; color: #8e44ad; }}
        .bp-type.time_inconsistency {{ background: #ebf5fb; color: #2980b9; }}
        .priority-badge {{ display: inline-block; padding: 3px 10px; border-radius: 12px; font-size: 0.85em; font-weight: 500; }}
        .priority-badge.critical {{ background: #c0392b; color: white; }}
        .priority-badge.high {{ background: #e74c3c; color: white; }}
        .priority-badge.medium {{ background: #f39c12; color: white; }}
        .priority-badge.low {{ background: #3498db; color: white; }}
        .high-priority-row {{ background: #fdf2f2 !important; }}
        .confidence-badge {{ display: inline-block; padding: 3px 10px; border-radius: 12px; font-size: 0.85em; font-weight: 500; }}
        .confidence-badge.high {{ background: #fdedec; color: #c0392b; }}
        .confidence-badge.medium {{ background: #fef5e7; color: #d35400; }}
        .confidence-badge.low {{ background: #ebf5fb; color: #2980b9; }}
        .patient-cell {{ font-weight: 500; color: #1a5276; }}
        .amount-cell {{ font-family: monospace; color: #27ae60; }}
        .desc-cell, .explanation-cell {{ max-width: 300px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }}
        .no-data {{ text-align: center; color: #7f8c8d; padding: 40px; font-size: 1.1em; }}
        .report-footer {{ text-align: center; color: #95a5a6; font-size: 0.85em; padding: 20px; }}
        @media (max-width: 768px) {{ .summary-cards {{ grid-template-columns: repeat(2, 1fr); }} }}
    </style>
</head>
<body>
    <div class="container">
        <div class="report-header">
            <h1>🏥 医嘱计费病历时间线断点检测报告</h1>
            <div class="meta">{self.hospital_name} | 生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} | 检测类型: 四种断点全覆盖</div>
        </div>

        <div class="section">
            <h2>📊 检测摘要</h2>
            {self.generate_summary_cards()}
        </div>

        <div class="section">
            <h2>🥧 断点类型分布</h2>
            {self.generate_timeline_chart()}
        </div>

        <div class="section">
            <h2>👥 患者摘要</h2>
            {self.generate_patient_summaries()}
        </div>

        <div class="section">
            <h2>📋 患者时间线（仅显示有断点的患者）</h2>
            {self.generate_patient_timelines()}
        </div>

        <div class="section">
            <h2>⚠️ 断点详情</h2>
            {self.generate_breakpoint_table()}
        </div>

        <div class="report-footer">
            本报告由医嘱计费病历时间线断点检测工具自动生成 | 仅供内部核查使用
        </div>
    </div>
</body>
</html>'''

    def export_json(self, output_path: Optional[str] = None) -> str:
        """
        导出 JSON 格式的结构化报告

        Args:
            output_path: 输出路径，未指定时使用 HTML 报告路径（将 .html 替换为 .json）

        Returns:
            实际保存的文件路径
        """
        if output_path is None:
            if self.output_path:
                output_path = self.output_path.replace('.html', '.json')
            else:
                raise ValueError("未指定输出路径")

        import os
        os.makedirs(os.path.dirname(output_path) if os.path.dirname(output_path) else '.', exist_ok=True)

        # 构建完整的报告数据结构
        summary = self.report.get_summary()
        stats = self.report.timeline_engine.get_timeline_stats()

        # 构建断点详情列表
        breakpoints = []
        for bp_type, events in self.report.breakpoints_by_type.items():
            for event in events:
                explanation_key = f"{event.breakpoint_type.value}_{event.related_patient_id}_{event.related_order_id or event.related_billing_id}"
                explanation = self.explanations.get(explanation_key, '')

                breakpoints.append({
                    'breakpoint_type': event.breakpoint_type.value,
                    'breakpoint_type_code': event.breakpoint_type.name,
                    'patient_id': event.related_patient_id,
                    'order_id': event.related_order_id,
                    'billing_id': event.related_billing_id,
                    'priority_score': event.priority_score,
                    'confidence': event.confidence,
                    'amount': event.amount,
                    'description': event.description,
                    'explanation': explanation,
                    'event_a': {
                        'time': event.event_a.time.isoformat() if event.event_a else None,
                        'source_system': event.event_a.source_system if event.event_a else None,
                        'event_type': event.event_a.event_type if event.event_a else None,
                        'record_id': event.event_a.record_id if event.event_a else None,
                        'key_data': event.event_a.key_data if event.event_a else None,
                    } if event.event_a else None,
                    'event_b': {
                        'time': event.event_b.time.isoformat() if event.event_b else None,
                        'source_system': event.event_b.source_system if event.event_b else None,
                        'event_type': event.event_b.event_type if event.event_b else None,
                        'record_id': event.event_b.record_id if event.event_b else None,
                        'key_data': event.event_b.key_data if event.event_b else None,
                    } if event.event_b else None,
                })

        # 构建完整报告结构
        report_data = {
            'metadata': {
                'hospital_name': self.hospital_name,
                'generated_time': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                'tool_version': '1.0.0',
            },
            'summary': {
                'total_patients': stats.total_patients,
                'total_events': stats.total_events,
                'order_events': stats.order_events,
                'billing_events': stats.billing_events,
                'medical_record_events': stats.medical_record_events,
                'total_breakpoints': summary['total_breakpoints'],
                'breakpoint_counts_by_type': summary['breakpoint_counts_by_type'],
                'high_confidence_count': summary['high_confidence_count'],
                'medium_confidence_count': summary['medium_confidence_count'],
                'low_confidence_count': summary['low_confidence_count'],
                'detection_time_seconds': self.report.detection_time,
            },
            'patients_with_breakpoints': self.report.get_patients_with_breakpoints(),
            'breakpoints': breakpoints,
            'top_breakpoints': [
                {
                    'breakpoint_type': e.breakpoint_type.value,
                    'patient_id': e.related_patient_id,
                    'priority_score': e.priority_score,
                    'confidence': e.confidence,
                    'description': e.description,
                }
                for e in self.report.get_top_breakpoints(10)
            ],
        }

        import json
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(report_data, f, ensure_ascii=False, indent=2)

        logger.info(f"JSON 报告已导出到: {output_path}")
        return output_path

    def export_excel(self, output_path: Optional[str] = None) -> str:
        """
        导出 Excel 格式的多 Sheet 报告

        Args:
            output_path: 输出路径，未指定时使用 HTML 报告路径（将 .html 替换为 .xlsx）

        Returns:
            实际保存的文件路径
        """
        if output_path is None:
            if self.output_path:
                output_path = self.output_path.replace('.html', '.xlsx')
            else:
                raise ValueError("未指定输出路径")

        import os
        os.makedirs(os.path.dirname(output_path) if os.path.dirname(output_path) else '.', exist_ok=True)

        try:
            import openpyxl
            from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
            from openpyxl.utils import get_column_letter
        except ImportError:
            raise ImportError("导出 Excel 需要安装 openpyxl: pip install openpyxl")

        wb = openpyxl.Workbook()
        wb.remove(wb.active)  # 删除默认 sheet

        # 样式定义
        header_font = Font(bold=True, color="FFFFFF")
        header_fill = PatternFill(start_color="1A5276", end_color="1A5276", fill_type="solid")
        header_alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        thin_border = Border(
            left=Side(style='thin'),
            right=Side(style='thin'),
            top=Side(style='thin'),
            bottom=Side(style='thin')
        )

        # Sheet 1: 统计摘要
        ws_summary = wb.create_sheet("统计摘要")
        summary = self.report.get_summary()
        stats = self.report.timeline_engine.get_timeline_stats()

        summary_data = [
            ["医嘱计费病历时间线断点检测报告"],
            [""],
            ["项目", "数值"],
            ["被检查患者数", stats.total_patients],
            ["总事件数", stats.total_events],
            ["医嘱事件数", stats.order_events],
            ["计费事件数", stats.billing_events],
            ["病历事件数", stats.medical_record_events],
            [""],
            ["断点检测结果"],
            ["总断点数", summary['total_breakpoints']],
            ["高置信度断点数 (≥80%)", summary['high_confidence_count']],
            ["中置信度断点数 (50-80%)", summary['medium_confidence_count']],
            ["低置信度断点数 (<50%)", summary['low_confidence_count']],
            [""],
            ["断点类型分布"],
        ]

        for bp_type, count in summary['breakpoint_counts_by_type'].items():
            summary_data.append([bp_type, count])

        summary_data.extend([
            [""],
            ["检测耗时(秒)", f"{self.report.detection_time:.3f}s"],
            ["生成时间", datetime.now().strftime('%Y-%m-%d %H:%M:%S')],
            ["医院名称", self.hospital_name],
        ])

        for row_idx, row_data in enumerate(summary_data, 1):
            for col_idx, value in enumerate(row_data, 1):
                cell = ws_summary.cell(row=row_idx, column=col_idx, value=value)
                cell.border = thin_border
                if row_idx == 1:
                    cell.font = Font(bold=True, size=14)
                    cell.alignment = Alignment(horizontal="left")
                elif row_idx in [3, 10, 16]:
                    cell.font = Font(bold=True)

        # 设置列宽
        ws_summary.column_dimensions['A'].width = 25
        ws_summary.column_dimensions['B'].width = 20

        # Sheet 2: 断点详情
        ws_breakpoints = wb.create_sheet("断点详情")

        # 表头
        headers = ["断点类型", "患者ID", "优先级", "优先级等级", "置信度", "涉及金额", "医嘱ID", "计费ID", "描述", "解释"]
        for col_idx, header in enumerate(headers, 1):
            cell = ws_breakpoints.cell(row=1, column=col_idx, value=header)
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = header_alignment
            cell.border = thin_border

        # 数据行
        row_idx = 2
        for bp_type, events in self.report.breakpoints_by_type.items():
            for event in events:
                explanation_key = f"{event.breakpoint_type.value}_{event.related_patient_id}_{event.related_order_id or event.related_billing_id}"
                explanation = self.explanations.get(explanation_key, '')

                # 优先级等级
                priority = event.priority_score
                if priority >= 80:
                    priority_label = '紧急'
                elif priority >= 60:
                    priority_label = '高'
                elif priority >= 40:
                    priority_label = '中'
                else:
                    priority_label = '低'

                row_data = [
                    event.breakpoint_type.value,
                    event.related_patient_id,
                    f"{event.priority_score:.1f}",
                    priority_label,
                    f"{event.confidence:.0%}",
                    f"¥{event.amount:,.2f}" if event.amount else '-',
                    event.related_order_id or '-',
                    event.related_billing_id or '-',
                    event.description,
                    explanation,
                ]

                for col_idx, value in enumerate(row_data, 1):
                    cell = ws_breakpoints.cell(row=row_idx, column=col_idx, value=value)
                    cell.border = thin_border
                    cell.alignment = Alignment(wrap_text=True, vertical="top")

                # 高优先级行标记颜色
                if priority >= 60:
                    for col_idx in range(1, len(headers) + 1):
                        ws_breakpoints.cell(row=row_idx, column=col_idx).fill = PatternFill(
                            start_color="FDF2F2", end_color="FDF2F2", fill_type="solid"
                        )

                row_idx += 1

        # 设置列宽
        col_widths = [20, 12, 10, 10, 10, 15, 15, 15, 50, 50]
        for col_idx, width in enumerate(col_widths, 1):
            ws_breakpoints.column_dimensions[get_column_letter(col_idx)].width = width

        # 设置行高（用于多行文本）
        ws_breakpoints.row_dimensions[1].height = 30

        # Sheet 3: 患者时间线（仅显示有断点的患者）
        ws_timelines = wb.create_sheet("患者时间线")

        patient_headers = ["患者ID", "事件时间", "来源系统", "事件类型", "记录ID", "关键数据", "是否断点", "断点类型"]
        for col_idx, header in enumerate(patient_headers, 1):
            cell = ws_timelines.cell(row=1, column=col_idx, value=header)
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = header_alignment
            cell.border = thin_border

        row_idx = 2
        for patient_id in self.report.get_patients_with_breakpoints():
            timeline = self.report.timeline_engine.get_patient_timeline(patient_id)
            patient_breakpoints = self.report.breakpoints_by_patient.get(patient_id, [])

            # 患者分组行
            cell = ws_timelines.cell(row=row_idx, column=1, value=f"患者: {patient_id} (断点数: {len(patient_breakpoints)})")
            cell.font = Font(bold=True, size=11)
            cell.fill = PatternFill(start_color="EBF5FB", end_color="EBF5FB", fill_type="solid")
            ws_timelines.merge_cells(start_row=row_idx, start_column=1, end_row=row_idx, end_column=len(patient_headers))
            row_idx += 1

            for event in timeline:
                # 检查是否为断点事件
                bp_found = None
                for bp in patient_breakpoints:
                    if (bp.event_a and bp.event_a.record_id == event.record_id) or \
                       (bp.event_b and bp.event_b.record_id == event.record_id):
                        bp_found = bp
                        break

                is_breakpoint = bp_found is not None
                bp_type_str = bp_found.breakpoint_type.value if is_breakpoint else ''

                # 序列化 key_data
                key_data_str = ', '.join([f"{k}: {v}" for k, v in event.key_data.items() if v is not None])

                row_data = [
                    patient_id,
                    event.time.strftime('%Y-%m-%d %H:%M:%S'),
                    event.source_system,
                    event.event_type,
                    event.record_id,
                    key_data_str,
                    '是' if is_breakpoint else '否',
                    bp_type_str,
                ]

                for col_idx, value in enumerate(row_data, 1):
                    cell = ws_timelines.cell(row=row_idx, column=col_idx, value=value)
                    cell.border = thin_border
                    cell.alignment = Alignment(wrap_text=True, vertical="top")
                    if is_breakpoint:
                        cell.fill = PatternFill(start_color="FDF2F2", end_color="FDF2F2", fill_type="solid")

                row_idx += 1

        # 设置列宽
        timeline_col_widths = [15, 20, 15, 20, 15, 40, 10, 20]
        for col_idx, width in enumerate(timeline_col_widths, 1):
            ws_timelines.column_dimensions[get_column_letter(col_idx)].width = width

        # 保存文件
        wb.save(output_path)
        logger.info(f"Excel 报告已导出到: {output_path}")
        return output_path

    def save(self, output_path: Optional[str] = None) -> str:
        """
        保存HTML报告到文件

        Args:
            output_path: 输出路径，未指定时使用初始化时的路径

        Returns:
            实际保存的文件路径
        """
        path = output_path or self.output_path
        if not path:
            raise ValueError("未指定输出路径")

        import os
        os.makedirs(os.path.dirname(path) if os.path.dirname(path) else '.', exist_ok=True)

        html_content = self.render()

        with open(path, 'w', encoding='utf-8') as f:
            f.write(html_content)

        logger.info(f"报告已保存到: {path}")
        return path
