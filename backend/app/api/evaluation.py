"""
实时评价 API 路由

支持单图和多图两种模式：
- 单图: 1 张生成图 → 1 个评价结果
- 多图: N 张生成图 → N 个评价结果（每个: 1 张生成图 + 所有参考图 + prompt）
  多图采用 asyncio.gather 并行评价，单张失败不影响其他图片。
"""

import asyncio
import json as json_module
from typing import Union

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from datetime import datetime
from loguru import logger

from app.core.database import get_db
from app.models.evaluation import EvaluationConfig, EvaluationResult, EvaluationTask
from app.schemas.evaluation import (
    EvaluateRequest,
    EvaluateResponse,
    MultiEvaluateResponse,
)
from app.services.orchestrator import get_orchestrator
from app.utils.image import load_image, save_base64_image

router = APIRouter()


@router.post("/evaluate", response_model=Union[EvaluateResponse, MultiEvaluateResponse])
async def evaluate_image(
    request: EvaluateRequest,
    db: AsyncSession = Depends(get_db),
):
    """
    实时评价 AI 生成图片。

    - 单图模式: 1 张生成图 → 返回 EvaluateResponse
    - 多图模式: N 张生成图 → 返回 MultiEvaluateResponse (含 N 个评价结果)
    """
    # 加载配置
    config = await _get_config(db, request.config_id)
    weights = config.weights if config else None
    thresholds = config.thresholds if config else None
    safety_enabled = config.safety_enabled if config else True

    gen_urls = request.generated_image_urls  # validator 已统一为 list
    ref_urls = request.reference_image_urls  # validator 已统一为 list (可能为空)

    # 加载所有参考图片（共享给每个生成图的评价）
    reference_images = []
    saved_ref_urls = []
    for i, ref_url in enumerate(ref_urls):
        try:
            ref_img = await load_image(ref_url)
            reference_images.append(ref_img)
            saved_ref_urls.append(save_base64_image(ref_url))
        except Exception as e:
            raise HTTPException(status_code=400, detail=f"无法加载第 {i + 1} 张参考图片: {e}")

    # 创建任务记录
    total_count = len(gen_urls)
    task = EvaluationTask(
        task_type="realtime",
        media_type=request.media_type,
        status="processing",
        config_snapshot={"weights": weights, "thresholds": thresholds} if config else None,
        total_images=total_count,
        completed_images=0,
    )
    db.add(task)
    await db.flush()

    orchestrator = get_orchestrator()
    responses = []

    async def _evaluate_single(i: int, gen_url: str):
        """评价单张生成图，返回 (index, EvaluateResponse) 或 (index, error_string)"""
        try:
            generated_image = await load_image(gen_url)
        except Exception as e:
            return i, f"无法加载第 {i + 1} 张生成图片: {e}"

        try:
            result = await orchestrator.evaluate(
                prompt=request.prompt,
                generated_image=generated_image,
                reference_images=reference_images if reference_images else None,
                weights=weights,
                thresholds=thresholds,
                safety_enabled=safety_enabled,
            )
        except Exception as e:
            logger.error(f"第 {i + 1} 张生成图评价失败: {type(e).__name__}: {e}")
            return i, f"第 {i + 1} 张生成图评价失败: {e}"

        # 保存图片文件
        saved_gen_url = save_base64_image(gen_url)
        saved_ref_url_list = [_ensure_upload_url(u) for u in saved_ref_urls]

        # 保存结果到 DB
        record = EvaluationResult(
            task_id=task.id,
            media_type=request.media_type,
            prompt=request.prompt,
            generated_image_url=saved_gen_url,
            reference_image_url=saved_ref_urls[0] if saved_ref_urls else None,
            reference_image_urls=saved_ref_urls if saved_ref_urls else None,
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
        await db.flush()

        now = datetime.utcnow()
        resp = EvaluateResponse(
            id=record.id,
            prompt=record.prompt,
            media_type=request.media_type,
            generated_image_url=_ensure_upload_url(saved_gen_url),
            reference_image_urls=saved_ref_url_list,
            semantic_score=result["semantic_score"],
            quality_score=result["quality_score"],
            safety_score=result["safety_score"],
            overall_score=result["overall_score"],
            semantic_detail=result["semantic_detail"],
            quality_detail=result["quality_detail"],
            safety_detail=result["safety_detail"],
            verdict=result["verdict"],
            reject_reasons=result["reject_reasons"],
            llm_triggered=result["llm_triggered"],
            llm_trigger_reason=result["llm_trigger_reason"],
            total_latency_ms=result["total_latency_ms"],
            created_at=now,
        )
        return i, resp

    # 并行评价所有生成图
    tasks = [_evaluate_single(i, url) for i, url in enumerate(gen_urls)]
    eval_results = await asyncio.gather(*tasks, return_exceptions=True)

    # 按原始顺序收集结果，跳过失败项
    errors = []
    for item in sorted(eval_results, key=lambda x: x[0] if isinstance(x, tuple) else 999):
        if isinstance(item, Exception):
            errors.append(str(item))
            continue
        idx, result_or_error = item
        if isinstance(result_or_error, str):
            errors.append(result_or_error)
            logger.warning(f"评价跳过: {result_or_error}")
        else:
            responses.append(result_or_error)

    if errors:
        logger.warning(f"多图评价部分失败 ({len(errors)}/{total_count}): {errors}")

    if not responses:
        raise HTTPException(
            status_code=500,
            detail=f"所有图片评价失败: {'; '.join(errors)}"
        )

    task.completed_images = len(responses)

    # 更新任务状态
    task.status = "completed"
    await db.flush()

    # 单图模式: 直接返回单个结果（向后兼容）
    if total_count == 1:
        return responses[0]

    # 多图模式: 返回包装结果
    return MultiEvaluateResponse(
        task_id=task.id,
        total_images=total_count,
        results=responses,
    )


@router.post("/evaluate/stream")
async def evaluate_image_stream(
    request: EvaluateRequest,
    db: AsyncSession = Depends(get_db),
):
    """
    SSE 流式评价端点 — 多图评价时逐张推送进度和结果。

    事件类型:
    - progress: {"completed": N, "total": M, "current_index": i}
    - result:   单张 EvaluateResponse JSON
    - error:    {"index": i, "message": "错误信息"}
    - done:     {"task_id": X, "total": M, "succeeded": S, "failed": F}
    """
    config = await _get_config(db, request.config_id)
    weights = config.weights if config else None
    thresholds = config.thresholds if config else None
    safety_enabled = config.safety_enabled if config else True

    gen_urls = request.generated_image_urls
    ref_urls = request.reference_image_urls

    # 加载参考图
    reference_images = []
    saved_ref_urls = []
    for i, ref_url in enumerate(ref_urls):
        try:
            ref_img = await load_image(ref_url)
            reference_images.append(ref_img)
            saved_ref_urls.append(save_base64_image(ref_url))
        except Exception as e:
            raise HTTPException(status_code=400, detail=f"无法加载第 {i + 1} 张参考图片: {e}")

    total_count = len(gen_urls)
    task = EvaluationTask(
        task_type="realtime",
        media_type=request.media_type,
        status="processing",
        config_snapshot={"weights": weights, "thresholds": thresholds} if config else None,
        total_images=total_count,
        completed_images=0,
    )
    db.add(task)
    await db.flush()

    orchestrator = get_orchestrator()

    async def _sse_generator():
        succeeded = 0
        failed = 0

        for i, gen_url in enumerate(gen_urls):
            # 推送进度
            yield _sse_event("progress", {
                "completed": succeeded,
                "total": total_count,
                "current_index": i,
                "message": f"正在评价第 {i + 1}/{total_count} 张...",
            })

            try:
                generated_image = await load_image(gen_url)
                result = await orchestrator.evaluate(
                    prompt=request.prompt,
                    generated_image=generated_image,
                    reference_images=reference_images if reference_images else None,
                    weights=weights,
                    thresholds=thresholds,
                    safety_enabled=safety_enabled,
                )

                saved_gen_url = save_base64_image(gen_url)
                saved_ref_url_list = [_ensure_upload_url(u) for u in saved_ref_urls]

                record = EvaluationResult(
                    task_id=task.id,
                    media_type=request.media_type,
                    prompt=request.prompt,
                    generated_image_url=saved_gen_url,
                    reference_image_url=saved_ref_urls[0] if saved_ref_urls else None,
                    reference_image_urls=saved_ref_urls if saved_ref_urls else None,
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
                await db.flush()

                now = datetime.utcnow()
                resp_data = {
                    "id": record.id,
                    "index": i,
                    "prompt": record.prompt,
                    "media_type": request.media_type,
                    "generated_image_url": _ensure_upload_url(saved_gen_url),
                    "reference_image_urls": saved_ref_url_list,
                    "semantic_score": result["semantic_score"],
                    "quality_score": result["quality_score"],
                    "safety_score": result["safety_score"],
                    "overall_score": result["overall_score"],
                    "semantic_detail": result["semantic_detail"],
                    "quality_detail": result["quality_detail"],
                    "safety_detail": result["safety_detail"],
                    "verdict": result["verdict"],
                    "reject_reasons": result["reject_reasons"],
                    "llm_triggered": result["llm_triggered"],
                    "llm_trigger_reason": result["llm_trigger_reason"],
                    "total_latency_ms": result["total_latency_ms"],
                    "created_at": now.isoformat(),
                }
                succeeded += 1
                yield _sse_event("result", resp_data)

            except Exception as e:
                failed += 1
                logger.error(f"SSE 评价第 {i + 1} 张失败: {e}")
                yield _sse_event("error", {"index": i, "message": str(e)})

        # 更新任务状态
        task.completed_images = succeeded
        task.status = "completed"
        await db.flush()

        yield _sse_event("done", {
            "task_id": task.id,
            "total": total_count,
            "succeeded": succeeded,
            "failed": failed,
        })

    return StreamingResponse(
        _sse_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


def _sse_event(event: str, data: dict) -> str:
    """格式化 SSE 事件"""
    return f"event: {event}\ndata: {json_module.dumps(data, ensure_ascii=False)}\n\n"


@router.get("/results/{result_id}", response_model=EvaluateResponse)
async def get_result(result_id: int, db: AsyncSession = Depends(get_db)):
    """获取单条评价结果"""
    stmt = select(EvaluationResult).where(EvaluationResult.id == result_id)
    row = await db.execute(stmt)
    record = row.scalar_one_or_none()
    if not record:
        raise HTTPException(status_code=404, detail="评价结果不存在")

    return _record_to_response(record)


@router.delete("/results/{result_id}")
async def delete_result(result_id: int, db: AsyncSession = Depends(get_db)):
    """删除单条评价结果"""
    stmt = select(EvaluationResult).where(EvaluationResult.id == result_id)
    row = await db.execute(stmt)
    record = row.scalar_one_or_none()
    if not record:
        raise HTTPException(status_code=404, detail="评价结果不存在")
    await db.delete(record)
    await db.flush()
    return {"message": "删除成功", "id": result_id}


@router.post("/results/batch-delete")
async def batch_delete_results(
    payload: dict,
    db: AsyncSession = Depends(get_db),
):
    """
    批量删除评价结果。

    请求体: {"ids": [1, 2, 3]}
    """
    ids = payload.get("ids", [])
    if not ids:
        raise HTTPException(status_code=400, detail="请提供要删除的结果 ID 列表")

    stmt = select(EvaluationResult).where(EvaluationResult.id.in_(ids))
    rows = await db.execute(stmt)
    records = rows.scalars().all()

    deleted_ids = []
    for record in records:
        deleted_ids.append(record.id)
        await db.delete(record)
    await db.flush()

    return {"message": f"成功删除 {len(deleted_ids)} 条", "deleted_ids": deleted_ids}


@router.get("/results")
async def list_results(
    task_id: int | None = None,
    verdict: str | None = None,
    min_score: float | None = None,
    max_score: float | None = None,
    keyword: str | None = None,
    page: int = 1,
    page_size: int = 20,
    db: AsyncSession = Depends(get_db),
):
    """分页查询评价结果，支持综合分范围和提示词关键字过滤"""
    stmt = select(EvaluationResult).order_by(EvaluationResult.id.desc())
    if task_id is not None:
        stmt = stmt.where(EvaluationResult.task_id == task_id)
    if verdict is not None:
        stmt = stmt.where(EvaluationResult.verdict == verdict)
    if min_score is not None:
        stmt = stmt.where(EvaluationResult.overall_score >= min_score)
    if max_score is not None:
        stmt = stmt.where(EvaluationResult.overall_score <= max_score)
    if keyword:
        stmt = stmt.where(EvaluationResult.prompt.ilike(f"%{keyword}%"))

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
    # 参考图: 优先使用新的 JSON 数组字段，回退到旧的单图字段
    ref_urls = record.reference_image_urls or []
    if not ref_urls and record.reference_image_url:
        ref_urls = [record.reference_image_url]
    ref_urls = [_ensure_upload_url(u) for u in ref_urls]

    return {
        "id": record.id,
        "prompt": record.prompt,
        "media_type": getattr(record, "media_type", "image"),
        "generated_image_url": _ensure_upload_url(record.generated_image_url),
        "reference_image_urls": ref_urls,
        "semantic_score": float(record.semantic_score or 0),
        "quality_score": float(record.quality_score or 0),
        "safety_score": float(record.safety_score) if record.safety_score is not None else None,
        "overall_score": float(record.overall_score or 0),
        "semantic_detail": record.semantic_detail or {},
        "quality_detail": record.quality_detail or {},
        "safety_detail": record.safety_detail,
        "verdict": record.verdict or "unknown",
        "reject_reasons": record.reject_reasons,
        "llm_triggered": record.llm_triggered,
        "llm_trigger_reason": record.llm_trigger_reason,
        "total_latency_ms": record.total_latency_ms or 0,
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
