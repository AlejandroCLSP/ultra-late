"""phase8_export_record

Revision ID: a1b2c3d4e5f6
Revises: 79864c31f483
Create Date: 2026-04-04

Phase 8: export_record table for recording export operations.
Stores what formats were generated, by whom, for which paper, and
where the files are stored on disk.
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "a1b2c3d4e5f6"
down_revision: Union[str, None] = "79864c31f483"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "export_record",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("paper_build_id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("formats_generated", sa.Text(), nullable=False),
        sa.Column("file_paths", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.ForeignKeyConstraint(
            ["paper_build_id"],
            ["paper_build.id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_export_record_paper_build_id",
        "export_record",
        ["paper_build_id"],
    )
    op.create_index(
        "ix_export_record_user_id",
        "export_record",
        ["user_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_export_record_user_id", table_name="export_record")
    op.drop_index("ix_export_record_paper_build_id", table_name="export_record")
    op.drop_table("export_record")
