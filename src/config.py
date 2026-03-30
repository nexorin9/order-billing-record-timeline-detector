"""
配置管理模块：管理数据格式映射、检测规则参数、断点置信度阈值等配置
"""

import os
from typing import Dict, Any, Optional, List, Tuple, Set
import yaml


class ValidationError(Exception):
    """数据验证错误异常"""

    def __init__(self, message: str, field: Optional[str] = None,
                 expected: Optional[Any] = None, actual: Optional[Any] = None):
        """
        初始化验证错误

        Args:
            message: 错误消息
            field: 错误字段名
            expected: 期望值
            actual: 实际值
        """
        self.field = field
        self.expected = expected
        self.actual = actual
        super().__init__(message)

    def __str__(self) -> str:
        parts = [super().__str__()]
        if self.field:
            parts.append(f"字段: {self.field}")
        if self.expected is not None:
            parts.append(f"期望: {self.expected}")
        if self.actual is not None:
            parts.append(f"实际: {self.actual}")
        return " | ".join(parts)


# 默认配置
DEFAULT_CONFIG: Dict[str, Any] = {
    # 列名映射配置
    "column_mapping": {
        "orders": {
            "患者ID": "patient_id",
            "医嘱ID": "order_id",
            "医嘱时间": "order_time",
            "医嘱类型": "order_type",
            "项目名称": "item_name",
            "项目代码": "item_code",
            "状态": "status",
            "科室": "department",
        },
        "billing": {
            "患者ID": "patient_id",
            "计费ID": "billing_id",
            "计费时间": "billing_time",
            "项目名称": "item_name",
            "项目代码": "item_code",
            "数量": "quantity",
            "单价": "unit_price",
            "总费用": "total_price",
            "关联医嘱ID": "order_id_ref",
        },
        "medical_records": {
            "患者ID": "patient_id",
            "记录ID": "record_id",
            "记录时间": "record_time",
            "记录类型": "record_type",
            "内容": "content",
            "书写科室": "author_department",
        },
    },

    # 支持的时间格式
    "time_formats": [
        "%Y-%m-%d %H:%M:%S",
        "%Y/%m/%d %H:%M:%S",
        "%Y-%m-%d %H:%M",
        "%Y/%m/%d %H:%M",
        "%Y-%m-%d",
        "%Y/%m/%d",
        "%Y%m%d %H:%M:%S",
        "%Y%m%d",
    ],

    # 断点置信度阈值
    "confidence_thresholds": {
        "high": 80,      # 高置信度阈值（百分比）
        "medium": 50,    # 中置信度阈值（百分比）
    },

    # 检测规则参数
    "detection_rules": {
        # 时间不一致容许范围（分钟）
        "time_tolerance_minutes": 5,
        # 是否启用特定检测规则
        "enable_billing_without_order": True,
        "enable_order_without_execution": True,
        "enable_order_without_medical_record": True,
        "enable_time_inconsistency": True,
    },

    # 日志配置
    "logging": {
        "level": "INFO",  # DEBUG, INFO, WARNING, ERROR
        "log_dir": "logs",
        "log_file": "detector.log",
        "console_output": True,
    },

    # 报告配置
    "report": {
        "default_hospital_name": "医院",
        "enable_chart": True,
    },
}


