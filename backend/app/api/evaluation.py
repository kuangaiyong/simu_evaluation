"""
实时评价 API 路由
"""

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from datetime import datetime

from app.core.database import get_db
from app.models.evaluation import EvaluationConfig, EvaluationResult, EvaluationTask
from app.schemas.evaluation import EvaluateRequest, EvaluateResponse
from app.services.orchestrator import get_orchestrator
from app.utils.image import load_image, save_base64_image

router = APIRouter()


@router.post("/evaluate", response_model=EvaluateResponse)
async def evaluate_image(
    request: EvaluateRequest,
    db: AsyncSession = Depends(get_db),
):
    """
    实时评价单张 AI 生成图片。

    接收提示词、生成图片（URL/路径）、可选参考图，返回评价结果。
    """
    # 加载配置
    config = await _get_config(db, request.config_id)
    weights = config.weights if config else None
    thresholds = config.thresholds if config else None
    safety_enabled = config.safety_enabled if config else True

    # 加载图片
    try:
        generated_image = await load_image(request.generated_image_url)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"无法加载生成图片: {e}")

    reference_image = None
    if request.reference_image_url:
        try:
            reference_image = await load_image(request.reference_image_url)
        except Exception as e:
            raise HTTPException(status_code=400, detail=f"无法加载参考图片: {e}")

    # 创建实时任务记录
    task = EvaluationTask(
        task_type="realtime",
        status="processing",
        config_snapshot={"weights": weights, "thresholds": thresholds} if config else None,
        total_images=1,
        completed_images=0,
    )
    db.add(task)
    await db.flush()

    # 执行评价
    orchestrator = get_orchestrator()
    result = await orchestrator.evaluate(
        prompt=request.prompt,
        generated_image=generated_image,
        reference_image=reference_image,
        weights=weights,
        thresholds=thresholds,
        safety_enabled=safety_enabled,
    )

    # 将 base64 图片保存为文件，DB 只存路径
    saved_generated_url = save_base64_image(request.generated_image_url)
    saved_reference_url = (
        save_base64_image(request.reference_image_url)
        if request.reference_image_url
        else None
    )

    # 保存结果
    record = EvaluationResult(
        task_id=task.id,
        prompt=request.prompt,
        generated_image_url=saved_generated_url,
        reference_image_url=saved_reference_url,
        semantic_score=result["semantic_score"],
        quality_score=result["quality_score"],
        safety_score=result["safety_score"],
        overall_score=result["overall_score"],
        semantic_detail=result["semantic_detail"],
        quality_detail=result["quality_detail"],
        safety_detail=result["safety_detail"],
        llm_triggered=result["llm_triggered"],
        llm_trigger_reason=result["llm_trigger_reason"],
        llm_detail=result.get("llm_detail"),
        verdict=result["verdict"],
        reject_reasons=result["reject_reasons"],
        pipeline_latency=result["pipeline_latency"],
        total_latency_ms=result["total_latency_ms"],
    )
    db.add(record)

    # 更新任务状态
    task.status = "completed"
    task.completed_images = 1
    await db.flush()

    now = datetime.utcnow()
    return EvaluateResponse(
        id=record.id,
        prompt=record.prompt,
        generated_image_url=_ensure_upload_url(saved_generated_url),
        reference_image_url=_ensure_upload_url(saved_reference_url) if saved_reference_url else None,
        semantic_score=result["semantic_score"],
        quality_score=result["quality_score"],
        safety_score=result["safety_score"],
        overall_score=result["overall_score"],
        semantic_detail=result["semantic_detail"],
        quality_detail=result["quality_detail"],
        safety_detail=result["safety_detail"],
        pipeline_scores=result["pipeline_scores"],
        verdict=result["verdict"],
        reject_reasons=result["reject_reasons"],
        llm_triggered=result["llm_triggered"],
        llm_trigger_reason=result["llm_trigger_reason"],
        total_latency_ms=result["total_latency_ms"],
        pipeline_latency=result["pipeline_latency"],
        created_at=now,
    )


