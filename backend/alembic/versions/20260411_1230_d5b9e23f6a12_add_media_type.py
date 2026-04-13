"""add media_type column to tasks and results

Revision ID: d5b9e23f6a12
Revises: c3a8f12d4e01
Create Date: 2026-04-11 12:30:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'd5b9e23f6a12'
down_revision: Union[str, None] = 'c3a8f12d4e01'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        'evaluation_tasks',
        sa.Column('media_type', sa.String(32), nullable=False, server_default='image',
                   comment='媒体类型: image, video, text')
    )
    op.add_column(
        'evaluation_results',
        sa.Column('media_type', sa.String(32), nullable=False, server_default='image',
                   comment='媒体类型: image, video, text')
    )


def downgrade() -> None:
    op.drop_column('evaluation_results', 'media_type')
    op.drop_column('evaluation_tasks', 'media_type')
