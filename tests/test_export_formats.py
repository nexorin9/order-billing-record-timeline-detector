"""
测试报告导出功能：JSON 和 Excel 格式
"""

import json
import os
import sys
import tempfile
from datetime import datetime, timedelta

import pytest

# 确保可以导入 src 模块
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src.data_models import OrderRecord, BillingRecord, MedicalRecord
from src.timeline_engine import TimelineEngine
from src.breakpoint_detector import BreakpointDetector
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
def sample_report():
    """创建示例报告用于测试"""
    # 创建测试数据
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

    # 构建时间线和检测
    timeline_engine = TimelineEngine(orders=orders, billing=billing, medical_records=records)
    timeline_engine.build_index()

    detector = BreakpointDetector(timeline_engine)
    report = detector.detect_all()

    return report


@pytest.fixture
def report_generator(sample_report):
    """创建报告生成器"""
    return ReportGenerator(
        report=sample_report,
        explanations={},
        hospital_name="测试医院",
        output_path="output/test_report.html"
    )


class TestExportJSON:
    """测试 JSON 导出功能"""

    def test_export_json_creates_file(self, report_generator):
        """测试 JSON 文件是否正确创建"""
        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = os.path.join(tmpdir, "test_report.json")

            result_path = report_generator.export_json(output_path)

            assert os.path.exists(result_path)
            assert result_path.endswith('.json')

    def test_export_json_structure(self, report_generator):
        """测试 JSON 数据结构完整性"""
        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = os.path.join(tmpdir, "test_report.json")

            report_generator.export_json(output_path)

            with open(output_path, 'r', encoding='utf-8') as f:
                data = json.load(f)

            # 检查顶层结构
            assert 'metadata' in data
            assert 'summary' in data
            assert 'breakpoints' in data
            assert 'patients_with_breakpoints' in data

            # 检查 metadata
            assert 'hospital_name' in data['metadata']
            assert 'generated_time' in data['metadata']
            assert data['metadata']['hospital_name'] == '测试医院'

            # 检查 summary
            assert 'total_patients' in data['summary']
            assert 'total_breakpoints' in data['summary']
            assert 'breakpoint_counts_by_type' in data['summary']

            # 检查 breakpoints 是列表
            assert isinstance(data['breakpoints'], list)

    def test_export_json_breakpoint_details(self, report_generator):
        """测试断点详情字段完整性"""
        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = os.path.join(tmpdir, "test_report.json")

            report_generator.export_json(output_path)

            with open(output_path, 'r', encoding='utf-8') as f:
                data = json.load(f)

            if len(data['breakpoints']) > 0:
                bp = data['breakpoints'][0]
                # 检查必要字段
                assert 'breakpoint_type' in bp
                assert 'patient_id' in bp
                assert 'priority_score' in bp
                assert 'confidence' in bp
                assert 'description' in bp

    def test_export_json_default_path(self, report_generator):
        """测试默认路径推断（.html -> .json）"""
        with tempfile.TemporaryDirectory() as tmpdir:
            # 使用包含 .html 的路径
            output_path = os.path.join(tmpdir, "test_report.html")
            report_generator.output_path = output_path

            result_path = report_generator.export_json()

            assert result_path.endswith('.json')
            assert os.path.exists(result_path)


class TestExportExcel:
    """测试 Excel 导出功能"""

    def test_export_excel_creates_file(self, report_generator):
        """测试 Excel 文件是否正确创建"""
        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = os.path.join(tmpdir, "test_report.xlsx")

            result_path = report_generator.export_excel(output_path)

            assert os.path.exists(result_path)
            assert result_path.endswith('.xlsx')

    def test_export_excel_has_sheets(self, report_generator):
        """测试 Excel 是否包含必要的 Sheet"""
        try:
            import openpyxl
        except ImportError:
            pytest.skip("openpyxl 未安装")

        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = os.path.join(tmpdir, "test_report.xlsx")

            report_generator.export_excel(output_path)

            wb = openpyxl.load_workbook(output_path)
            sheet_names = wb.sheetnames

            # 检查必要的 sheet
            assert '统计摘要' in sheet_names
            assert '断点详情' in sheet_names
            assert '患者时间线' in sheet_names

    def test_export_excel_summary_sheet(self, report_generator):
        """测试统计摘要 Sheet 内容"""
        try:
            import openpyxl
        except ImportError:
            pytest.skip("openpyxl 未安装")

        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = os.path.join(tmpdir, "test_report.xlsx")

            report_generator.export_excel(output_path)

            wb = openpyxl.load_workbook(output_path)
            ws = wb['统计摘要']

            # 检查标题
            assert ws.cell(row=1, column=1).value == "医嘱计费病历时间线断点检测报告"

    def test_export_excel_default_path(self, report_generator):
        """测试默认路径推断（.html -> .xlsx）"""
        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = os.path.join(tmpdir, "test_report.html")
            report_generator.output_path = output_path

            result_path = report_generator.export_excel()

            assert result_path.endswith('.xlsx')
            assert os.path.exists(result_path)


class TestExportAll:
    """测试全部格式导出"""

    def test_export_all_formats(self, sample_report):
        """测试同时导出所有格式"""
        report_generator = ReportGenerator(
            report=sample_report,
            explanations={},
            hospital_name="测试医院",
            output_path="output/test_report.html"
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            html_path = os.path.join(tmpdir, "report.html")
            report_generator.output_path = html_path

            # 导出所有格式
            json_path = report_generator.export_json()
            xlsx_path = report_generator.export_excel()
            html_path_saved = report_generator.save()

            # 验证所有文件都存在
            assert os.path.exists(json_path)
            assert os.path.exists(xlsx_path)
            assert os.path.exists(html_path_saved)

            # 验证文件不为空
            assert os.path.getsize(json_path) > 0
            assert os.path.getsize(xlsx_path) > 0
            assert os.path.getsize(html_path_saved) > 0


class TestExportEdgeCases:
    """测试导出边界情况"""

    def test_export_with_empty_explanations(self, sample_report):
        """测试空解释字典情况"""
        report_generator = ReportGenerator(
            report=sample_report,
            explanations={},  # 空解释
            hospital_name="测试医院",
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            json_path = os.path.join(tmpdir, "test.json")
            xlsx_path = os.path.join(tmpdir, "test.xlsx")

            # 不应抛出异常
            report_generator.export_json(json_path)
            report_generator.export_excel(xlsx_path)

            assert os.path.exists(json_path)
            assert os.path.exists(xlsx_path)

    def test_export_json_with_special_characters(self, sample_report):
        """测试包含特殊字符的内容"""
        report_generator = ReportGenerator(
            report=sample_report,
            explanations={
                "测试_key": "这是测试说明，包含特殊字符：<>\"'& 和 emoji 🎉"
            },
            hospital_name="测试医院",
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            json_path = os.path.join(tmpdir, "test.json")

            # 不应抛出异常
            report_generator.export_json(json_path)

            with open(json_path, 'r', encoding='utf-8') as f:
                data = json.load(f)

            # 验证数据正确加载
            assert 'metadata' in data
