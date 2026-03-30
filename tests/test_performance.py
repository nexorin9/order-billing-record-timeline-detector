"""
性能测试模块：测试数据加载、时间线重建、断点检测的性能
性能要求：
1. 1000条记录的加载时间应 < 2秒
2. 1000条记录的时间线重建应 < 1秒
3. 1000条记录的断点检测应 < 2秒
"""

import pytest
import time
import csv
import os
import sys
import tempfile
from datetime import datetime, timedelta
from typing import List

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src.data_models import OrderRecord, BillingRecord, MedicalRecord
from src.data_loader import DataLoader
from src.timeline_engine import TimelineEngine
from src.breakpoint_detector import BreakpointDetector


def generate_test_data(num_records: int = 1000) -> tuple:
    """
    生成测试数据

    Args:
        num_records: 生成的记录数量

    Returns:
        (orders, billing, medical_records) 元组
    """
    orders = []
    billing = []
    medical_records = []

    # 计算每种记录的数量（大致均匀分布）
    records_per_type = num_records // 3

    base_time = datetime(2024, 1, 1, 8, 0, 0)

    for i in range(records_per_type):
        patient_id = f"P{i % 100:03d}"  # 100个不同患者
        order_time = base_time + timedelta(hours=i % 168)  # 分布在一周内

        # 生成医嘱记录
        order = OrderRecord(
            patient_id=patient_id,
            order_id=f"ORD{i:06d}",
            order_time=order_time,
            order_type=['检查', '治疗', '手术', '检验', '输液'][i % 5],
            item_name=['血常规', 'CT扫描', 'B超', '心电图', '尿检'][i % 5],
            item_code=f"CODE{i % 5:03d}",
            status=['已执行', '待执行', '执行中'][i % 3],
            department=['内科', '外科', '检验科', '放射科', '急诊科'][i % 5],
            doctor_id=f"D{i % 20:03d}",
        )
        orders.append(order)

        # 生成计费记录（大部分有关联医嘱）
        billing_time = order_time + timedelta(minutes=30)
        billing.append(BillingRecord(
            patient_id=patient_id,
            billing_id=f"BIL{i:06d}",
            billing_time=billing_time,
            item_name=order.item_name,
            item_code=order.item_code,
            quantity=1.0,
            unit_price=50.0 + (i % 10) * 10,
            total_price=50.0 + (i % 10) * 10,
            order_id_ref=order.order_id,  # 关联医嘱
            department=order.department,
            billing_type=['检查费', '治疗费', '手术费', '检验费', '材料费'][i % 5],
        ))

        # 生成病历记录
        record_time = order_time + timedelta(hours=2)
        medical_records.append(MedicalRecord(
            patient_id=patient_id,
            record_id=f"REC{i:06d}",
            record_time=record_time,
            record_type=['入院记录', '病程记录', '手术记录', '检查报告', '出院记录'][i % 5],
            content=f"患者于{order_time.strftime('%Y年%m月%d日')}因{'发热', '腹痛', '胸闷', '头痛', '咳嗽'}[i % 5]入院...",
            author_department=order.department,
            author_id=f"D{i % 20:03d}",
            diagnosis=['上呼吸道感染', '急性胃炎', '冠心病', '偏头痛', '支气管炎'][i % 5],
        ))

    # 添加一些无关联医嘱的计费记录（制造断点）
    for i in range(50):
        patient_id = f"P{i:03d}"
        billing_time = base_time + timedelta(hours=i * 2)
        billing.append(BillingRecord(
            patient_id=patient_id,
            billing_id=f"BIL_NO_ORD{i:04d}",
            billing_time=billing_time,
            item_name='特殊材料费',
            item_code='SPEC001',
            quantity=1.0,
            unit_price=500.0,
            total_price=500.0,
            order_id_ref=None,  # 无关联医嘱
            department='材料科',
        ))

    return orders, billing, medical_records


