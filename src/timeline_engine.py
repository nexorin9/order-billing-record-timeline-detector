"""
时间线对齐引擎模块：将医嘱、计费、病历记录按患者ID和时间顺序对齐，重建患者时间线
"""

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional, Literal
from collections import defaultdict
from enum import Enum

from .data_models import OrderRecord, BillingRecord, MedicalRecord


class RiskLevel(Enum):
    """风险等级枚举"""
    HIGH = "高风险"
    MEDIUM = "中风险"
    LOW = "低风险"


@dataclass
class PatientSummary:
    """
    患者摘要数据类

    Attributes:
        patient_id: 患者ID
        hospital_days: 住院天数
        order_count: 医嘱数
        billing_count: 计费笔数
        medical_record_count: 病历记录数
        breakpoint_count: 断点数
        risk_level: 风险等级
        total_billing_amount: 总计费金额
        suspicious_billing_amount: 可疑计费金额
    """
    patient_id: str
    hospital_days: int
    order_count: int
    billing_count: int
    medical_record_count: int
    breakpoint_count: int
    risk_level: RiskLevel
    total_billing_amount: float
    suspicious_billing_amount: float

    def to_dict(self) -> Dict[str, Any]:
        """序列化为字典"""
        return {
            'patient_id': self.patient_id,
            'hospital_days': self.hospital_days,
            'order_count': self.order_count,
            'billing_count': self.billing_count,
            'medical_record_count': self.medical_record_count,
            'breakpoint_count': self.breakpoint_count,
            'risk_level': self.risk_level.value,
            'total_billing_amount': self.total_billing_amount,
            'suspicious_billing_amount': self.suspicious_billing_amount,
        }


@dataclass
class TimelineEvent:
    """
    时间线事件数据类

    Attributes:
        time: 事件发生时间
        source_system: 来源系统 ('orders', 'billing', 'medical_records')
        event_type: 事件类型
        record_id: 原始记录ID
        patient_id: 患者ID
        key_data: 关键数据字典
    """
    time: datetime
    source_system: Literal['orders', 'billing', 'medical_records']
    event_type: str
    record_id: str
    patient_id: str
    key_data: Dict[str, Any]

    def __lt__(self, other: 'TimelineEvent') -> bool:
        """按时间排序"""
        return self.time < other.time

    def __repr__(self) -> str:
        return (f"TimelineEvent(time={self.time}, source={self.source_system}, "
                f"type={self.event_type}, id={self.record_id})")


@dataclass
class TimelineStats:
    """
    时间线统计信息

    Attributes:
        total_patients: 总患者数
        total_events: 总事件数
        order_events: 医嘱事件数
        billing_events: 计费事件数
        medical_record_events: 病历事件数
        patient_event_counts: 每个患者的事件数量字典
    """
    total_patients: int
    total_events: int
    order_events: int
    billing_events: int
    medical_record_events: int
    patient_event_counts: Dict[str, int]


