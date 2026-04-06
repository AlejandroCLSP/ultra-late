"""phase7_paper_build_v2

Revision ID: 8d7284a2f4ac
Revises: 1af07f98fd4b
Create Date: 2026-04-04 18:23:52.117553

Phase 7: PaperBuild, PaperSection, PaperQuestion, PaperVersion, Collection tables.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '8d7284a2f4ac'
down_revision: Union[str, Sequence[str], None] = '1af07f98fd4b'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create Phase 7 tables: paper_build, paper_section, paper_question, paper_version, collection."""

    op.create_table(
        'paper_build',
        sa.Column('id', sa.Integer(), nullable=False, autoincrement=True),
        sa.Column('title', sa.String(500), nullable=False),
        sa.Column('subject', sa.String(200), nullable=True),
        sa.Column('board_attribution', sa.String(200), nullable=True),
        sa.Column('qualification_level', sa.String(50), nullable=True),
        sa.Column('tier', sa.String(50), nullable=True),
        sa.Column('tiered_mode', sa.Boolean(), nullable=False, default=False),
        sa.Column('date', sa.String(20), nullable=True),
        sa.Column('duration_minutes', sa.Integer(), nullable=True),
        sa.Column('instructions', sa.Text(), nullable=True),
        sa.Column('total_marks', sa.Integer(), nullable=False, default=0),
        sa.Column('status', sa.String(20), nullable=False, default='Draft'),
        sa.Column('watermark_text', sa.String(200), nullable=True),
        sa.Column('cover_page_config', sa.Text(), nullable=True),
        sa.Column('reference_supplement_id', sa.Integer(), nullable=True),
        sa.Column('created_by', sa.Integer(), nullable=True),
        sa.Column('current_version_id', sa.Integer(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(['created_by'], ['users.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['reference_supplement_id'], ['reference_documents.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
    )

    op.create_table(
        'paper_section',
        sa.Column('id', sa.Integer(), nullable=False, autoincrement=True),
        sa.Column('paper_build_id', sa.Integer(), nullable=False),
        sa.Column('title', sa.String(300), nullable=False, default='Section A'),
        sa.Column('instructions', sa.Text(), nullable=True),
        sa.Column('question_type_descriptor', sa.String(300), nullable=True),
        sa.Column('order_index', sa.Integer(), nullable=False, default=0),
        sa.Column('marks', sa.Integer(), nullable=False, default=0),
        sa.ForeignKeyConstraint(['paper_build_id'], ['paper_build.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )

    op.create_table(
        'paper_question',
        sa.Column('id', sa.Integer(), nullable=False, autoincrement=True),
        sa.Column('paper_section_id', sa.Integer(), nullable=False),
        sa.Column('question_id', sa.Integer(), nullable=False),
        sa.Column('order_index', sa.Integer(), nullable=False, default=0),
        sa.Column('answer_space_override', sa.Text(), nullable=True),
        sa.Column('tier_assignment', sa.String(20), nullable=True),
        sa.Column('custom_marks', sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(['paper_section_id'], ['paper_section.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['question_id'], ['questions.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )

    op.create_table(
        'paper_version',
        sa.Column('id', sa.Integer(), nullable=False, autoincrement=True),
        sa.Column('paper_build_id', sa.Integer(), nullable=False),
        sa.Column('version_number', sa.Integer(), nullable=False, default=1),
        sa.Column('version_label', sa.String(300), nullable=True),
        sa.Column('snapshot', sa.Text(), nullable=True),
        sa.Column('created_by', sa.Integer(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(['paper_build_id'], ['paper_build.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['created_by'], ['users.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
    )

    op.create_table(
        'collection',
        sa.Column('id', sa.Integer(), nullable=False, autoincrement=True),
        sa.Column('name', sa.String(300), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('user_id', sa.Integer(), nullable=True),
        sa.Column('question_ids', sa.Text(), nullable=False, default='[]'),
        sa.Column('is_shared', sa.Boolean(), nullable=False, default=False),
        sa.Column('shared_with', sa.Text(), nullable=False, default='[]'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )


def downgrade() -> None:
    """Drop Phase 7 tables."""
    op.drop_table('collection')
    op.drop_table('paper_version')
    op.drop_table('paper_question')
    op.drop_table('paper_section')
    op.drop_table('paper_build')
