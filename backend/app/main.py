"""
FastAPI 应用入口
"""

import os
import traceback
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from loguru import logger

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


# ── 全局异常处理中间件 ──────────────────────────────────────

@app.middleware("http")
async def global_exception_middleware(request: Request, call_next):
    """
    捕获所有未处理的异常，返回统一格式的 JSON 错误响应，
    避免向客户端暴露内部堆栈信息。
    """
    try:
        response = await call_next(request)
        return response
    except Exception as exc:
        logger.error(
            f"Unhandled exception on {request.method} {request.url.path}: "
            f"{type(exc).__name__}: {exc}\n{traceback.format_exc()}"
        )
        return JSONResponse(
            status_code=500,
            content={"detail": "服务器内部错误，请联系管理员"},
        )


# ── 文件上传大小限制中间件 ──────────────────────────────────

MAX_UPLOAD_BYTES = settings.max_upload_size_mb * 1024 * 1024


@app.middleware("http")
async def upload_size_limit_middleware(request: Request, call_next):
    """
    对 POST/PUT 请求检查 Content-Length，
    超过 max_upload_size_mb 配置值时直接拒绝。
    """
    if request.method in ("POST", "PUT"):
        content_length = request.headers.get("content-length")
        if content_length and int(content_length) > MAX_UPLOAD_BYTES:
            return JSONResponse(
                status_code=413,
                content={
                    "detail": f"请求体过大，最大允许 {settings.max_upload_size_mb} MB"
                },
            )
    return await call_next(request)


# ── CORS ──────────────────────────────────────────────────

# 生产环境应在 .env 中配置具体域名列表，例如:
#   CORS_ORIGINS=["https://app.example.com","https://admin.example.com"]
# 开发环境默认 ["*"] 允许所有来源。
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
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