def generate_csv_files(num_records: int = 1000) -> tuple:
    """
    生成临时CSV文件用于测试DataLoader性能

    Returns:
        (orders_path, billing_path, records_path) 文件路径元组
    """
    orders, billing, medical_records = generate_test_data(num_records)

    # 创建临时目录
    temp_dir = tempfile.mkdtemp()

    # 写入医嘱CSV
    orders_path = os.path.join(temp_dir, 'orders.csv')
    with open(orders_path, 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(['patient_id', 'order_id', 'order_time', 'order_type',
                        'item_name', 'item_code', 'status', 'department', 'doctor_id'])
        for o in orders:
            writer.writerow([o.patient_id, o.order_id, o.order_time.strftime('%Y-%m-%d %H:%M:%S'),
                           o.order_type, o.item_name, o.item_code, o.status, o.department, o.doctor_id])

    # 写入计费CSV
    billing_path = os.path.join(temp_dir, 'billing.csv')
    with open(billing_path, 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(['patient_id', 'billing_id', 'billing_time', 'item_name',
                        'item_code', 'quantity', 'unit_price', 'total_price', 'order_id_ref', 'department'])
        for b in billing:
            writer.writerow([b.patient_id, b.billing_id, b.billing_time.strftime('%Y-%m-%d %H:%M:%S'),
                           b.item_name, b.item_code, b.quantity, b.unit_price, b.total_price,
                           b.order_id_ref or '', b.department])

    # 写入病历CSV
    records_path = os.path.join(temp_dir, 'medical_records.csv')
    with open(records_path, 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(['patient_id', 'record_id', 'record_time', 'record_type',
                        'content', 'author_department', 'author_id', 'diagnosis'])
        for r in medical_records:
            writer.writerow([r.patient_id, r.record_id, r.record_time.strftime('%Y-%m-%d %H:%M:%S'),
                           r.record_type, r.content, r.author_department, r.author_id, r.diagnosis or ''])

    return orders_path, billing_path, records_path, temp_dir


class TestPerformance:
    """性能测试类"""

    @pytest.fixture
    def test_data(self):
        """生成1000条测试数据"""
        orders, billing, medical_records = generate_test_data(1000)
        return orders, billing, medical_records

    @pytest.fixture
    def csv_files(self):
        """生成临时CSV文件"""
        orders_path, billing_path, records_path, temp_dir = generate_csv_files(1000)
        yield orders_path, billing_path, records_path
        # 清理临时文件
        import shutil
        shutil.rmtree(temp_dir, ignore_errors=True)

    def test_data_loader_performance(self, csv_files):
        """测试 DataLoader 加载1000条记录的性能（应 < 2秒）"""
        orders_path, billing_path, records_path = csv_files
        loader = DataLoader()

        start_time = time.time()
        orders = loader.load_orders(orders_path)
        billing = loader.load_billing(billing_path)
        medical_records = loader.load_medical_records(records_path)
        elapsed = time.time() - start_time

        print(f"\n[DataLoader] 加载 {len(orders) + len(billing) + len(medical_records)} 条记录耗时: {elapsed:.3f}秒")

        assert elapsed < 2.0, f"DataLoader 性能测试失败：加载耗时 {elapsed:.3f}秒，超过2秒阈值"
        assert len(orders) > 0
        assert len(billing) > 0
        assert len(medical_records) > 0

    def test_timeline_engine_performance(self, test_data):
        """测试 TimelineEngine 构建1000条记录时间线的性能（应 < 1秒）"""
        orders, billing, medical_records = test_data

        # 先构建引擎
        engine = TimelineEngine(
            orders=orders,
            billing=billing,
            medical_records=medical_records
        )

        # 测试索引构建时间
        start_time = time.time()
        engine.build_index()
        elapsed = time.time() - start_time

        print(f"\n[TimelineEngine] 构建 {len(orders) + len(billing) + len(medical_records)} 条事件时间线耗时: {elapsed:.3f}秒")

        assert elapsed < 1.0, f"TimelineEngine 性能测试失败：构建耗时 {elapsed:.3f}秒，超过1秒阈值"

        # 验证功能正确性
        patient_ids = engine.get_all_patient_ids()
        assert len(patient_ids) > 0

        # 获取任意患者时间线验证排序正确
        for pid in patient_ids[:5]:
            timeline = engine.get_patient_timeline(pid)
            for i in range(len(timeline) - 1):
                assert timeline[i].time <= timeline[i + 1].time, "时间线未正确排序"

    def test_breakpoint_detector_performance(self, test_data):
        """测试 BreakpointDetector 检测1000条记录的性能（应 < 2秒）"""
        orders, billing, medical_records = test_data

        # 构建时间线
        engine = TimelineEngine(
            orders=orders,
            billing=billing,
            medical_records=medical_records
        )
        engine.build_index()

        # 测试断点检测时间
        detector = BreakpointDetector(engine)

        start_time = time.time()
        report = detector.detect_all()
        elapsed = time.time() - start_time

        print(f"\n[BreakpointDetector] 检测 {len(orders) + len(billing) + len(medical_records)} 条记录耗时: {elapsed:.3f}秒")
        print(f"  检测到 {report.total_breakpoints} 个断点")

        assert elapsed < 2.0, f"BreakpointDetector 性能测试失败：检测耗时 {elapsed:.3f}秒，超过2秒阈值"

        # 验证功能正确性
        assert report.total_patients > 0
        assert isinstance(report.breakpoints_by_type, dict)

    def test_end_to_end_performance(self, csv_files):
        """端到端性能测试：加载 -> 时间线 -> 检测（应 < 5秒）"""
        orders_path, billing_path, records_path = csv_files

        start_total = time.time()

        # 1. 数据加载
        start_time = time.time()
        loader = DataLoader()
        orders = loader.load_orders(orders_path)
        billing = loader.load_billing(billing_path)
        medical_records = loader.load_medical_records(records_path)
        load_time = time.time() - start_time

        # 2. 时间线构建
        start_time = time.time()
        engine = TimelineEngine(
            orders=orders,
            billing=billing,
            medical_records=medical_records
        )
        engine.build_index()
        timeline_time = time.time() - start_time

        # 3. 断点检测
        start_time = time.time()
        detector = BreakpointDetector(engine)
        report = detector.detect_all()
        detect_time = time.time() - start_time

        total_time = time.time() - start_total

        print(f"\n[端到端] 总耗时: {total_time:.3f}秒")
        print(f"  - 数据加载: {load_time:.3f}秒")
        print(f"  - 时间线构建: {timeline_time:.3f}秒")
        print(f"  - 断点检测: {detect_time:.3f}秒")
        print(f"  - 检测到 {report.total_breakpoints} 个断点")

        assert total_time < 5.0, f"端到端性能测试失败：总耗时 {total_time:.3f}秒，超过5秒阈值"

    def test_large_scale_performance(self):
        """大规模性能测试：3000条记录"""
        orders, billing, medical_records = generate_test_data(3000)

        print(f"\n[大规模测试] 生成 {len(orders) + len(billing) + len(medical_records)} 条测试数据")

        # 时间线构建
        engine = TimelineEngine(
            orders=orders,
            billing=billing,
            medical_records=medical_records
        )

        start_time = time.time()
        engine.build_index()
        timeline_time = time.time() - start_time
        print(f"  - 时间线构建: {timeline_time:.3f}秒")

        # 断点检测
        detector = BreakpointDetector(engine)

        start_time = time.time()
        report = detector.detect_all()
        detect_time = time.time() - start_time
        print(f"  - 断点检测: {detect_time:.3f}秒")

        # 3000条记录的总时间应该合理（给予更宽松的阈值）
        total_time = timeline_time + detect_time
        assert total_time < 10.0, f"大规模性能测试失败：总耗时 {total_time:.3f}秒，超过10秒阈值"
        print(f"  - 总耗时: {total_time:.3f}秒 ✓")


if __name__ == '__main__':
    pytest.main([__file__, '-v', '-s'])
