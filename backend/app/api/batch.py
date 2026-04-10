"""
批量评价 API 路由
"""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.models.evaluation import EvaluationConfig, EvaluationTask
from app.schemas.evaluation import (
    BatchEvaluateRequest,
    BatchTaskResponse,
    TaskStatusResponse,
)

router = APIRouter()


@router.post("/batch/evaluate", response_model=BatchTaskResponse)
async def create_batch_evaluation(
    request: BatchEvaluateRequest,
    db: AsyncSession = Depends(get_db),
):
    """
    创建批量评价任务。

    图片列表提交后，通过 Celery 异步处理。
    """
    # 获取配置
    config = None
    config_snapshot = None
    if request.config_id:
        stmt = select(EvaluationConfig).where(EvaluationConfig.id == request.config_id)
        row = await db.execute(stmt)
        config = row.scalar_one_or_none()
        if not config:
            raise HTTPException(status_code=404, detail=f"配置 ID {request.config_id} 不存在")
        config_snapshot = {
            "weights": config.weights,
            "thresholds": config.thresholds,
            "safety_enabled": config.safety_enabled,
            "llm_fallback_enabled": config.llm_fallback_enabled,
        }

    # 创建任务
    task = EvaluationTask(
        task_type="batch",
        status="pending",
        config_id=request.config_id,
        config_snapshot=config_snapshot,
        total_images=len(request.images),
        completed_images=0,
        failed_images=0,
    )
    db.add(task)
    await db.flush()

    # 提交 Celery 任务
    from app.tasks.evaluation import run_batch_evaluation

    images_data = [item.model_dump() for item in request.images]
    celery_result = run_batch_evaluation.delay(task.id, images_data, config_snapshot)

    task.celery_task_id = celery_result.id
    task.status = "processing"
    await db.flush()

    return BatchTaskResponse(
        task_id=task.id,
        celery_task_id=celery_result.id,
        status="processing",
        total_images=len(request.images),
        message=f"批量评价任务已提交，共 {len(request.images)} 张图片",
    )


@router.get("/batch/tasks/{task_id}", response_model=TaskStatusResponse)
async def get_task_status(task_id: int, db: AsyncSession = Depends(get_db)):
    """查询批量任务状态"""
    stmt = select(EvaluationTask).where(EvaluationTask.id == task_id)
    row = await db.execute(stmt)
    task = row.scalar_one_or_none()
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")
    return task


@router.get("/batch/tasks")
async def list_tasks(
    status: str | None = None,
    page: int = 1,
    page_size: int = 20,
    db: AsyncSession = Depends(get_db),
):
    """分页查询批量任务列表"""
    from sqlalchemy import func

    stmt = select(EvaluationTask).where(
        EvaluationTask.task_type == "batch"
    ).order_by(EvaluationTask.id.desc())

    if status:
        stmt = stmt.where(EvaluationTask.status == status)

    count_stmt = select(func.count()).select_from(stmt.subquery())
    total = (await db.execute(count_stmt)).scalar() or 0

    stmt = stmt.offset((page - 1) * page_size).limit(page_size)
    rows = await db.execute(stmt)
    tasks = rows.scalars().all()

    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": [
            TaskStatusResponse.model_validate(t).model_dump() for t in tasks
        ],
    }
