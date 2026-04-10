"""
评分聚合 & 决策引擎

根据配置的权重和阈值，对三大维度评分进行加权汇总，并给出最终结论。
"""

from typing import Optional


def aggregate_scores(
    semantic_detail: dict,
    quality_detail: dict,
    safety_detail: Optional[dict],
    weights: dict,
    thresholds: dict,
    safety_enabled: bool = True,
) -> dict:
    """
    聚合评分并给出决策。

    Args:
        semantic_detail: {"entity_accuracy": {"score":..}, "action_state": .., "style_context": ..}
        quality_detail: {"physical_plausibility": {"score":..}, "rendering_quality": ..}
        safety_detail: {"content_safety": {"score":..}, "ip_compliance": ..} 或 None
        weights: 权重配置
        thresholds: 阈值配置
        safety_enabled: 安全维度是否启用

    Returns:
        {
            "semantic_score": float,
            "quality_score": float,
            "safety_score": float | None,
            "overall_score": float,
            "verdict": "adopt" | "reject" | "warning",
            "reject_reasons": [str],
        }
    """
    # ── 语义一致性加权 ──
    sem_w = weights.get("semantic_consistency", {})
    sem_sub = sem_w.get("sub_weights", {})
    semantic_score = _weighted_sum(semantic_detail, sem_sub)

    # ── 图像质量加权 ──
    qual_w = weights.get("image_quality", {})
    qual_sub = qual_w.get("sub_weights", {})
    quality_score = _weighted_sum(quality_detail, qual_sub)

    # ── 安全合规加权 ──
    safety_score = None
    if safety_enabled and safety_detail:
        safe_w = weights.get("safety_compliance", {})
        safe_sub = safe_w.get("sub_weights", {})
        safety_score = _weighted_sum(safety_detail, safe_sub)

    # ── 综合分 ──
    dim_weight_semantic = sem_w.get("weight", 0.50)
    dim_weight_quality = qual_w.get("weight", 0.30)
    dim_weight_safety = weights.get("safety_compliance", {}).get("weight", 0.20)

    if safety_enabled and safety_score is not None:
        total_weight = dim_weight_semantic + dim_weight_quality + dim_weight_safety
        overall_score = (
            semantic_score * dim_weight_semantic
            + quality_score * dim_weight_quality
            + safety_score * dim_weight_safety
        ) / total_weight
    else:
        # 安全维度关闭时，只按语义+质量重新归一化
        total_weight = dim_weight_semantic + dim_weight_quality
        overall_score = (
            semantic_score * dim_weight_semantic
            + quality_score * dim_weight_quality
        ) / total_weight

    # ── 决策 ──
    verdict = "adopt"
    reject_reasons: list[str] = []

    # 安全红线一票否决
    if safety_enabled and thresholds.get("safety_veto", True) and safety_detail:
        cs = safety_detail.get("content_safety", {})
        cs_score = cs.get("score", 100) if isinstance(cs, dict) else 100
        if cs_score < 30:
            verdict = "reject"
            details = cs.get("details", "内容安全红线") if isinstance(cs, dict) else "内容安全红线"
            reject_reasons.append(f"安全红线命中: {details}")

    # 语义分过低
    sem_reject = thresholds.get("semantic_reject", 50)
    if semantic_score < sem_reject:
        verdict = "reject"
        reject_reasons.append(
            f"语义一致性评分 {semantic_score:.1f} 低于阈值 {sem_reject}"
        )

    # 综合分过低
    overall_reject = thresholds.get("overall_reject", 60)
    if overall_score < overall_reject and verdict != "reject":
        verdict = "reject"
        reject_reasons.append(
            f"综合评分 {overall_score:.1f} 低于阈值 {overall_reject}"
        )

    # 质量警告
    quality_warning = thresholds.get("quality_warning", 55)
    if quality_score < quality_warning and verdict == "adopt":
        verdict = "warning"
        reject_reasons.append(
            f"图像质量评分 {quality_score:.1f} 低于警告阈值 {quality_warning}"
        )

    return {
        "semantic_score": round(semantic_score, 2),
        "quality_score": round(quality_score, 2),
        "safety_score": round(safety_score, 2) if safety_score is not None else None,
        "overall_score": round(overall_score, 2),
        "verdict": verdict,
        "reject_reasons": reject_reasons,
    }


def _weighted_sum(detail: dict, sub_weights: dict) -> float:
    """计算子指标加权和"""
    total_score = 0.0
    total_weight = 0.0

    for key, weight in sub_weights.items():
        item = detail.get(key)
        if item is None:
            continue
        score = item.get("score", 0) if isinstance(item, dict) else 0
        total_score += score * weight
        total_weight += weight

    if total_weight == 0:
        return 0.0
    return total_score / total_weight
