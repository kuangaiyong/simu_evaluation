"""
数据库模型定义

包含评价任务、评价结果、评价配置三张核心表。
"""

from datetime import datetime
from typing import Optional

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.mysql import JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin


class EvaluationTask(Base, TimestampMixin):
    """评价任务表"""

    __tablename__ = "evaluation_tasks"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    task_type: Mapped[str] = mapped_column(
        Enum("realtime", "batch", name="task_type_enum"), nullable=False
    )
    media_type: Mapped[str] = mapped_column(
        String(32), nullable=False, default="image", server_default="image",
        comment="媒体类型: image, video, text"
    )
    status: Mapped[str] = mapped_column(
        Enum("pending", "processing", "completed", "failed", name="task_status_enum"),
        nullable=False,
        default="pending",
    )
    config_id: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    config_snapshot: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    total_images: Mapped[int] = mapped_column(Integer, default=0)
    completed_images: Mapped[int] = mapped_column(Integer, default=0)
    failed_images: Mapped[int] = mapped_column(Integer, default=0)
    celery_task_id: Mapped[Optional[str]] = mapped_column(
        String(255), nullable=True
    )

    # 关联
    results: Mapped[list["EvaluationResult"]] = relationship(
        back_populates="task", lazy="selectin"
    )


class EvaluationResult(Base, TimestampMixin):
    """评价结果表"""

    __tablename__ = "evaluation_results"
    __table_args__ = (
        Index("idx_task_id", "task_id"),
        Index("idx_verdict", "verdict"),
        Index("idx_created", "created_at"),
        Index("idx_overall_score", "overall_score"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    task_id: Mapped[Optional[int]] = mapped_column(ForeignKey("evaluation_tasks.id"), nullable=True)
    media_type: Mapped[str] = mapped_column(
        String(32), nullable=False, default="image", server_default="image",
        comment="媒体类型: image, video, text"
    )
    prompt: Mapped[str] = mapped_column(Text, nullable=False)
    generated_image_url: Mapped[str] = mapped_column(String(512), nullable=False)
    reference_image_url: Mapped[Optional[str]] = mapped_column(
        String(512), nullable=True
    )
    # 多参考图支持（JSON 数组）
    reference_image_urls: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)

    # ── 三大维度评分 ──
    semantic_score: Mapped[Optional[float]] = mapped_column(
        Numeric(5, 2), nullable=True
    )
    quality_score: Mapped[Optional[float]] = mapped_column(
        Numeric(5, 2), nullable=True
    )
    safety_score: Mapped[Optional[float]] = mapped_column(
        Numeric(5, 2), nullable=True
    )
    overall_score: Mapped[Optional[float]] = mapped_column(
        Numeric(5, 2), nullable=True
    )

    # ── 详细结果 JSON ──
    semantic_detail: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    quality_detail: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    safety_detail: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)

    # ── Pipeline 各模型原始分数 ──
    clip_score: Mapped[Optional[float]] = mapped_column(Numeric(7, 4), nullable=True)
    blip_nli_label: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    blip_nli_score: Mapped[Optional[float]] = mapped_column(
        Numeric(7, 4), nullable=True
    )
    musiq_score: Mapped[Optional[float]] = mapped_column(Numeric(5, 2), nullable=True)
    ssim_score: Mapped[Optional[float]] = mapped_column(Numeric(7, 4), nullable=True)
    lpips_score: Mapped[Optional[float]] = mapped_column(Numeric(7, 4), nullable=True)
    nudenet_score: Mapped[Optional[float]] = mapped_column(
        Numeric(7, 4), nullable=True
    )
    hand_check: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    ocr_detections: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)

    # ── LLM fallback ──
    llm_triggered: Mapped[bool] = mapped_column(Boolean, default=False)
    llm_trigger_reason: Mapped[Optional[str]] = mapped_column(
        String(256), nullable=True
    )
    llm_detail: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)

    # ── 决策 ──
    verdict: Mapped[Optional[str]] = mapped_column(
        Enum("adopt", "reject", "warning", name="verdict_enum"), nullable=True
    )
    reject_reasons: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # ── 性能 ──
    pipeline_latency: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    total_latency_ms: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    # 关联
    task: Mapped[Optional["EvaluationTask"]] = relationship(back_populates="results")


class EvaluationConfig(Base, TimestampMixin):
    """评价配置表"""

    __tablename__ = "evaluation_configs"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False, unique=True)
    description: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)

    # ── 权重 ──
    weights: Mapped[dict] = mapped_column(
        JSON,
        nullable=False,
        default=lambda: {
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
        },
    )

    # ── 阈值 ──
    thresholds: Mapped[dict] = mapped_column(
        JSON,
        nullable=False,
        default=lambda: {
            "overall_reject": 60,
            "semantic_reject": 50,
            "safety_veto": True,
            "quality_warning": 55,
        },
    )

    # ── 开关 ──
    safety_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    llm_fallback_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    is_default: Mapped[bool] = mapped_column(Boolean, default=False)
