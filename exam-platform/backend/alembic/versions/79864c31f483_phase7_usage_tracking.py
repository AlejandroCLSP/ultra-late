"""phase7_usage_tracking

Revision ID: 79864c31f483
Revises: 8d7284a2f4ac
Create Date: 2026-04-04 18:37:58.685862

Phase 7: question_usage_records table for tracking question usage per export.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '79864c31f483'
down_revision: Union[str, Sequence[str], None] = '8d7284a2f4ac'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create question_usage_records table."""
    op.create_table(
        'question_usage_records',
        sa.Column('id', sa.Integer(), nullable=False, autoincrement=True),
        sa.Column('question_id', sa.Integer(), nullable=False),
        sa.Column('paper_build_id', sa.Integer(), nullable=True),
        sa.Column('user_id', sa.Integer(), nullable=True),
        sa.Column('used_at', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(['paper_build_id'], ['paper_build.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['question_id'], ['questions.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_question_usage_records_question_id', 'question_usage_records', ['question_id'])
    op.create_index('ix_question_usage_records_user_id', 'question_usage_records', ['user_id'])
    op.create_index('ix_question_usage_records_used_at', 'question_usage_records', ['used_at'])


def downgrade() -> None:
    """Drop question_usage_records table."""
    op.drop_index('ix_question_usage_records_used_at', table_name='question_usage_records')
    op.drop_index('ix_question_usage_records_user_id', table_name='question_usage_records')
    op.drop_index('ix_question_usage_records_question_id', table_name='question_usage_records')
    op.drop_table('question_usage_records')
