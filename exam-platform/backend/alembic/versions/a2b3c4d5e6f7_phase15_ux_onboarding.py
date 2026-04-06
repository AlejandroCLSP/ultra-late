"""phase15_ux_onboarding

Revision ID: a2b3c4d5e6f7
Revises: 302ffbf662ad
Create Date: 2026-04-04 12:00:00.000000

Phase 15: UX and Onboarding Overhaul schema changes.

Step A: Add is_fixture boolean column to resources table.
Step B: Create system_config table with seed rows.
Step C: Create crawl_progress table.
Step D: Tag existing fixture resources.
"""
from typing import Sequence, Union

import re

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'a2b3c4d5e6f7'
down_revision: Union[str, Sequence[str], None] = '302ffbf662ad'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # ------------------------------------------------------------------
    # Step A: Add is_fixture column to resources
    # ------------------------------------------------------------------
    with op.batch_alter_table('resources') as batch_op:
        batch_op.add_column(
            sa.Column(
                'is_fixture',
                sa.Boolean(),
                nullable=False,
                server_default=sa.text('0'),
            )
        )

    # ------------------------------------------------------------------
    # Step B: Create system_config table
    # ------------------------------------------------------------------
    op.create_table(
        'system_config',
        sa.Column('key', sa.String(100), primary_key=True),
        sa.Column('value', sa.Text(), nullable=False),
        sa.Column(
            'updated_at',
            sa.DateTime(),
            nullable=False,
            server_default=sa.text('CURRENT_TIMESTAMP'),
        ),
    )

    # Seed initial rows
    op.execute(
        sa.text(
            "INSERT INTO system_config (key, value) VALUES "
            "('show_fixtures_in_catalogue', 'false'), "
            "('crawl_subjects', '[]'), "
            "('onboarding_completed', 'false'), "
            "('platform_name', 'Exam Platform')"
        )
    )

    # ------------------------------------------------------------------
    # Step C: Create crawl_progress table
    # ------------------------------------------------------------------
    op.create_table(
        'crawl_progress',
        sa.Column('id', sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column(
            'crawl_id',
            sa.Integer(),
            sa.ForeignKey('crawl_logs.id', ondelete='CASCADE'),
            nullable=False,
        ),
        sa.Column('phase', sa.String(30), nullable=False),
        sa.Column(
            'status',
            sa.String(20),
            nullable=False,
            server_default=sa.text("'pending'"),
        ),
        sa.Column(
            'message',
            sa.Text(),
            nullable=False,
            server_default=sa.text("''"),
        ),
        sa.Column(
            'detail_json',
            sa.Text(),
            nullable=False,
            server_default=sa.text("'{}'"),
        ),
        sa.Column(
            'updated_at',
            sa.DateTime(),
            nullable=False,
            server_default=sa.text('CURRENT_TIMESTAMP'),
        ),
    )
    op.create_index(
        'idx_crawl_progress_crawl_id',
        'crawl_progress',
        ['crawl_id'],
    )

    # ------------------------------------------------------------------
    # Step D: Tag fixture resources
    # ------------------------------------------------------------------
    conn = op.get_bind()

    # Simple pattern matches
    conn.execute(sa.text(
        "UPDATE resources SET is_fixture = 1 WHERE "
        "title LIKE '%AccuracyTest%' OR "
        "title LIKE '%Fixture%' OR "
        "title LIKE '%Seed%' OR "
        "source_url LIKE 'file://%' OR "
        "source_url LIKE 'test://%'"
    ))

    # Hex-suffix pattern: fetch candidates and filter in Python
    rows = conn.execute(sa.text(
        "SELECT id, title FROM resources WHERE title LIKE '%Test Paper %'"
    )).fetchall()

    pattern = re.compile(r'Test Paper [0-9a-f]{4,}')
    ids_to_tag = [r[0] for r in rows if r[1] and pattern.search(r[1])]
    if ids_to_tag:
        id_list = ','.join(str(i) for i in ids_to_tag)
        conn.execute(sa.text(
            f"UPDATE resources SET is_fixture = 1 WHERE id IN ({id_list})"
        ))


def downgrade() -> None:
    op.drop_index('idx_crawl_progress_crawl_id', table_name='crawl_progress')
    op.drop_table('crawl_progress')
    op.drop_table('system_config')

    with op.batch_alter_table('resources') as batch_op:
        batch_op.drop_column('is_fixture')
