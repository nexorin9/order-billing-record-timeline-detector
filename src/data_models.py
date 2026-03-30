"""
数据模型模块：定义医嘱、计费、病历记录的核心数据结构
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional, Dict, Any, List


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
        # 先尝试 ISO 格式（标准格式）
        try:
            return datetime.fromisoformat(dt.replace('/', '-'))
        except ValueError:
            pass

        # 尝试多种格式
        for fmt in DATETIME_FORMATS:
            try:
                return datetime.strptime(dt, fmt)
            except ValueError:
                continue

    return None


@dataclass
class OrderRecord:
    """医嘱记录数据模型"""
    patient_id: str
    order_id: str
    order_time: datetime
    order_type: str
    item_name: str
    item_code: str
    status: str
    department: str
    doctor_id: Optional[str] = None
    department_code: Optional[str] = None
    notes: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        """序列化为字典"""
        return {
            'patient_id': self.patient_id,
            'order_id': self.order_id,
            'order_time': self.order_time.isoformat() if isinstance(self.order_time, datetime) else self.order_time,
            'order_type': self.order_type,
            'item_name': self.item_name,
            'item_code': self.item_code,
            'status': self.status,
            'department': self.department,
            'doctor_id': self.doctor_id,
            'department_code': self.department_code,
            'notes': self.notes,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'OrderRecord':
        """从字典反序列化"""
        order_time = parse_datetime(data.get('order_time'))
        return cls(
            patient_id=data.get('patient_id', ''),
            order_id=data.get('order_id', ''),
            order_time=order_time,
            order_type=data.get('order_type', ''),
            item_name=data.get('item_name', ''),
            item_code=data.get('item_code', ''),
            status=data.get('status', ''),
            department=data.get('department', ''),
            doctor_id=data.get('doctor_id'),
            department_code=data.get('department_code'),
            notes=data.get('notes'),
        )

    def __repr__(self) -> str:
        return (f"OrderRecord(order_id={self.order_id}, patient_id={self.patient_id}, "
                f"item_name={self.item_name}, order_time={self.order_time})")


@dataclass
class BillingRecord:
    """计费记录数据模型"""
    patient_id: str
    billing_id: str
    billing_time: datetime
    item_name: str
    item_code: str
    quantity: float
    unit_price: float
    total_price: float
    order_id_ref: Optional[str] = None
    department: Optional[str] = None
    operator_id: Optional[str] = None
    billing_type: Optional[str] = None
    notes: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        """序列化为字典"""
        return {
            'patient_id': self.patient_id,
            'billing_id': self.billing_id,
            'billing_time': self.billing_time.isoformat() if isinstance(self.billing_time, datetime) else self.billing_time,
            'item_name': self.item_name,
            'item_code': self.item_code,
            'quantity': self.quantity,
            'unit_price': self.unit_price,
            'total_price': self.total_price,
            'order_id_ref': self.order_id_ref,
            'department': self.department,
            'operator_id': self.operator_id,
            'billing_type': self.billing_type,
            'notes': self.notes,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'BillingRecord':
        """从字典反序列化"""
        billing_time = parse_datetime(data.get('billing_time'))
        return cls(
            patient_id=data.get('patient_id', ''),
            billing_id=data.get('billing_id', ''),
            billing_time=billing_time,
            item_name=data.get('item_name', ''),
            item_code=data.get('item_code', ''),
            quantity=float(data.get('quantity', 0) or 0),
            unit_price=float(data.get('unit_price', 0) or 0),
            total_price=float(data.get('total_price', 0) or 0),
            order_id_ref=data.get('order_id_ref'),
            department=data.get('department'),
            operator_id=data.get('operator_id'),
            billing_type=data.get('billing_type'),
            notes=data.get('notes'),
        )

    def __repr__(self) -> str:
        return (f"BillingRecord(billing_id={self.billing_id}, patient_id={self.patient_id}, "
                f"item_name={self.item_name}, total_price={self.total_price})")


@dataclass
class MedicalRecord:
    """病历记录数据模型"""
    patient_id: str
    record_id: str
    record_time: datetime
    record_type: str
    content: str
    author_department: str
    author_id: Optional[str] = None
    record_status: Optional[str] = None
    diagnosis: Optional[str] = None
    notes: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        """序列化为字典"""
        return {
            'patient_id': self.patient_id,
            'record_id': self.record_id,
            'record_time': self.record_time.isoformat() if isinstance(self.record_time, datetime) else self.record_time,
            'record_type': self.record_type,
            'content': self.content,
            'author_department': self.author_department,
            'author_id': self.author_id,
            'record_status': self.record_status,
            'diagnosis': self.diagnosis,
            'notes': self.notes,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'MedicalRecord':
        """从字典反序列化"""
        record_time = parse_datetime(data.get('record_time'))
        return cls(
            patient_id=data.get('patient_id', ''),
            record_id=data.get('record_id', ''),
            record_time=record_time,
            record_type=data.get('record_type', ''),
            content=data.get('content', ''),
            author_department=data.get('author_department', ''),
            author_id=data.get('author_id'),
            record_status=data.get('record_status'),
            diagnosis=data.get('diagnosis'),
            notes=data.get('notes'),
        )

    def __repr__(self) -> str:
        return (f"MedicalRecord(record_id={self.record_id}, patient_id={self.patient_id}, "
                f"record_type={self.record_type}, record_time={self.record_time})")
