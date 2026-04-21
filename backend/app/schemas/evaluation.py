"""
Pydantic Schema 定义

用于 API 请求/响应的数据验证和序列化。
"""

from datetime import datetime
from typing import Optional, Union

from pydantic import BaseModel, Field, model_validator


WEIGHT_TARGET_TOTAL = 1.0
WEIGHT_TOTAL_EPSILON = 1e-6


def _format_weight_percent(total: float) -> str:
    percentage = total * 100
    if percentage.is_integer():
        return f"{int(percentage)}%"
    return f"{percentage:.2f}%"


def _ensure_weight_total(label: str, total: float) -> None:
    if abs(total - WEIGHT_TARGET_TOTAL) <= WEIGHT_TOTAL_EPSILON:
        return
    raise ValueError(f"{label}权重合计必须为100%，当前为{_format_weight_percent(total)}")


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

    @model_validator(mode="after")
    def validate_weight_totals(self):
        dimension_map = {
            "语义一致性": self.semantic_consistency,
            "图像质量": self.image_quality,
            "安全合规": self.safety_compliance,
        }

        _ensure_weight_total("三大类", sum(item.weight for item in dimension_map.values()))
        for label, item in dimension_map.items():
            _ensure_weight_total(f"{label}子类", sum(item.sub_weights.values()))

        return self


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
    """实时评价请求 — 支持单图和多图两种模式

    单图模式（向后兼容）:
        generated_image_url: str
        reference_image_url: Optional[str]

    多图模式:
        generated_image_urls: list[str]  (最多 9 张)
        reference_image_urls: list[str]  (最多 9 张)

    N 张生成图 → N 个独立评价结果（每个评价: 1 张生成图 + 所有参考图 + prompt）
    """
    prompt: str = Field(..., description="输入提示词")
    media_type: str = Field("image", description="媒体类型: image, video, text")

    # 单图模式（向后兼容）
    generated_image_url: Optional[str] = Field(None, description="单张生成图片 URL 或路径")
    reference_image_url: Optional[str] = Field(None, description="单张参考图片 URL 或路径")

    # 多图模式
    generated_image_urls: Optional[list[str]] = Field(None, description="多张生成图片 URL 列表（最多 9 张）", max_length=9)
    reference_image_urls: Optional[list[str]] = Field(None, description="多张参考图片 URL 列表（最多 9 张）", max_length=9)

    config_id: Optional[int] = Field(None, description="评价配置 ID（不传则使用默认配置）")

    @model_validator(mode="after")
    def normalize_images(self):
        """将单图/多图统一为 list 格式"""
        # 生成图: 至少需要一张
        if self.generated_image_urls:
            pass  # 多图模式优先
        elif self.generated_image_url:
            self.generated_image_urls = [self.generated_image_url]
        else:
            raise ValueError("必须提供至少一张生成图片（generated_image_url 或 generated_image_urls）")

        if len(self.generated_image_urls) > 9:
            raise ValueError("生成图片最多 9 张")

        # 参考图: 可选
        if self.reference_image_urls:
            pass
        elif self.reference_image_url:
            self.reference_image_urls = [self.reference_image_url]
        else:
            self.reference_image_urls = []

        if len(self.reference_image_urls) > 9:
            raise ValueError("参考图片最多 9 张")

        return self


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


class EvaluateResponse(BaseModel):
    """单张图片评价结果"""
    id: int
    prompt: str
    media_type: str = "image"
    generated_image_url: str  # 当前评价的那张生成图
    reference_image_urls: list[str] = []  # 所有参考图

    # 三大维度
    semantic_score: float
    quality_score: float
    safety_score: Optional[float]
    overall_score: float

    # 详细
    semantic_detail: Optional[dict] = None
    quality_detail: Optional[dict] = None
    safety_detail: Optional[dict] = None

    # 决策
    verdict: str  # adopt / reject / warning
    reject_reasons: Optional[str]

    # LLM
    llm_triggered: bool
    llm_trigger_reason: Optional[str]

    # 性能
    total_latency_ms: int

    # 时间
    created_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class MultiEvaluateResponse(BaseModel):
    """多图评价结果（1 次提交返回 N 个评价）"""
    task_id: int
    total_images: int
    results: list[EvaluateResponse]


# ── 批量评价 ──

class BatchImageItem(BaseModel):
    prompt: str
    generated_image_url: Optional[str] = None
    reference_image_url: Optional[str] = None
    generated_image_urls: Optional[list[str]] = None
    reference_image_urls: Optional[list[str]] = None

    @model_validator(mode="after")
    def normalize_images(self):
        """统一为 list 格式"""
        if self.generated_image_urls:
            pass
        elif self.generated_image_url:
            self.generated_image_urls = [self.generated_image_url]
        else:
            raise ValueError("必须提供至少一张生成图片")

        if self.reference_image_urls:
            pass
        elif self.reference_image_url:
            self.reference_image_urls = [self.reference_image_url]
        else:
            self.reference_image_urls = []

        return self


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
