"""phase12_collections_usage_tracking

Revision ID: 302ffbf662ad
Revises: a1b2c3d4e5f6
Create Date: 2026-04-04 21:13:00.037414

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '302ffbf662ad'
down_revision: Union[str, Sequence[str], None] = 'a1b2c3d4e5f6'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Phase 12: add student_profile_id to question_usage_records."""
    # Add student_profile_id column to question_usage_records.
    # SQLite doesn't support ADD COLUMN with FK natively — batch mode recreates the table.
    with op.batch_alter_table("question_usage_records", recreate="auto") as batch_op:
        batch_op.add_column(
            sa.Column(
                "student_profile_id",
                sa.Integer(),
                nullable=True,
            )
        )
        batch_op.create_index(
            "ix_question_usage_records_student_profile_id",
            ["student_profile_id"],
        )


def downgrade() -> None:
    """Remove student_profile_id from question_usage_records."""
    with op.batch_alter_table("question_usage_records", recreate="auto") as batch_op:
        batch_op.drop_index("ix_question_usage_records_student_profile_id")
        batch_op.drop_column("student_profile_id")
