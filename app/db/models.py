from datetime import date, datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


class Source(Base):
    __tablename__ = "sources"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    name: Mapped[str] = mapped_column(String(200), unique=True)
    feed_url: Mapped[str] = mapped_column(Text, unique=True)
    source_type: Mapped[str] = mapped_column(String(50))
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=func.now(), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=func.now(), server_default=func.now()
    )

    articles: Mapped[list["Article"]] = relationship(back_populates="source")
    fetches: Mapped[list["SourceFetch"]] = relationship(back_populates="source")


class Article(Base):
    __tablename__ = "articles"
    __table_args__ = (
        CheckConstraint("char_length(title) > 0", name="ck_articles_title_not_empty"),
        CheckConstraint(
            "status IN ('new', 'reviewed', 'excluded')",
            name="ck_articles_status",
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    source_id: Mapped[int] = mapped_column(ForeignKey("sources.id"), index=True)
    title: Mapped[str] = mapped_column(Text)
    url: Mapped[str] = mapped_column(Text, unique=True)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    first_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=func.now(), server_default=func.now()
    )
    last_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=func.now(), server_default=func.now()
    )
    summary: Mapped[str | None] = mapped_column(Text)
    content_hash: Mapped[str | None] = mapped_column(String(64), index=True)
    status: Mapped[str] = mapped_column(
        String(20), default="new", server_default="new", index=True
    )

    source: Mapped[Source] = relationship(back_populates="articles")


class FetchRun(Base):
    __tablename__ = "fetch_runs"
    __table_args__ = (
        CheckConstraint(
            "status IN ('running', 'success', 'partial', 'failure')",
            name="ck_fetch_runs_status",
        ),
        CheckConstraint("sources_attempted >= 0", name="ck_fetch_runs_sources_attempted"),
        CheckConstraint("articles_found >= 0", name="ck_fetch_runs_articles_found"),
        CheckConstraint("articles_inserted >= 0", name="ck_fetch_runs_articles_inserted"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=func.now(), server_default=func.now()
    )
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(
        String(20), default="running", server_default="running", index=True
    )
    sources_attempted: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    articles_found: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    articles_inserted: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    error_summary: Mapped[str | None] = mapped_column(Text)

    source_fetches: Mapped[list["SourceFetch"]] = relationship(back_populates="run")


class SourceFetch(Base):
    __tablename__ = "source_fetches"
    __table_args__ = (
        UniqueConstraint("run_id", "source_id", name="uq_source_fetches_run_source"),
        CheckConstraint(
            "status IN ('success', 'failure')", name="ck_source_fetches_status"
        ),
        CheckConstraint("entries_found >= 0", name="ck_source_fetches_entries_found"),
        CheckConstraint(
            "articles_inserted >= 0", name="ck_source_fetches_articles_inserted"
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    run_id: Mapped[int] = mapped_column(
        ForeignKey("fetch_runs.id", ondelete="CASCADE"), index=True
    )
    source_id: Mapped[int] = mapped_column(ForeignKey("sources.id"), index=True)
    status: Mapped[str] = mapped_column(String(20))
    http_status: Mapped[int | None] = mapped_column(Integer)
    fetched_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=func.now(), server_default=func.now()
    )
    entries_found: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    articles_inserted: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    error_message: Mapped[str | None] = mapped_column(Text)

    run: Mapped[FetchRun] = relationship(back_populates="source_fetches")
    source: Mapped[Source] = relationship(back_populates="fetches")


class Edition(Base):
    __tablename__ = "editions"
    __table_args__ = (
        CheckConstraint(
            "status IN ('draft', 'approved', 'published', 'failed')",
            name="ck_editions_status",
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    edition_date: Mapped[date] = mapped_column(unique=True)
    status: Mapped[str] = mapped_column(
        String(20), default="draft", server_default="draft", index=True
    )
    caption: Mapped[str | None] = mapped_column(Text)
    output_directory: Mapped[str | None] = mapped_column(Text)
    instagram_media_id: Mapped[str | None] = mapped_column(String(100), unique=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=func.now(), server_default=func.now()
    )
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    stories: Mapped[list["EditionStory"]] = relationship(back_populates="edition")


class EditionStory(Base):
    __tablename__ = "edition_stories"
    __table_args__ = (
        UniqueConstraint("edition_id", "article_id", name="uq_edition_stories_edition_article"),
        UniqueConstraint("edition_id", "position", name="uq_edition_stories_edition_position"),
        CheckConstraint("position BETWEEN 1 AND 5", name="ck_edition_stories_position"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    edition_id: Mapped[int] = mapped_column(
        ForeignKey("editions.id", ondelete="CASCADE"), index=True
    )
    article_id: Mapped[int] = mapped_column(ForeignKey("articles.id"), index=True)
    position: Mapped[int] = mapped_column(Integer)
    category: Mapped[str] = mapped_column(String(60))
    summary: Mapped[str] = mapped_column(Text)
    why_it_matters: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=func.now(), server_default=func.now()
    )

    edition: Mapped[Edition] = relationship(back_populates="stories")
