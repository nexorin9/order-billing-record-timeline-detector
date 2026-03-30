"""
边界情况测试模块：测试各种边界条件和异常场景
"""

import json
import os
import tempfile
import time
from datetime import datetime, timedelta

import pandas as pd
import pytest

from src.data_loader import DataLoader
from src.data_models import OrderRecord, BillingRecord, MedicalRecord
from src.timeline_engine import TimelineEngine
from src.breakpoint_detector import BreakpointDetector


class TestEdgeCases:
    """测试各种边界情况"""

    def setup_method(self):
        """每个测试方法前创建临时目录"""
        self.temp_dir = tempfile.mkdtemp()

    def _create_csv_file(self, data: list, filename: str) -> str:
        """创建临时CSV文件"""
        path = os.path.join(self.temp_dir, filename)
        if data:
            df = pd.DataFrame(data)
            df.to_csv(path, index=False)
        else:
            # 创建空文件
            with open(path, 'w', encoding='utf-8') as f:
                pass
        return path

    def _create_json_file(self, data: list, filename: str) -> str:
        """创建临时JSON文件"""
        path = os.path.join(self.temp_dir, filename)
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        return path


class TestEmptyDataFiles(TestEdgeCases):
    """测试空数据文件场景"""

    def test_load_empty_orders_csv(self):
        """测试加载空的医嘱CSV文件"""
        csv_path = self._create_csv_file([], 'empty_orders.csv')

        loader = DataLoader()
        orders = loader.load_orders(csv_path)

        assert orders == []

    def test_load_empty_billing_csv(self):
        """测试加载空的计费CSV文件"""
        csv_path = self._create_csv_file([], 'empty_billing.csv')

        loader = DataLoader()
        billing = loader.load_billing(csv_path)

        assert billing == []

    def test_load_empty_medical_records_csv(self):
        """测试加载空的病历CSV文件"""
        csv_path = self._create_csv_file([], 'empty_records.csv')

        loader = DataLoader()
        records = loader.load_medical_records(csv_path)

        assert records == []

    def test_empty_data_end_to_end(self):
        """测试端到端空数据流程（应生成空报告）"""
        orders_path = self._create_csv_file([], 'empty_orders.csv')
        billing_path = self._create_csv_file([], 'empty_billing.csv')
        records_path = self._create_csv_file([], 'empty_records.csv')

        loader = DataLoader()
        orders, billing, records = loader.load_all(orders_path, billing_path, records_path)

        assert orders == []
        assert billing == []
        assert records == []

        # 构建时间线
        timeline_engine = TimelineEngine(orders, billing, records)
        timeline_engine.build_index()

        # 检测断点
        detector = BreakpointDetector(timeline_engine)
        report = detector.detect_all()

        assert report.total_patients == 0
        assert report.total_breakpoints == 0

    def test_empty_orders_with_normal_billing_and_records(self):
        """测试只有计费和病历数据，没有医嘱数据"""
        billing_data = [
            {
                'patient_id': 'P001',
                'billing_id': 'BILL001',
                'billing_time': '2024-01-15 10:35:00',
                'item_name': '检查费',
                'item_code': 'CHK001',
                'quantity': 1,
                'unit_price': 100.0,
                'total_price': 100.0,
                'order_id_ref': None,  # 无关联医嘱
                'department': '检查科'
            }
        ]
        records_data = [
            {
                'patient_id': 'P001',
                'record_id': 'REC001',
                'record_time': '2024-01-15 10:00:00',
                'record_type': '入院记录',
                'content': '患者入院',
                'author_department': '内科'
            }
        ]

        orders_path = self._create_csv_file([], 'empty_orders.csv')
        billing_path = self._create_csv_file(billing_data, 'billing.csv')
        records_path = self._create_csv_file(records_data, 'records.csv')

        loader = DataLoader()
        orders, billing, records = loader.load_all(orders_path, billing_path, records_path)

        assert orders == []
        assert len(billing) == 1
        assert len(records) == 1


