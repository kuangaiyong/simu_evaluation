"""
评价调度器

调用多模态大模型统一评价引擎，聚合结果并生成最终评价。
"""

import time
from typing import Optional

from loguru import logger
from PIL import Image

from app.services.models.llm_client import call_llm_evaluate
from app.services.scoring import aggregate_scores


class EvaluationOrchestrator:
    """多模态大模型统一评价调度器"""

    async def evaluate(
        self,
        prompt: str,
        generated_image: Image.Image,
        reference_image: Optional[Image.Image] = None,
        weights: Optional[dict] = None,
        thresholds: Optional[dict] = None,
        safety_enabled: bool = True,
        **kwargs,
    ) -> dict:
        """
        调用多模态大模型进行统一评价并聚合结果。

        Returns:
            完整评价结果字典，包含各维度分数、详情、决策等。
        """
        start = time.perf_counter()

        # 默认权重和阈值
        if weights is None:
            weights = _default_weights()
        if thresholds is None:
            thresholds = _default_thresholds()

        # ── 调用 LLM 统一评价 ──
        llm_result = await call_llm_evaluate(
            prompt=prompt,
            generated_image=generated_image,
            reference_image=reference_image,
            safety_enabled=safety_enabled,
        )

        llm_latency_ms = int((time.perf_counter() - start) * 1000)

        if llm_result is None:
            # LLM 调用失败，返回降级结果
            logger.warning("LLM 评价调用失败，返回降级结果")
            return _fallback_full_result(safety_enabled, llm_latency_ms)

        # ── 提取子分数 ──
        semantic_detail = llm_result.get("semantic_consistency", {})
        quality_detail = llm_result.get("image_quality", {})
        safety_detail = llm_result.get("safety_compliance") if safety_enabled else None

        # ── 聚合评分 & 决策 ──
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
            # 三大维度分数
            "semantic_score": decision["semantic_score"],
            "quality_score": decision["quality_score"],
            "safety_score": decision["safety_score"],
            "overall_score": decision["overall_score"],
            # 详情
            "semantic_detail": semantic_detail,
            "quality_detail": quality_detail,
            "safety_detail": safety_detail,
            # Pipeline 原始数据（LLM 模式下无传统模型分数）
            "pipeline_scores": {},
            # LLM
            "llm_triggered": True,
            "llm_trigger_reason": "LLM-First 统一评价模式",
            "llm_detail": llm_result,
            # 决策
            "verdict": decision["verdict"],
            "reject_reasons": "; ".join(decision["reject_reasons"]) if decision["reject_reasons"] else None,
            # 性能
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


def _fallback_full_result(safety_enabled: bool, llm_latency_ms: int) -> dict:
    """LLM 调用失败时的降级结果（所有维度评分为 0，verdict 为 reject）"""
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
        "pipeline_scores": {},
        "llm_triggered": True,
        "llm_trigger_reason": fail_msg,
        "llm_detail": None,
        "verdict": "reject",
        "reject_reasons": fail_msg,
        "pipeline_latency": {"llm": llm_latency_ms},
        "total_latency_ms": llm_latency_ms,
    }


# 全局单例
_orchestrator: EvaluationOrchestrator | None = None


def get_orchestrator() -> EvaluationOrchestrator:
    global _orchestrator
    if _orchestrator is None:
        _orchestrator = EvaluationOrchestrator()
    return _orchestrator
