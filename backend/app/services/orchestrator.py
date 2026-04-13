"""
评价调度器

通过 EvaluatorRegistry 路由到对应媒体类型的评价器。
目前支持 image 类型，未来可扩展 video / text。
"""

from typing import Any, Optional

from loguru import logger
from PIL import Image

from app.services.evaluators import EvaluatorRegistry
from app.services.evaluators.image import ImageEvaluator


class EvaluationOrchestrator:
    """多媒体评价调度器

    通过 media_type 路由到对应的评价器 (ImageEvaluator, 未来 VideoEvaluator 等)。
    """

    def __init__(self):
        self._registry = EvaluatorRegistry()
        # 注册图片评价器
        self._registry.register(ImageEvaluator())

    @property
    def supported_types(self) -> list[str]:
        """返回当前支持的媒体类型列表"""
        return self._registry.supported_types

    async def evaluate(
        self,
        prompt: str,
        generated_image: Image.Image,
        reference_images: Optional[list[Image.Image]] = None,
        weights: Optional[dict] = None,
        thresholds: Optional[dict] = None,
        safety_enabled: bool = True,
        media_type: str = "image",
        **kwargs,
    ) -> dict:
        """
        执行评价（向后兼容接口）。

        对于图片评价，保持原有的参数签名不变。
        新增 media_type 参数用于未来路由到不同评价器。

        Args:
            prompt: 用户提示词
            generated_image: 当前评价的生成图片
            reference_images: 参考图片列表（可选）
            weights: 维度权重配置
            thresholds: 阈值配置
            safety_enabled: 是否启用安全合规评价
            media_type: 媒体类型，默认 "image"

        Returns:
            完整评价结果字典
        """
        evaluator = self._registry.get(media_type)

        return await evaluator.evaluate(
            prompt=prompt,
            generated_content=generated_image,
            reference_contents=reference_images,
            weights=weights,
            thresholds=thresholds,
            safety_enabled=safety_enabled,
            **kwargs,
        )

    async def evaluate_generic(
        self,
        media_type: str,
        prompt: str,
        generated_content: Any,
        reference_contents: Optional[list[Any]] = None,
        weights: Optional[dict] = None,
        thresholds: Optional[dict] = None,
        safety_enabled: bool = True,
        **kwargs,
    ) -> dict:
        """
        通用评价接口（新代码推荐使用）。

        根据 media_type 路由到对应评价器。

        Args:
            media_type: 媒体类型 ("image", "video", "text")
            prompt: 用户提示词
            generated_content: 待评价的生成内容
            reference_contents: 参考内容列表
            weights: 维度权重配置
            thresholds: 阈值配置
            safety_enabled: 是否启用安全合规评价

        Returns:
            完整评价结果字典
        """
        evaluator = self._registry.get(media_type)

        return await evaluator.evaluate(
            prompt=prompt,
            generated_content=generated_content,
            reference_contents=reference_contents,
            weights=weights,
            thresholds=thresholds,
            safety_enabled=safety_enabled,
            **kwargs,
        )


# 全局单例
_orchestrator: EvaluationOrchestrator | None = None


def get_orchestrator() -> EvaluationOrchestrator:
    global _orchestrator
    if _orchestrator is None:
        _orchestrator = EvaluationOrchestrator()
    return _orchestrator