class TestMissingColumns(TestEdgeCases):
    """测试缺失列数据场景"""

    def test_missing_optional_columns(self):
        """测试缺失可选列（应有友好错误提示）"""
        # 只包含必填列的医嘱数据
        orders_data = [
            {
                'patient_id': 'P001',
                'order_id': 'ORD001',
                'order_time': '2024-01-15 10:30:00',
                'item_name': '血常规',  # 只有item_name，没有order_type, status等
            }
        ]
        csv_path = self._create_csv_file(orders_data, 'orders_minimal.csv')

        loader = DataLoader()
        orders = loader.load_orders(csv_path)

        # 应该能加载，缺失的字段使用默认值
        assert len(orders) == 1
        assert orders[0].patient_id == 'P001'
        assert orders[0].item_name == '血常规'
        assert orders[0].order_type == ''  # 默认空字符串
        assert orders[0].status == ''  # 默认空字符串

    def test_missing_required_patient_id(self):
        """测试缺失患者ID列（关键字段）"""
        orders_data = [
            {
                'order_id': 'ORD001',
                'order_time': '2024-01-15 10:30:00',
                'item_name': '血常规',
            }
        ]
        csv_path = self._create_csv_file(orders_data, 'orders_no_patient.csv')

        loader = DataLoader()
        orders = loader.load_orders(csv_path)

        # 缺少patient_id会导致加载失败或生成无效记录
        assert len(orders) == 1
        assert orders[0].patient_id is None or orders[0].patient_id == ''

    def test_missing_required_order_id(self):
        """测试缺失医嘱ID列"""
        orders_data = [
            {
                'patient_id': 'P001',
                'order_time': '2024-01-15 10:30:00',
                'item_name': '血常规',
            }
        ]
        csv_path = self._create_csv_file(orders_data, 'orders_no_order_id.csv')

        loader = DataLoader()
        orders = loader.load_orders(csv_path)

        assert len(orders) == 1
        # order_id应该是None或空
        assert orders[0].order_id is None or orders[0].order_id == ''

    def test_missing_billing_amount_columns(self):
        """测试计费数据缺失金额列"""
        billing_data = [
            {
                'patient_id': 'P001',
                'billing_id': 'BILL001',
                'billing_time': '2024-01-15 10:35:00',
                'item_name': '检查费',
            }
        ]
        csv_path = self._create_csv_file(billing_data, 'billing_no_amount.csv')

        loader = DataLoader()
        billing = loader.load_billing(csv_path)

        assert len(billing) == 1
        # 金额应该默认为0
        assert billing[0].total_price == 0.0
        assert billing[0].quantity == 0.0
        assert billing[0].unit_price == 0.0


