"""
数据模型单元测试
测试 OrderRecord, BillingRecord, MedicalRecord 的序列化/反序列化
"""

import pytest
from datetime import datetime

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src.data_models import OrderRecord, BillingRecord, MedicalRecord


class TestOrderRecord:
    """OrderRecord 类的单元测试"""

    def test_create_order_record(self):
        """测试创建医嘱记录"""
        order = OrderRecord(
            patient_id='P001',
            order_id='ORD001',
            order_time=datetime(2024, 1, 15, 10, 30),
            order_type='检查',
            item_name='血常规',
            item_code='CBC001',
            status='已执行',
            department='检验科',
            doctor_id='D001',
            department_code='DPT001',
            notes='常规检查'
        )

        assert order.patient_id == 'P001'
        assert order.order_id == 'ORD001'
        assert order.order_time == datetime(2024, 1, 15, 10, 30)
        assert order.order_type == '检查'
        assert order.item_name == '血常规'
        assert order.item_code == 'CBC001'
        assert order.status == '已执行'
        assert order.department == '检验科'
        assert order.doctor_id == 'D001'
        assert order.department_code == 'DPT001'
        assert order.notes == '常规检查'

    def test_order_record_to_dict(self):
        """测试医嘱记录序列化为字典"""
        order = OrderRecord(
            patient_id='P001',
            order_id='ORD001',
            order_time=datetime(2024, 1, 15, 10, 30),
            order_type='检查',
            item_name='血常规',
            item_code='CBC001',
            status='已执行',
            department='检验科'
        )

        data = order.to_dict()

        assert isinstance(data, dict)
        assert data['patient_id'] == 'P001'
        assert data['order_id'] == 'ORD001'
        assert data['order_time'] == '2024-01-15T10:30:00'
        assert data['order_type'] == '检查'
        assert data['item_name'] == '血常规'
        assert data['item_code'] == 'CBC001'
        assert data['status'] == '已执行'
        assert data['department'] == '检验科'

    def test_order_record_from_dict(self):
        """测试从字典反序列化医嘱记录"""
        data = {
            'patient_id': 'P002',
            'order_id': 'ORD002',
            'order_time': '2024-01-15T11:00:00',
            'order_type': '药品',
            'item_name': '阿司匹林',
            'item_code': 'MED001',
            'status': '待执行',
            'department': '药房',
            'doctor_id': 'D002'
        }

        order = OrderRecord.from_dict(data)

        assert order.patient_id == 'P002'
        assert order.order_id == 'ORD002'
        assert order.order_time == datetime(2024, 1, 15, 11, 0)
        assert order.order_type == '药品'
        assert order.item_name == '阿司匹林'
        assert order.status == '待执行'

    def test_order_record_from_dict_with_slash_date(self):
        """测试从字典反序列化医嘱记录（斜杠日期格式）"""
        data = {
            'patient_id': 'P003',
            'order_id': 'ORD003',
            'order_time': '2024/01/15 14:30:00',
            'order_type': '检验',
            'item_name': '尿常规',
            'item_code': 'UA001',
            'status': '已执行',
            'department': '检验科'
        }

        order = OrderRecord.from_dict(data)

        assert order.patient_id == 'P003'
        assert order.order_time == datetime(2024, 1, 15, 14, 30)

    def test_order_record_from_dict_missing_optional_fields(self):
        """测试从字典反序列化（可选字段缺失）"""
        data = {
            'patient_id': 'P004',
            'order_id': 'ORD004',
            'order_time': '2024-01-15T15:00:00',
        }

        order = OrderRecord.from_dict(data)

        assert order.patient_id == 'P004'
        assert order.order_id == 'ORD004'
        assert order.order_type == ''  # 默认空字符串
        assert order.item_name == ''  # 默认空字符串
        assert order.doctor_id is None  # 默认 None

    def test_order_record_repr(self):
        """测试医嘱记录 repr"""
        order = OrderRecord(
            patient_id='P001',
            order_id='ORD001',
            order_time=datetime(2024, 1, 15, 10, 30),
            order_type='检查',
            item_name='血常规',
            item_code='CBC001',
            status='已执行',
            department='检验科'
        )

        repr_str = repr(order)

        assert 'ORD001' in repr_str
        assert 'P001' in repr_str
        assert '血常规' in repr_str

    def test_order_record_roundtrip(self):
        """测试医嘱记录序列化/反序列化往返"""
        original = OrderRecord(
            patient_id='P005',
            order_id='ORD005',
            order_time=datetime(2024, 1, 15, 16, 0),
            order_type='手术',
            item_name='腹腔镜手术',
            item_code='SUR001',
            status='已执行',
            department='外科',
            doctor_id='D003',
            notes='手术顺利'
        )

        # 序列化 -> 反序列化
        data = original.to_dict()
        restored = OrderRecord.from_dict(data)

        assert restored.patient_id == original.patient_id
        assert restored.order_id == original.order_id
        assert restored.order_time == original.order_time
        assert restored.order_type == original.order_type
        assert restored.item_name == original.item_name
        assert restored.status == original.status
        assert restored.department == original.department
        assert restored.doctor_id == original.doctor_id


