"""Create the reviewable carousel-edition schema.

Revision ID: 20261018_0002
Revises: 20261017_0001
Create Date: 2026-10-18 00:00:00

"""
from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa


revision: str = "20261018_0002"
down_revision: str | Sequence[str] | None = "20261017_0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "editions",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column("edition_date", sa.Date(), nullable=False),
        sa.Column(
            "status", sa.String(length=20), nullable=False, server_default="draft"
        ),
        sa.Column("caption", sa.Text()),
        sa.Column("output_directory", sa.Text()),
        sa.Column("instagram_media_id", sa.String(length=100)),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        sa.Column("approved_at", sa.DateTime(timezone=True)),
        sa.Column("published_at", sa.DateTime(timezone=True)),
        sa.CheckConstraint(
            "status IN ('draft', 'approved', 'published', 'failed')",
            name="ck_editions_status",
        ),
        sa.UniqueConstraint("edition_date", name="uq_editions_edition_date"),
        sa.UniqueConstraint("instagram_media_id", name="uq_editions_instagram_media_id"),
    )
    op.create_index("ix_editions_status", "editions", ["status"])
    op.create_table(
        "edition_stories",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column("edition_id", sa.BigInteger(), nullable=False),
        sa.Column("article_id", sa.BigInteger(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("category", sa.String(length=60), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("why_it_matters", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        sa.CheckConstraint("position BETWEEN 1 AND 5", name="ck_edition_stories_position"),
        sa.ForeignKeyConstraint(["edition_id"], ["editions.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["article_id"], ["articles.id"]),
        sa.UniqueConstraint("edition_id", "article_id", name="uq_edition_stories_edition_article"),
        sa.UniqueConstraint("edition_id", "position", name="uq_edition_stories_edition_position"),
    )
    op.create_index("ix_edition_stories_edition_id", "edition_stories", ["edition_id"])
    op.create_index("ix_edition_stories_article_id", "edition_stories", ["article_id"])


def downgrade() -> None:
    op.drop_index("ix_edition_stories_article_id", table_name="edition_stories")
    op.drop_index("ix_edition_stories_edition_id", table_name="edition_stories")
    op.drop_table("edition_stories")
    op.drop_index("ix_editions_status", table_name="editions")
    op.drop_table("editions")