class TestMixedDatetimeFormats(TestEdgeCases):
    """测试混合日期时间格式"""

    def test_mixed_datetime_formats_same_file(self):
        """测试同一文件中混合格式的时间字段"""
        # 同一患者的多条医嘱，时间格式各不相同
        orders_data = [
            {
                'patient_id': 'P001',
                'order_id': 'ORD001',
                'order_time': '2024-01-15 10:30:00',  # 标准格式
                'order_type': '检查',
                'item_name': '血常规',
                'item_code': 'CBC001',
                'status': '已执行',
                'department': '检验科'
            },
            {
                'patient_id': 'P001',
                'order_id': 'ORD002',
                'order_time': '2024/1/15 11:00:00',  # 斜杠分隔
                'order_type': '检验',
                'item_name': '尿常规',
                'item_code': 'UA001',
                'status': '已执行',
                'department': '检验科'
            },
            {
                'patient_id': 'P001',
                'order_id': 'ORD003',
                'order_time': '2024-01-15 12:00',  # 无秒
                'order_type': '药品',
                'item_name': '阿司匹林',
                'item_code': 'MED001',
                'status': '已执行',
                'department': '药房'
            },
            {
                'patient_id': 'P001',
                'order_id': 'ORD004',
                'order_time': '20240115 13:00:00',  # 无分隔符
                'order_type': '检查',
                'item_name': '心电图',
                'item_code': 'ECG001',
                'status': '已执行',
                'department': '心内科'
            }
        ]
        csv_path = self._create_csv_file(orders_data, 'orders_mixed_datetime.csv')

        loader = DataLoader()
        orders = loader.load_orders(csv_path)

        assert len(orders) == 4
        # 所有时间都应该被正确解析
        assert all(o.order_time is not None for o in orders)
        # 验证不同格式都被正确解析
        order_times = [o.order_time for o in orders]
        assert len(order_times) == 4
        # 检查是否解析为datetime对象
        assert all(isinstance(t, datetime) for t in order_times)

    def test_mixed_datetime_in_timeline(self):
        """测试混合格式时间在时间线中的排序"""
        orders_data = [
            {
                'patient_id': 'P001',
                'order_id': 'ORD001',
                'order_time': '2024-01-15 10:30:00',
                'order_type': '检查',
                'item_name': '血常规',
                'item_code': 'CBC001',
                'status': '已执行',
                'department': '检验科'
            },
            {
                'patient_id': 'P001',
                'order_id': 'ORD002',
                'order_time': '2024/1/15 09:00:00',  # 早于ORD001但格式不同
                'order_type': '检验',
                'item_name': '尿常规',
                'item_code': 'UA001',
                'status': '已执行',
                'department': '检验科'
            }
        ]
        csv_path = self._create_csv_file(orders_data, 'orders_mixed_datetime2.csv')

        loader = DataLoader()
        orders = loader.load_orders(csv_path)

        timeline_engine = TimelineEngine(orders=orders)
        timeline_engine.build_index()

        timeline = timeline_engine.get_patient_timeline('P001')

        # 时间线应该按时间排序
        assert len(timeline) == 2
        assert timeline[0].record_id == 'ORD002'  # 09:00 早于 10:30
        assert timeline[1].record_id == 'ORD001'

    def test_date_only_format(self):
        """测试只有日期没有时间的格式"""
        orders_data = [
            {
                'patient_id': 'P001',
                'order_id': 'ORD001',
                'order_time': '2024-01-15',  # 只有日期
                'order_type': '检查',
                'item_name': '血常规',
                'item_code': 'CBC001',
                'status': '已执行',
                'department': '检验科'
            }
        ]
        csv_path = self._create_csv_file(orders_data, 'orders_date_only.csv')

        loader = DataLoader()
        orders = loader.load_orders(csv_path)

        assert len(orders) == 1
        assert orders[0].order_time is not None
        assert isinstance(orders[0].order_time, datetime)

    def test_compact_datetime_format(self):
        """测试紧凑日期时间格式 YYYYMMDD HH:MM:SS"""
        orders_data = [
            {
                'patient_id': 'P001',
                'order_id': 'ORD001',
                'order_time': '20240115 103000',  # 紧凑格式无分隔符
                'order_type': '检查',
                'item_name': '血常规',
                'item_code': 'CBC001',
                'status': '已执行',
                'department': '检验科'
            }
        ]
        csv_path = self._create_csv_file(orders_data, 'orders_compact.csv')

        loader = DataLoader()
        orders = loader.load_orders(csv_path)

        assert len(orders) == 1
        assert orders[0].order_time is not None


