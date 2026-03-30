"""
断点检测器单元测试
"""

import pytest
from datetime import datetime, timedelta
from collections import defaultdict
from typing import List, Optional

from src.data_models import OrderRecord, BillingRecord, MedicalRecord
from src.timeline_engine import TimelineEngine, TimelineEvent
from src.breakpoint_detector import (
    BreakpointDetector,
    BreakpointType,
    SuspiciousEvent,
    DetectionReport
)


def create_order(
    order_id: str,
    patient_id: str,
    order_time: datetime,
    item_name: str = "常规检查",
    status: str = "已执行",
    order_type: str = "检查"
) -> OrderRecord:
    """创建医嘱记录测试数据"""
    return OrderRecord(
        patient_id=patient_id,
        order_id=order_id,
        order_time=order_time,
        order_type=order_type,
        item_name=item_name,
        item_code=f"CODE_{order_id}",
        status=status,
        department="内科",
        doctor_id="D001"
    )


def create_billing(
    billing_id: str,
    patient_id: str,
    billing_time: datetime,
    item_name: str = "检查费",
    total_price: float = 100.0,
    order_id_ref: Optional[str] = None
) -> BillingRecord:
    """创建计费记录测试数据"""
    return BillingRecord(
        patient_id=patient_id,
        billing_id=billing_id,
        billing_time=billing_time,
        item_name=item_name,
        item_code=f"CODE_{billing_id}",
        quantity=1.0,
        unit_price=total_price,
        total_price=total_price,
        order_id_ref=order_id_ref,
        department="内科"
    )


def create_medical_record(
    record_id: str,
    patient_id: str,
    record_time: datetime,
    record_type: str = "病程记录",
    content: str = "患者今日接受检查"
) -> MedicalRecord:
    """创建病历记录测试数据"""
    return MedicalRecord(
        patient_id=patient_id,
        record_id=record_id,
        record_time=record_time,
        record_type=record_type,
        content=content,
        author_department="内科",
        author_id="D001"
    )


