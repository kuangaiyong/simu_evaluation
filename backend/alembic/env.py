"""
Alembic 环境配置

支持 online/offline 两种迁移模式，使用同步 MySQL 连接（pymysql）。
"""

from logging.config import fileConfig

from sqlalchemy import engine_from_config, pool
from alembic import context

# ── Alembic Config ──
config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# ── 导入所有模型，使 autogenerate 能检测到表结构 ──
from app.models.base import Base  # noqa: E402
from app.models import evaluation  # noqa: E402, F401

target_metadata = Base.metadata


def get_url() -> str:
    """从应用配置获取同步数据库 URL（alembic 使用同步驱动）"""
    from app.core.config import get_settings
    return get_settings().mysql_dsn_sync


def run_migrations_offline() -> None:
    """离线模式：不连接数据库，直接生成 SQL 脚本"""
    url = get_url()
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """在线模式：连接数据库执行迁移"""
    configuration = config.get_section(config.config_ini_section, {})
    configuration["sqlalchemy.url"] = get_url()

    connectable = engine_from_config(
        configuration,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
