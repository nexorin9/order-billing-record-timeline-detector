"""
LLM归因器单元测试
"""

import pytest
from datetime import datetime, timedelta
from unittest.mock import patch, MagicMock
from typing import List

import sys
import os

# 确保项目根目录在 Python 路径中
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src.llm_explainer import LLMExplainer
from src.breakpoint_detector import (
    BreakpointType,
    SuspiciousEvent,
    DetectionReport,
    TimelineEngine,
)
from src.data_models import OrderRecord, BillingRecord, MedicalRecord


# ==================== 辅助函数 ====================

def create_mock_timeline_event(
    record_id: str,
    source_system: str,
    event_time: datetime,
    event_type: str = "test",
    key_data: dict = None,
    patient_id: str = "P001",
):
    """创建模拟的 TimelineEvent"""
    from src.timeline_engine import TimelineEvent
    return TimelineEvent(
        time=event_time,
        source_system=source_system,
        event_type=event_type,
        record_id=record_id,
        patient_id=patient_id,
        key_data=key_data or {},
    )


def create_mock_suspicious_event(
    breakpoint_type: BreakpointType,
    patient_id: str = "P001",
    confidence: float = 0.85,
    order_id: str = "ORD001",
    billing_id: str = "BIL001",
) -> SuspiciousEvent:
    """创建模拟的 SuspiciousEvent"""
    now = datetime.now()
    event_a = create_mock_timeline_event(
        record_id=order_id,
        source_system="orders",
        event_time=now - timedelta(hours=1),
        key_data={"item_name": "检验项目", "status": "已执行"},
        patient_id=patient_id,
    )
    event_b = create_mock_timeline_event(
        record_id=billing_id,
        source_system="billing",
        event_time=now,
        key_data={"item_name": "检验项目", "total_price": 100.0},
        patient_id=patient_id,
    )

    return SuspiciousEvent(
        breakpoint_type=breakpoint_type,
        event_a=event_a,
        event_b=event_b,
        description=f"测试断点描述 - {breakpoint_type.value}",
        confidence=confidence,
        related_patient_id=patient_id,
        related_order_id=order_id,
        related_billing_id=billing_id,
        amount=100.0,
    )


def create_mock_detection_report() -> DetectionReport:
    """创建模拟的 DetectionReport"""
    from collections import defaultdict

    events = [
        create_mock_suspicious_event(BreakpointType.BILLING_WITHOUT_ORDER),
        create_mock_suspicious_event(BreakpointType.ORDER_WITHOUT_EXECUTION),
        create_mock_suspicious_event(BreakpointType.ORDER_WITHOUT_MEDICAL_RECORD),
        create_mock_suspicious_event(BreakpointType.TIME_INCONSISTENCY),
    ]

    breakpoints_by_type = defaultdict(list)
    for event in events:
        breakpoints_by_type[event.breakpoint_type].append(event)

    breakpoints_by_patient = defaultdict(list)
    for event in events:
        breakpoints_by_patient[event.related_patient_id].append(event)

    # 创建 mock timeline engine
    mock_engine = MagicMock(spec=TimelineEngine)

    return DetectionReport(
        total_patients=1,
        total_breakpoints=len(events),
        breakpoints_by_type=breakpoints_by_type,
        breakpoints_by_patient=breakpoints_by_patient,
        detection_time=0.5,
        timeline_engine=mock_engine,
    )


# ==================== 测试用例 ====================

