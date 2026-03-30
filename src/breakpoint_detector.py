"""
断点检测引擎模块：检测医嘱、计费、病历记录时间线中的可疑断点
检测类型：
1. BILLING_WITHOUT_ORDER: 计费但无对应医嘱
2. ORDER_WITHOUT_EXECUTION: 医嘱但无计费执行
3. ORDER_WITHOUT_MEDICAL_RECORD: 关键医嘱但无病历记录
4. TIME_INCONSISTENCY: 时间顺序矛盾（如计费时间早于医嘱）
"""

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import List, Dict, Any, Optional, Tuple
from collections import defaultdict

from .data_models import OrderRecord, BillingRecord, MedicalRecord
from .timeline_engine import TimelineEngine, TimelineEvent


class BreakpointType(Enum):
    """断点类型枚举"""
    BILLING_WITHOUT_ORDER = "计费无对应医嘱"  # 计费但无对应医嘱
    ORDER_WITHOUT_EXECUTION = "医嘱无计费执行"  # 医嘱但无计费执行
    ORDER_WITHOUT_MEDICAL_RECORD = "医嘱无病历记录"  # 关键医嘱但无病历记录
    TIME_INCONSISTENCY = "时间顺序矛盾"  # 时间顺序矛盾


@dataclass
class SuspiciousEvent:
    """
    可疑事件数据类

    Attributes:
        breakpoint_type: 断点类型
        event_a: 事件A（通常是较早的事件）
        event_b: 事件B（通常是较晚的事件，当有配对事件时）
        description: 断点描述
        confidence: 置信度 (0.0 - 1.0)
        related_patient_id: 相关患者ID
        related_order_id: 相关医嘱ID（如果有）
        related_billing_id: 相关计费ID（如果有）
        amount: 涉及金额（用于计费相关断点）
        priority_score: 优先级分数 (0.0 - 100.0)，分数越高越严重
    """
    breakpoint_type: BreakpointType
    event_a: Optional[TimelineEvent]
    event_b: Optional[TimelineEvent]
    description: str
    confidence: float
    related_patient_id: str
    related_order_id: Optional[str] = None
    related_billing_id: Optional[str] = None
    amount: Optional[float] = None
    priority_score: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        """序列化为字典"""
        return {
            'breakpoint_type': self.breakpoint_type.value,
            'breakpoint_type_code': self.breakpoint_type.name,
            'description': self.description,
            'confidence': self.confidence,
            'priority_score': self.priority_score,
            'related_patient_id': self.related_patient_id,
            'related_order_id': self.related_order_id,
            'related_billing_id': self.related_billing_id,
            'amount': self.amount,
            'event_a': {
                'time': self.event_a.time.isoformat() if self.event_a else None,
                'source_system': self.event_a.source_system if self.event_a else None,
                'event_type': self.event_a.event_type if self.event_a else None,
                'record_id': self.event_a.record_id if self.event_a else None,
            } if self.event_a else None,
            'event_b': {
                'time': self.event_b.time.isoformat() if self.event_b else None,
                'source_system': self.event_b.source_system if self.event_b else None,
                'event_type': self.event_b.event_type if self.event_b else None,
                'record_id': self.event_b.record_id if self.event_b else None,
            } if self.event_b else None,
        }

    def __repr__(self) -> str:
        return (f"SuspiciousEvent(type={self.breakpoint_type.value}, "
                f"patient={self.related_patient_id}, confidence={self.confidence:.2f}, "
                f"priority={self.priority_score:.1f})")