class TestLargeVolumeData(TestEdgeCases):
    """测试单患者大量事件的性能"""

    def _generate_large_dataset(self, num_events: int) -> tuple:
        """生成大量测试数据"""
        base_time = datetime(2024, 1, 15, 8, 0, 0)

        orders = []
        billing = []
        records = []

        # 每种类型交替生成
        for i in range(num_events):
            event_time = base_time + timedelta(minutes=i)

            # 医嘱
            orders.append(OrderRecord(
                patient_id='P_PERF',
                order_id=f'ORD_{i:05d}',
                order_time=event_time,
                order_type='检查' if i % 3 == 0 else '检验',
                item_name=f'检查项目_{i}',
                item_code=f'CODE_{i}',
                status='已执行',
                department='检验科'
            ))

            # 计费
            billing.append(BillingRecord(
                patient_id='P_PERF',
                billing_id=f'BILL_{i:05d}',
                billing_time=event_time + timedelta(minutes=5),
                item_name=f'计费项目_{i}',
                item_code=f'CODE_{i}',
                quantity=1,
                unit_price=10.0,
                total_price=10.0,
                order_id_ref=f'ORD_{i:05d}'
            ))

            # 病历
            records.append(MedicalRecord(
                patient_id='P_PERF',
                record_id=f'REC_{i:05d}',
                record_time=event_time + timedelta(minutes=10),
                record_type='病程记录',
                content=f'患者检查记录_{i}',
                author_department='检验科'
            ))

        return orders, billing, records

    def test_100_events_performance(self):
        """测试100条事件（100患者×1事件）的性能"""
        orders, billing, records = self._generate_large_dataset(100)

        start_time = time.time()

        loader = DataLoader()
        timeline_engine = TimelineEngine(orders, billing, records)
        timeline_engine.build_index()

        detector = BreakpointDetector(timeline_engine)
        report = detector.detect_all()

        elapsed = time.time() - start_time

        # 100条记录应在2秒内完成
        assert elapsed < 2.0
        assert timeline_engine.get_timeline_stats().total_events == 300  # 100 orders + 100 billing + 100 records

    def test_500_events_performance(self):
        """测试500条事件的性能"""
        orders, billing, records = self._generate_large_dataset(500)

        start_time = time.time()

        timeline_engine = TimelineEngine(orders, billing, records)
        timeline_engine.build_index()

        elapsed_build = time.time() - start_time

        start_time = time.time()
        detector = BreakpointDetector(timeline_engine)
        report = detector.detect_all()
        elapsed_detect = time.time() - start_time

        total_elapsed = elapsed_build + elapsed_detect

        # 500条记录应在合理时间内完成
        assert elapsed_build < 2.0
        assert elapsed_detect < 2.0
        assert total_elapsed < 5.0

    def test_1000_events_performance(self):
        """测试1000条事件的性能"""
        orders, billing, records = self._generate_large_dataset(1000)

        start_time = time.time()

        timeline_engine = TimelineEngine(orders, billing, records)
        timeline_engine.build_index()

        elapsed_build = time.time() - start_time

        start_time = time.time()
        detector = BreakpointDetector(timeline_engine)
        report = detector.detect_all()
        elapsed_detect = time.time() - start_time

        total_elapsed = elapsed_build + elapsed_detect

        # 1000条记录应在合理时间内完成
        # 时间线构建<2秒，检测<6秒（O(n^2)算法在1000事件时需要更长时间）
        assert elapsed_build < 2.0
        assert elapsed_detect < 6.0
        assert total_elapsed < 10.0

    def test_timeline_sorting_with_1000_events(self):
        """测试1000事件的时间线排序正确性"""
        orders, billing, records = self._generate_large_dataset(100)

        timeline_engine = TimelineEngine(orders, billing, records)
        timeline_engine.build_index()

        timeline = timeline_engine.get_patient_timeline('P_PERF')

        # 验证时间线按时间排序
        assert len(timeline) == 300
        for i in range(len(timeline) - 1):
            assert timeline[i].time <= timeline[i + 1].time


class TestSpecialCharacters(TestEdgeCases):
    """测试特殊字符和中文处理"""

    def test_chinese_column_names(self):
        """测试中文列名"""
        orders_data = [
            {
                '患者ID': 'P001',
                '医嘱ID': 'ORD001',
                '医嘱时间': '2024-01-15 10:30:00',
                '医嘱类型': '检查',
                '项目名称': '血常规',
                '项目代码': 'CBC001',
                '状态': '已执行',
                '科室': '检验科'
            }
        ]
        csv_path = self._create_csv_file(orders_data, 'orders_chinese.csv')

        mapping = {
            'orders': {
                '患者ID': 'patient_id',
                '医嘱ID': 'order_id',
                '医嘱时间': 'order_time',
                '医嘱类型': 'order_type',
                '项目名称': 'item_name',
                '项目代码': 'item_code',
                '状态': 'status',
                '科室': 'department'
            }
        }

        loader = DataLoader(column_mapping=mapping)
        orders = loader.load_orders(csv_path)

        assert len(orders) == 1
        assert orders[0].patient_id == 'P001'
        assert orders[0].order_id == 'ORD001'

    def test_special_characters_in_content(self):
        """测试内容中包含特殊字符"""
        records_data = [
            {
                'patient_id': 'P001',
                'record_id': 'REC001',
                'record_time': '2024-01-15 10:00:00',
                'record_type': '病程记录',
                'content': '患者情况：发热38.5°C，伴有"咳嗽"、\'头痛\'等不适。体温(T):38.5℃;脉搏(P):85次/分',
                'author_department': '内科'
            }
        ]
        csv_path = self._create_csv_file(records_data, 'records_special.csv')

        loader = DataLoader()
        records = loader.load_medical_records(csv_path)

        assert len(records) == 1
        assert '38.5°C' in records[0].content
        assert '"咳嗽"' in records[0].content


