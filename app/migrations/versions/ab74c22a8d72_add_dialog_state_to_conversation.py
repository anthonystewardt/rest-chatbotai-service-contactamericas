"""add dialog_state to conversation

Revision ID: ab74c22a8d72
Revises:
Create Date: 2025-09-13 20:21:39.704637
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql  # ← usamos JSONB de Postgres

# revision identifiers, used by Alembic.
revision: str = 'ab74c22a8d72'
down_revision: Union[str, Sequence[str], None] = None  # ⚠️ si ya tienes migraciones previas, pon aquí su ID
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema: add dialog_state JSONB column to conversation."""
    op.add_column(
        'conversation',
        sa.Column('dialog_state', postgresql.JSONB(astext_type=sa.Text()), nullable=True)
    )


def downgrade() -> None:
    """Downgrade schema: drop dialog_state column."""
    op.drop_column('conversation', 'dialog_state')
