"""add rain_station_nodes (ADR-049)

Revision ID: 3039bedb302e
Revises: c998b817332a
Create Date: 2026-12-14 20:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '3039bedb302e'
down_revision: Union[str, Sequence[str], None] = 'c998b817332a'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table('rain_station_nodes',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('station_id', sa.String(), nullable=False),
    sa.Column('node_id', sa.String(), nullable=False),
    sa.Column('area_type', sa.String(), nullable=False),
    sa.ForeignKeyConstraint(['node_id'], ['nodes.id'], ),
    sa.ForeignKeyConstraint(['station_id'], ['rain_stations.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('station_id', 'node_id', 'area_type')
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table('rain_station_nodes')
