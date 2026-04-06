"""phase1_resource_crawllog

Revision ID: 001_phase1_models
Revises: 7bbcb2c59c91
Create Date: 2026-04-03

Creates the core Phase 1 tables:
  - resource_groups: Groups related PDF documents (QP + MS + ER)
  - resources: Individual PDF documents discovered by the crawler
  - crawl_logs: Audit records for each crawl execution
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "001_phase1_models"
down_revision: Union[str, Sequence[str], None] = "7bbcb2c59c91"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create Phase 1 tables."""

    # ------------------------------------------------------------------
    # resource_groups
    # ------------------------------------------------------------------
    op.create_table(
        "resource_groups",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("board", sa.String(20), nullable=False),
        sa.Column("subject", sa.String(100), nullable=False),
        sa.Column("year", sa.Integer, nullable=False),
        sa.Column("component", sa.String(100), nullable=True),
    )
    op.create_index("ix_resource_groups_board", "resource_groups", ["board"])
    op.create_index("ix_resource_groups_subject", "resource_groups", ["subject"])
    op.create_index("ix_resource_groups_year", "resource_groups", ["year"])

    # ------------------------------------------------------------------
    # resources
    # ------------------------------------------------------------------
    op.create_table(
        "resources",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("title", sa.String(300), nullable=True),
        sa.Column("original_filename", sa.String(300), nullable=True),
        sa.Column("exam_board", sa.String(20), nullable=False),
        sa.Column("subject", sa.String(100), nullable=True),
        sa.Column("subject_code", sa.String(30), nullable=True),
        sa.Column("qualification_level", sa.String(20), nullable=True),
        sa.Column("year", sa.Integer, nullable=True),
        sa.Column("session", sa.String(30), nullable=True),
        sa.Column("tier", sa.String(20), nullable=True),
        sa.Column("component", sa.String(100), nullable=True),
        sa.Column("document_type", sa.String(30), nullable=False),
        sa.Column("region", sa.String(30), nullable=True),
        sa.Column("is_pre_reform", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("source_url", sa.String(1000), nullable=False),
        sa.Column("alternate_urls", sa.Text, nullable=False, server_default="[]"),
        sa.Column("local_path", sa.String(1000), nullable=True),
        sa.Column("segment", sa.String(10), nullable=False, server_default="Public"),
        sa.Column("file_hash", sa.String(64), nullable=True),
        sa.Column("file_hash_history", sa.Text, nullable=False, server_default="[]"),
        sa.Column("file_size_bytes", sa.Integer, nullable=True),
        sa.Column("availability_status", sa.String(20), nullable=False, server_default="Available"),
        sa.Column("extraction_status", sa.String(30), nullable=False, server_default="Pending"),
        sa.Column("metadata_confidence", sa.Float, nullable=True),
        sa.Column("first_discovered", sa.DateTime, nullable=False),
        sa.Column("last_verified", sa.DateTime, nullable=False),
        sa.Column(
            "resource_group_id",
            sa.Integer,
            sa.ForeignKey("resource_groups.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )
    op.create_index("ix_resources_exam_board", "resources", ["exam_board"])
    op.create_index("ix_resources_subject", "resources", ["subject"])
    op.create_index("ix_resources_subject_code", "resources", ["subject_code"])
    op.create_index("ix_resources_qualification_level", "resources", ["qualification_level"])
    op.create_index("ix_resources_year", "resources", ["year"])
    op.create_index("ix_resources_session", "resources", ["session"])
    op.create_index("ix_resources_document_type", "resources", ["document_type"])
    op.create_index("ix_resources_source_url", "resources", ["source_url"])
    op.create_index("ix_resources_file_hash", "resources", ["file_hash"])
    op.create_index("ix_resources_original_filename", "resources", ["original_filename"])
    op.create_index("ix_resources_resource_group_id", "resources", ["resource_group_id"])
    op.create_index("ix_resources_availability_status", "resources", ["availability_status"])

    # ------------------------------------------------------------------
    # crawl_logs
    # ------------------------------------------------------------------
    op.create_table(
        "crawl_logs",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("board", sa.String(20), nullable=False),
        sa.Column("crawl_type", sa.String(20), nullable=False, server_default="Full"),
        sa.Column("started_at", sa.DateTime, nullable=False),
        sa.Column("completed_at", sa.DateTime, nullable=True),
        sa.Column("duration_seconds", sa.Float, nullable=True),
        sa.Column("status", sa.String(20), nullable=False, server_default="Running"),
        sa.Column("resources_discovered", sa.Integer, nullable=False, server_default="0"),
        sa.Column("resources_downloaded", sa.Integer, nullable=False, server_default="0"),
        sa.Column("resources_updated", sa.Integer, nullable=False, server_default="0"),
        sa.Column("resources_failed", sa.Integer, nullable=False, server_default="0"),
        sa.Column("errors", sa.Text, nullable=True),
        sa.Column("anomalies_detected", sa.Text, nullable=True),
    )
    op.create_index("ix_crawl_logs_board", "crawl_logs", ["board"])
    op.create_index("ix_crawl_logs_status", "crawl_logs", ["status"])
    op.create_index("ix_crawl_logs_started_at", "crawl_logs", ["started_at"])


def downgrade() -> None:
    """Drop Phase 1 tables."""
    op.drop_table("crawl_logs")
    op.drop_table("resources")
    op.drop_table("resource_groups")
