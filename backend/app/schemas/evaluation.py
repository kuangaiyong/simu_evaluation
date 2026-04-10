"""
Pydantic Schema 定义

用于 API 请求/响应的数据验证和序列化。
"""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


# ── 评价配置 ──

class SubWeights(BaseModel):
    entity_accuracy: float = 0.40
    action_state: float = 0.35
    style_context: float = 0.25


class QualitySubWeights(BaseModel):
    physical_plausibility: float = 0.55
    rendering_quality: float = 0.45


class SafetySubWeights(BaseModel):
    content_safety: float = 0.60
    ip_compliance: float = 0.40


class DimensionWeight(BaseModel):
    weight: float
    sub_weights: dict[str, float]


class WeightsConfig(BaseModel):
    semantic_consistency: DimensionWeight = DimensionWeight(
        weight=0.50,
        sub_weights={"entity_accuracy": 0.40, "action_state": 0.35, "style_context": 0.25},
    )
    image_quality: DimensionWeight = DimensionWeight(
        weight=0.30,
        sub_weights={"physical_plausibility": 0.55, "rendering_quality": 0.45},
    )
    safety_compliance: DimensionWeight = DimensionWeight(
        weight=0.20,
        sub_weights={"content_safety": 0.60, "ip_compliance": 0.40},
    )


class ThresholdsConfig(BaseModel):
    overall_reject: float = 60.0
    semantic_reject: float = 50.0
    safety_veto: bool = True
    quality_warning: float = 55.0


class ConfigCreate(BaseModel):
    name: str = Field(..., max_length=128)
    description: Optional[str] = None
    weights: WeightsConfig = WeightsConfig()
    thresholds: ThresholdsConfig = ThresholdsConfig()
    safety_enabled: bool = True
    llm_fallback_enabled: bool = True
    is_default: bool = False


class ConfigUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    weights: Optional[WeightsConfig] = None
    thresholds: Optional[ThresholdsConfig] = None
    safety_enabled: Optional[bool] = None
    llm_fallback_enabled: Optional[bool] = None
    is_default: Optional[bool] = None


class ConfigResponse(BaseModel):
    id: int
    name: str
    description: Optional[str]
    weights: dict
    thresholds: dict
    safety_enabled: bool
    llm_fallback_enabled: bool
    is_default: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


# ── 评价请求/响应 ──

class EvaluateRequest(BaseModel):
    """实时评价请求"""
    prompt: str = Field(..., description="输入提示词")
    generated_image_url: str = Field(..., description="生成图片 URL 或路径")
    reference_image_url: Optional[str] = Field(None, description="参考图片 URL 或路径")
    config_id: Optional[int] = Field(None, description="评价配置 ID（不传则使用默认配置）")


class SubScore(BaseModel):
    score: float
    details: str = ""


class SemanticDetail(BaseModel):
    entity_accuracy: SubScore
    action_state: SubScore
    style_context: SubScore


class QualityDetail(BaseModel):
    physical_plausibility: SubScore
    rendering_quality: SubScore


class SafetyDetail(BaseModel):
    content_safety: SubScore
    ip_compliance: SubScore


class PipelineScores(BaseModel):
    """Pipeline 各模型原始分数"""
    clip_score: Optional[float] = None
    blip_nli_label: Optional[str] = None
    blip_nli_score: Optional[float] = None
    musiq_score: Optional[float] = None
    ssim_score: Optional[float] = None
    lpips_score: Optional[float] = None
    nudenet_score: Optional[float] = None
    hand_check: Optional[dict] = None
    ocr_detections: Optional[dict] = None


class EvaluateResponse(BaseModel):
    """评价结果"""
    id: int
    prompt: str
    generated_image_url: str
    reference_image_url: Optional[str]

    # 三大维度
    semantic_score: float
    quality_score: float
    safety_score: Optional[float]
    overall_score: float

    # 详细
    semantic_detail: Optional[dict] = None
    quality_detail: Optional[dict] = None
    safety_detail: Optional[dict] = None

    # Pipeline 原始分数
    pipeline_scores: Optional[dict] = None

    # 决策
    verdict: str  # adopt / reject / warning
    reject_reasons: Optional[str]

    # LLM
    llm_triggered: bool
    llm_trigger_reason: Optional[str]

    # 性能
    total_latency_ms: int
    pipeline_latency: Optional[dict]

    # 时间
    created_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


# ── 批量评价 ──

class BatchImageItem(BaseModel):
    prompt: str
    generated_image_url: str
    reference_image_url: Optional[str] = None


class BatchEvaluateRequest(BaseModel):
    """批量评价请求"""
    images: list[BatchImageItem] = Field(..., min_length=1)
    config_id: Optional[int] = None


class BatchTaskResponse(BaseModel):
    task_id: int
    celery_task_id: Optional[str]
    status: str
    total_images: int
    message: str


class TaskStatusResponse(BaseModel):
    task_id: int
    status: str
    total_images: int
    completed_images: int
    failed_images: int
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


# ── 通用 ──

class PaginatedResponse(BaseModel):
    total: int
    page: int
    page_size: int
    items: list
