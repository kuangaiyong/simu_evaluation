"""
评价配置 API 路由
"""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.models.evaluation import EvaluationConfig
from app.schemas.evaluation import ConfigCreate, ConfigResponse, ConfigUpdate

router = APIRouter()


@router.post("/configs", response_model=ConfigResponse)
async def create_config(
    request: ConfigCreate,
    db: AsyncSession = Depends(get_db),
):
    """创建评价配置"""
    config = EvaluationConfig(
        name=request.name,
        description=request.description,
        weights=request.weights.model_dump(),
        thresholds=request.thresholds.model_dump(),
        safety_enabled=request.safety_enabled,
        llm_fallback_enabled=request.llm_fallback_enabled,
        is_default=request.is_default,
    )

    # 如果设为默认，取消其他默认
    if request.is_default:
        await _clear_default(db)

    db.add(config)
    await db.flush()
    await db.refresh(config)
    return config


@router.get("/configs", response_model=list[ConfigResponse])
async def list_configs(db: AsyncSession = Depends(get_db)):
    """列出所有配置"""
    stmt = select(EvaluationConfig).order_by(EvaluationConfig.id.desc())
    rows = await db.execute(stmt)
    return rows.scalars().all()


@router.get("/configs/{config_id}", response_model=ConfigResponse)
async def get_config(config_id: int, db: AsyncSession = Depends(get_db)):
    """获取单个配置"""
    config = await _get_or_404(db, config_id)
    return config


@router.put("/configs/{config_id}", response_model=ConfigResponse)
async def update_config(
    config_id: int,
    request: ConfigUpdate,
    db: AsyncSession = Depends(get_db),
):
    """更新配置"""
    config = await _get_or_404(db, config_id)

    if request.name is not None:
        config.name = request.name
    if request.description is not None:
        config.description = request.description
    if request.weights is not None:
        config.weights = request.weights.model_dump()
    if request.thresholds is not None:
        config.thresholds = request.thresholds.model_dump()
    if request.safety_enabled is not None:
        config.safety_enabled = request.safety_enabled
    if request.llm_fallback_enabled is not None:
        config.llm_fallback_enabled = request.llm_fallback_enabled
    if request.is_default is not None:
        if request.is_default:
            await _clear_default(db)
        config.is_default = request.is_default

    await db.flush()
    await db.refresh(config)
    return config


@router.delete("/configs/{config_id}")
async def delete_config(config_id: int, db: AsyncSession = Depends(get_db)):
    """删除配置"""
    config = await _get_or_404(db, config_id)
    await db.delete(config)
    return {"message": "配置已删除"}


async def _get_or_404(db: AsyncSession, config_id: int) -> EvaluationConfig:
    stmt = select(EvaluationConfig).where(EvaluationConfig.id == config_id)
    row = await db.execute(stmt)
    config = row.scalar_one_or_none()
    if not config:
        raise HTTPException(status_code=404, detail="配置不存在")
    return config


async def _clear_default(db: AsyncSession) -> None:
    stmt = select(EvaluationConfig).where(EvaluationConfig.is_default == True)
    rows = await db.execute(stmt)
    for c in rows.scalars().all():
        c.is_default = False
