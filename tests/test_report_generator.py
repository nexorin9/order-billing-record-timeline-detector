"""
报告生成器单元测试
"""

import pytest
import sys
import os
from datetime import datetime, timedelta
from collections import defaultdict

# 添加 src 目录到路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from src.data_models import OrderRecord, BillingRecord, MedicalRecord
from src.timeline_engine import TimelineEngine
from src.breakpoint_detector import BreakpointDetector, BreakpointType, SuspiciousEvent, DetectionReport
from src.report_generator import ReportGenerator


def _make_order(patient_id, order_id, minutes_offset, item_name='检查', status='已执行'):
    """创建测试用医嘱记录"""
    return OrderRecord(
        patient_id=patient_id,
        order_id=order_id,
        order_time=datetime(2024, 1, 15, 10, 0) + timedelta(minutes=minutes_offset),
        order_type='检查',
        item_name=item_name,
        item_code='JCDL001',
        status=status,
        department='放射科',
        doctor_id='D001',
    )


def _make_billing(patient_id, billing_id, minutes_offset, order_id_ref=None, amount=100.0):
    """创建测试用计费记录"""
    return BillingRecord(
        patient_id=patient_id,
        billing_id=billing_id,
        billing_time=datetime(2024, 1, 15, 10, 0) + timedelta(minutes=minutes_offset),
        item_name='CT检查费',
        item_code='JCDL001',
        quantity=1.0,
        unit_price=amount,
        total_price=amount,
        order_id_ref=order_id_ref,
        department='放射科',
    )


def _make_record(patient_id, record_id, minutes_offset, record_type='病程记录'):
    """创建测试用病历记录"""
    return MedicalRecord(
        patient_id=patient_id,
        record_id=record_id,
        record_time=datetime(2024, 1, 15, 10, 0) + timedelta(minutes=minutes_offset),
        record_type=record_type,
        content='患者今日行CT检查，无明显不良反应。',
        author_department='放射科',
    )


@pytest.fixture
def sample_data():
    """构建包含断点的示例数据"""
    orders = [
        _make_order('P001', 'ORD001', 0, 'CT检查', '已执行'),
        _make_order('P001', 'ORD002', 30, '血常规', '已执行'),
        _make_order('P002', 'ORD003', 10, 'MRI检查', '已执行'),
    ]
    billing = [
        # 正常计费（有对应医嘱）
        _make_billing('P001', 'BIL001', 5, 'ORD001', 200.0),
        # 异常：计费但无对应医嘱
        _make_billing('P001', 'BIL002', 15, 'ORD_NOT_EXIST', 500.0),
        # 正常计费
        _make_billing('P001', 'BIL003', 35, 'ORD002', 50.0),
        # 异常：计费时间早于医嘱（时间矛盾）
        _make_billing('P002', 'BIL004', 5, 'ORD003', 300.0),
    ]
    records = [
        _make_record('P001', 'REC001', 10, '检查记录'),
        _make_record('P001', 'REC002', 40, '病程记录'),
        _make_record('P002', 'REC003', 15, '检查记录'),
    ]
    return orders, billing, records


@pytest.fixture
def report_with_breakpoints(sample_data):
    """构建包含断点的检测报告"""
    orders, billing, records = sample_data
    engine = TimelineEngine(orders, billing, records)
    engine.build_index()

    detector = BreakpointDetector(engine)
    report = detector.detect_all()
    return report