class TestBillingRecord:
    """BillingRecord 类的单元测试"""

    def test_create_billing_record(self):
        """测试创建计费记录"""
        billing = BillingRecord(
            patient_id='P001',
            billing_id='BILL001',
            billing_time=datetime(2024, 1, 15, 10, 35),
            item_name='血常规',
            item_code='CBC001',
            quantity=1.0,
            unit_price=25.0,
            total_price=25.0,
            order_id_ref='ORD001',
            department='检验科',
            operator_id='OP001',
            billing_type='检查费',
            notes='常规检查'
        )

        assert billing.patient_id == 'P001'
        assert billing.billing_id == 'BILL001'
        assert billing.billing_time == datetime(2024, 1, 15, 10, 35)
        assert billing.item_name == '血常规'
        assert billing.quantity == 1.0
        assert billing.unit_price == 25.0
        assert billing.total_price == 25.0
        assert billing.order_id_ref == 'ORD001'
        assert billing.operator_id == 'OP001'
        assert billing.billing_type == '检查费'

    def test_billing_record_to_dict(self):
        """测试计费记录序列化为字典"""
        billing = BillingRecord(
            patient_id='P001',
            billing_id='BILL001',
            billing_time=datetime(2024, 1, 15, 10, 35),
            item_name='血常规',
            item_code='CBC001',
            quantity=1.0,
            unit_price=25.0,
            total_price=25.0
        )

        data = billing.to_dict()

        assert isinstance(data, dict)
        assert data['patient_id'] == 'P001'
        assert data['billing_id'] == 'BILL001'
        assert data['billing_time'] == '2024-01-15T10:35:00'
        assert data['item_name'] == '血常规'
        assert data['quantity'] == 1.0
        assert data['unit_price'] == 25.0
        assert data['total_price'] == 25.0

    def test_billing_record_from_dict(self):
        """测试从字典反序列化计费记录"""
        data = {
            'patient_id': 'P002',
            'billing_id': 'BILL002',
            'billing_time': '2024-01-15T11:05:00',
            'item_name': '心电图',
            'item_code': 'ECG001',
            'quantity': 1,
            'unit_price': 30.0,
            'total_price': 30.0,
            'order_id_ref': 'ORD002',
            'department': '心内科'
        }

        billing = BillingRecord.from_dict(data)

        assert billing.patient_id == 'P002'
        assert billing.billing_id == 'BILL002'
        assert billing.billing_time == datetime(2024, 1, 15, 11, 5)
        assert billing.item_name == '心电图'
        assert billing.quantity == 1.0
        assert billing.total_price == 30.0

    def test_billing_record_from_dict_with_slash_date(self):
        """测试从字典反序列化计费记录（斜杠日期格式）"""
        data = {
            'patient_id': 'P003',
            'billing_id': 'BILL003',
            'billing_time': '2024/01/15 14:30:00',
            'item_name': 'CT扫描',
            'item_code': 'CT001',
            'quantity': 1,
            'unit_price': 300.0,
            'total_price': 300.0
        }

        billing = BillingRecord.from_dict(data)

        assert billing.patient_id == 'P003'
        assert billing.billing_time == datetime(2024, 1, 15, 14, 30)

    def test_billing_record_from_dict_missing_optional_fields(self):
        """测试从字典反序列化（可选字段缺失）"""
        data = {
            'patient_id': 'P004',
            'billing_id': 'BILL004',
            'billing_time': '2024-01-15T15:00:00',
        }

        billing = BillingRecord.from_dict(data)

        assert billing.patient_id == 'P004'
        assert billing.billing_id == 'BILL004'
        assert billing.item_name == ''  # 默认空字符串
        assert billing.quantity == 0.0  # 默认 0.0
        assert billing.unit_price == 0.0  # 默认 0.0
        assert billing.order_id_ref is None  # 默认 None

    def test_billing_record_repr(self):
        """测试计费记录 repr"""
        billing = BillingRecord(
            patient_id='P001',
            billing_id='BILL001',
            billing_time=datetime(2024, 1, 15, 10, 35),
            item_name='血常规',
            item_code='CBC001',
            quantity=1.0,
            unit_price=25.0,
            total_price=25.0
        )

        repr_str = repr(billing)

        assert 'BILL001' in repr_str
        assert 'P001' in repr_str
        assert '血常规' in repr_str
        assert '25.0' in repr_str

    def test_billing_record_roundtrip(self):
        """测试计费记录序列化/反序列化往返"""
        original = BillingRecord(
            patient_id='P005',
            billing_id='BILL005',
            billing_time=datetime(2024, 1, 15, 16, 30),
            item_name='MRI扫描',
            item_code='MRI001',
            quantity=1.0,
            unit_price=800.0,
            total_price=800.0,
            order_id_ref='ORD005',
            department='放射科',
            operator_id='OP002',
            billing_type='检查费'
        )

        # 序列化 -> 反序列化
        data = original.to_dict()
        restored = BillingRecord.from_dict(data)

        assert restored.patient_id == original.patient_id
        assert restored.billing_id == original.billing_id
        assert restored.billing_time == original.billing_time
        assert restored.item_name == original.item_name
        assert restored.quantity == original.quantity
        assert restored.unit_price == original.unit_price
        assert restored.total_price == original.total_price
        assert restored.order_id_ref == original.order_id_ref
        assert restored.department == original.department


