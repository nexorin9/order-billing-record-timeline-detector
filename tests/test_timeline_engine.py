"""
时间线引擎模块的单元测试
"""

import pytest
from datetime import datetime, timedelta

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src.data_models import OrderRecord, BillingRecord, MedicalRecord
from src.timeline_engine import TimelineEngine, TimelineEvent, TimelineStats, PatientSummary, RiskLevel


class TestTimelineEngine:
    """TimelineEngine 类的单元测试"""

    @pytest.fixture
    def sample_orders(self):
        """示例医嘱数据"""
        return [
            OrderRecord(
                patient_id='P001',
                order_id='ORD001',
                order_time=datetime(2024, 1, 1, 9, 0),
                order_type='检查',
                item_name='血常规',
                item_code='CBC001',
                status='已执行',
                department='检验科',
            ),
            OrderRecord(
                patient_id='P001',
                order_id='ORD002',
                order_time=datetime(2024, 1, 1, 10, 0),
                order_type='治疗',
                item_name='输液',
                item_code='RX001',
                status='已执行',
                department='内科',
            ),
            OrderRecord(
                patient_id='P002',
                order_id='ORD003',
                order_time=datetime(2024, 1, 2, 8, 0),
                order_type='检查',
                item_name='CT扫描',
                item_code='CT001',
                status='待执行',
                department='放射科',
            ),
        ]

    @pytest.fixture
    def sample_billing(self):
        """示例计费数据"""
        return [
            BillingRecord(
                patient_id='P001',
                billing_id='BIL001',
                billing_time=datetime(2024, 1, 1, 9, 30),
                item_name='血常规',
                item_code='CBC001',
                quantity=1,
                unit_price=50.0,
                total_price=50.0,
                order_id_ref='ORD001',
            ),
            BillingRecord(
                patient_id='P001',
                billing_id='BIL002',
                billing_time=datetime(2024, 1, 1, 11, 0),
                item_name='输液费',
                item_code='RX001',
                quantity=1,
                unit_price=30.0,
                total_price=30.0,
                order_id_ref='ORD002',
            ),
            BillingRecord(
                patient_id='P001',
                billing_id='BIL003',
                billing_time=datetime(2024, 1, 1, 12, 0),
                item_name='材料费',
                item_code='MAT001',
                quantity=1,
                unit_price=20.0,
                total_price=20.0,
                order_id_ref=None,  # 无对应医嘱
            ),
        ]

    @pytest.fixture
    def sample_medical_records(self):
        """示例病历数据"""
        return [
            MedicalRecord(
                patient_id='P001',
                record_id='REC001',
                record_time=datetime(2024, 1, 1, 10, 30),
                record_type='入院记录',
                content='患者因发热入院...',
                author_department='内科',
            ),
            MedicalRecord(
                patient_id='P002',
                record_id='REC002',
                record_time=datetime(2024, 1, 2, 9, 0),
                record_type='病程记录',
                content='CT检查后...',
                author_department='放射科',
            ),
        ]

    def test_init_empty(self):
        """测试空初始化"""
        engine = TimelineEngine()
        assert engine.orders == []
        assert engine.billing == []
        assert engine.medical_records == []
        assert engine._index_built is False

    def test_init_with_data(self, sample_orders, sample_billing, sample_medical_records):
        """测试带数据初始化"""
        engine = TimelineEngine(
            orders=sample_orders,
            billing=sample_billing,
            medical_records=sample_medical_records
        )
        assert len(engine.orders) == 3
        assert len(engine.billing) == 3
        assert len(engine.medical_records) == 2

    def test_build_index(self, sample_orders, sample_billing, sample_medical_records):
        """测试索引构建"""
        engine = TimelineEngine(
            orders=sample_orders,
            billing=sample_billing,
            medical_records=sample_medical_records
        )
        engine.build_index()

        assert engine._index_built is True
        assert 'P001' in engine._index
        assert 'P002' in engine._index

        # P001 应该有 5 个事件 (2 orders + 3 billing + 1 medical_record)
        assert len(engine._index['P001']) == 6
        # P002 应该有 2 个事件 (1 order + 1 medical_record)
        assert len(engine._index['P002']) == 2

    def test_get_patient_timeline(self, sample_orders, sample_billing, sample_medical_records):
        """测试获取患者时间线"""
        engine = TimelineEngine(
            orders=sample_orders,
            billing=sample_billing,
            medical_records=sample_medical_records
        )

        timeline = engine.get_patient_timeline('P001')

        # 应该按时间排序
        assert len(timeline) == 6
        assert timeline[0].source_system == 'orders'  # 9:00 医嘱
        assert timeline[1].source_system == 'billing'  # 9:30 计费
        assert timeline[2].source_system == 'orders'  # 10:00 医嘱

    def test_get_patient_timeline_sorted(self, sample_orders, sample_billing, sample_medical_records):
        """测试时间线按时间正确排序"""
        engine = TimelineEngine(
            orders=sample_orders,
            billing=sample_billing,
            medical_records=sample_medical_records
        )

        timeline = engine.get_patient_timeline('P001')

        # 验证时间递增
        for i in range(len(timeline) - 1):
            assert timeline[i].time <= timeline[i + 1].time

    def test_get_all_patient_ids(self, sample_orders, sample_billing, sample_medical_records):
        """测试获取所有患者ID"""
        engine = TimelineEngine(
            orders=sample_orders,
            billing=sample_billing,
            medical_records=sample_medical_records
        )

        patient_ids = engine.get_all_patient_ids()

        assert len(patient_ids) == 2
        assert 'P001' in patient_ids
        assert 'P002' in patient_ids

    def test_get_timeline_stats(self, sample_orders, sample_billing, sample_medical_records):
        """测试获取统计信息"""
        engine = TimelineEngine(
            orders=sample_orders,
            billing=sample_billing,
            medical_records=sample_medical_records
        )

        stats = engine.get_timeline_stats()

        assert isinstance(stats, TimelineStats)
        assert stats.total_patients == 2
        assert stats.total_events == 8  # 3 orders + 3 billing + 2 medical_records
        assert stats.order_events == 3
        assert stats.billing_events == 3
        assert stats.medical_record_events == 2
        assert stats.patient_event_counts['P001'] == 6
        assert stats.patient_event_counts['P002'] == 2

    def test_get_events_by_type(self, sample_orders, sample_billing, sample_medical_records):
        """测试按来源系统筛选事件"""
        engine = TimelineEngine(
            orders=sample_orders,
            billing=sample_billing,
            medical_records=sample_medical_records
        )

        billing_events = engine.get_events_by_type('P001', 'billing')

        assert len(billing_events) == 3
        assert all(e.source_system == 'billing' for e in billing_events)

    def test_get_events_in_timerange(self, sample_orders, sample_billing, sample_medical_records):
        """测试时间范围筛选"""
        engine = TimelineEngine(
            orders=sample_orders,
            billing=sample_billing,
            medical_records=sample_medical_records
        )

        events = engine.get_events_in_timerange(
            'P001',
            datetime(2024, 1, 1, 9, 0),
            datetime(2024, 1, 1, 10, 0)
        )

        # 9:00 医嘱、9:30 计费应该在范围内
        assert len(events) >= 2
        assert all(datetime(2024, 1, 1, 9, 0) <= e.time <= datetime(2024, 1, 1, 10, 0) for e in events)

    def test_find_patients_with_gaps(self, sample_orders, sample_billing, sample_medical_records):
        """测试查找时间间隙"""
        # 添加一个时间跨度大的事件
        orders = sample_orders + [
            OrderRecord(
                patient_id='P001',
                order_id='ORD004',
                order_time=datetime(2024, 1, 1, 18, 0),  # 距离上一个事件8小时
                order_type='检查',
                item_name='MRI',
                item_code='MRI001',
                status='待执行',
                department='放射科',
            ),
        ]

        engine = TimelineEngine(
            orders=orders,
            billing=sample_billing,
            medical_records=sample_medical_records
        )

        gaps = engine.find_patients_with_gaps(gap_minutes=60)  # 60分钟以上

        assert 'P001' in gaps
        # 应该有多个间隙（事件多）
        assert len(gaps['P001']) > 0

    def test_parse_datetime(self):
        """测试日期时间解析"""
        # 测试 ISO 格式
        dt1 = TimelineEngine.parse_datetime('2024-01-01 10:00:00')
        assert dt1 == datetime(2024, 1, 1, 10, 0, 0)

        # 测试斜杠格式
        dt2 = TimelineEngine.parse_datetime('2024/01/01 10:00')
        assert dt2 == datetime(2024, 1, 1, 10, 0)

        # 测试 date 对象
        dt3 = TimelineEngine.parse_datetime(datetime(2024, 1, 1))
        assert dt3 == datetime(2024, 1, 1)

        # 测试无效格式
        dt4 = TimelineEngine.parse_datetime('invalid')
        assert dt4 is None

    def test_timeline_event_lt(self):
        """测试 TimelineEvent 排序"""
        e1 = TimelineEvent(
            time=datetime(2024, 1, 1, 10, 0),
            source_system='orders',
            event_type='医嘱',
            record_id='R1',
            patient_id='P001',
            key_data={}
        )
        e2 = TimelineEvent(
            time=datetime(2024, 1, 1, 11, 0),
            source_system='billing',
            event_type='计费',
            record_id='R2',
            patient_id='P001',
            key_data={}
        )

        assert e1 < e2

    def test_nonexistent_patient(self):
        """测试不存在的患者ID"""
        engine = TimelineEngine()
        engine.build_index()

        timeline = engine.get_patient_timeline('NONEXISTENT')
        assert timeline == []

    def test_empty_data_patient(self):
        """测试无对应数据的患者"""
        engine = TimelineEngine(
            orders=[],
            billing=[],
            medical_records=[]
        )
        engine.build_index()

        assert engine.get_all_patient_ids() == []

    def test_get_patient_summary(self, sample_orders, sample_billing, sample_medical_records):
        """测试获取患者摘要"""
        engine = TimelineEngine(
            orders=sample_orders,
            billing=sample_billing,
            medical_records=sample_medical_records
        )

        summary = engine.get_patient_summary(
            patient_id='P001',
            breakpoint_count=2,
            suspicious_billing_amount=1000.0
        )

        assert isinstance(summary, PatientSummary)
        assert summary.patient_id == 'P001'
        assert summary.order_count == 2
        assert summary.billing_count == 3
        assert summary.medical_record_count == 1
        assert summary.breakpoint_count == 2
        assert summary.suspicious_billing_amount == 1000.0
        assert summary.hospital_days >= 1

    def test_get_patient_summary_nonexistent(self):
        """测试获取不存在患者的摘要"""
        engine = TimelineEngine()
        engine.build_index()

        summary = engine.get_patient_summary(
            patient_id='NONEXISTENT',
            breakpoint_count=0,
            suspicious_billing_amount=0.0
        )

        assert summary.patient_id == 'NONEXISTENT'
        assert summary.order_count == 0
        assert summary.billing_count == 0
        assert summary.medical_record_count == 0
        assert summary.risk_level == RiskLevel.LOW

    def test_patient_summary_risk_level_high(self, sample_orders, sample_billing, sample_medical_records):
        """测试患者摘要高风险等级判定"""
        engine = TimelineEngine(
            orders=sample_orders,
            billing=sample_billing,
            medical_records=sample_medical_records
        )

        # 高风险：多个断点 + 大额可疑金额
        summary = engine.get_patient_summary(
            patient_id='P001',
            breakpoint_count=5,
            suspicious_billing_amount=6000.0
        )

        assert summary.risk_level == RiskLevel.HIGH

    def test_patient_summary_risk_level_medium(self, sample_orders, sample_billing, sample_medical_records):
        """测试患者摘要中风险等级判定"""
        engine = TimelineEngine(
            orders=sample_orders,
            billing=sample_billing,
            medical_records=sample_medical_records
        )

        # 中风险：1个断点(10分) + 800元可疑金额(5分) = 15分 → MEDIUM
        summary = engine.get_patient_summary(
            patient_id='P001',
            breakpoint_count=1,
            suspicious_billing_amount=800.0
        )

        assert summary.risk_level == RiskLevel.MEDIUM

    def test_patient_summary_risk_level_low(self, sample_orders, sample_billing, sample_medical_records):
        """测试患者摘要低风险等级判定"""
        engine = TimelineEngine(
            orders=sample_orders,
            billing=sample_billing,
            medical_records=sample_medical_records
        )

        # 低风险：0个断点 + 无可疑金额
        summary = engine.get_patient_summary(
            patient_id='P001',
            breakpoint_count=0,
            suspicious_billing_amount=0.0
        )

        assert summary.risk_level == RiskLevel.LOW

    def test_patient_summary_to_dict(self, sample_orders, sample_billing, sample_medical_records):
        """测试患者摘要序列化"""
        engine = TimelineEngine(
            orders=sample_orders,
            billing=sample_billing,
            medical_records=sample_medical_records
        )

        summary = engine.get_patient_summary(
            patient_id='P001',
            breakpoint_count=0,
            suspicious_billing_amount=0.0
        )

        summary_dict = summary.to_dict()

        assert isinstance(summary_dict, dict)
        assert summary_dict['patient_id'] == 'P001'
        assert summary_dict['breakpoint_count'] == 0
        assert summary_dict['risk_level'] == RiskLevel.LOW.value
        assert summary_dict['suspicious_billing_amount'] == 0.0


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