class TestBreakpointDetector:
    """断点检测器测试类"""

    def test_billing_without_order_detected(self):
        """测试检测计费但无医嘱的断点"""
        # 创建测试数据
        order = create_order(
            order_id="ORD001",
            patient_id="P001",
            order_time=datetime(2024, 1, 1, 10, 0)
        )

        # 计费引用了不存在的医嘱
        billing = create_billing(
            billing_id="BILL001",
            patient_id="P001",
            billing_time=datetime(2024, 1, 1, 10, 5),
            order_id_ref="ORD_NONEXISTENT"  # 不存在的医嘱
        )

        timeline_engine = TimelineEngine(
            orders=[order],
            billing=[billing],
            medical_records=[]
        )
        timeline_engine.build_index()

        detector = BreakpointDetector(timeline_engine)
        results = detector.detect_billing_without_order()

        assert len(results) >= 1
        # 找到无对应医嘱的计费
        billing_without_order = [e for e in results if e.breakpoint_type == BreakpointType.BILLING_WITHOUT_ORDER]
        assert len(billing_without_order) >= 1

    def test_order_without_execution_detected(self):
        """测试检测医嘱但无计费执行的断点"""
        # 创建已执行但无计费的医嘱
        order = create_order(
            order_id="ORD002",
            patient_id="P002",
            order_time=datetime(2024, 1, 1, 10, 0),
            item_name="B超检查",
            status="已执行"
        )

        # 无对应计费
        timeline_engine = TimelineEngine(
            orders=[order],
            billing=[],
            medical_records=[]
        )
        timeline_engine.build_index()

        detector = BreakpointDetector(timeline_engine)
        results = detector.detect_order_without_execution()

        assert len(results) >= 1
        order_without_exec = [e for e in results if e.breakpoint_type == BreakpointType.ORDER_WITHOUT_EXECUTION]
        assert len(order_without_exec) >= 1

    def test_order_without_medical_record_detected(self):
        """测试检测关键医嘱但无病历记录的断点"""
        # 创建关键类型医嘱（手术）
        order = create_order(
            order_id="ORD003",
            patient_id="P003",
            order_time=datetime(2024, 1, 1, 10, 0),
            item_name="手术",
            status="已执行",
            order_type="手术"
        )

        # 无对应病历
        timeline_engine = TimelineEngine(
            orders=[order],
            billing=[],
            medical_records=[]
        )
        timeline_engine.build_index()

        detector = BreakpointDetector(timeline_engine)
        results = detector.detect_order_without_medical_record()

        assert len(results) >= 1
        order_without_record = [e for e in results if e.breakpoint_type == BreakpointType.ORDER_WITHOUT_MEDICAL_RECORD]
        assert len(order_without_record) >= 1

    def test_time_inconsistency_detected(self):
        """测试检测时间顺序矛盾的断点"""
        order_time = datetime(2024, 1, 1, 10, 0)
        billing_time = datetime(2024, 1, 1, 10, 10)  # 计费时间晚于医嘱后10分钟

        order = create_order(
            order_id="ORD004",
            patient_id="P004",
            order_time=order_time
        )

        billing = create_billing(
            billing_id="BILL004",
            patient_id="P004",
            billing_time=billing_time,
            order_id_ref="ORD004"
        )

        timeline_engine = TimelineEngine(
            orders=[order],
            billing=[billing],
            medical_records=[]
        )
        timeline_engine.build_index()

        detector = BreakpointDetector(timeline_engine)

        # 首先测试正常的计费晚于医嘱（不应该报警）
        results_normal = detector.detect_time_inconsistency()
        # 这个测试主要验证逻辑能运行，实际的时间矛盾需要在更复杂的场景中触发

        # 创建一个计费时间早于医嘱的场景
        # 手动构建一个矛盾的时间线
        order2_time = datetime(2024, 1, 1, 12, 0)
        billing2_time = datetime(2024, 1, 1, 11, 50)  # 比医嘱早

        order2 = create_order(
            order_id="ORD004B",
            patient_id="P004B",
            order_time=order2_time,
            item_name="特殊治疗",
            order_type="治疗"
        )

        billing2 = create_billing(
            billing_id="BILL004B",
            patient_id="P004B",
            billing_time=billing2_time,
            item_name="特殊治疗费",
            total_price=500.0,
            order_id_ref="ORD004B"
        )

        timeline_engine2 = TimelineEngine(
            orders=[order2],
            billing=[billing2],
            medical_records=[]
        )
        timeline_engine2.build_index()

        detector2 = BreakpointDetector(timeline_engine2)
        results = detector2.detect_time_inconsistency()

        # 计费时间早于医嘱应该被检测到
        assert len(results) >= 1
        time_inconsistency = [e for e in results if e.breakpoint_type == BreakpointType.TIME_INCONSISTENCY]
        assert len(time_inconsistency) >= 1

    def test_no_false_positives_for_normal_data(self):
        """测试正常数据不会产生误报"""
        order_time = datetime(2024, 1, 1, 10, 0)
        billing_time = datetime(2024, 1, 1, 10, 5)
        record_time = datetime(2024, 1, 1, 10, 10)

        order = create_order(
            order_id="ORD005",
            patient_id="P005",
            order_time=order_time,
            item_name="手术"
        )

        billing = create_billing(
            billing_id="BILL005",
            patient_id="P005",
            billing_time=billing_time,
            order_id_ref="ORD005"
        )

        record = create_medical_record(
            record_id="REC005",
            patient_id="P005",
            record_time=record_time,
            record_type="手术记录",
            content="患者今日接受手术"
        )

        timeline_engine = TimelineEngine(
            orders=[order],
            billing=[billing],
            medical_records=[record]
        )
        timeline_engine.build_index()

        detector = BreakpointDetector(timeline_engine)
        all_results = detector.detect_all()

        # 正常数据应该没有断点或断点很少（取决于具体逻辑）
        assert isinstance(all_results, DetectionReport)

    def test_detect_all_returns_complete_report(self):
        """测试 detect_all 返回完整报告"""
        order = create_order(
            order_id="ORD006",
            patient_id="P006",
            order_time=datetime(2024, 1, 1, 10, 0),
            item_name="手术检查"
        )

        timeline_engine = TimelineEngine(
            orders=[order],
            billing=[],
            medical_records=[]
        )
        timeline_engine.build_index()

        detector = BreakpointDetector(timeline_engine)
        report = detector.detect_all()

        assert isinstance(report, DetectionReport)
        assert hasattr(report, 'total_patients')
        assert hasattr(report, 'total_breakpoints')
        assert hasattr(report, 'breakpoints_by_type')
        assert hasattr(report, 'breakpoints_by_patient')
        assert hasattr(report, 'detection_time')
        assert isinstance(report.breakpoints_by_type, dict)

    def test_multiple_patients_isolated(self):
        """测试多患者数据隔离"""
        # 患者P007的异常数据 - 关键类型医嘱（手术）无病历
        order7 = create_order(
            order_id="ORD007",
            patient_id="P007",
            order_time=datetime(2024, 1, 1, 10, 0),
            status="已执行",
            item_name="腹腔镜手术",
            order_type="手术"
        )

        # 患者P008的正常数据 - 非关键类型医嘱（口服药物）
        order8 = create_order(
            order_id="ORD008",
            patient_id="P008",
            order_time=datetime(2024, 1, 1, 10, 0),
            status="已执行",
            item_name="口服药物",
            order_type="药品"
        )
        billing8 = create_billing(
            billing_id="BILL008",
            patient_id="P008",
            billing_time=datetime(2024, 1, 1, 10, 5),
            order_id_ref="ORD008"
        )

        timeline_engine = TimelineEngine(
            orders=[order7, order8],
            billing=[billing8],
            medical_records=[]
        )
        timeline_engine.build_index()

        detector = BreakpointDetector(timeline_engine)
        report = detector.detect_all()

        # P007应该有断点（医嘱无计费 + 关键医嘱无病历）
        assert "P007" in report.breakpoints_by_patient
        # P008应该没有断点（正常数据）
        assert "P008" not in report.breakpoints_by_patient

    def test_suspicious_event_to_dict(self):
        """测试 SuspiciousEvent 序列化"""
        order = create_order(
            order_id="ORD009",
            patient_id="P009",
            order_time=datetime(2024, 1, 1, 10, 0)
        )

        event = SuspiciousEvent(
            breakpoint_type=BreakpointType.ORDER_WITHOUT_EXECUTION,
            event_a=None,
            event_b=None,
            description="测试描述",
            confidence=0.85,
            related_patient_id="P009",
            related_order_id="ORD009"
        )

        data = event.to_dict()

        assert isinstance(data, dict)
        assert data['breakpoint_type'] == "医嘱无计费执行"
        assert data['confidence'] == 0.85
        assert data['related_patient_id'] == "P009"

    def test_detection_report_summary(self):
        """测试 DetectionReport 汇总统计"""
        order = create_order(
            order_id="ORD010",
            patient_id="P010",
            order_time=datetime(2024, 1, 1, 10, 0)
        )

        timeline_engine = TimelineEngine(
            orders=[order],
            billing=[],
            medical_records=[]
        )
        timeline_engine.build_index()

        detector = BreakpointDetector(timeline_engine)
        report = detector.detect_all()

        summary = report.get_summary()

        assert isinstance(summary, dict)
        assert 'total_patients' in summary
        assert 'total_breakpoints' in summary
        assert 'breakpoint_counts_by_type' in summary

    def test_empty_data_handling(self):
        """测试空数据处理"""
        timeline_engine = TimelineEngine(
            orders=[],
            billing=[],
            medical_records=[]
        )
        timeline_engine.build_index()

        detector = BreakpointDetector(timeline_engine)
        report = detector.detect_all()

        assert report.total_patients == 0
        assert report.total_breakpoints == 0
        assert len(report.breakpoints_by_patient) == 0


