"""create service table

Revision ID: 0ecbd332641f
Revises: ab74c22a8d72
Create Date: 2025-09-15 20:43:39.573812

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '0ecbd332641f'
down_revision: Union[str, Sequence[str], None] = 'ab74c22a8d72'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    pass


def downgrade() -> None:
    """Downgrade schema."""
    pass