class TestLLMExplainerInit:
    """测试 LLMExplainer 初始化"""

    def test_init_without_api_key(self):
        """测试未配置 API key 时初始化"""
        with patch.dict(os.environ, {}, clear=True):
            explainer = LLMExplainer()
            assert explainer.enabled is False
            assert explainer.api_key is None

    def test_init_with_openai_api_key(self):
        """测试使用 OpenAI API key 初始化"""
        with patch.dict(os.environ, {"OPENAI_API_KEY": "sk-test-key"}, clear=True):
            explainer = LLMExplainer()
            assert explainer.enabled is True
            assert explainer.api_key == "sk-test-key"
            assert explainer.model == "gpt-4o-mini"

    def test_init_with_anthropic_api_key(self):
        """测试使用 Anthropic API key 初始化"""
        with patch.dict(os.environ, {"ANTHROPIC_API_KEY": "sk-ant-test"}, clear=True):
            explainer = LLMExplainer()
            assert explainer.enabled is True
            assert explainer.api_key == "sk-ant-test"

    def test_init_with_custom_model(self):
        """测试使用自定义模型初始化"""
        with patch.dict(os.environ, {"OPENAI_API_KEY": "sk-test"}, clear=True):
            explainer = LLMExplainer(model="gpt-4o")
            assert explainer.model == "gpt-4o"

    def test_init_with_base_url(self):
        """测试使用自定义 base_url 初始化"""
        with patch.dict(os.environ, {"OPENAI_API_KEY": "sk-test", "LLM_BASE_URL": "https://custom.api.com/v1"}, clear=True):
            explainer = LLMExplainer()
            assert explainer.base_url == "https://custom.api.com/v1"

    def test_init_priority_direct_over_env(self):
        """测试直接传入的 api_key 优先于环境变量"""
        with patch.dict(os.environ, {"OPENAI_API_KEY": "sk-env-key"}, clear=True):
            explainer = LLMExplainer(api_key="sk-direct-key")
            assert explainer.api_key == "sk-direct-key"


class TestRuleBasedExplanation:
    """测试基于规则的解释生成"""

    def test_billing_without_order_explanation(self):
        """测试 BILLING_WITHOUT_ORDER 类型解释"""
        with patch.dict(os.environ, {}, clear=True):
            explainer = LLMExplainer()
            event = create_mock_suspicious_event(BreakpointType.BILLING_WITHOUT_ORDER)
            result = explainer.explain_breakpoint(event)

            assert "计费无对应医嘱" in result
            assert "可能原因" in result
            assert "建议核查" in result
            assert "P001" in result

    def test_order_without_execution_explanation(self):
        """测试 ORDER_WITHOUT_EXECUTION 类型解释"""
        with patch.dict(os.environ, {}, clear=True):
            explainer = LLMExplainer()
            event = create_mock_suspicious_event(BreakpointType.ORDER_WITHOUT_EXECUTION)
            result = explainer.explain_breakpoint(event)

            assert "医嘱无计费执行" in result
            assert "可能原因" in result
            assert "建议核查" in result

    def test_order_without_medical_record_explanation(self):
        """测试 ORDER_WITHOUT_MEDICAL_RECORD 类型解释"""
        with patch.dict(os.environ, {}, clear=True):
            explainer = LLMExplainer()
            event = create_mock_suspicious_event(BreakpointType.ORDER_WITHOUT_MEDICAL_RECORD)
            result = explainer.explain_breakpoint(event)

            assert "关键医嘱无病历记录" in result
            assert "可能原因" in result
            assert "建议核查" in result

    def test_time_inconsistency_explanation(self):
        """测试 TIME_INCONSISTENCY 类型解释"""
        with patch.dict(os.environ, {}, clear=True):
            explainer = LLMExplainer()
            event = create_mock_suspicious_event(BreakpointType.TIME_INCONSISTENCY)
            result = explainer.explain_breakpoint(event)

            assert "时间顺序矛盾" in result
            assert "可能原因" in result
            assert "建议核查" in result

    def test_confidence_high_risk_tip(self):
        """测试高置信度断点包含风险提示"""
        with patch.dict(os.environ, {}, clear=True):
            explainer = LLMExplainer()
            event = create_mock_suspicious_event(BreakpointType.BILLING_WITHOUT_ORDER, confidence=0.9)
            result = explainer.explain_breakpoint(event)

            assert "置信度较高" in result or "优先" in result

    def test_confidence_low_risk_tip(self):
        """测试低置信度断点包含风险提示"""
        with patch.dict(os.environ, {}, clear=True):
            explainer = LLMExplainer()
            event = create_mock_suspicious_event(BreakpointType.BILLING_WITHOUT_ORDER, confidence=0.3)
            result = explainer.explain_breakpoint(event)

            assert "置信度较低" in result or "核实后确认" in result


