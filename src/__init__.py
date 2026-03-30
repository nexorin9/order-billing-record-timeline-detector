"""
医嘱计费病历时间线断点检测工具

导出主要类供外部使用
"""

from .data_models import OrderRecord, BillingRecord, MedicalRecord
from .data_loader import DataLoader
from .timeline_engine import TimelineEngine, TimelineEvent
from .breakpoint_detector import (
    BreakpointDetector,
    BreakpointType,
    SuspiciousEvent,
    DetectionReport,
)
from .llm_explainer import LLMExplainer
from .report_generator import ReportGenerator
from .cli import main as cli_main

__all__ = [
    # 数据模型
    'OrderRecord',
    'BillingRecord',
    'MedicalRecord',
    # 数据加载
    'DataLoader',
    # 时间线引擎
    'TimelineEngine',
    'TimelineEvent',
    # 断点检测
    'BreakpointDetector',
    'BreakpointType',
    'SuspiciousEvent',
    'DetectionReport',
    # LLM归因
    'LLMExplainer',
    # 报告生成
    'ReportGenerator',
    # CLI
    'cli_main',
]

__version__ = '0.1.0'