@router.get("/results/{result_id}", response_model=EvaluateResponse)
async def get_result(result_id: int, db: AsyncSession = Depends(get_db)):
    """获取单条评价结果"""
    stmt = select(EvaluationResult).where(EvaluationResult.id == result_id)
    row = await db.execute(stmt)
    record = row.scalar_one_or_none()
    if not record:
        raise HTTPException(status_code=404, detail="评价结果不存在")

    return _record_to_response(record)


@router.get("/results")
async def list_results(
    task_id: int | None = None,
    verdict: str | None = None,
    page: int = 1,
    page_size: int = 20,
    db: AsyncSession = Depends(get_db),
):
    """分页查询评价结果"""
    stmt = select(EvaluationResult).order_by(EvaluationResult.id.desc())
    if task_id is not None:
        stmt = stmt.where(EvaluationResult.task_id == task_id)
    if verdict is not None:
        stmt = stmt.where(EvaluationResult.verdict == verdict)

    # 总数
    from sqlalchemy import func
    count_stmt = select(func.count()).select_from(stmt.subquery())
    total = (await db.execute(count_stmt)).scalar() or 0

    # 分页
    stmt = stmt.offset((page - 1) * page_size).limit(page_size)
    rows = await db.execute(stmt)
    records = rows.scalars().all()

    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": [_record_to_response(r) for r in records],
    }


async def _get_config(db: AsyncSession, config_id: int | None) -> EvaluationConfig | None:
    """获取评价配置"""
    if config_id:
        stmt = select(EvaluationConfig).where(EvaluationConfig.id == config_id)
    else:
        stmt = select(EvaluationConfig).where(EvaluationConfig.is_default == True)
    row = await db.execute(stmt)
    return row.scalar_one_or_none()


def _record_to_response(record: EvaluationResult) -> dict:
    """ORM 记录转响应格式"""
    return {
        "id": record.id,
        "prompt": record.prompt,
        "generated_image_url": _ensure_upload_url(record.generated_image_url),
        "reference_image_url": _ensure_upload_url(record.reference_image_url) if record.reference_image_url else None,
        "semantic_score": float(record.semantic_score or 0),
        "quality_score": float(record.quality_score or 0),
        "safety_score": float(record.safety_score) if record.safety_score is not None else None,
        "overall_score": float(record.overall_score or 0),
        "semantic_detail": record.semantic_detail or {},
        "quality_detail": record.quality_detail or {},
        "safety_detail": record.safety_detail,
        "pipeline_scores": {
            "clip_score": float(record.clip_score) if record.clip_score else None,
            "blip_nli_label": record.blip_nli_label,
            "blip_nli_score": float(record.blip_nli_score) if record.blip_nli_score else None,
            "musiq_score": float(record.musiq_score) if record.musiq_score else None,
            "ssim_score": float(record.ssim_score) if record.ssim_score else None,
            "lpips_score": float(record.lpips_score) if record.lpips_score else None,
            "nudenet_score": float(record.nudenet_score) if record.nudenet_score else None,
            "hand_check": record.hand_check,
            "ocr_detections": record.ocr_detections,
        },
        "verdict": record.verdict or "unknown",
        "reject_reasons": record.reject_reasons,
        "llm_triggered": record.llm_triggered,
        "llm_trigger_reason": record.llm_trigger_reason,
        "total_latency_ms": record.total_latency_ms or 0,
        "pipeline_latency": record.pipeline_latency,
        "created_at": record.created_at.isoformat() if record.created_at else None,
    }


def _ensure_upload_url(url: str) -> str:
    """确保图片 URL 包含 /uploads/ 前缀，以便前端正确加载。"""
    if not url:
        return url
    # 已是完整 URL、Data URL 或已有 /uploads/ 前缀
    if url.startswith(("http://", "https://", "data:", "/uploads/", "/")):
        return url
    # 纯文件名 → 添加 /uploads/ 前缀
    return f"/uploads/{url}"
