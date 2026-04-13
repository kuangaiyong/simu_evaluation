"""
Celery 批量评价任务
"""

import asyncio
from typing import Optional

from loguru import logger

from app.tasks.celery_app import celery_app


def _run_async(coro):
    """在 Celery worker（同步进程）中运行异步代码"""
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


@celery_app.task(bind=True, name="run_batch_evaluation")
def run_batch_evaluation(
    self,
    task_id: int,
    images_data: list[dict],
    config_snapshot: Optional[dict] = None,
):
    """
    批量评价 Celery 任务。

    Args:
        task_id: 数据库任务 ID
        images_data: [{"prompt": ..., "generated_image_url": ..., "reference_image_url": ...}]
        config_snapshot: 配置快照
    """
    logger.info(f"开始批量评价任务 #{task_id}，共 {len(images_data)} 张图片")
    _run_async(_process_batch(self, task_id, images_data, config_snapshot))


async def _process_batch(
    celery_task,
    task_id: int,
    images_data: list[dict],
    config_snapshot: Optional[dict],
):
    """异步处理批量评价"""
    from sqlalchemy import select
    from sqlalchemy.ext.asyncio import AsyncSession

    from app.core.config import get_settings
    from app.core.database import async_session_factory
    from app.models.evaluation import EvaluationResult, EvaluationTask
    from app.services.orchestrator import get_orchestrator
    from app.utils.image import load_image

    settings = get_settings()
    orchestrator = get_orchestrator()

    weights = config_snapshot.get("weights") if config_snapshot else None
    thresholds = config_snapshot.get("thresholds") if config_snapshot else None
    safety_enabled = config_snapshot.get("safety_enabled", True) if config_snapshot else True

    completed = 0
    failed = 0

    # 分批处理，控制并发
    batch_size = settings.batch_concurrency
    for i in range(0, len(images_data), batch_size):
        batch = images_data[i : i + batch_size]

        tasks = []
        for item in batch:
            tasks.append(
                _evaluate_single(
                    orchestrator, task_id, item,
                    weights, thresholds, safety_enabled,
                )
            )

        results = await asyncio.gather(*tasks, return_exceptions=True)

        for result in results:
            if isinstance(result, Exception):
                logger.error(f"批量评价单图失败: {result}")
                failed += 1
            else:
                completed += 1

        # 更新进度
        async with async_session_factory() as db:
            stmt = select(EvaluationTask).where(EvaluationTask.id == task_id)
            row = await db.execute(stmt)
            task = row.scalar_one_or_none()
            if task:
                task.completed_images = completed
                task.failed_images = failed
                await db.commit()

        # 更新 Celery 进度
        celery_task.update_state(
            state="PROGRESS",
            meta={
                "completed": completed,
                "failed": failed,
                "total": len(images_data),
            },
        )

    # 最终更新状态
    async with async_session_factory() as db:
        stmt = select(EvaluationTask).where(EvaluationTask.id == task_id)
        row = await db.execute(stmt)
        task = row.scalar_one_or_none()
        if task:
            task.status = "completed" if failed == 0 else "failed"
            task.completed_images = completed
            task.failed_images = failed
            await db.commit()

    logger.info(
        f"批量评价任务 #{task_id} 完成: 成功={completed}, 失败={failed}"
    )


async def _evaluate_single(
    orchestrator,
    task_id: int,
    item: dict,
    weights, thresholds, safety_enabled,
):
    """评价单张图片并保存结果（支持多参考图）"""
    from app.core.database import async_session_factory
    from app.models.evaluation import EvaluationResult
    from app.utils.image import load_image, save_base64_image

    prompt = item["prompt"]
    # 兼容新旧格式
    gen_urls = item.get("generated_image_urls") or []
    if not gen_urls and item.get("generated_image_url"):
        gen_urls = [item["generated_image_url"]]

    ref_urls = item.get("reference_image_urls") or []
    if not ref_urls and item.get("reference_image_url"):
        ref_urls = [item["reference_image_url"]]

    # 加载参考图
    reference_images = []
    saved_ref_urls = []
    for ref_url in ref_urls:
        ref_img = await load_image(ref_url)
        reference_images.append(ref_img)
        saved_ref_urls.append(save_base64_image(ref_url))

    # 逐张生成图评价
    for gen_url in gen_urls:
        generated_image = await load_image(gen_url)
        saved_gen_url = save_base64_image(gen_url)

        result = await orchestrator.evaluate(
            prompt=prompt,
            generated_image=generated_image,
            reference_images=reference_images if reference_images else None,
            weights=weights,
            thresholds=thresholds,
            safety_enabled=safety_enabled,
        )

        # 保存结果
        async with async_session_factory() as db:
            record = EvaluationResult(
                task_id=task_id,
                prompt=prompt,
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
            await db.commit()