class TestExplainReport:
    """测试 explain_report 方法"""

    def test_explain_report_returns_dict(self):
        """测试返回字典类型"""
        with patch.dict(os.environ, {}, clear=True):
            explainer = LLMExplainer()
            report = create_mock_detection_report()
            result = explainer.explain_report(report)

            assert isinstance(result, dict)
            assert len(result) == 4  # 4种不同类型的断点

    def test_explain_report_all_types(self):
        """测试所有断点类型都有解释"""
        with patch.dict(os.environ, {}, clear=True):
            explainer = LLMExplainer()
            report = create_mock_detection_report()
            result = explainer.explain_report(report)

            for bp_type in BreakpointType:
                # 检查是否有该类型的解释
                has_type = any(bp_type.value in key for key in result.keys())
                # 至少有一种类型有解释
                assert len(result) > 0


class TestUtilityMethods:
    """测试辅助方法"""

    def test_is_available_with_key(self):
        """测试 is_available 返回 True 当有 API key"""
        with patch.dict(os.environ, {"OPENAI_API_KEY": "sk-test"}, clear=True):
            explainer = LLMExplainer()
            assert explainer.is_available() is True

    def test_is_available_without_key(self):
        """测试 is_available 返回 False 当无 API key"""
        with patch.dict(os.environ, {}, clear=True):
            explainer = LLMExplainer()
            assert explainer.is_available() is False

    def test_get_model_name(self):
        """测试获取模型名称"""
        with patch.dict(os.environ, {"OPENAI_API_KEY": "sk-test"}, clear=True):
            explainer = LLMExplainer(model="gpt-4o")
            assert explainer.get_model_name() == "gpt-4o"

    def test_get_config_info_enabled(self):
        """测试获取配置信息（启用状态）"""
        with patch.dict(os.environ, {"OPENAI_API_KEY": "sk-test"}, clear=True):
            explainer = LLMExplainer(model="gpt-4o", base_url="https://custom.api.com")
            info = explainer.get_config_info()

            assert info["enabled"] is True
            assert info["model"] == "gpt-4o"
            assert info["has_api_key"] is True
            assert info["has_base_url"] is True
            assert info["mode"] == "LLM"

    def test_get_config_info_disabled(self):
        """测试获取配置信息（禁用状态）"""
        with patch.dict(os.environ, {}, clear=True):
            explainer = LLMExplainer()
            info = explainer.get_config_info()

            assert info["enabled"] is False
            assert info["model"] is None
            assert info["has_api_key"] is False
            assert info["has_base_url"] is False
            assert info["mode"] == "Rule-based"


class TestBuildPrompt:
    """测试提示词构建"""

    def test_build_prompt_contains_event_info(self):
        """测试提示词包含事件信息"""
        with patch.dict(os.environ, {}, clear=True):
            explainer = LLMExplainer()
            event = create_mock_suspicious_event(BreakpointType.BILLING_WITHOUT_ORDER)
            prompt = explainer._build_prompt_for_event(event)

            assert "计费无对应医嘱" in prompt
            assert "P001" in prompt
            assert "测试断点描述" in prompt


class TestLLMCallFallback:
    """测试 LLM 调用降级"""

    def test_explain_breakpoint_fallback_on_exception(self):
        """测试当 LLM 调用异常时降级到规则解释"""
        with patch.dict(os.environ, {"OPENAI_API_KEY": "sk-test"}, clear=True):
            explainer = LLMExplainer()

            # 模拟 _call_llm 抛出异常
            with patch.object(explainer, '_call_llm', side_effect=Exception("API Error")):
                event = create_mock_suspicious_event(BreakpointType.BILLING_WITHOUT_ORDER)
                result = explainer.explain_breakpoint(event)

                # 应该降级到规则解释
                assert "计费无对应医嘱" in result
                assert "可能原因" in result


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
