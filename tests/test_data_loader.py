"""
数据加载器测试模块
"""

import json
import os
import tempfile
from datetime import datetime

import pandas as pd
import pytest

from src.data_loader import DataLoader
from src.data_models import OrderRecord, BillingRecord, MedicalRecord


class TestDataLoader:
    """测试DataLoader类"""

    def setup_method(self):
        """每个测试方法前创建临时目录"""
        self.temp_dir = tempfile.mkdtemp()

    def _create_csv_file(self, data: list, filename: str) -> str:
        """创建临时CSV文件"""
        path = os.path.join(self.temp_dir, filename)
        df = pd.DataFrame(data)
        df.to_csv(path, index=False)
        return path

    def _create_excel_file(self, data: list, filename: str) -> str:
        """创建临时Excel文件"""
        path = os.path.join(self.temp_dir, filename)
        df = pd.DataFrame(data)
        df.to_excel(path, index=False)
        return path

    def _create_json_file(self, data: list, filename: str) -> str:
        """创建临时JSON文件"""
        path = os.path.join(self.temp_dir, filename)
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False)
        return path

    def test_infer_file_type_csv(self):
        """测试CSV文件类型推断"""
        loader = DataLoader()
        assert loader._infer_file_type('test.csv') == 'csv'

    def test_infer_file_type_excel(self):
        """测试Excel文件类型推断"""
        loader = DataLoader()
        assert loader._infer_file_type('test.xlsx') == 'excel'
        assert loader._infer_file_type('test.xls') == 'excel'

    def test_infer_file_type_json(self):
        """测试JSON文件类型推断"""
        loader = DataLoader()
        assert loader._infer_file_type('test.json') == 'json'

    def test_infer_file_type_unsupported(self):
        """测试不支持的文件类型"""
        loader = DataLoader()
        with pytest.raises(ValueError, match="不支持的文件类型"):
            loader._infer_file_type('test.txt')

    def test_load_orders_from_csv(self):
        """测试从CSV加载医嘱数据"""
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
                'order_time': '2024-01-15 11:00:00',
                'order_type': '药品',
                'item_name': '阿司匹林',
                'item_code': 'MED001',
                'status': '已执行',
                'department': '药房'
            }
        ]
        csv_path = self._create_csv_file(orders_data, 'orders.csv')

        loader = DataLoader()
        orders = loader.load_orders(csv_path)

        assert len(orders) == 2
        assert all(isinstance(o, OrderRecord) for o in orders)
        assert orders[0].patient_id == 'P001'
        assert orders[0].order_id == 'ORD001'
        assert orders[0].item_name == '血常规'

    def test_load_billing_from_csv(self):
        """测试从CSV加载计费数据"""
        billing_data = [
            {
                'patient_id': 'P001',
                'billing_id': 'BILL001',
                'billing_time': '2024-01-15 10:35:00',
                'item_name': '血常规',
                'item_code': 'CBC001',
                'quantity': 1,
                'unit_price': 25.0,
                'total_price': 25.0,
                'order_id_ref': 'ORD001',
                'department': '检验科'
            }
        ]
        csv_path = self._create_csv_file(billing_data, 'billing.csv')

        loader = DataLoader()
        billing = loader.load_billing(csv_path)

        assert len(billing) == 1
        assert all(isinstance(b, BillingRecord) for b in billing)
        assert billing[0].patient_id == 'P001'
        assert billing[0].total_price == 25.0

    def test_load_medical_records_from_csv(self):
        """测试从CSV加载病历数据"""
        records_data = [
            {
                'patient_id': 'P001',
                'record_id': 'REC001',
                'record_time': '2024-01-15 10:40:00',
                'record_type': '入院记录',
                'content': '患者因咳嗽就诊...',
                'author_department': '呼吸科'
            }
        ]
        csv_path = self._create_csv_file(records_data, 'records.csv')

        loader = DataLoader()
        records = loader.load_medical_records(csv_path)

        assert len(records) == 1
        assert all(isinstance(r, MedicalRecord) for r in records)
        assert records[0].patient_id == 'P001'
        assert records[0].record_type == '入院记录'

    def test_load_orders_from_excel(self):
        """测试从Excel加载医嘱数据"""
        orders_data = [
            {
                'patient_id': 'P002',
                'order_id': 'ORD003',
                'order_time': '2024-01-16 09:00:00',
                'order_type': '检查',
                'item_name': '心电图',
                'item_code': 'ECG001',
                'status': '已执行',
                'department': '心内科'
            }
        ]
        excel_path = self._create_excel_file(orders_data, 'orders.xlsx')

        loader = DataLoader()
        orders = loader.load_orders(excel_path)

        assert len(orders) == 1
        assert orders[0].order_id == 'ORD003'

    def test_load_orders_from_json(self):
        """测试从JSON加载医嘱数据"""
        orders_data = [
            {
                'patient_id': 'P003',
                'order_id': 'ORD004',
                'order_time': '2024-01-17 14:00:00',
                'order_type': '检验',
                'item_name': '尿常规',
                'item_code': 'UA001',
                'status': '待执行',
                'department': '检验科'
            }
        ]
        json_path = self._create_json_file(orders_data, 'orders.json')

        loader = DataLoader()
        orders = loader.load_orders(json_path)

        assert len(orders) == 1
        assert orders[0].patient_id == 'P003'

    def test_load_orders_from_json_dict_format(self):
        """测试从JSON加载医嘱数据（字典格式）"""
        data = {
            'orders': [
                {
                    'patient_id': 'P004',
                    'order_id': 'ORD005',
                    'order_time': '2024-01-18 10:00:00',
                    'order_type': '检查',
                    'item_name': 'CT',
                    'item_code': 'CT001',
                    'status': '已执行',
                    'department': '放射科'
                }
            ]
        }
        path = os.path.join(self.temp_dir, 'orders_dict.json')
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(data, f)

        loader = DataLoader()
        orders = loader.load_orders(path)

        assert len(orders) == 1
        assert orders[0].order_id == 'ORD005'

    def test_load_with_column_mapping(self):
        """测试列名映射功能"""
        orders_data = [
            {
                '患者ID': 'P005',
                '医嘱ID': 'ORD006',
                '时间': '2024-01-19 08:00:00',
                '类型': '药品',
                '项目名称': '头孢',
                '项目代码': 'CEF001',
                '状态': '已执行',
                '科室': '药房'
            }
        ]
        csv_path = self._create_csv_file(orders_data, 'orders_mapping.csv')

        mapping = {
            'orders': {
                '患者ID': 'patient_id',
                '医嘱ID': 'order_id',
                '时间': 'order_time',
                '类型': 'order_type',
                '项目名称': 'item_name',
                '项目代码': 'item_code',
                '状态': 'status',
                '科室': 'department'
            }
        }

        loader = DataLoader(column_mapping=mapping)
        orders = loader.load_orders(csv_path)

        assert len(orders) == 1
        assert orders[0].patient_id == 'P005'
        assert orders[0].order_id == 'ORD006'

    def test_load_orders_file_not_found(self):
        """测试文件不存在时的错误处理"""
        loader = DataLoader()
        with pytest.raises(FileNotFoundError):
            loader.load_orders('/nonexistent/path/orders.csv')

    def test_load_all(self):
        """测试批量加载功能"""
        orders_data = [{'patient_id': 'P001', 'order_id': 'ORD001', 'order_time': '2024-01-15 10:00:00',
                        'order_type': '检查', 'item_name': '血常规', 'item_code': 'CBC001',
                        'status': '已执行', 'department': '检验科'}]
        billing_data = [{'patient_id': 'P001', 'billing_id': 'BILL001', 'billing_time': '2024-01-15 10:05:00',
                         'item_name': '血常规', 'item_code': 'CBC001', 'quantity': 1,
                         'unit_price': 25.0, 'total_price': 25.0, 'order_id_ref': 'ORD001'}]
        records_data = [{'patient_id': 'P001', 'record_id': 'REC001', 'record_time': '2024-01-15 10:10:00',
                        'record_type': '病程记录', 'content': '患者检查完成', 'author_department': '检验科'}]

        orders_path = self._create_csv_file(orders_data, 'orders.csv')
        billing_path = self._create_csv_file(billing_data, 'billing.csv')
        records_path = self._create_csv_file(records_data, 'records.csv')

        loader = DataLoader()
        orders, billing, records = loader.load_all(orders_path, billing_path, records_path)

        assert len(orders) == 1
        assert len(billing) == 1
        assert len(records) == 1

    def test_load_all_partial(self):
        """测试批量加载（部分数据）"""
        orders_data = [{'patient_id': 'P001', 'order_id': 'ORD001', 'order_time': '2024-01-15 10:00:00',
                        'order_type': '检查', 'item_name': '血常规', 'item_code': 'CBC001',
                        'status': '已执行', 'department': '检验科'}]

        orders_path = self._create_csv_file(orders_data, 'orders.csv')

        loader = DataLoader()
        orders, billing, records = loader.load_all(orders_path=orders_path)

        assert len(orders) == 1
        assert len(billing) == 0
        assert len(records) == 0

    def test_load_billing_from_json_dict_format(self):
        """测试从JSON加载计费数据（字典格式）"""
        data = {
            'billing': [
                {
                    'patient_id': 'P006',
                    'billing_id': 'BILL006',
                    'billing_time': '2024-01-18 10:00:00',
                    'item_name': '血糖检测',
                    'item_code': 'GLU001',
                    'quantity': 1,
                    'unit_price': 15.0,
                    'total_price': 15.0,
                    'order_id_ref': 'ORD010',
                    'department': '内分泌科',
                    'operator_id': 'OP006',
                    'billing_type': '检查'
                }
            ]
        }
        path = os.path.join(self.temp_dir, 'billing_dict.json')
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(data, f)

        loader = DataLoader()
        billing = loader.load_billing(path)

        assert len(billing) == 1
        assert billing[0].billing_id == 'BILL006'
        assert billing[0].total_price == 15.0

    def test_load_medical_records_from_json_dict_format(self):
        """测试从JSON加载病历数据（字典格式）"""
        data = {
            'medical_records': [
                {
                    'patient_id': 'P007',
                    'record_id': 'REC007',
                    'record_time': '2024-01-19 09:00:00',
                    'record_type': '入院记录',
                    'content': '患者因纳差乏力半月入院。',
                    'author_department': '消化科',
                    'author_id': 'D008',
                    'record_status': '完成',
                    'diagnosis': '肝功能异常'
                }
            ]
        }
        path = os.path.join(self.temp_dir, 'records_dict.json')
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(data, f)

        loader = DataLoader()
        records = loader.load_medical_records(path)

        assert len(records) == 1
        assert records[0].record_id == 'REC007'
        assert records[0].record_type == '入院记录'

    def test_load_from_combined_json(self):
        """测试从组合JSON文件加载所有类型数据"""
        data = {
            'orders': [
                {
                    'patient_id': 'P008',
                    'order_id': 'ORD008',
                    'order_time': '2024-01-20 08:00:00',
                    'order_type': '检查',
                    'item_name': '肾功能检测',
                    'item_code': 'RFT001',
                    'status': '执行',
                    'department': '肾内科'
                }
            ],
            'billing': [
                {
                    'patient_id': 'P008',
                    'billing_id': 'BILL008',
                    'billing_time': '2024-01-20 08:15:00',
                    'item_name': '肾功能检测',
                    'item_code': 'RFT001',
                    'quantity': 1,
                    'unit_price': 55.0,
                    'total_price': 55.0,
                    'order_id_ref': 'ORD008',
                    'department': '肾内科'
                }
            ],
            'medical_records': [
                {
                    'patient_id': 'P008',
                    'record_id': 'REC008',
                    'record_time': '2024-01-20 08:00:00',
                    'record_type': '入院记录',
                    'content': '患者因肾衰竭行透析治疗。',
                    'author_department': '肾内科',
                    'author_id': 'D009',
                    'record_status': '完成',
                    'diagnosis': '慢性肾功能衰竭'
                }
            ]
        }
        path = os.path.join(self.temp_dir, 'combined.json')
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(data, f)

        loader = DataLoader()

        orders_path = path
        billing_path = path
        records_path = path

        # 加载医嘱
        orders = loader.load_orders(orders_path)
        assert len(orders) == 1
        assert orders[0].order_id == 'ORD008'

        # 加载计费
        billing = loader.load_billing(billing_path)
        assert len(billing) == 1
        assert billing[0].billing_id == 'BILL008'

        # 加载病历
        records = loader.load_medical_records(records_path)
        assert len(records) == 1
        assert records[0].record_id == 'REC008'

    def test_load_json_list_format(self):
        """测试从JSON列表格式加载医嘱数据"""
        data = [
            {
                'patient_id': 'P009',
                'order_id': 'ORD009',
                'order_time': '2024-01-21 08:00:00',
                'order_type': '检查',
                'item_name': '凝血功能',
                'item_code': 'COAG001',
                'status': '执行',
                'department': '血液科'
            },
            {
                'patient_id': 'P009',
                'order_id': 'ORD010',
                'order_time': '2024-01-21 10:00:00',
                'order_type': '药品',
                'item_name': '铁剂',
                'item_code': 'DRUG005',
                'status': '执行',
                'department': '血液科'
            }
        ]
        path = os.path.join(self.temp_dir, 'orders_list.json')
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(data, f)

        loader = DataLoader()
        orders = loader.load_orders(path)

        assert len(orders) == 2
        assert orders[0].patient_id == 'P009'
        assert orders[1].order_id == 'ORD010'