class TestMedicalRecord:
    """MedicalRecord 类的单元测试"""

    def test_create_medical_record(self):
        """测试创建病历记录"""
        record = MedicalRecord(
            patient_id='P001',
            record_id='REC001',
            record_time=datetime(2024, 1, 15, 10, 40),
            record_type='入院记录',
            content='患者因咳嗽发热3天就诊...',
            author_department='呼吸科',
            author_id='D001',
            record_status='已完成',
            diagnosis='上呼吸道感染',
            notes='患者要求出院'
        )

        assert record.patient_id == 'P001'
        assert record.record_id == 'REC001'
        assert record.record_time == datetime(2024, 1, 15, 10, 40)
        assert record.record_type == '入院记录'
        assert record.content == '患者因咳嗽发热3天就诊...'
        assert record.author_department == '呼吸科'
        assert record.author_id == 'D001'
        assert record.record_status == '已完成'
        assert record.diagnosis == '上呼吸道感染'

    def test_medical_record_to_dict(self):
        """测试病历记录序列化为字典"""
        record = MedicalRecord(
            patient_id='P001',
            record_id='REC001',
            record_time=datetime(2024, 1, 15, 10, 40),
            record_type='入院记录',
            content='患者因咳嗽发热3天就诊...',
            author_department='呼吸科'
        )

        data = record.to_dict()

        assert isinstance(data, dict)
        assert data['patient_id'] == 'P001'
        assert data['record_id'] == 'REC001'
        assert data['record_time'] == '2024-01-15T10:40:00'
        assert data['record_type'] == '入院记录'
        assert data['content'] == '患者因咳嗽发热3天就诊...'
        assert data['author_department'] == '呼吸科'

    def test_medical_record_from_dict(self):
        """测试从字典反序列化病历记录"""
        data = {
            'patient_id': 'P002',
            'record_id': 'REC002',
            'record_time': '2024-01-15T11:10:00',
            'record_type': '病程记录',
            'content': '患者服药后症状缓解...',
            'author_department': '内科',
            'author_id': 'D002',
            'record_status': '已完成',
            'diagnosis': '急性胃炎'
        }

        record = MedicalRecord.from_dict(data)

        assert record.patient_id == 'P002'
        assert record.record_id == 'REC002'
        assert record.record_time == datetime(2024, 1, 15, 11, 10)
        assert record.record_type == '病程记录'
        assert record.content == '患者服药后症状缓解...'
        assert record.diagnosis == '急性胃炎'

    def test_medical_record_from_dict_with_slash_date(self):
        """测试从字典反序列化病历记录（斜杠日期格式）"""
        data = {
            'patient_id': 'P003',
            'record_id': 'REC003',
            'record_time': '2024/01/15 14:30:00',
            'record_type': '出院记录',
            'content': '患者康复出院...',
            'author_department': '外科'
        }

        record = MedicalRecord.from_dict(data)

        assert record.patient_id == 'P003'
        assert record.record_time == datetime(2024, 1, 15, 14, 30)

    def test_medical_record_from_dict_missing_optional_fields(self):
        """测试从字典反序列化（可选字段缺失）"""
        data = {
            'patient_id': 'P004',
            'record_id': 'REC004',
            'record_time': '2024-01-15T15:00:00',
        }

        record = MedicalRecord.from_dict(data)

        assert record.patient_id == 'P004'
        assert record.record_id == 'REC004'
        assert record.record_type == ''  # 默认空字符串
        assert record.content == ''  # 默认空字符串
        assert record.author_id is None  # 默认 None

    def test_medical_record_repr(self):
        """测试病历记录 repr"""
        record = MedicalRecord(
            patient_id='P001',
            record_id='REC001',
            record_time=datetime(2024, 1, 15, 10, 40),
            record_type='入院记录',
            content='患者因咳嗽发热3天就诊...',
            author_department='呼吸科'
        )

        repr_str = repr(record)

        assert 'REC001' in repr_str
        assert 'P001' in repr_str
        assert '入院记录' in repr_str

    def test_medical_record_roundtrip(self):
        """测试病历记录序列化/反序列化往返"""
        original = MedicalRecord(
            patient_id='P005',
            record_id='REC005',
            record_time=datetime(2024, 1, 15, 16, 30),
            record_type='手术记录',
            content='腹腔镜探查术...',
            author_department='外科',
            author_id='D003',
            record_status='已完成',
            diagnosis='胆囊炎',
            notes='手术顺利'
        )

        # 序列化 -> 反序列化
        data = original.to_dict()
        restored = MedicalRecord.from_dict(data)

        assert restored.patient_id == original.patient_id
        assert restored.record_id == original.record_id
        assert restored.record_time == original.record_time
        assert restored.record_type == original.record_type
        assert restored.content == original.content
        assert restored.author_department == original.author_department
        assert restored.author_id == original.author_id
        assert restored.diagnosis == original.diagnosis


