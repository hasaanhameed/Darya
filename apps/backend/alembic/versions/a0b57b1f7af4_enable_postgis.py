"""Enable the PostGIS extension (ADR-026)

Revision ID: a0b57b1f7af4
Revises: 38e33b60eddb
Create Date: 2026-12-05 14:49:40.770331

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'a0b57b1f7af4'
down_revision: Union[str, Sequence[str], None] = '38e33b60eddb'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.execute("CREATE EXTENSION IF NOT EXISTS postgis")


def downgrade() -> None:
    """Downgrade schema."""
    op.execute("DROP EXTENSION IF EXISTS postgis")