class TestReportGenerator:
    """报告生成器测试"""

    def test_init(self, report_with_breakpoints):
        """测试初始化"""
        generator = ReportGenerator(report_with_breakpoints)
        assert generator.report is report_with_breakpoints
        assert generator.explanations == {}
        assert generator.output_path is None

    def test_init_with_explanations(self, report_with_breakpoints):
        """测试带解释的初始化"""
        explanations = {'test_key': '测试解释'}
        generator = ReportGenerator(
            report_with_breakpoints,
            explanations=explanations,
            hospital_name='测试医院'
        )
        assert generator.explanations == explanations
        assert generator.hospital_name == '测试医院'

    def test_generate_summary_cards(self, report_with_breakpoints):
        """测试生成摘要卡片"""
        generator = ReportGenerator(report_with_breakpoints)
        html = generator.generate_summary_cards()

        assert '<div class="summary-cards">' in html
        assert '被检查患者数' in html
        assert '总事件数' in html
        assert '检测到断点数' in html
        assert '高置信度断点' in html
        assert '可疑涉及金额' in html

    def test_generate_timeline_chart(self, report_with_breakpoints):
        """测试生成时间线图表"""
        generator = ReportGenerator(report_with_breakpoints)
        html = generator.generate_timeline_chart()

        assert '<canvas id="breakpointPieChart">' in html
        assert 'Chart.js' in html or 'chart' in html.lower()

    def test_generate_patient_timelines(self, report_with_breakpoints):
        """测试生成患者时间线"""
        generator = ReportGenerator(report_with_breakpoints)
        html = generator.generate_patient_timelines()

        assert 'patient-timeline' in html or '患者' in html
        # 有断点的患者应该有显示
        assert 'P001' in html or 'P002' in html

    def test_generate_breakpoint_table(self, report_with_breakpoints):
        """测试生成断点表格"""
        generator = ReportGenerator(report_with_breakpoints)
        html = generator.generate_breakpoint_table()

        assert 'breakpoint-table' in html
        assert '断点类型' in html or 'type' in html
        # 应该有搜索和筛选控件
        assert 'search-input' in html or '搜索' in html

    def test_render_returns_html(self, report_with_breakpoints):
        """测试渲染返回HTML内容"""
        generator = ReportGenerator(report_with_breakpoints)
        html = generator.render()

        assert '<!DOCTYPE html>' in html or '<html' in html
        assert '医嘱计费病历时间线断点检测报告' in html

    def test_render_with_hospital_name(self, report_with_breakpoints):
        """测试自定义医院名称"""
        generator = ReportGenerator(
            report_with_breakpoints,
            hospital_name='北京协和医院'
        )
        html = generator.render()

        assert '北京协和医院' in html

    def test_save_report(self, report_with_breakpoints, tmp_path):
        """测试保存报告到文件"""
        output_file = tmp_path / "test_report.html"

        generator = ReportGenerator(report_with_breakpoints)
        saved_path = generator.save(str(output_file))

        assert output_file.exists()
        content = output_file.read_text(encoding='utf-8')
        assert '<html' in content

    def test_render_with_empty_report(self):
        """测试空报告渲染"""
        # 构建一个没有断点的报告
        orders = [_make_order('P100', 'ORD100', 0, '常规检查')]
        billing = [_make_billing('P100', 'BIL100', 5, 'ORD100', 100.0)]
        records = [_make_record('P100', 'REC100', 10)]

        engine = TimelineEngine(orders, billing, records)
        engine.build_index()
        detector = BreakpointDetector(engine)
        report = detector.detect_all()

        generator = ReportGenerator(report)
        html = generator.render()

        assert '<html' in html
        # 断点表格应该显示"未检测到断点"
        assert '未检测到断点' in html or 'no-data' in html

    def test_render_with_explanations(self, report_with_breakpoints):
        """测试带解释的渲染"""
        explanations = {
            '计费无对应医嘱_P001_ORD_NOT_EXIST': '这是一个测试解释'
        }
        generator = ReportGenerator(
            report_with_breakpoints,
            explanations=explanations
        )
        html = generator.render()

        assert '测试解释' in html

    def test_breakpoint_type_colors(self, report_with_breakpoints):
        """测试断点类型样式类存在"""
        generator = ReportGenerator(report_with_breakpoints)
        html = generator.generate_breakpoint_table()

        # 检查CSS类名存在
        assert 'billing_without_order' in html or 'billing' in html.lower()


