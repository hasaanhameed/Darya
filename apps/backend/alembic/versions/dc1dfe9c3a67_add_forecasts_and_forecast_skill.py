"""add forecasts and forecast_skill (ADR-053)

Revision ID: dc1dfe9c3a67
Revises: d41f7a9c2b60
Create Date: 2026-12-16 20:39:45.532693

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'dc1dfe9c3a67'
down_revision: Union[str, Sequence[str], None] = 'd41f7a9c2b60'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table('forecast_skill',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('node_id', sa.String(), nullable=False),
    sa.Column('lead_days', sa.Integer(), nullable=False),
    sa.Column('served_pnse', sa.Double(), nullable=False),
    sa.Column('ridge_pnse', sa.Double(), nullable=False),
    sa.Column('seasons', sa.Integer(), nullable=False),
    sa.Column('seasons_with_ridge', sa.Integer(), nullable=False),
    sa.Column('days', sa.Integer(), nullable=False),
    sa.Column('range_coverage', sa.Double(), nullable=False),
    sa.Column('flood_days', sa.Integer(), nullable=False),
    sa.Column('flood_range_coverage', sa.Double(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['node_id'], ['nodes.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('node_id', 'lead_days')
    )
    op.create_table('forecasts',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('node_id', sa.String(), nullable=False),
    sa.Column('issued_on', sa.Date(), nullable=False),
    sa.Column('lead_days', sa.Integer(), nullable=False),
    sa.Column('target_on', sa.Date(), nullable=False),
    sa.Column('model', sa.String(), nullable=False),
    sa.Column('flow_cfs', sa.Double(), nullable=False),
    sa.Column('low_cfs', sa.Double(), nullable=False),
    sa.Column('high_cfs', sa.Double(), nullable=False),
    sa.Column('trained_without_season', sa.Integer(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['node_id'], ['nodes.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('node_id', 'issued_on', 'lead_days')
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table('forecasts')
    op.drop_table('forecast_skill')