class TestDataModelEdgeCases:
    """数据模型边界情况测试"""

    def test_order_record_with_special_characters_in_item_name(self):
        """测试医嘱项目名称含特殊字符"""
        order = OrderRecord(
            patient_id='P001',
            order_id='ORD001',
            order_time=datetime(2024, 1, 15, 10, 0),
            order_type='检查',
            item_name='CT增强扫描（含造影剂）',
            item_code='CT-E001',
            status='已执行',
            department='放射科'
        )

        data = order.to_dict()
        restored = OrderRecord.from_dict(data)

        assert restored.item_name == 'CT增强扫描（含造影剂）'

    def test_billing_record_with_none_order_ref(self):
        """测试计费记录无关联医嘱ID"""
        billing = BillingRecord(
            patient_id='P001',
            billing_id='BILL001',
            billing_time=datetime(2024, 1, 15, 10, 5),
            item_name='自费项目',
            item_code='SELF001',
            quantity=1.0,
            unit_price=100.0,
            total_price=100.0,
            order_id_ref=None,  # 无关联医嘱
            department='特需门诊'
        )

        assert billing.order_id_ref is None

        data = billing.to_dict()
        restored = BillingRecord.from_dict(data)

        assert restored.order_id_ref is None

    def test_medical_record_with_long_content(self):
        """测试病历内容很长的情况"""
        # '患者主诉：' = 6 字符, '病史详情。' = 5 字符 * 2000 = 10000 + 6 = 10006 字符
        long_content = '患者主诉：' + '病史详情。' * 2000

        record = MedicalRecord(
            patient_id='P001',
            record_id='REC001',
            record_time=datetime(2024, 1, 15, 10, 0),
            record_type='病程记录',
            content=long_content,
            author_department='内科'
        )

        data = record.to_dict()
        restored = MedicalRecord.from_dict(data)

        assert restored.content == long_content
        assert len(restored.content) > 10000


if __name__ == '__main__':
    pytest.main([__file__, '-v'])