class Config:
    """配置管理类"""

    def __init__(self, config_dict: Optional[Dict[str, Any]] = None):
        """
        初始化配置

        Args:
            config_dict: 配置字典（如果为None，使用默认配置）
        """
        self._config = config_dict or DEFAULT_CONFIG.copy()

    def get(self, key: str, default: Any = None) -> Any:
        """
        获取配置值

        Args:
            key: 配置键（支持点号分隔的嵌套键，如 'column_mapping.orders'）
            default: 默认值

        Returns:
            配置值
        """
        keys = key.split('.')
        value = self._config
        for k in keys:
            if isinstance(value, dict) and k in value:
                value = value[k]
            else:
                return default
        return value

    def set(self, key: str, value: Any) -> None:
        """
        设置配置值

        Args:
            key: 配置键（支持点号分隔的嵌套键）
            value: 配置值
        """
        keys = key.split('.')
        config = self._config
        for k in keys[:-1]:
            if k not in config:
                config[k] = {}
            config = config[k]
        config[keys[-1]] = value

    def get_column_mapping(self, record_type: str) -> Dict[str, str]:
        """
        获取指定记录类型的列名映射

        Args:
            record_type: 记录类型 ('orders', 'billing', 'medical_records')

        Returns:
            列名映射字典
        """
        return self.get(f"column_mapping.{record_type}", {})

    def get_time_formats(self) -> List[str]:
        """获取支持的时间格式列表"""
        return self.get("time_formats", DEFAULT_CONFIG["time_formats"])

    def get_confidence_threshold(self, level: str) -> float:
        """
        获取置信度阈值

        Args:
            level: 阈值级别 ('high', 'medium')

        Returns:
            阈值（百分比）
        """
        return self.get(f"confidence_thresholds.{level}", 0)

    def to_dict(self) -> Dict[str, Any]:
        """返回配置字典"""
        return self._config

    @classmethod
    def from_yaml(cls, yaml_path: str) -> 'Config':
        """
        从YAML文件加载配置

        Args:
            yaml_path: YAML配置文件路径

        Returns:
            Config实例
        """
        if not os.path.exists(yaml_path):
            raise FileNotFoundError(f"配置文件不存在: {yaml_path}")

        with open(yaml_path, 'r', encoding='utf-8') as f:
            config_dict = yaml.safe_load(f)

        # 合并默认配置和文件配置
        merged_config = _deep_merge(DEFAULT_CONFIG.copy(), config_dict or {})

        return cls(merged_config)


def _deep_merge(base: Dict[str, Any], override: Dict[str, Any]) -> Dict[str, Any]:
    """
    深度合并两个字典

    Args:
        base: 基础字典
        override: 覆盖字典

    Returns:
        合并后的字典
    """
    result = base.copy()
    for key, value in override.items():
        if key in result and isinstance(result[key], dict) and isinstance(value, dict):
            result[key] = _deep_merge(result[key], value)
        else:
            result[key] = value
    return result


def validate_column_mapping(columns: List[str], required_columns: List[str],
                             record_type: str = "") -> Tuple[bool, List[str], List[str]]:
    """
    验证列名映射是否正确

    Args:
        columns: 实际列名列表
        required_columns: 必需列名列表
        record_type: 记录类型（用于错误提示）

    Returns:
        (is_valid, missing_columns, extra_columns)
    """
    columns_set = set(columns)
    required_set = set(required_columns)

    missing = required_set - columns_set
    extra = columns_set - required_set

    return len(missing) == 0, list(missing), list(extra)


# 必需列定义（标准英文字段名）
REQUIRED_COLUMNS = {
    'orders': ['patient_id', 'order_id', 'order_time', 'order_type', 'item_name', 'item_code', 'status', 'department'],
    'billing': ['patient_id', 'billing_id', 'billing_time', 'item_name', 'item_code', 'quantity', 'unit_price', 'total_price'],
    'medical_records': ['patient_id', 'record_id', 'record_time', 'record_type', 'content', 'author_department'],
}


def get_required_columns(record_type: str) -> List[str]:
    """
    获取指定记录类型的必需列名

    Args:
        record_type: 记录类型 ('orders', 'billing', 'medical_records')

    Returns:
        必需列名列表
    """
    return REQUIRED_COLUMNS.get(record_type, [])


def format_validation_error(record_type: str, missing_columns: List[str],
                             extra_columns: List[str] = None) -> str:
    """
    格式化验证错误消息（中文友好）

    Args:
        record_type: 记录类型
        missing_columns: 缺失的列名
        extra_columns: 多余的列名

    Returns:
        格式化的错误消息
    """
    record_type_names = {
        'orders': '医嘱数据',
        'billing': '计费数据',
        'medical_records': '病历数据'
    }
    name = record_type_names.get(record_type, record_type)

    messages = [f"【{name}】列名验证失败"]

    if missing_columns:
        messages.append(f"  缺失必需列: {', '.join(missing_columns)}")
        messages.append(f"  提示: 请检查数据文件是否包含上述列，或在配置文件中添加列名映射")

    if extra_columns:
        messages.append(f"  多余列（不影响检测）: {', '.join(extra_columns)}")

    return "\n".join(messages)


# 全局默认配置实例
_default_config: Optional[Config] = None


def get_default_config() -> Config:
    """获取默认配置实例（单例）"""
    global _default_config
    if _default_config is None:
        _default_config = Config()
    return _default_config


def load_config(config_path: Optional[str] = None) -> Config:
    """
    加载配置

    Args:
        config_path: 配置文件路径（如果为None，使用默认配置）

    Returns:
        Config实例
    """
    if config_path is None:
        return get_default_config()
    return Config.from_yaml(config_path)