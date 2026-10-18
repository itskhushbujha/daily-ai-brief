"""Create the Phase 1 collector schema.

Revision ID: 20261017_0001
Revises:
Create Date: 2026-10-17 00:00:00

"""
from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa


revision: str = "20261017_0001"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "sources",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("feed_url", sa.Text(), nullable=False),
        sa.Column("source_type", sa.String(length=50), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        sa.UniqueConstraint("name", name="uq_sources_name"),
        sa.UniqueConstraint("feed_url", name="uq_sources_feed_url"),
    )
    op.create_table(
        "fetch_runs",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column(
            "started_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        sa.Column("finished_at", sa.DateTime(timezone=True)),
        sa.Column(
            "status",
            sa.String(length=20),
            nullable=False,
            server_default="running",
        ),
        sa.Column(
            "sources_attempted", sa.Integer(), nullable=False, server_default="0"
        ),
        sa.Column("articles_found", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("articles_inserted", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("error_summary", sa.Text()),
        sa.CheckConstraint(
            "status IN ('running', 'success', 'partial', 'failure')",
            name="ck_fetch_runs_status",
        ),
        sa.CheckConstraint(
            "sources_attempted >= 0", name="ck_fetch_runs_sources_attempted"
        ),
        sa.CheckConstraint(
            "articles_found >= 0", name="ck_fetch_runs_articles_found"
        ),
        sa.CheckConstraint(
            "articles_inserted >= 0", name="ck_fetch_runs_articles_inserted"
        ),
    )
    op.create_index("ix_fetch_runs_status", "fetch_runs", ["status"])
    op.create_table(
        "articles",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column("source_id", sa.BigInteger(), nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("url", sa.Text(), nullable=False),
        sa.Column("published_at", sa.DateTime(timezone=True)),
        sa.Column(
            "first_seen_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        sa.Column(
            "last_seen_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        sa.Column("summary", sa.Text()),
        sa.Column("content_hash", sa.String(length=64)),
        sa.Column(
            "status", sa.String(length=20), nullable=False, server_default="new"
        ),
        sa.CheckConstraint("char_length(title) > 0", name="ck_articles_title_not_empty"),
        sa.CheckConstraint(
            "status IN ('new', 'reviewed', 'excluded')",
            name="ck_articles_status",
        ),
        sa.ForeignKeyConstraint(["source_id"], ["sources.id"]),
        sa.UniqueConstraint("url", name="uq_articles_url"),
    )
    op.create_index("ix_articles_source_id", "articles", ["source_id"])
    op.create_index("ix_articles_content_hash", "articles", ["content_hash"])
    op.create_index("ix_articles_status", "articles", ["status"])
    op.create_table(
        "source_fetches",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column("run_id", sa.BigInteger(), nullable=False),
        sa.Column("source_id", sa.BigInteger(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("http_status", sa.Integer()),
        sa.Column(
            "fetched_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        sa.Column("entries_found", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("articles_inserted", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("error_message", sa.Text()),
        sa.CheckConstraint(
            "status IN ('success', 'failure')", name="ck_source_fetches_status"
        ),
        sa.CheckConstraint(
            "entries_found >= 0", name="ck_source_fetches_entries_found"
        ),
        sa.CheckConstraint(
            "articles_inserted >= 0", name="ck_source_fetches_articles_inserted"
        ),
        sa.ForeignKeyConstraint(["run_id"], ["fetch_runs.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["source_id"], ["sources.id"]),
        sa.UniqueConstraint("run_id", "source_id", name="uq_source_fetches_run_source"),
    )
    op.create_index("ix_source_fetches_run_id", "source_fetches", ["run_id"])
    op.create_index("ix_source_fetches_source_id", "source_fetches", ["source_id"])


def downgrade() -> None:
    op.drop_index("ix_source_fetches_source_id", table_name="source_fetches")
    op.drop_index("ix_source_fetches_run_id", table_name="source_fetches")
    op.drop_table("source_fetches")
    op.drop_index("ix_articles_status", table_name="articles")
    op.drop_index("ix_articles_content_hash", table_name="articles")
    op.drop_index("ix_articles_source_id", table_name="articles")
    op.drop_table("articles")
    op.drop_index("ix_fetch_runs_status", table_name="fetch_runs")
    op.drop_table("fetch_runs")
    op.drop_table("sources")