class TimelineEngine:
    """
    时间线对齐引擎

    将同一患者的所有医嘱、计费、病历记录按时间顺序排列，
    重建每患者的时间线，用于后续断点检测。
    """

    # 支持的日期时间格式列表
    DATETIME_FORMATS = [
        '%Y-%m-%d %H:%M:%S',
        '%Y-%m-%d %H:%M',
        '%Y-%m-%d %H',
        '%Y-%m-%d',
        '%Y/%m/%d %H:%M:%S',
        '%Y/%m/%d %H:%M',
        '%Y/%m/%d',
        '%Y%m%d %H:%M:%S',
        '%Y%m%d %H:%M',
        '%Y%m%d',
        '%Y%m%d %H%M%S',  # 紧凑格式：如 20240115 103000
    ]

    def __init__(
        self,
        orders: Optional[List[OrderRecord]] = None,
        billing: Optional[List[BillingRecord]] = None,
        medical_records: Optional[List[MedicalRecord]] = None
    ):
        """
        初始化时间线引擎

        Args:
            orders: 医嘱记录列表
            billing: 计费记录列表
            medical_records: 病历记录列表
        """
        self.orders: List[OrderRecord] = orders or []
        self.billing: List[BillingRecord] = billing or []
        self.medical_records: List[MedicalRecord] = medical_records or []

        # 按患者ID索引的缓存
        self._index: Dict[str, List[TimelineEvent]] = {}
        self._index_built: bool = False

    @staticmethod
    def parse_datetime(dt: Any) -> Optional[datetime]:
        """
        解析日期时间，支持多种格式

        Args:
            dt: 日期时间对象（datetime、str或其他）

        Returns:
            datetime 对象，解析失败返回 None
        """
        if dt is None:
            return None

        if isinstance(dt, datetime):
            return dt

        if isinstance(dt, str):
            # 先尝试 ISO 格式
            try:
                return datetime.fromisoformat(dt.replace('/', '-'))
            except ValueError:
                pass

            # 尝试多种格式
            for fmt in TimelineEngine.DATETIME_FORMATS:
                try:
                    return datetime.strptime(dt, fmt)
                except ValueError:
                    continue

        return None

    def build_index(self) -> None:
        """
        按 patient_id 建立索引

        将所有记录转换为 TimelineEvent 并按患者分组
        """
        self._index = defaultdict(list)

        # 转换医嘱记录
        for order in self.orders:
            event = TimelineEvent(
                time=order.order_time,
                source_system='orders',
                event_type=f"医嘱_{order.order_type}",
                record_id=order.order_id,
                patient_id=order.patient_id,
                key_data={
                    'item_name': order.item_name,
                    'item_code': order.item_code,
                    'status': order.status,
                    'department': order.department,
                    'doctor_id': order.doctor_id,
                    'total_price': None,  # 医嘱无金额
                }
            )
            self._index[order.patient_id].append(event)

        # 转换计费记录
        for billing in self.billing:
            event = TimelineEvent(
                time=billing.billing_time,
                source_system='billing',
                event_type=f"计费_{billing.billing_type or '一般'}" if billing.billing_type else '计费',
                record_id=billing.billing_id,
                patient_id=billing.patient_id,
                key_data={
                    'item_name': billing.item_name,
                    'item_code': billing.item_code,
                    'quantity': billing.quantity,
                    'unit_price': billing.unit_price,
                    'total_price': billing.total_price,
                    'order_id_ref': billing.order_id_ref,
                    'department': billing.department,
                }
            )
            self._index[billing.patient_id].append(event)

        # 转换病历记录
        for record in self.medical_records:
            event = TimelineEvent(
                time=record.record_time,
                source_system='medical_records',
                event_type=f"病历_{record.record_type}",
                record_id=record.record_id,
                patient_id=record.patient_id,
                key_data={
                    'content_preview': record.content[:100] if record.content else '',  # 截取前100字符
                    'author_department': record.author_department,
                    'author_id': record.author_id,
                    'record_status': record.record_status,
                    'diagnosis': record.diagnosis,
                }
            )
            self._index[record.patient_id].append(event)

        # 对每个患者的事件按时间排序
        for patient_id in self._index:
            self._index[patient_id].sort()

        self._index_built = True

    def _ensure_index(self) -> None:
        """确保索引已构建"""
        if not self._index_built:
            self.build_index()

    def get_patient_timeline(self, patient_id: str) -> List[TimelineEvent]:
        """
        获取指定患者的时间线事件列表

        Args:
            patient_id: 患者ID

        Returns:
            按时间排序的 TimelineEvent 列表
        """
        self._ensure_index()
        return self._index.get(patient_id, [])

    def get_all_patient_ids(self) -> List[str]:
        """
        获取所有有记录的患者ID列表

        Returns:
            患者ID列表（按ID排序）
        """
        self._ensure_index()
        return sorted(self._index.keys())

    def get_timeline_stats(self) -> TimelineStats:
        """
        获取时间线统计信息

        Returns:
            TimelineStats 对象，包含各项统计
        """
        self._ensure_index()

        patient_ids = list(self._index.keys())
        total_events = sum(len(events) for events in self._index.values())

        order_count = sum(
            1 for events in self._index.values()
            for e in events if e.source_system == 'orders'
        )
        billing_count = sum(
            1 for events in self._index.values()
            for e in events if e.source_system == 'billing'
        )
        medical_record_count = sum(
            1 for events in self._index.values()
            for e in events if e.source_system == 'medical_records'
        )

        patient_event_counts = {
            pid: len(events) for pid, events in self._index.items()
        }

        return TimelineStats(
            total_patients=len(patient_ids),
            total_events=total_events,
            order_events=order_count,
            billing_events=billing_count,
            medical_record_events=medical_record_count,
            patient_event_counts=patient_event_counts,
        )

    def get_events_by_type(
        self,
        patient_id: str,
        source_system: str
    ) -> List[TimelineEvent]:
        """
        获取指定患者在特定来源系统的事件

        Args:
            patient_id: 患者ID
            source_system: 来源系统 ('orders', 'billing', 'medical_records')

        Returns:
            符合条件的 TimelineEvent 列表
        """
        timeline = self.get_patient_timeline(patient_id)
        return [e for e in timeline if e.source_system == source_system]

    def get_events_in_timerange(
        self,
        patient_id: str,
        start_time: datetime,
        end_time: datetime
    ) -> List[TimelineEvent]:
        """
        获取指定患者在时间范围内的事件

        Args:
            patient_id: 患者ID
            start_time: 开始时间
            end_time: 结束时间

        Returns:
            符合条件的 TimelineEvent 列表
        """
        timeline = self.get_patient_timeline(patient_id)
        return [
            e for e in timeline
            if start_time <= e.time <= end_time
        ]

    def find_patients_with_gaps(
        self,
        gap_minutes: int = 30
    ) -> Dict[str, List[tuple]]:
        """
        查找时间线存在较大间隙的患者事件对

        Args:
            gap_minutes: 间隙阈值（分钟）

        Returns:
            字典 {patient_id: [(event_a, event_b, gap_minutes), ...]}
        """
        self._ensure_index()

        gaps = {}
        for patient_id in self.get_all_patient_ids():
            timeline = self.get_patient_timeline(patient_id)
            patient_gaps = []

            for i in range(len(timeline) - 1):
                event_a = timeline[i]
                event_b = timeline[i + 1]
                delta = (event_b.time - event_a.time).total_seconds() / 60

                if delta >= gap_minutes:
                    patient_gaps.append((event_a, event_b, delta))

            if patient_gaps:
                gaps[patient_id] = patient_gaps

        return gaps

    def get_patient_summary(
        self,
        patient_id: str,
        breakpoint_count: int = 0,
        suspicious_billing_amount: float = 0.0
    ) -> PatientSummary:
        """
        获取指定患者的摘要信息

        Args:
            patient_id: 患者ID
            breakpoint_count: 该患者的断点数（由检测器提供）
            suspicious_billing_amount: 该患者涉及的可疑计费金额

        Returns:
            PatientSummary 对象
        """
        self._ensure_index()
        timeline = self.get_patient_timeline(patient_id)

        if not timeline:
            return PatientSummary(
                patient_id=patient_id,
                hospital_days=0,
                order_count=0,
                billing_count=0,
                medical_record_count=0,
                breakpoint_count=breakpoint_count,
                risk_level=RiskLevel.LOW,
                total_billing_amount=0.0,
                suspicious_billing_amount=suspicious_billing_amount,
            )

        # 统计各类事件数量
        order_count = sum(1 for e in timeline if e.source_system == 'orders')
        billing_count = sum(1 for e in timeline if e.source_system == 'billing')
        medical_record_count = sum(1 for e in timeline if e.source_system == 'medical_records')

        # 计算住院天数（最早事件到最后事件）
        if len(timeline) >= 2:
            first_time = timeline[0].time
            last_time = timeline[-1].time
            hospital_days = (last_time - first_time).days + 1
        else:
            hospital_days = 1

        # 计算总计费金额
        total_billing_amount = 0.0
        for event in timeline:
            if event.source_system == 'billing':
                amount = event.key_data.get('total_price')
                if amount:
                    total_billing_amount += float(amount)

        # 计算风险等级
        # 风险等级基于：断点数量、断点类型（金额越大风险越高）
        risk_score = breakpoint_count * 10  # 每个断点10分

        # 金额因子：可疑金额超过一定阈值增加风险
        if suspicious_billing_amount >= 5000:
            risk_score += 20
        elif suspicious_billing_amount >= 1000:
            risk_score += 10
        elif suspicious_billing_amount > 0:
            risk_score += 5

        # 根据风险分数确定风险等级
        if risk_score >= 30:
            risk_level = RiskLevel.HIGH
        elif risk_score >= 15:
            risk_level = RiskLevel.MEDIUM
        else:
            risk_level = RiskLevel.LOW

        return PatientSummary(
            patient_id=patient_id,
            hospital_days=hospital_days,
            order_count=order_count,
            billing_count=billing_count,
            medical_record_count=medical_record_count,
            breakpoint_count=breakpoint_count,
            risk_level=risk_level,
            total_billing_amount=total_billing_amount,
            suspicious_billing_amount=suspicious_billing_amount,
        )
