"""
FastAPI 应用入口
"""

import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.core.config import get_settings
from app.core.database import close_redis, engine
from app.models.base import Base
from app.models import evaluation  # noqa: F401 — 确保模型注册到 metadata


settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    # 启动：创建上传目录
    os.makedirs(settings.upload_dir, exist_ok=True)

    # 自动建表（初次部署时创建所有数据库表）
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    yield

    # 关闭：释放资源
    await close_redis()
    await engine.dispose()


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="AI 生成图片评价系统 — 多模态大模型统一评价方案",
    lifespan=lifespan,
)

# ── CORS ──
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── 静态文件（上传的图片） ──
os.makedirs(settings.upload_dir, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=settings.upload_dir), name="uploads")

# ── 注册路由 ──
from app.api import evaluation, batch, config, report  # noqa: E402

app.include_router(evaluation.router, prefix="/api/v1", tags=["评价"])
app.include_router(batch.router, prefix="/api/v1", tags=["批量评价"])
app.include_router(config.router, prefix="/api/v1", tags=["配置"])
app.include_router(report.router, prefix="/api/v1", tags=["报告"])


@app.get("/health")
async def health_check():
    return {"status": "ok", "version": settings.app_version}