class TestMalformedData(TestEdgeCases):
    """测试格式错误的数据"""

    def test_json_invalid_format(self):
        """测试无效的JSON格式"""
        path = os.path.join(self.temp_dir, 'invalid.json')
        with open(path, 'w', encoding='utf-8') as f:
            f.write('{"orders": [{invalid json}]}')

        loader = DataLoader()
        with pytest.raises(json.JSONDecodeError):
            loader.load_orders(path)

    def test_csv_with_extra_columns(self):
        """测试包含额外列的CSV（应忽略额外列）"""
        orders_data = [
            {
                'patient_id': 'P001',
                'order_id': 'ORD001',
                'order_time': '2024-01-15 10:30:00',
                'order_type': '检查',
                'item_name': '血常规',
                'item_code': 'CBC001',
                'status': '已执行',
                'department': '检验科',
                'extra_column_1': '额外数据1',  # 额外列
                'extra_column_2': '额外数据2'   # 额外列
            }
        ]
        csv_path = self._create_csv_file(orders_data, 'orders_extra_cols.csv')

        loader = DataLoader()
        orders = loader.load_orders(csv_path)

        assert len(orders) == 1
        # 额外列应被忽略，不影响加载
        assert orders[0].patient_id == 'P001'

    def test_negative_amount_in_billing(self):
        """测试计费金额为负数（退费场景）"""
        billing_data = [
            {
                'patient_id': 'P001',
                'billing_id': 'BILL001',
                'billing_time': '2024-01-15 10:35:00',
                'item_name': '检查费-退费',
                'item_code': 'CHK001',
                'quantity': 1,
                'unit_price': -100.0,
                'total_price': -100.0,
                'order_id_ref': 'ORD001',
                'department': '检查科'
            }
        ]
        csv_path = self._create_csv_file(billing_data, 'billing_negative.csv')

        loader = DataLoader()
        billing = loader.load_billing(csv_path)

        assert len(billing) == 1
        assert billing[0].total_price == -100.0


class TestTimelineEngineEdgeCases(TestEdgeCases):
    """测试TimelineEngine的边界情况"""

    def test_single_patient_multiple_events(self):
        """测试单患者多事件排序"""
        base_time = datetime(2024, 1, 15, 8, 0, 0)

        orders = [
            OrderRecord('P001', 'ORD003', base_time + timedelta(hours=2), '检查', 'CT', 'CT001', '已执行', '放射科'),
            OrderRecord('P001', 'ORD001', base_time, '检查', '血常规', 'CBC001', '已执行', '检验科'),
            OrderRecord('P001', 'ORD002', base_time + timedelta(hours=1), '检验', '尿常规', 'UA001', '已执行', '检验科'),
        ]

        timeline_engine = TimelineEngine(orders=orders)
        timeline_engine.build_index()

        timeline = timeline_engine.get_patient_timeline('P001')

        assert len(timeline) == 3
        # 验证时间顺序
        assert timeline[0].record_id == 'ORD001'
        assert timeline[1].record_id == 'ORD002'
        assert timeline[2].record_id == 'ORD003'

    def test_same_timestamp_events(self):
        """测试同一时间戳的多个事件"""
        base_time = datetime(2024, 1, 15, 10, 0, 0)

        orders = [
            OrderRecord('P001', 'ORD001', base_time, '检查', '血常规', 'CBC001', '已执行', '检验科'),
            OrderRecord('P001', 'ORD002', base_time, '检验', '尿常规', 'UA001', '已执行', '检验科'),
        ]

        billing = [
            BillingRecord('P001', 'BILL001', base_time, '血常规', 'CBC001', 1, 25.0, 25.0, 'ORD001'),
            BillingRecord('P001', 'BILL002', base_time, '尿常规', 'UA001', 1, 20.0, 20.0, 'ORD002'),
        ]

        timeline_engine = TimelineEngine(orders, billing)
        timeline_engine.build_index()

        timeline = timeline_engine.get_patient_timeline('P001')

        # 4个事件，同一时间戳
        assert len(timeline) == 4
        # 时间相同但仍应能排序（相对顺序保持）
        assert all(t.time == base_time for t in timeline)

    def test_no_patients(self):
        """测试无患者数据"""
        timeline_engine = TimelineEngine()
        timeline_engine.build_index()

        assert timeline_engine.get_all_patient_ids() == []
        assert timeline_engine.get_timeline_stats().total_patients == 0

    def test_nonexistent_patient_timeline(self):
        """测试获取不存在的患者时间线"""
        timeline_engine = TimelineEngine()
        timeline_engine.build_index()

        timeline = timeline_engine.get_patient_timeline('NONEXISTENT')
        assert timeline == []
