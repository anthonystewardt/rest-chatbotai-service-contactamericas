"""added description to service model

Revision ID: c4ea9e703fae
Revises: 0ecbd332641f
Create Date: 2025-09-16 21:57:56.660740

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'c4ea9e703fae'
down_revision: Union[str, Sequence[str], None] = '0ecbd332641f'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column('service', sa.Column('description', sa.Text(), nullable=True))


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column('service', 'description')