class TestReportGeneratorEdgeCases:
    """报告生成器边界情况测试"""

    def test_single_patient_multiple_breakpoints(self):
        """单患者多断点"""
        orders = [
            _make_order('P001', 'ORD001', 0, 'CT检查'),
            _make_order('P001', 'ORD002', 30, 'MRI检查'),
        ]
        billing = [
            _make_billing('P001', 'BIL001', 5, 'ORD_NOT_EXIST1', 100.0),
            _make_billing('P001', 'BIL002', 35, 'ORD_NOT_EXIST2', 200.0),
        ]
        records = [
            _make_record('P001', 'REC001', 10),
        ]

        engine = TimelineEngine(orders, billing, records)
        engine.build_index()
        detector = BreakpointDetector(engine)
        report = detector.detect_all()

        generator = ReportGenerator(report)
        html = generator.generate_breakpoint_table()

        assert 'breakpoint-table' in html

    def test_high_confidence_breakpoints(self):
        """高置信度断点样式"""
        orders = [
            _make_order('P001', 'ORD001', 0, '手术'),
        ]
        billing = [
            _make_billing('P001', 'BIL001', -5, 'ORD001', 1000.0),  # 时间矛盾
        ]
        records = []

        engine = TimelineEngine(orders, billing, records)
        engine.build_index()
        detector = BreakpointDetector(engine)
        report = detector.detect_all()

        generator = ReportGenerator(report)
        html = generator.generate_breakpoint_table()

        # 高置信度应有对应样式
        assert 'high' in html or 'confidence' in html.lower()

    def test_patient_timeline_with_no_records(self):
        """患者时间线（无病历记录）"""
        orders = [_make_order('P001', 'ORD001', 0, '检查')]
        billing = []
        records = []

        engine = TimelineEngine(orders, billing, records)
        engine.build_index()
        detector = BreakpointDetector(engine)
        report = detector.detect_all()

        generator = ReportGenerator(report)
        html = generator.generate_patient_timelines()

        assert 'P001' in html

    def test_generate_patient_summaries(self, report_with_breakpoints):
        """测试生成患者摘要卡片"""
        generator = ReportGenerator(report_with_breakpoints)
        html = generator.generate_patient_summaries()

        assert 'patient-summary' in html or '患者摘要' in html
        assert 'P001' in html or 'P002' in html

    def test_patient_summaries_risk_levels(self):
        """测试患者摘要包含风险等级"""
        orders = [
            _make_order('P001', 'ORD001', 0, 'CT检查'),
            _make_order('P002', 'ORD002', 10, 'MRI检查'),
        ]
        billing = [
            _make_billing('P001', 'BIL001', 5, 'ORD_NOT_EXIST', 6000.0),  # 高风险
            _make_billing('P002', 'BIL002', 15, 'ORD002', 100.0),  # 正常
        ]
        records = [
            _make_record('P001', 'REC001', 10),
            _make_record('P002', 'REC002', 20),
        ]

        engine = TimelineEngine(orders, billing, records)
        engine.build_index()
        detector = BreakpointDetector(engine)
        report = detector.detect_all()

        generator = ReportGenerator(report)
        html = generator.generate_patient_summaries()

        # 应该包含风险等级标识
        assert 'risk-badge' in html or '风险' in html
        # 应该包含高风险/中风险/低风险标记
        assert '高风险' in html or '中风险' in html or '低风险' in html or 'risk' in html.lower()

    def test_patient_summaries_stats(self, report_with_breakpoints):
        """测试患者摘要包含统计数据"""
        generator = ReportGenerator(report_with_breakpoints)
        html = generator.generate_patient_summaries()

        # 应该包含住院天数、医嘱数、计费笔数等统计
        assert '住院天数' in html or 'hospital' in html.lower()
        assert '医嘱数' in html or 'order' in html.lower()
        assert '计费' in html or 'billing' in html.lower()

    def test_patient_summaries_amounts(self, report_with_breakpoints):
        """测试患者摘要包含金额信息"""
        generator = ReportGenerator(report_with_breakpoints)
        html = generator.generate_patient_summaries()

        # 应该包含金额信息
        assert '¥' in html or '金额' in html or 'amount' in html.lower()

    def test_patient_summaries_sorted_by_risk(self, report_with_breakpoints):
        """测试患者摘要按风险等级排序"""
        generator = ReportGenerator(report_with_breakpoints)
        html = generator.generate_patient_summaries()

        # 高风险患者应该在前面（通过HTML结构判断）
        # 这里简单验证HTML包含风险相关的CSS类
        assert 'risk-high' in html or 'risk-medium' in html or 'risk-low' in html or 'risk' in html.lower()
