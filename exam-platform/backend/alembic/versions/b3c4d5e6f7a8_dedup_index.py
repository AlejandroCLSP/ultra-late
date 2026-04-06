"""dedup_index

Revision ID: b3c4d5e6f7a8
Revises: a2b3c4d5e6f7
Create Date: 2026-04-04 12:01:00.000000

Phase 15 Part 2: Add composite deduplication index on resources table.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'b3c4d5e6f7a8'
down_revision: Union[str, Sequence[str], None] = 'a2b3c4d5e6f7'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_index(
        'idx_resources_dedup',
        'resources',
        ['title', 'exam_board', 'subject', 'year', 'session', 'document_type', 'component'],
    )


def downgrade() -> None:
    op.drop_index('idx_resources_dedup', table_name='resources')
