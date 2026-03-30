"""
验证功能测试模块
"""

import json
import os
import tempfile

import pandas as pd
import pytest

from src.data_loader import DataLoader, ValidationResult
from src.config import (
    validate_column_mapping, format_validation_error,
    get_required_columns, ValidationError
)


class TestValidationResult:
    """测试ValidationResult类"""

    def test_validation_result_valid(self):
        """测试有效验证结果"""
        result = ValidationResult(
            is_valid=True,
            record_type='orders',
            file_path='/path/to/file.csv',
            missing_columns=[],
            extra_columns=['extra_col']
        )
        assert result.is_valid is True
        assert bool(result) is True
        assert result.error_message is None

    def test_validation_result_invalid(self):
        """测试无效验证结果"""
        result = ValidationResult(
            is_valid=False,
            record_type='orders',
            file_path='/path/to/file.csv',
            missing_columns=['patient_id', 'order_id'],
            extra_columns=['extra_col'],
            error_message='Missing required columns'
        )
        assert result.is_valid is False
        assert bool(result) is False
        assert result.missing_columns == ['patient_id', 'order_id']
        assert result.extra_columns == ['extra_col']

    def test_validation_result_to_dict(self):
        """测试ValidationResult序列化为字典"""
        result = ValidationResult(
            is_valid=True,
            record_type='billing',
            file_path='/path/to/file.csv',
            missing_columns=[],
            extra_columns=[]
        )
        d = result.to_dict()
        assert d['is_valid'] is True
        assert d['record_type'] == 'billing'
        assert d['missing_columns'] == []


class TestValidateColumnMapping:
    """测试validate_column_mapping函数"""

    def test_all_columns_present(self):
        """测试所有列都存在的情况"""
        columns = ['patient_id', 'order_id', 'order_time']
        required = ['patient_id', 'order_id']
        is_valid, missing, extra = validate_column_mapping(columns, required)
        assert is_valid is True
        assert missing == []
        assert extra == ['order_time']

    def test_missing_columns(self):
        """测试缺失列的情况"""
        columns = ['patient_id']
        required = ['patient_id', 'order_id', 'order_time']
        is_valid, missing, extra = validate_column_mapping(columns, required)
        assert is_valid is False
        assert set(missing) == {'order_id', 'order_time'}  # set comparison for order-independent check
        assert extra == []

    def test_no_columns(self):
        """测试空列名列表"""
        columns = []
        required = ['patient_id', 'order_id']
        is_valid, missing, extra = validate_column_mapping(columns, required)
        assert is_valid is False
        assert set(missing) == {'patient_id', 'order_id'}  # set comparison for order-independent check
        assert extra == []

    def test_exact_match(self):
        """测试列名完全匹配"""
        columns = ['patient_id', 'order_id']
        required = ['patient_id', 'order_id']
        is_valid, missing, extra = validate_column_mapping(columns, required)
        assert is_valid is True
        assert missing == []
        assert extra == []


class TestGetRequiredColumns:
    """测试get_required_columns函数"""

    def test_orders_required_columns(self):
        """测试医嘱数据的必需列"""
        required = get_required_columns('orders')
        assert 'patient_id' in required
        assert 'order_id' in required
        assert 'order_time' in required

    def test_billing_required_columns(self):
        """测试计费数据的必需列"""
        required = get_required_columns('billing')
        assert 'patient_id' in required
        assert 'billing_id' in required
        assert 'billing_time' in required

    def test_medical_records_required_columns(self):
        """测试病历数据的必需列"""
        required = get_required_columns('medical_records')
        assert 'patient_id' in required
        assert 'record_id' in required
        assert 'record_time' in required

    def test_unknown_record_type(self):
        """测试未知记录类型"""
        required = get_required_columns('unknown_type')
        assert required == []