@dataclass
class DetectionReport:
    """
    检测报告数据类

    Attributes:
        total_patients: 被检查的患者总数
        total_breakpoints: 总断点数
        breakpoints_by_type: 按类型分组的断点列表
        breakpoints_by_patient: 按患者分组的断点字典
        detection_time: 检测耗时（秒）
        timeline_engine: 关联的时间线引擎
    """
    total_patients: int
    total_breakpoints: int
    breakpoints_by_type: Dict[BreakpointType, List[SuspiciousEvent]]
    breakpoints_by_patient: Dict[str, List[SuspiciousEvent]]
    detection_time: float
    timeline_engine: TimelineEngine

    def get_summary(self) -> Dict[str, Any]:
        """获取汇总统计"""
        return {
            'total_patients': self.total_patients,
            'total_breakpoints': self.total_breakpoints,
            'breakpoint_counts_by_type': {
                bt.value: len(events) for bt, events in self.breakpoints_by_type.items()
            },
            'high_confidence_count': sum(
                1 for events in self.breakpoints_by_type.values()
                for e in events if e.confidence >= 0.8
            ),
            'medium_confidence_count': sum(
                1 for events in self.breakpoints_by_type.values()
                for e in events if 0.5 <= e.confidence < 0.8
            ),
            'low_confidence_count': sum(
                1 for events in self.breakpoints_by_type.values()
                for e in events if e.confidence < 0.5
            ),
        }

    def get_patients_with_breakpoints(self) -> List[str]:
        """获取有断点的患者ID列表"""
        return list(self.breakpoints_by_patient.keys())

    def get_top_breakpoints(self, n: int = 10) -> List[SuspiciousEvent]:
        """获取优先级最高的N个断点"""
        all_events = []
        for events in self.breakpoints_by_type.values():
            all_events.extend(events)
        all_events.sort(key=lambda x: x.priority_score, reverse=True)
        return all_events[:n]