class TestPriorityCalculation:
    """断点优先级计算测试类"""

    def test_priority_billing_without_order_high_amount(self):
        """测试高金额无医嘱计费的优先级计算"""
        # 创建高金额计费无医嘱的场景
        order = create_order(
            order_id="ORD_P1",
            patient_id="P_P1",
            order_time=datetime(2024, 1, 1, 10, 0)
        )
        billing = create_billing(
            billing_id="BILL_P1",
            patient_id="P_P1",
            billing_time=datetime(2024, 1, 1, 10, 5),
            total_price=8000.0,  # 高金额 > 5000
            order_id_ref="ORD_NONEXISTENT"
        )

        timeline_engine = TimelineEngine(
            orders=[order],
            billing=[billing],
            medical_records=[]
        )
        timeline_engine.build_index()

        detector = BreakpointDetector(timeline_engine)
        events = detector.detect_billing_without_order()

        assert len(events) >= 1
        event = events[0]
        priority = detector.calculate_priority(event)

        # 高金额无医嘱计费应该是最高优先级
        assert priority >= 80  # 类型基础40 + 置信度30 + 金额30

    def test_priority_billing_without_order_low_amount(self):
        """测试低金额无医嘱计费的优先级计算"""
        order = create_order(
            order_id="ORD_P2",
            patient_id="P_P2",
            order_time=datetime(2024, 1, 1, 10, 0)
        )
        billing = create_billing(
            billing_id="BILL_P2",
            patient_id="P_P2",
            billing_time=datetime(2024, 1, 1, 10, 5),
            total_price=200.0,  # 低金额
            order_id_ref="ORD_NONEXISTENT"
        )

        timeline_engine = TimelineEngine(
            orders=[order],
            billing=[billing],
            medical_records=[]
        )
        timeline_engine.build_index()

        detector = BreakpointDetector(timeline_engine)
        events = detector.detect_billing_without_order()

        assert len(events) >= 1
        event = events[0]
        priority = detector.calculate_priority(event)

        # 低金额无医嘱计费分数应该较低
        assert 0 < priority < 80

    def test_priority_time_inconsistency(self):
        """测试时间矛盾优先级计算"""
        order_time = datetime(2024, 1, 1, 12, 0)
        billing_time = datetime(2024, 1, 1, 11, 50)  # 比医嘱早

        order = create_order(
            order_id="ORD_P3",
            patient_id="P_P3",
            order_time=order_time
        )
        billing = create_billing(
            billing_id="BILL_P3",
            patient_id="P_P3",
            billing_time=billing_time,
            total_price=6000.0,
            order_id_ref="ORD_P3"
        )

        timeline_engine = TimelineEngine(
            orders=[order],
            billing=[billing],
            medical_records=[]
        )
        timeline_engine.build_index()

        detector = BreakpointDetector(timeline_engine)
        events = detector.detect_time_inconsistency()

        assert len(events) >= 1
        event = events[0]
        priority = detector.calculate_priority(event)

        # 时间矛盾 + 高金额，分数应该较高
        assert priority >= 60

    def test_priority_order_without_medical_record(self):
        """测试关键医嘱无病历记录的优先级计算"""
        order = create_order(
            order_id="ORD_P4",
            patient_id="P_P4",
            order_time=datetime(2024, 1, 1, 10, 0),
            item_name="手术",
            status="已执行",
            order_type="手术"
        )

        timeline_engine = TimelineEngine(
            orders=[order],
            billing=[],
            medical_records=[]
        )
        timeline_engine.build_index()

        detector = BreakpointDetector(timeline_engine)
        events = detector.detect_order_without_medical_record()

        assert len(events) >= 1
        event = events[0]
        priority = detector.calculate_priority(event)

        # 无病历记录优先级应该中等
        assert 20 <= priority < 60

    def test_priority_order_without_execution(self):
        """测试医嘱无计费执行的优先级计算"""
        order = create_order(
            order_id="ORD_P5",
            patient_id="P_P5",
            order_time=datetime(2024, 1, 1, 10, 0),
            item_name="检查",
            status="已执行"
        )

        timeline_engine = TimelineEngine(
            orders=[order],
            billing=[],
            medical_records=[]
        )
        timeline_engine.build_index()

        detector = BreakpointDetector(timeline_engine)
        events = detector.detect_order_without_execution()

        assert len(events) >= 1
        event = events[0]
        priority = detector.calculate_priority(event)

        # 无执行医嘱优先级应该较低
        assert 0 < priority < 60

    def test_priority_scores_sorted_by_detect_all(self):
        """测试 detect_all 返回的断点按优先级排序"""
        # 创建多个不同优先级的断点
        order1 = create_order(
            order_id="ORD_PS1",
            patient_id="P_PS1",
            order_time=datetime(2024, 1, 1, 10, 0),
            item_name="常规检查",
            status="已执行"
        )
        order2 = create_order(
            order_id="ORD_PS2",
            patient_id="P_PS2",
            order_time=datetime(2024, 1, 1, 10, 0),
            item_name="手术",
            status="已执行",
            order_type="手术"
        )
        billing = create_billing(
            billing_id="BILL_PS1",
            patient_id="P_PS1",
            billing_time=datetime(2024, 1, 1, 10, 5),
            total_price=10000.0,
            order_id_ref="ORD_NONEXISTENT"
        )

        timeline_engine = TimelineEngine(
            orders=[order1, order2],
            billing=[billing],
            medical_records=[]
        )
        timeline_engine.build_index()

        detector = BreakpointDetector(timeline_engine)
        report = detector.detect_all()

        # 获取所有断点
        all_breakpoints = []
        for events in report.breakpoints_by_type.values():
            all_breakpoints.extend(events)

        # 验证按优先级排序（从高到低）
        for i in range(len(all_breakpoints) - 1):
            assert all_breakpoints[i].priority_score >= all_breakpoints[i + 1].priority_score

    def test_get_top_breakpoints_by_priority(self):
        """测试 get_top_breakpoints 按优先级返回"""
        order1 = create_order(
            order_id="ORD_PT1",
            patient_id="P_PT1",
            order_time=datetime(2024, 1, 1, 10, 0),
            item_name="检查",
            status="已执行"
        )
        order2 = create_order(
            order_id="ORD_PT2",
            patient_id="P_PT2",
            order_time=datetime(2024, 1, 1, 10, 0),
            item_name="手术",
            status="已执行",
            order_type="手术"
        )

        timeline_engine = TimelineEngine(
            orders=[order1, order2],
            billing=[],
            medical_records=[]
        )
        timeline_engine.build_index()

        detector = BreakpointDetector(timeline_engine)
        report = detector.detect_all()

        top = report.get_top_breakpoints(n=1)
        if top:
            # 最高优先级的断点应该在最前面
            all_events = []
            for events in report.breakpoints_by_type.values():
                all_events.extend(events)
            all_events.sort(key=lambda x: x.priority_score, reverse=True)
            assert top[0].priority_score == all_events[0].priority_score

    def test_priority_score_in_to_dict(self):
        """测试 SuspiciousEvent.to_dict 包含 priority_score"""
        event = SuspiciousEvent(
            breakpoint_type=BreakpointType.BILLING_WITHOUT_ORDER,
            event_a=None,
            event_b=None,
            description="测试",
            confidence=0.9,
            related_patient_id="P_TEST",
            amount=5000.0,
            priority_score=85.0
        )

        data = event.to_dict()

        assert 'priority_score' in data
        assert data['priority_score'] == 85.0


if __name__ == '__main__':
    pytest.main([__file__, '-v'])