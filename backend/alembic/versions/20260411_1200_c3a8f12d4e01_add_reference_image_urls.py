"""add reference_image_urls JSON column

Revision ID: c3a8f12d4e01
Revises: b166e6b07075
Create Date: 2026-04-11 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'c3a8f12d4e01'
down_revision: Union[str, None] = 'b166e6b07075'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        'evaluation_results',
        sa.Column('reference_image_urls', sa.JSON(), nullable=True, comment='参考图片 URL 列表 (JSON array)')
    )


def downgrade() -> None:
    op.drop_column('evaluation_results', 'reference_image_urls')
