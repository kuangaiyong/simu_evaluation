"""
评价器抽象层

定义通用评价器接口，支持多媒体类型（图片、视频、文本）扩展。
每种媒体类型实现自己的 Evaluator，通过 EvaluatorRegistry 注册和路由。
"""

from abc import ABC, abstractmethod
from typing import Any, Optional


class BaseEvaluator(ABC):
    """评价器抽象基类

    所有媒体类型的评价器（ImageEvaluator, VideoEvaluator, TextEvaluator 等）
    都需要继承此类并实现 evaluate() 方法。

    返回值必须是符合 EvaluateResponse schema 的字典，至少包含：
    - semantic_score, quality_score, safety_score, overall_score
    - semantic_detail, quality_detail, safety_detail
    - verdict, reject_reasons
    - llm_triggered, llm_trigger_reason
    - total_latency_ms
    """

    media_type: str = ""  # 子类必须覆盖: "image", "video", "text"

    @abstractmethod
    async def evaluate(
        self,
        prompt: str,
        generated_content: Any,
        reference_contents: Optional[list[Any]] = None,
        weights: Optional[dict] = None,
        thresholds: Optional[dict] = None,
        safety_enabled: bool = True,
        **kwargs,
    ) -> dict:
        """
        执行评价。

        Args:
            prompt: 用户提示词
            generated_content: 待评价的生成内容（图片为 PIL.Image，视频为文件路径，文本为 str）
            reference_contents: 参考内容列表（可选）
            weights: 维度权重配置
            thresholds: 阈值配置
            safety_enabled: 是否启用安全合规评价

        Returns:
            完整评价结果字典
        """
        ...


class EvaluatorRegistry:
    """评价器注册器

    根据 media_type 自动路由到对应的评价器。

    使用方式:
        registry = EvaluatorRegistry()
        registry.register(ImageEvaluator())
        evaluator = registry.get("image")
        result = await evaluator.evaluate(...)
    """

    def __init__(self):
        self._evaluators: dict[str, BaseEvaluator] = {}

    def register(self, evaluator: BaseEvaluator) -> None:
        """注册评价器"""
        if not evaluator.media_type:
            raise ValueError(f"评价器 {type(evaluator).__name__} 未设置 media_type")
        self._evaluators[evaluator.media_type] = evaluator

    def get(self, media_type: str) -> BaseEvaluator:
        """获取对应媒体类型的评价器"""
        evaluator = self._evaluators.get(media_type)
        if evaluator is None:
            supported = ", ".join(self._evaluators.keys()) or "(无)"
            raise ValueError(
                f"不支持的媒体类型: '{media_type}'，当前已注册: {supported}"
            )
        return evaluator

    @property
    def supported_types(self) -> list[str]:
        """返回所有已注册的媒体类型"""
        return list(self._evaluators.keys())
