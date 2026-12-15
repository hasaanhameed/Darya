"""add ffc_daily_flows (ADR-052)

Revision ID: d41f7a9c2b60
Revises: c67951eaea53
Create Date: 2026-12-15 20:30:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'd41f7a9c2b60'
down_revision: Union[str, Sequence[str], None] = 'c67951eaea53'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table('ffc_daily_flows',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('node_id', sa.String(), nullable=False),
    sa.Column('observed_on', sa.Date(), nullable=False),
    sa.Column('reading_time', sa.Time(), nullable=True),
    sa.Column('level_ft', sa.Float(), nullable=True),
    sa.Column('inflow_cfs', sa.Float(), nullable=True),
    sa.Column('outflow_cfs', sa.Float(), nullable=True),
    sa.Column('flags', sa.ARRAY(sa.String()), server_default=sa.text("'{}'"), nullable=False),
    sa.Column('source_file', sa.String(), nullable=False),
    sa.Column('page', sa.Integer(), nullable=False),
    sa.Column('ingested_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['node_id'], ['nodes.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('node_id', 'observed_on')
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table('ffc_daily_flows')
