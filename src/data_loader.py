"""
数据加载器模块：从CSV、Excel、JSON文件加载医嘱、计费、病历数据
"""

import json
import os
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass

import pandas as pd

from .data_models import OrderRecord, BillingRecord, MedicalRecord
from .config import Config, get_default_config, validate_column_mapping, get_required_columns, format_validation_error


@dataclass
class ValidationResult:
    """数据验证结果"""
    is_valid: bool
    record_type: str
    file_path: str
    missing_columns: List[str]
    extra_columns: List[str]
    error_message: Optional[str] = None

    def __bool__(self) -> bool:
        return self.is_valid

    def to_dict(self) -> Dict[str, Any]:
        return {
            'is_valid': self.is_valid,
            'record_type': self.record_type,
            'file_path': self.file_path,
            'missing_columns': self.missing_columns,
            'extra_columns': self.extra_columns,
            'error_message': self.error_message
        }


class DataLoader:
    """数据加载器类，支持从多种格式加载医疗数据"""

    def __init__(self, config: Optional[Config] = None, column_mapping: Optional[Dict[str, Dict[str, str]]] = None):
        """
        初始化数据加载器

        Args:
            config: 配置对象（如果为None，使用默认配置）
            column_mapping: 列名映射配置（例如 {'orders': {'时间': 'order_time', '患者ID': 'patient_id'}}），
                          如果为None但提供了config，则从config读取
        """
        self._config = config or get_default_config()
        # 优先使用传入的column_mapping，否则从config读取
        if column_mapping:
            self.column_mapping = column_mapping
        else:
            self.column_mapping = self._config.get("column_mapping", {})

    def _infer_file_type(self, path: str) -> str:
        """
        根据文件扩展名推断文件类型

        Args:
            path: 文件路径

        Returns:
            文件类型：'csv', 'excel', 或 'json'
        """
        ext = Path(path).suffix.lower()
        if ext == '.csv':
            return 'csv'
        elif ext in ['.xlsx', '.xls']:
            return 'excel'
        elif ext == '.json':
            return 'json'
        else:
            raise ValueError(f"不支持的文件类型: {ext}，支持的类型：.csv, .xlsx, .xls, .json")

    def _load_csv(self, path: str, record_type: str) -> List[Dict[str, Any]]:
        """
        从CSV文件加载数据

        Args:
            path: CSV文件路径
            record_type: 记录类型 ('orders', 'billing', 'medical_records')

        Returns:
            字典列表
        """
        # 检查文件是否为空（通过文件大小）
        if os.path.getsize(path) == 0:
            return []

        try:
            df = pd.read_csv(path)
        except pd.errors.EmptyDataError:
            return []

        # 检查是否为空文件
        if df.empty:
            return []

        # 应用列名映射
        if record_type in self.column_mapping:
            df = df.rename(columns=self.column_mapping[record_type])
        return df.to_dict('records')

    def _load_excel(self, path: str, record_type: str) -> List[Dict[str, Any]]:
        """
        从Excel文件加载数据

        Args:
            path: Excel文件路径
            record_type: 记录类型

        Returns:
            字典列表
        """
        try:
            df = pd.read_excel(path)
        except Exception:
            # Excel文件为空或格式错误时返回空列表
            return []

        # 检查是否为空文件
        if df.empty:
            return []

        # 应用列名映射
        if record_type in self.column_mapping:
            df = df.rename(columns=self.column_mapping[record_type])
        return df.to_dict('records')

    def _load_json(self, path: str, record_type: str) -> List[Dict[str, Any]]:
        """
        从JSON文件加载数据

        Args:
            path: JSON文件路径
            record_type: 记录类型

        Returns:
            字典列表
        """
        with open(path, 'r', encoding='utf-8') as f:
            data = json.load(f)

        # 支持多种JSON结构
        if isinstance(data, dict):
            # 检查是否有嵌套的记录类型
            if record_type in data:
                records = data[record_type]
            elif 'orders' in data and record_type == 'orders':
                records = data['orders']
            elif 'billing' in data and record_type == 'billing':
                records = data['billing']
            elif 'medical_records' in data and record_type == 'medical_records':
                records = data['medical_records']
            else:
                # 假设整个JSON是一个记录列表
                records = data
        elif isinstance(data, list):
            records = data
        else:
            raise ValueError(f"JSON文件格式不支持: {path}")

        # 确保返回的是列表
        if isinstance(records, dict):
            return [records]
        return records

    def _load_file(self, path: str, record_type: str) -> List[Dict[str, Any]]:
        """
        根据文件类型加载数据

        Args:
            path: 文件路径
            record_type: 记录类型

        Returns:
            字典列表
        """
        file_type = self._infer_file_type(path)

        if file_type == 'csv':
            return self._load_csv(path, record_type)
        elif file_type == 'excel':
            return self._load_excel(path, record_type)
        elif file_type == 'json':
            return self._load_json(path, record_type)
        else:
            raise ValueError(f"不支持的文件类型: {file_type}")

    def validate_data(self, path: str, record_type: str) -> ValidationResult:
        """
        验证数据文件的列名是否符合要求

        Args:
            path: 数据文件路径
            record_type: 记录类型 ('orders', 'billing', 'medical_records')

        Returns:
            ValidationResult 验证结果对象
        """
        file_type = self._infer_file_type(path)
        required_columns = get_required_columns(record_type)

        if not required_columns:
            return ValidationResult(
                is_valid=False,
                record_type=record_type,
                file_path=path,
                missing_columns=[],
                extra_columns=[],
                error_message=f"未知的记录类型: {record_type}"
            )

        try:
            if file_type == 'csv':
                df = pd.read_csv(path)
            elif file_type == 'excel':
                df = pd.read_excel(path)
            elif file_type == 'json':
                with open(path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                # JSON可能是字典或列表
                if isinstance(data, dict):
                    # 尝试获取该类型的记录
                    if record_type in data:
                        data = data[record_type]
                    elif 'orders' in data and record_type == 'orders':
                        data = data['orders']
                    elif 'billing' in data and record_type == 'billing':
                        data = data['billing']
                    elif 'medical_records' in data and record_type == 'medical_records':
                        data = data['medical_records']
                if isinstance(data, list):
                    df = pd.DataFrame(data)
                elif isinstance(data, dict):
                    # 单条记录
                    df = pd.DataFrame([data])
                else:
                    return ValidationResult(
                        is_valid=False,
                        record_type=record_type,
                        file_path=path,
                        missing_columns=required_columns,
                        extra_columns=[],
                        error_message=f"JSON格式不支持: {path}"
                    )
            else:
                return ValidationResult(
                    is_valid=False,
                    record_type=record_type,
                    file_path=path,
                    missing_columns=required_columns,
                    extra_columns=[],
                    error_message=f"不支持的文件类型: {file_type}"
                )
        except FileNotFoundError:
            return ValidationResult(
                is_valid=False,
                record_type=record_type,
                file_path=path,
                missing_columns=required_columns,
                extra_columns=[],
                error_message=f"文件不存在: {path}"
            )
        except pd.errors.EmptyDataError:
            return ValidationResult(
                is_valid=False,
                record_type=record_type,
                file_path=path,
                missing_columns=required_columns,
                extra_columns=[],
                error_message=f"文件为空: {path}"
            )
        except Exception as e:
            return ValidationResult(
                is_valid=False,
                record_type=record_type,
                file_path=path,
                missing_columns=required_columns,
                extra_columns=[],
                error_message=f"读取文件失败: {path}, 错误: {e}"
            )

        # 检查是否为空文件
        if df.empty:
            return ValidationResult(
                is_valid=False,
                record_type=record_type,
                file_path=path,
                missing_columns=required_columns,
                extra_columns=[],
                error_message=f"文件无数据: {path}"
            )

        # 获取实际文件列名
        columns = list(df.columns)
        extra_columns = []

        # 如果配置了列名映射，将文件列名转换为标准列名后再验证
        if record_type in self.column_mapping:
            # column_mapping: {原始列名: 标准列名}
            # 例如: {'患者ID': 'patient_id', '医嘱ID': 'order_id'}
            col_mapping = self.column_mapping[record_type]

            # 将实际列名通过映射转换为标准列名进行检查
            mapped_columns = []
            for col in columns:
                if col in col_mapping:
                    mapped_columns.append(col_mapping[col])  # 映射后的标准列名
                else:
                    mapped_columns.append(col)  # 未映射的列保持原名
                    extra_columns.append(col)  # 未映射的列视为多余列

            # 检查映射后的列是否包含必需列
            is_valid, missing, _ = validate_column_mapping(mapped_columns, required_columns, record_type)
        else:
            mapped_columns = columns
            extra_columns = list(set(columns) - set(required_columns))
            is_valid, missing, _ = validate_column_mapping(mapped_columns, required_columns, record_type)

        if not is_valid:
            error_msg = format_validation_error(record_type, missing, extra_columns)
            return ValidationResult(
                is_valid=False,
                record_type=record_type,
                file_path=path,
                missing_columns=missing,
                extra_columns=extra_columns,
                error_message=error_msg
            )

        return ValidationResult(
            is_valid=True,
            record_type=record_type,
            file_path=path,
            missing_columns=[],
            extra_columns=extra_columns
        )

    def validate_all(self, orders_path: str, billing_path: str,
                     medical_records_path: str) -> Tuple[ValidationResult, ValidationResult, ValidationResult]:
        """
        批量验证所有数据文件

        Args:
            orders_path: 医嘱数据文件路径
            billing_path: 计费数据文件路径
            medical_records_path: 病历数据文件路径

        Returns:
            (orders_validation, billing_validation, medical_records_validation)
        """
        orders_result = self.validate_data(orders_path, 'orders')
        billing_result = self.validate_data(billing_path, 'billing')
        records_result = self.validate_data(medical_records_path, 'medical_records')

        return orders_result, billing_result, records_result

    def load_orders(self, path: str, file_type: Optional[str] = None) -> List[OrderRecord]:
        """
        加载医嘱记录

        Args:
            path: 医嘱数据文件路径
            file_type: 文件类型，可选（自动推断如果为None）

        Returns:
            OrderRecord列表
        """
        if not os.path.exists(path):
            raise FileNotFoundError(f"文件不存在: {path}")

        if file_type is None:
            file_type = self._infer_file_type(path)

        # 如果指定了文件类型但与实际不符，给出警告
        actual_type = self._infer_file_type(path)
        if file_type != actual_type:
            raise ValueError(f"指定的文件类型 {file_type} 与实际文件类型 {actual_type} 不符")

        records = self._load_file(path, 'orders')
        return [OrderRecord.from_dict(r) for r in records]

    def load_billing(self, path: str, file_type: Optional[str] = None) -> List[BillingRecord]:
        """
        加载计费记录

        Args:
            path: 计费数据文件路径
            file_type: 文件类型，可选（自动推断如果为None）

        Returns:
            BillingRecord列表
        """
        if not os.path.exists(path):
            raise FileNotFoundError(f"文件不存在: {path}")

        if file_type is None:
            file_type = self._infer_file_type(path)

        actual_type = self._infer_file_type(path)
        if file_type != actual_type:
            raise ValueError(f"指定的文件类型 {file_type} 与实际文件类型 {actual_type} 不符")

        records = self._load_file(path, 'billing')
        return [BillingRecord.from_dict(r) for r in records]

    def load_medical_records(self, path: str, file_type: Optional[str] = None) -> List[MedicalRecord]:
        """
        加载病历记录

        Args:
            path: 病历数据文件路径
            file_type: 文件类型，可选（自动推断如果为None）

        Returns:
            MedicalRecord列表
        """
        if not os.path.exists(path):
            raise FileNotFoundError(f"文件不存在: {path}")

        if file_type is None:
            file_type = self._infer_file_type(path)

        actual_type = self._infer_file_type(path)
        if file_type != actual_type:
            raise ValueError(f"指定的文件类型 {file_type} 与实际文件类型 {actual_type} 不符")

        records = self._load_file(path, 'medical_records')
        return [MedicalRecord.from_dict(r) for r in records]

    def load_all(
        self,
        orders_path: Optional[str] = None,
        billing_path: Optional[str] = None,
        medical_records_path: Optional[str] = None
    ) -> tuple:
        """
        批量加载所有类型的数据

        Args:
            orders_path: 医嘱数据文件路径
            billing_path: 计费数据文件路径
            medical_records_path: 病历数据文件路径

        Returns:
            (orders, billing, medical_records) 元组
        """
        orders = []
        billing = []
        medical_records = []

        if orders_path:
            orders = self.load_orders(orders_path)
        if billing_path:
            billing = self.load_billing(billing_path)
        if medical_records_path:
            medical_records = self.load_medical_records(medical_records_path)

        return orders, billing, medical_records
