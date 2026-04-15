"""
应用配置管理

使用 pydantic-settings 从环境变量和 .env 文件加载配置。
"""

from functools import lru_cache
from typing import Optional

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """应用全局配置"""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    # ── 基础 ──
    app_name: str = "SimuEvaluation"
    app_version: str = "0.1.0"
    debug: bool = False

    # ── 服务 ──
    host: str = "0.0.0.0"
    port: int = 8000
    workers: int = 4

    # ── MySQL ──
    mysql_host: str = "127.0.0.1"
    mysql_port: int = 3306
    mysql_user: str = "root"
    mysql_password: str = ""
    mysql_db: str = "simu_evaluation"

    @property
    def mysql_dsn(self) -> str:
        return (
            f"mysql+aiomysql://{self.mysql_user}:{self.mysql_password}"
            f"@{self.mysql_host}:{self.mysql_port}/{self.mysql_db}"
            "?charset=utf8mb4"
        )

    @property
    def mysql_dsn_sync(self) -> str:
        return (
            f"mysql+pymysql://{self.mysql_user}:{self.mysql_password}"
            f"@{self.mysql_host}:{self.mysql_port}/{self.mysql_db}"
            "?charset=utf8mb4"
        )

    # ── Redis ──
    redis_host: str = "127.0.0.1"
    redis_port: int = 6379
    redis_db: int = 0
    redis_password: Optional[str] = None

    @property
    def redis_url(self) -> str:
        auth = f":{self.redis_password}@" if self.redis_password else ""
        return f"redis://{auth}{self.redis_host}:{self.redis_port}/{self.redis_db}"

    # ── Celery ──
    celery_broker_db: int = 1
    celery_backend_db: int = 2

    @property
    def celery_broker_url(self) -> str:
        auth = f":{self.redis_password}@" if self.redis_password else ""
        return f"redis://{auth}{self.redis_host}:{self.redis_port}/{self.celery_broker_db}"

    @property
    def celery_backend_url(self) -> str:
        auth = f":{self.redis_password}@" if self.redis_password else ""
        return f"redis://{auth}{self.redis_host}:{self.redis_port}/{self.celery_backend_db}"

    # ── 文件存储 ──
    upload_dir: str = "./uploads"
    max_upload_size_mb: int = 50

    # ── 多模态 LLM（统一评价引擎）──
    # 供应商标识，影响兼容性行为（URL 补全、思考模式处理等）
    # 可选值: zhipu | openai | qwen | vllm | custom
    llm_provider: str = "openai"
    llm_api_url: str = "http://localhost:8080/v1/chat/completions"
    llm_api_key: str = ""
    llm_model: str = "default"
    llm_timeout: int = 300
    llm_max_tokens: int = 2048
    llm_temperature: float = 0.1

    # ── 评价默认参数 ──
    batch_concurrency: int = 8

    # ── CORS ──
    cors_origins: list[str] = Field(default=["*"])


@lru_cache
def get_settings() -> Settings:
    return Settings()