class TestFormatValidationError:
    """测试format_validation_error函数"""

    def test_format_missing_columns(self):
        """测试格式化缺失列错误"""
        msg = format_validation_error('orders', ['patient_id', 'order_id'])
        assert '医嘱数据' in msg
        assert 'patient_id' in msg
        assert 'order_id' in msg
        assert '缺失必需列' in msg

    def test_format_missing_and_extra_columns(self):
        """测试格式化缺失和多余列错误"""
        msg = format_validation_error('billing', ['patient_id'], ['extra_col'])
        assert '计费数据' in msg
        assert 'patient_id' in msg
        assert 'extra_col' in msg
        assert '缺失必需列' in msg
        assert '多余列' in msg

    def test_format_no_missing_columns(self):
        """测试无缺失列时的格式化"""
        msg = format_validation_error('medical_records', [], ['extra_col'])
        assert '病历数据' in msg
        assert '多余列' in msg


class TestDataLoaderValidation:
    """测试DataLoader的validate_data方法"""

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

    def test_validate_orders_missing_columns(self):
        """测试验证医嘱数据缺失列"""
        # 缺少必需列
        data = [{'patient_id': 'P001'}]  # 只有patient_id
        path = self._create_csv_file(data, 'orders.csv')

        loader = DataLoader()
        result = loader.validate_data(path, 'orders')

        assert result.is_valid is False
        assert 'order_id' in result.missing_columns
        assert 'order_time' in result.missing_columns

    def test_validate_orders_valid(self):
        """测试验证医嘱数据有效"""
        data = [{
            'patient_id': 'P001',
            'order_id': 'ORD001',
            'order_time': '2024-01-15 10:00:00',
            'order_type': '检查',
            'item_name': '血常规',
            'item_code': 'CBC001',
            'status': '已执行',
            'department': '检验科'
        }]
        path = self._create_csv_file(data, 'orders.csv')

        loader = DataLoader()
        result = loader.validate_data(path, 'orders')

        assert result.is_valid is True
        assert result.missing_columns == []

    def test_validate_orders_extra_columns(self):
        """测试验证医嘱数据含多余列"""
        data = [{
            'patient_id': 'P001',
            'order_id': 'ORD001',
            'order_time': '2024-01-15 10:00:00',
            'order_type': '检查',
            'item_name': '血常规',
            'item_code': 'CBC001',
            'status': '已执行',
            'department': '检验科',
            'extra_column': 'extra_value',  # 多余列
            'another_extra': 123
        }]
        path = self._create_csv_file(data, 'orders.csv')

        loader = DataLoader()
        result = loader.validate_data(path, 'orders')

        assert result.is_valid is True  # 多余列不影响有效性
        assert 'extra_column' in result.extra_columns
        assert 'another_extra' in result.extra_columns

    def test_validate_billing_missing_columns(self):
        """测试验证计费数据缺失列"""
        data = [{'patient_id': 'P001'}]  # 只有patient_id
        path = self._create_csv_file(data, 'billing.csv')

        loader = DataLoader()
        result = loader.validate_data(path, 'billing')

        assert result.is_valid is False
        assert 'billing_id' in result.missing_columns

    def test_validate_medical_records_missing_columns(self):
        """测试验证病历数据缺失列"""
        data = [{'patient_id': 'P001'}]  # 只有patient_id
        path = self._create_csv_file(data, 'records.csv')

        loader = DataLoader()
        result = loader.validate_data(path, 'medical_records')

        assert result.is_valid is False
        assert 'record_id' in result.missing_columns

    def test_validate_file_not_found(self):
        """测试验证不存在的文件"""
        loader = DataLoader()
        result = loader.validate_data('/nonexistent/path.csv', 'orders')

        assert result.is_valid is False
        assert '文件不存在' in result.error_message

    def test_validate_empty_file(self):
        """测试验证空文件"""
        path = os.path.join(self.temp_dir, 'empty.csv')
        with open(path, 'w') as f:
            pass  # 创建空文件

        loader = DataLoader()
        result = loader.validate_data(path, 'orders')

        assert result.is_valid is False

    def test_validate_excel_file(self):
        """测试验证Excel文件"""
        data = [{
            'patient_id': 'P001',
            'order_id': 'ORD001',
            'order_time': '2024-01-15 10:00:00',
            'order_type': '检查',
            'item_name': '血常规',
            'item_code': 'CBC001',
            'status': '已执行',
            'department': '检验科'
        }]
        path = self._create_excel_file(data, 'orders.xlsx')

        loader = DataLoader()
        result = loader.validate_data(path, 'orders')

        assert result.is_valid is True

    def test_validate_json_file(self):
        """测试验证JSON文件"""
        data = [{
            'patient_id': 'P001',
            'order_id': 'ORD001',
            'order_time': '2024-01-15 10:00:00',
            'order_type': '检查',
            'item_name': '血常规',
            'item_code': 'CBC001',
            'status': '已执行',
            'department': '检验科'
        }]
        path = self._create_json_file(data, 'orders.json')

        loader = DataLoader()
        result = loader.validate_data(path, 'orders')

        assert result.is_valid is True

    def test_validate_json_dict_format(self):
        """测试验证JSON字典格式"""
        data = {
            'orders': [{
                'patient_id': 'P001',
                'order_id': 'ORD001',
                'order_time': '2024-01-15 10:00:00',
                'order_type': '检查',
                'item_name': '血常规',
                'item_code': 'CBC001',
                'status': '已执行',
                'department': '检验科'
            }]
        }
        path = os.path.join(self.temp_dir, 'orders_dict.json')
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(data, f)

        loader = DataLoader()
        result = loader.validate_data(path, 'orders')

        assert result.is_valid is True

    def test_validate_unknown_record_type(self):
        """测试验证未知记录类型"""
        data = [{'patient_id': 'P001'}]
        path = self._create_csv_file(data, 'data.csv')

        loader = DataLoader()
        result = loader.validate_data(path, 'unknown_type')

        assert result.is_valid is False

    def test_validate_all(self):
        """测试批量验证"""
        orders_data = [{
            'patient_id': 'P001',
            'order_id': 'ORD001',
            'order_time': '2024-01-15 10:00:00',
            'order_type': '检查',
            'item_name': '血常规',
            'item_code': 'CBC001',
            'status': '已执行',
            'department': '检验科'
        }]
        billing_data = [{
            'patient_id': 'P001',
            'billing_id': 'BILL001',
            'billing_time': '2024-01-15 10:05:00',
            'item_name': '血常规',
            'item_code': 'CBC001',
            'quantity': 1,
            'unit_price': 25.0,
            'total_price': 25.0
        }]
        records_data = [{
            'patient_id': 'P001',
            'record_id': 'REC001',
            'record_time': '2024-01-15 10:10:00',
            'record_type': '病程记录',
            'content': '检查完成',
            'author_department': '检验科'
        }]

        orders_path = self._create_csv_file(orders_data, 'orders.csv')
        billing_path = self._create_csv_file(billing_data, 'billing.csv')
        records_path = self._create_csv_file(records_data, 'records.csv')

        loader = DataLoader()
        orders_result, billing_result, records_result = loader.validate_all(
            orders_path, billing_path, records_path
        )

        assert orders_result.is_valid is True
        assert billing_result.is_valid is True
        assert records_result.is_valid is True

    def test_validate_with_column_mapping(self):
        """测试带列名映射的验证"""
        # 数据使用中文列名
        data = [{
            '患者ID': 'P001',
            '医嘱ID': 'ORD001',
            '医嘱时间': '2024-01-15 10:00:00',
            '医嘱类型': '检查',
            '项目名称': '血常规',
            '项目代码': 'CBC001',
            '状态': '已执行',
            '科室': '检验科'
        }]
        path = self._create_csv_file(data, 'orders.csv')

        # 配置中文列名映射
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
        result = loader.validate_data(path, 'orders')

        assert result.is_valid is True


class TestValidationError:
    """测试ValidationError异常"""

    def test_validation_error_basic(self):
        """测试基本ValidationError"""
        err = ValidationError("测试错误")
        assert str(err) == "测试错误"
        assert err.field is None

    def test_validation_error_with_field(self):
        """测试带字段的ValidationError"""
        err = ValidationError("字段验证失败", field="patient_id")
        assert "patient_id" in str(err)
        assert err.field == "patient_id"

    def test_validation_error_with_expected_actual(self):
        """测试带期望值和实际值的ValidationError"""
        err = ValidationError(
            "值不匹配",
            field="patient_id",
            expected="P001",
            actual="P002"
        )
        assert "patient_id" in str(err)
        assert "P001" in str(err)
        assert "P002" in str(err)
