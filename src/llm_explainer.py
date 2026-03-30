"""
LLM辅助归因模块：为断点检测结果生成自然语言解释

支持两种模式：
1. LLM模式：当配置了 API key 时，使用 LLM 生成解释
2. 规则模式：当未配置 API key 时，使用基于规则的简单解释
"""

import os
import json
import logging
from typing import Dict, List, Optional, Any

from .breakpoint_detector import (
    BreakpointDetector,
    BreakpointType,
    SuspiciousEvent,
    DetectionReport,
)

logger = logging.getLogger(__name__)


class LLMExplainer:
    """
    LLM辅助归因器

    为每个可疑断点生成自然语言解释，帮助用户理解：
    - 为什么会触发这个断点
    - 可能的原因有哪些
    - 需要关注的风险等级

    Attributes:
        api_key: API密钥（支持 OpenAI 兼容接口）
        model: 模型名称，默认为 gpt-4o-mini
        enabled: 是否启用LLM模式（当api_key存在时为True）
        base_url: API基础URL（支持代理或兼容接口）
    """

    # 支持的模型列表（用于验证）
    SUPPORTED_MODELS = [
        'gpt-4o', 'gpt-4o-mini', 'gpt-4-turbo', 'gpt-3.5-turbo',
        'claude-3-opus', 'claude-3-sonnet', 'claude-3-haiku',
        'claude-3.5-opus', 'claude-3.5-sonnet',
        'deepseek-chat', 'qwen-turbo', 'qwen-plus', 'moonshot-v1-8k',
    ]

    def __init__(
        self,
        api_key: Optional[str] = None,
        model: str = "gpt-4o-mini",
        base_url: Optional[str] = None,
    ):
        """
        初始化LLM归因器

        Args:
            api_key: API密钥。如果为None，从环境变量 OPENAI_API_KEY 或 ANTHROPIC_API_KEY 读取。
            model: 模型名称。
            base_url: API基础URL，支持代理或兼容接口。
        """
        # 优先级：直接传入 > 环境变量
        self.api_key = api_key or os.environ.get("OPENAI_API_KEY") or os.environ.get("ANTHROPIC_API_KEY")
        self.model = model
        self.base_url = base_url or os.environ.get("LLM_BASE_URL")

        # 检查是否启用LLM模式
        self.enabled = bool(self.api_key)

        if self.enabled:
            logger.info(f"LLM归因已启用，使用模型: {self.model}")
            if self.base_url:
                logger.info(f"API Base URL: {self.base_url}")
        else:
            logger.info("未检测到 API key，LLM归因降级为规则归因模式")

    def explain_breakpoint(self, event: SuspiciousEvent) -> str:
        """
        为单个断点生成自然语言解释

        Args:
            event: 可疑事件

        Returns:
            自然语言解释字符串
        """
        if not self.enabled:
            return self._rule_based_explanation(event)

        try:
            return self._call_llm(self._build_prompt_for_event(event))
        except Exception as e:
            logger.warning(f"LLM调用失败，降级为规则归因: {e}")
            return self._rule_based_explanation(event)

    def explain_report(self, report: DetectionReport) -> Dict[str, str]:
        """
        为整个检测报告生成逐断点解释

        Args:
            report: 检测报告

        Returns:
            字典，key为断点描述的摘要，value为解释文本
        """
        explanations: Dict[str, str] = {}

        # 遍历所有类型的断点
        for bp_type, events in report.breakpoints_by_type.items():
            for event in events:
                # 使用断点类型+患者ID+记录ID作为唯一key
                key = f"{event.breakpoint_type.value}_{event.related_patient_id}_{event.related_order_id or event.related_billing_id}"
                if key not in explanations:
                    explanations[key] = self.explain_breakpoint(event)

        return explanations

    def _build_prompt_for_event(self, event: SuspiciousEvent) -> str:
        """
        为单个断点构建LLM提示词

        Args:
            event: 可疑事件

        Returns:
            提示词字符串
        """
        # 提取关键信息
        bp_type = event.breakpoint_type.value
        patient_id = event.related_patient_id
        description = event.description
        confidence = event.confidence

        # 获取事件A和事件B的详细信息
        event_a_info = ""
        if event.event_a:
            event_a_info = f"""事件A信息：
- 时间：{event.event_a.time.strftime('%Y-%m-%d %H:%M:%S')}
- 来源：{event.event_a.source_system}
- 类型：{event.event_a.event_type}
- 记录ID：{event.event_a.record_id}
- 关键数据：{json.dumps(event.event_a.key_data, ensure_ascii=False, indent=2)}"""

        event_b_info = ""
        if event.event_b:
            event_b_info = f"""事件B信息：
- 时间：{event.event_b.time.strftime('%Y-%m-%d %H:%M:%S')}
- 来源：{event.event_b.source_system}
- 类型：{event.event_b.event_type}
- 记录ID：{event.event_b.record_id}
- 关键数据：{json.dumps(event.event_b.key_data, ensure_ascii=False, indent=2)}"""

        # 构建提示词
        prompt = f"""你是一位医院医保管理专家，擅长分析医疗服务和计费数据中的异常情况。

以下是一条可疑断点的检测结果，请生成专业的分析解释：

## 断点类型
{bp_type}

## 相关患者ID
{patient_id}

## 置信度
{confidence:.0%}

## 详细描述
{description}

{event_a_info}

{event_b_info}

## 分析要求
请从以下角度生成解释：
1. **为什么会触发这个断点**：简明说明检测逻辑
2. **可能的原因**：列举2-4种可能性（如系统导入延迟、人工操作失误、数据同步问题等）
3. **风险提示**：提醒需要注意的关键点

请使用专业但易懂的语言，适合医院信息科或医保办工作人员阅读。
不要使用"控方/辩方"、"有罪推定"等不符合国内医院合规沟通习惯的表述。
"""
        return prompt

    def _call_llm(self, prompt: str) -> str:
        """
        调用LLM API生成解释

        Args:
            prompt: 提示词

        Returns:
            LLM生成的解释文本
        """
        try:
            import openai
        except ImportError:
            # 如果没有 openai 库，尝试使用 httpx 直接调用
            return self._call_llm_via_httpx(prompt)

        # 使用 openai 库调用
        client_kwargs: Dict[str, Any] = {
            "api_key": self.api_key,
        }
        if self.base_url:
            client_kwargs["base_url"] = self.base_url

        client = openai.OpenAI(**client_kwargs)

        response = client.chat.completions.create(
            model=self.model,
            messages=[
                {
                    "role": "system",
                    "content": "你是一位专业的医院医保管理专家，擅长分析医疗服务和计费数据异常。"
                },
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            temperature=0.3,
            max_tokens=500,
        )

        return response.choices[0].message.content.strip()

    def _call_llm_via_httpx(self, prompt: str) -> str:
        """
        通过 httpx 直接调用 LLM 兼容接口（当 openai 库不可用时）

        Args:
            prompt: 提示词

        Returns:
            LLM生成的解释文本
        """
        import httpx

        headers: Dict[str, str] = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

        payload: Dict[str, Any] = {
            "model": self.model,
            "messages": [
                {
                    "role": "system",
                    "content": "你是一位专业的医院医保管理专家，擅长分析医疗服务和计费数据异常。"
                },
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            "temperature": 0.3,
            "max_tokens": 500,
        }

        # 确定 API 端点
        if self.base_url:
            url = f"{self.base_url.rstrip('/')}/chat/completions"
        else:
            url = "https://api.openai.com/v1/chat/completions"

        with httpx.Client(timeout=30.0) as client:
            response = client.post(url, headers=headers, json=payload)
            response.raise_for_status()
            result = response.json()

        return result["choices"][0]["message"]["content"].strip()

    def _rule_based_explanation(self, event: SuspiciousEvent) -> str:
        """
        基于规则的简单解释（无API key时使用）

        Args:
            event: 可疑事件

        Returns:
            规则生成的解释文本
        """
        bp_type = event.breakpoint_type
        patient_id = event.related_patient_id
        confidence = event.confidence

        # 根据断点类型生成解释
        explanations_by_type = {
            BreakpointType.BILLING_WITHOUT_ORDER: (
                "【计费无对应医嘱】\n"
                "可能原因：\n"
                "1. 医嘱已开具但因系统传输延迟尚未同步到计费系统\n"
                "2. 计费人员录入时选错了关联医嘱ID\n"
                "3. 医嘱被取消或修改，但计费记录未同步更新\n"
                "4. 自主选择的附加服务（如特殊材料费）\n\n"
                "建议核查：\n"
                "- 核对计费记录与病历医嘱是否一致\n"
                "- 联系开医嘱的科室确认操作时间线\n"
                "- 检查是否有补录医嘱的情况"
            ),
            BreakpointType.ORDER_WITHOUT_EXECUTION: (
                "【医嘱无计费执行】\n"
                "可能原因：\n"
                "1. 医嘱已执行但计费环节遗漏录入\n"
                "2. 医嘱取消或变更后未通知执行科室\n"
                "3. 跨科室执行（如检验科）但信息同步失败\n"
                "4. 医嘱状态更新存在时间差\n\n"
                "建议核查：\n"
                "- 联系执行科室确认实际执行情况\n"
                "- 检查是否存在事后补计费的情况\n"
                "- 核对护理执行记录与医嘱时间是否吻合"
            ),
            BreakpointType.ORDER_WITHOUT_MEDICAL_RECORD: (
                "【关键医嘱无病历记录】\n"
                "可能原因：\n"
                "1. 执行科室未及时书写病历或操作记录\n"
                "2. 病历书写与医嘱执行存在时间差\n"
                "3. 系统间数据同步存在延迟\n"
                "4. 电子病历与HIS系统接口传输异常\n\n"
                "建议核查：\n"
                "- 联系执行科室补录相关病历记录\n"
                "- 检查电子病历系统与HIS的数据同步状态\n"
                "- 确认关键操作（如手术、检查）是否有纸质记录备查"
            ),
            BreakpointType.TIME_INCONSISTENCY: (
                "【时间顺序矛盾】\n"
                "可能原因：\n"
                "1. 各系统时间不同步，存在时钟误差\n"
                "2. 事后补录数据导致时间逻辑矛盾\n"
                "3. 不同时区或夏令时切换导致的时间混乱\n"
                "4. 数据迁移或系统切换时时间戳丢失\n\n"
                "建议核查：\n"
                "- 检查各服务器时间是否校准到统一NTP服务器\n"
                "- 核对操作实际发生的时间顺序\n"
                "- 确认数据来源系统的时区和时间设置"
            ),
        }

        explanation = explanations_by_type.get(bp_type, "未知断点类型，无法生成解释")

        # 添加置信度和患者信息
        confidence_tip = ""
        if confidence >= 0.8:
            confidence_tip = "\n\n【风险提示】此断点置信度较高，建议优先核查。"
        elif confidence >= 0.5:
            confidence_tip = "\n\n【风险提示】此断点置信度中等，建议核实相关操作记录。"
        else:
            confidence_tip = "\n\n【风险提示】此断点置信度较低，可能为正常情况，请核实后确认。"

        return f"{explanation}{confidence_tip}\n\n相关患者ID：{patient_id}"

    def is_available(self) -> bool:
        """
        检查LLM模式是否可用

        Returns:
            如果API key存在且有效返回True，否则返回False
        """
        return self.enabled

    def get_model_name(self) -> str:
        """
        获取当前使用的模型名称

        Returns:
            模型名称字符串
        """
        return self.model

    def get_config_info(self) -> Dict[str, Any]:
        """
        获取当前配置信息（用于调试和日志）

        Returns:
            配置信息字典
        """
        return {
            "enabled": self.enabled,
            "model": self.model if self.enabled else None,
            "has_api_key": bool(self.api_key),
            "has_base_url": bool(self.base_url),
            "mode": "LLM" if self.enabled else "Rule-based",
        }