class BreakpointDetector:
    """
    断点检测器

    基于时间线引擎的输出，检测四种类型的可疑断点：
    1. BILLING_WITHOUT_ORDER: 计费但无对应医嘱
    2. ORDER_WITHOUT_EXECUTION: 医嘱但无计费执行
    3. ORDER_WITHOUT_MEDICAL_RECORD: 关键医嘱但无病历记录
    4. TIME_INCONSISTENCY: 时间顺序矛盾
    """

    # 时间容差（分钟）：超过此时间认为事件缺失
    DEFAULT_TIME_TOLERANCE_MINUTES = 5

    # 关键医嘱类型（这些类型的医嘱必须有病历记录）
    CRITICAL_ORDER_TYPES = ['手术', '检查', '检验', '治疗', '操作']

    def __init__(self, timeline_engine: TimelineEngine):
        """
        初始化断点检测器

        Args:
            timeline_engine: 时间线引擎实例（需已调用 build_index）
        """
        self.timeline_engine = timeline_engine
        self._ensure_index()

        # 构建医嘱到计费的映射索引
        self._order_to_billing: Dict[str, List[TimelineEvent]] = defaultdict(list)
        self._billing_to_order: Dict[str, TimelineEvent] = {}
        self._build_billing_order_mapping()

    def _ensure_index(self) -> None:
        """确保索引已构建"""
        if not self.timeline_engine._index_built:
            self.timeline_engine.build_index()

    def _build_billing_order_mapping(self) -> None:
        """构建计费与医嘱的映射关系"""
        for event in self.timeline_engine.billing:
            if event.order_id_ref:
                # 存储到 key_data 中以供后续使用
                pass

        # 构建内存索引
        for patient_id in self.timeline_engine.get_all_patient_ids():
            timeline = self.timeline_engine.get_patient_timeline(patient_id)
            for event in timeline:
                if event.source_system == 'billing':
                    order_id_ref = event.key_data.get('order_id_ref')
                    if order_id_ref:
                        self._order_to_billing[order_id_ref].append(event)
                elif event.source_system == 'orders':
                    self._billing_to_order[event.record_id] = event

    # 断点类型严重程度权重（分数越高越严重）
    BREAKPOINT_TYPE_WEIGHTS = {
        BreakpointType.BILLING_WITHOUT_ORDER: 40.0,      # 无医嘱计费：最严重，涉及金额
        BreakpointType.TIME_INCONSISTENCY: 35.0,        # 时间矛盾：严重，可能是数据造假
        BreakpointType.ORDER_WITHOUT_EXECUTION: 25.0,   # 无执行医嘱：较严重
        BreakpointType.ORDER_WITHOUT_MEDICAL_RECORD: 20.0,  # 无病历记录：中等
    }

    # 金额阈值（用于计算金额因子）
    AMOUNT_THRESHOLD_HIGH = 5000.0   # 高金额阈值
    AMOUNT_THRESHOLD_MEDIUM = 1000.0  # 中金额阈值

    @staticmethod
    def calculate_priority(event: 'SuspiciousEvent') -> float:
        """
        计算断点优先级分数

        优先级分数由以下因素综合计算：
        1. 断点类型严重程度（基础分，0-40）
        2. 置信度因子（0-30）
        3. 金额因子（0-30，仅对计费相关断点有效）

        总分范围 0-100，分数越高越需要优先关注。

        Args:
            event: 可疑事件

        Returns:
            优先级分数 (0.0 - 100.0)
        """
        # 1. 基础分：断点类型严重程度
        type_score = BreakpointDetector.BREAKPOINT_TYPE_WEIGHTS.get(
            event.breakpoint_type, 20.0
        )

        # 2. 置信度因子：置信度越高，分数越高
        # 置信度 0.0-1.0 -> 0-30 分
        confidence_score = event.confidence * 30.0

        # 3. 金额因子：金额越大，分数越高
        # 仅对 BILLING_WITHOUT_ORDER 类型有效
        amount_score = 0.0
        if event.breakpoint_type == BreakpointType.BILLING_WITHOUT_ORDER and event.amount:
            amount = event.amount
            if amount >= BreakpointDetector.AMOUNT_THRESHOLD_HIGH:
                amount_score = 30.0
            elif amount >= BreakpointDetector.AMOUNT_THRESHOLD_MEDIUM:
                amount_score = 20.0
            elif amount > 0:
                amount_score = 10.0

        # 时间矛盾类型也考虑金额
        if event.breakpoint_type == BreakpointType.TIME_INCONSISTENCY and event.amount:
            amount = event.amount
            if amount >= BreakpointDetector.AMOUNT_THRESHOLD_HIGH:
                amount_score = max(amount_score, 25.0)
            elif amount >= BreakpointDetector.AMOUNT_THRESHOLD_MEDIUM:
                amount_score = max(amount_score, 15.0)
            elif amount > 0:
                amount_score = max(amount_score, 8.0)

        total_score = type_score + confidence_score + amount_score

        # 确保分数在有效范围内
        return min(100.0, max(0.0, total_score))

    def detect_billing_without_order(
        self,
        patient_id: Optional[str] = None
    ) -> List[SuspiciousEvent]:
        """
        检测「计费但无对应医嘱」的断点

        对于每个计费记录，如果其 order_id_ref 在医嘱列表中找不到对应记录，
        则认为是可疑的「无医嘱计费」。

        Args:
            patient_id: 可选，指定患者ID。为None时检测所有患者。

        Returns:
            可疑事件列表
        """
        suspicious_events = []
        patient_ids = [patient_id] if patient_id else self.timeline_engine.get_all_patient_ids()

        for pid in patient_ids:
            timeline = self.timeline_engine.get_patient_timeline(pid)
            billing_events = [e for e in timeline if e.source_system == 'billing']

            for billing in billing_events:
                order_id_ref = billing.key_data.get('order_id_ref')

                # 如果计费记录有关联医嘱ID，检查是否存在
                if order_id_ref:
                    # 在时间线中查找对应的医嘱
                    order_exists = any(
                        e.source_system == 'orders' and e.record_id == order_id_ref
                        for e in timeline
                    )

                    if not order_exists:
                        # 计费有 order_id_ref 但在时间线中找不到对应医嘱
                        suspicious_events.append(SuspiciousEvent(
                            breakpoint_type=BreakpointType.BILLING_WITHOUT_ORDER,
                            event_a=billing,
                            event_b=None,
                            description=(
                                f"计费记录 {billing.record_id}（{billing.key_data.get('item_name', '未知项目')}，"
                                f"金额:{billing.key_data.get('total_price', 0):.2f}元）"
                                f"关联医嘱ID {order_id_ref}，但该医嘱不存在于时间线中"
                            ),
                            confidence=0.95,
                            related_patient_id=pid,
                            related_billing_id=billing.record_id,
                            related_order_id=order_id_ref,
                            amount=billing.key_data.get('total_price'),
                        ))
                else:
                    # 计费记录没有关联医嘱ID（独立计费）
                    # 这在某些场景下是正常的（如自主选择的附加服务），
                    # 但如果金额较大则需要关注
                    amount = billing.key_data.get('total_price', 0)
                    if amount and amount > 500:  # 超过500元的独立计费
                        suspicious_events.append(SuspiciousEvent(
                            breakpoint_type=BreakpointType.BILLING_WITHOUT_ORDER,
                            event_a=billing,
                            event_b=None,
                            description=(
                                f"计费记录 {billing.record_id}（{billing.key_data.get('item_name', '未知项目')}，"
                                f"金额:{amount:.2f}元）无关联医嘱ID，为独立计费"
                            ),
                            confidence=0.6,  # 独立计费置信度较低
                            related_patient_id=pid,
                            related_billing_id=billing.record_id,
                            amount=amount,
                        ))

        return suspicious_events

    def detect_order_without_execution(
        self,
        patient_id: Optional[str] = None
    ) -> List[SuspiciousEvent]:
        """
        检测「医嘱但无计费执行」的断点

        对于每个医嘱记录，如果在合理时间范围内（默认5分钟）
        找不到对应的计费记录，则认为是可疑的「无执行医嘱」。

        Args:
            patient_id: 可选，指定患者ID。为None时检测所有患者。

        Returns:
            可疑事件列表
        """
        suspicious_events = []
        patient_ids = [patient_id] if patient_id else self.timeline_engine.get_all_patient_ids()

        for pid in patient_ids:
            timeline = self.timeline_engine.get_patient_timeline(pid)
            order_events = [e for e in timeline if e.source_system == 'orders']
            billing_events = {e.record_id: e for e in timeline if e.source_system == 'billing'}

            for order in order_events:
                # 跳过已取消或已完成的医嘱
                if order.key_data.get('status') in ['已取消', '已作废', '取消']:
                    continue

                # 在时间线中查找对应的计费（通过 order_id_ref）
                has_execution = False
                for billing in billing_events.values():
                    if billing.key_data.get('order_id_ref') == order.record_id:
                        has_execution = True
                        break

                if not has_execution:
                    # 检查是否有医嘱状态为"已执行"但无计费
                    status = order.key_data.get('status', '')
                    if status in ['已执行', '执行中', '完成']:
                        suspicious_events.append(SuspiciousEvent(
                            breakpoint_type=BreakpointType.ORDER_WITHOUT_EXECUTION,
                            event_a=order,
                            event_b=None,
                            description=(
                                f"医嘱记录 {order.record_id}（{order.key_data.get('item_name', '未知项目')}，"
                                f"科室:{order.key_data.get('department', '未知')}）"
                                f"状态为「{status}」，但在时间线中找不到对应计费记录"
                            ),
                            confidence=0.85,
                            related_patient_id=pid,
                            related_order_id=order.record_id,
                        ))

        return suspicious_events

    def detect_order_without_medical_record(
        self,
        patient_id: Optional[str] = None
    ) -> List[SuspiciousEvent]:
        """
        检测「关键医嘱但无病历记录」的断点

        对于关键类型的医嘱（如手术、检查、检验、治疗等），
        如果在合理时间范围内找不到对应的病历记录，则认为是可疑的。

        Args:
            patient_id: 可选，指定患者ID。为None时检测所有患者。

        Returns:
            可疑事件列表
        """
        suspicious_events = []
        patient_ids = [patient_id] if patient_id else self.timeline_engine.get_all_patient_ids()

        for pid in patient_ids:
            timeline = self.timeline_engine.get_patient_timeline(pid)
            order_events = [e for e in timeline if e.source_system == 'orders']

            for order in order_events:
                # 检查是否为关键医嘱类型
                order_type = order.key_data.get('item_name', '')
                is_critical = any(
                    ct in order_type for ct in self.CRITICAL_ORDER_TYPES
                )

                if not is_critical:
                    continue

                # 跳过已取消的医嘱
                if order.key_data.get('status') in ['已取消', '已作废', '取消']:
                    continue

                # 在时间线中查找对应的病历记录
                has_record = False
                medical_records = [e for e in timeline if e.source_system == 'medical_records']

                # 检查是否有与该医嘱类型相关的病历记录
                for record in medical_records:
                    record_type = record.key_data.get('record_type', '')
                    content = record.key_data.get('content_preview', '')

                    # 简单匹配：病历类型或内容中包含医嘱项目名
                    if (order_type in record_type or
                        order_type in content or
                        any(kw in content for kw in [order.key_data.get('item_name', '')])):
                        has_record = True
                        break

                if not has_record:
                    suspicious_events.append(SuspiciousEvent(
                        breakpoint_type=BreakpointType.ORDER_WITHOUT_MEDICAL_RECORD,
                        event_a=order,
                        event_b=None,
                        description=(
                            f"关键医嘱 {order.record_id}（{order_type}）"
                            f"执行时间为 {order.time.strftime('%Y-%m-%d %H:%M')}，"
                            f"但在时间线中找不到对应病历记录"
                        ),
                        confidence=0.75,
                        related_patient_id=pid,
                        related_order_id=order.record_id,
                    ))

        return suspicious_events

    def detect_time_inconsistency(
        self,
        patient_id: Optional[str] = None
    ) -> List[SuspiciousEvent]:
        """
        检测「时间顺序矛盾」的断点

        检查同一患者时间线中的事件顺序是否合理，
        例如：计费时间早于医嘱时间、病历记录时间早于医嘱执行时间等。

        Args:
            patient_id: 可选，指定患者ID。为None时检测所有患者。

        Returns:
            可疑事件列表
        """
        suspicious_events = []
        patient_ids = [patient_id] if patient_id else self.timeline_engine.get_all_patient_ids()

        for pid in patient_ids:
            timeline = self.timeline_engine.get_patient_timeline(pid)

            # 构建医嘱事件映射：order_id -> order_event
            order_events = {}
            for event in timeline:
                if event.source_system == 'orders':
                    order_events[event.record_id] = event

            # 检查每个计费事件
            for event in timeline:
                if event.source_system != 'billing':
                    continue

                order_id_ref = event.key_data.get('order_id_ref')
                if not order_id_ref:
                    continue

                # 找到对应的医嘱
                order_event = order_events.get(order_id_ref)
                if order_event and event.time < order_event.time:
                    # 计费时间早于医嘱时间
                    suspicious_events.append(SuspiciousEvent(
                        breakpoint_type=BreakpointType.TIME_INCONSISTENCY,
                        event_a=event,
                        event_b=order_event,
                        description=(
                            f"时间顺序矛盾：计费记录 {event.record_id} "
                            f"（时间:{event.time.strftime('%Y-%m-%d %H:%M')}）"
                            f"早于对应医嘱 {order_id_ref} "
                            f"（时间:{order_event.time.strftime('%Y-%m-%d %H:%M')}）"
                        ),
                        confidence=0.95,
                        related_patient_id=pid,
                        related_billing_id=event.record_id,
                        related_order_id=order_id_ref,
                        amount=event.key_data.get('total_price'),
                    ))

            # 检查病历记录时间矛盾
            for event in timeline:
                if event.source_system != 'medical_records':
                    continue

                record_time = event.time

                # 查找在病历记录之前的医嘱，看是否有矛盾
                for order_event in order_events.values():
                    # 如果病历记录比医嘱还早（且超过容差），认为是矛盾
                    if record_time < order_event.time - timedelta(minutes=self.DEFAULT_TIME_TOLERANCE_MINUTES):
                        suspicious_events.append(SuspiciousEvent(
                            breakpoint_type=BreakpointType.TIME_INCONSISTENCY,
                            event_a=event,
                            event_b=order_event,
                            description=(
                                f"时间顺序矛盾：病历记录 {event.record_id} "
                                f"（时间:{record_time.strftime('%Y-%m-%d %H:%M')}）"
                                f"早于对应医嘱 {order_event.record_id} "
                                f"（时间:{order_event.time.strftime('%Y-%m-%d %H:%M')}）"
                            ),
                            confidence=0.9,
                            related_patient_id=pid,
                            related_order_id=order_event.record_id,
                        ))
                        break  # 每个病历只报一次

        return suspicious_events

    def detect_all(self) -> DetectionReport:
        """
        执行所有断点检测

        Returns:
            DetectionReport 检测报告
        """
        import time
        start_time = time.time()

        # 执行所有检测
        billing_without_order = self.detect_billing_without_order()
        order_without_execution = self.detect_order_without_execution()
        order_without_medical_record = self.detect_order_without_medical_record()
        time_inconsistency = self.detect_time_inconsistency()

        # 汇总结果
        all_events = (
            billing_without_order +
            order_without_execution +
            order_without_medical_record +
            time_inconsistency
        )

        # 计算每个断点的优先级分数
        for event in all_events:
            event.priority_score = self.calculate_priority(event)

        # 按优先级分数从高到低排序
        all_events.sort(key=lambda x: x.priority_score, reverse=True)

        # 按类型分组（每组内也按优先级排序）
        breakpoints_by_type: Dict[BreakpointType, List[SuspiciousEvent]] = {
            BreakpointType.BILLING_WITHOUT_ORDER: billing_without_order,
            BreakpointType.ORDER_WITHOUT_EXECUTION: order_without_execution,
            BreakpointType.ORDER_WITHOUT_MEDICAL_RECORD: order_without_medical_record,
            BreakpointType.TIME_INCONSISTENCY: time_inconsistency,
        }

        # 每组内按优先级排序
        for bp_type in breakpoints_by_type:
            breakpoints_by_type[bp_type].sort(key=lambda x: x.priority_score, reverse=True)

        # 按患者分组
        breakpoints_by_patient: Dict[str, List[SuspiciousEvent]] = defaultdict(list)
        for event in all_events:
            breakpoints_by_patient[event.related_patient_id].append(event)

        # 每患者组内按优先级排序
        for patient_id in breakpoints_by_patient:
            breakpoints_by_patient[patient_id].sort(key=lambda x: x.priority_score, reverse=True)

        detection_time = time.time() - start_time

        return DetectionReport(
            total_patients=len(self.timeline_engine.get_all_patient_ids()),
            total_breakpoints=len(all_events),
            breakpoints_by_type=breakpoints_by_type,
            breakpoints_by_patient=breakpoints_by_patient,
            detection_time=detection_time,
            timeline_engine=self.timeline_engine,
        )

    def get_breakpoint_statistics(
        self,
        report: DetectionReport
    ) -> Dict[str, Any]:
        """
        获取断点统计信息

        Args:
            report: 检测报告

        Returns:
            统计信息字典
        """
        stats = report.get_summary()

        # 添加金额统计
        total_amount = 0.0
        for event in report.breakpoints_by_type.get(BreakpointType.BILLING_WITHOUT_ORDER, []):
            if event.amount:
                total_amount += event.amount

        stats['total_suspicious_amount'] = total_amount

        return stats