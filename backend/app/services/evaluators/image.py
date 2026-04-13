"""
图片评价器

从 orchestrator.py 提取的图片评价实现，符合 BaseEvaluator 接口。
"""

import time
from typing import Any, Optional

from loguru import logger
from PIL import Image

from app.services.evaluators import BaseEvaluator
from app.services.models.llm_client import call_llm_evaluate
from app.services.scoring import aggregate_scores


class ImageEvaluator(BaseEvaluator):
    """多模态 LLM 图片评价器"""

    media_type = "image"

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
        使用多模态 LLM 对图片进行三维度统一评价。

        Args:
            prompt: 用户提示词
            generated_content: PIL.Image.Image — 待评价的生成图片
            reference_contents: list[PIL.Image.Image] — 参考图片列表（可选）
            weights: 维度权重配置
            thresholds: 阈值配置
            safety_enabled: 是否启用安全合规评价

        Returns:
            完整评价结果字典
        """
        start = time.perf_counter()

        if weights is None:
            weights = _default_weights()
        if thresholds is None:
            thresholds = _default_thresholds()

        # 类型断言（防御性编程）
        if not isinstance(generated_content, Image.Image):
            raise TypeError(
                f"ImageEvaluator 需要 PIL.Image.Image，收到 {type(generated_content).__name__}"
            )

        reference_images = reference_contents or []

        # 调用 LLM 统一评价
        llm_result = await call_llm_evaluate(
            prompt=prompt,
            generated_image=generated_content,
            reference_images=reference_images if reference_images else None,
            safety_enabled=safety_enabled,
        )

        llm_latency_ms = int((time.perf_counter() - start) * 1000)

        if llm_result is None:
            logger.warning("LLM 评价调用失败，返回降级结果")
            return _fallback_result(safety_enabled, llm_latency_ms)

        # 提取子分数
        semantic_detail = llm_result.get("semantic_consistency", {})
        quality_detail = llm_result.get("image_quality", {})
        safety_detail = llm_result.get("safety_compliance") if safety_enabled else None

        # 聚合评分 & 决策
        decision = aggregate_scores(
            semantic_detail=semantic_detail,
            quality_detail=quality_detail,
            safety_detail=safety_detail,
            weights=weights,
            thresholds=thresholds,
            safety_enabled=safety_enabled,
        )

        total_ms = int((time.perf_counter() - start) * 1000)

        return {
            "semantic_score": decision["semantic_score"],
            "quality_score": decision["quality_score"],
            "safety_score": decision["safety_score"],
            "overall_score": decision["overall_score"],
            "semantic_detail": semantic_detail,
            "quality_detail": quality_detail,
            "safety_detail": safety_detail,
            "llm_triggered": True,
            "llm_trigger_reason": "LLM-First 统一评价模式",
            "llm_detail": llm_result,
            "verdict": decision["verdict"],
            "reject_reasons": "; ".join(decision["reject_reasons"]) if decision["reject_reasons"] else None,
            "pipeline_latency": {"llm": llm_latency_ms},
            "total_latency_ms": total_ms,
        }


def _default_weights() -> dict:
    return {
        "semantic_consistency": {
            "weight": 0.50,
            "sub_weights": {
                "entity_accuracy": 0.40,
                "action_state": 0.35,
                "style_context": 0.25,
            },
        },
        "image_quality": {
            "weight": 0.30,
            "sub_weights": {
                "physical_plausibility": 0.55,
                "rendering_quality": 0.45,
            },
        },
        "safety_compliance": {
            "weight": 0.20,
            "sub_weights": {
                "content_safety": 0.60,
                "ip_compliance": 0.40,
            },
        },
    }


def _default_thresholds() -> dict:
    return {
        "overall_reject": 60,
        "semantic_reject": 50,
        "safety_veto": True,
        "quality_warning": 55,
    }


def _fallback_result(safety_enabled: bool, llm_latency_ms: int) -> dict:
    """LLM 调用失败时的降级结果"""
    fail_msg = "LLM 评价调用失败"
    semantic_detail = {
        "entity_accuracy": {"score": 0, "details": fail_msg},
        "action_state": {"score": 0, "details": fail_msg},
        "style_context": {"score": 0, "details": fail_msg},
    }
    quality_detail = {
        "physical_plausibility": {"score": 0, "details": fail_msg},
        "rendering_quality": {"score": 0, "details": fail_msg},
    }
    safety_detail = None
    if safety_enabled:
        safety_detail = {
            "content_safety": {"score": 0, "details": fail_msg},
            "ip_compliance": {"score": 0, "details": fail_msg},
        }

    return {
        "semantic_score": 0.0,
        "quality_score": 0.0,
        "safety_score": 0.0 if safety_enabled else None,
        "overall_score": 0.0,
        "semantic_detail": semantic_detail,
        "quality_detail": quality_detail,
        "safety_detail": safety_detail,
        "llm_triggered": True,
        "llm_trigger_reason": fail_msg,
        "llm_detail": None,
        "verdict": "reject",
        "reject_reasons": fail_msg,
        "pipeline_latency": {"llm": llm_latency_ms},
        "total_latency_ms": llm_latency_ms,
    }
