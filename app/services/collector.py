import argparse
import hashlib
import sys
import tomllib
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from time import struct_time
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

import feedparser
import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Article, FetchRun, Source, SourceFetch
from app.db.session import SessionLocal


SOURCES_FILE = Path("sources.toml")
REQUEST_TIMEOUT_SECONDS = 20
USER_AGENT = "DailyAIBrief/0.1 (+local RSS collector)"
TRACKING_PARAMETERS = {"fbclid", "gclid", "mc_cid", "mc_eid"}


@dataclass(frozen=True)
class SourceDefinition:
    name: str
    feed_url: str
    source_type: str
    enabled: bool


def load_sources(path: Path = SOURCES_FILE) -> list[SourceDefinition]:
    with path.open("rb") as file:
        data = tomllib.load(file)

    definitions = []
    for source in data.get("sources", []):
        definitions.append(
            SourceDefinition(
                name=source["name"],
                feed_url=source["feed_url"],
                source_type=source["source_type"],
                enabled=source.get("enabled", True),
            )
        )
    return definitions


def normalize_url(url: str) -> str:
    parts = urlsplit(url.strip())
    parameters = [
        (key, value)
        for key, value in parse_qsl(parts.query, keep_blank_values=True)
        if not key.lower().startswith("utm_") and key.lower() not in TRACKING_PARAMETERS
    ]
    return urlunsplit(
        (parts.scheme.lower(), parts.netloc.lower(), parts.path, urlencode(parameters), "")
    )


def as_utc(value: struct_time | None) -> datetime | None:
    if value is None:
        return None
    return datetime(*value[:6], tzinfo=UTC)


def entry_summary(entry: object) -> str | None:
    summary = getattr(entry, "summary", None) or getattr(entry, "description", None)
    return summary.strip() if isinstance(summary, str) and summary.strip() else None


def entry_hash(title: str, summary: str | None) -> str:
    content = f"{title}\n{summary or ''}".encode()
    return hashlib.sha256(content).hexdigest()


def sync_sources(session: Session, definitions: list[SourceDefinition]) -> dict[str, Source]:
    sources = {}
    now = datetime.now(UTC)
    for definition in definitions:
        source = session.scalar(
            select(Source).where(Source.feed_url == definition.feed_url)
        )
        if source is None:
            source = Source(
                name=definition.name,
                feed_url=definition.feed_url,
                source_type=definition.source_type,
                enabled=definition.enabled,
            )
            session.add(source)
            session.flush()
        else:
            source.name = definition.name
            source.source_type = definition.source_type
            source.enabled = definition.enabled
            source.updated_at = now
        sources[definition.feed_url] = source
    return sources


def save_entries(session: Session, source: Source, entries: list[object]) -> int:
    inserted = 0
    now = datetime.now(UTC)
    for entry in entries:
        title = getattr(entry, "title", "").strip()
        link = getattr(entry, "link", "").strip()
        if not title or not link:
            continue

        url = normalize_url(link)
        article = session.scalar(select(Article).where(Article.url == url))
        if article is None:
            summary = entry_summary(entry)
            article = Article(
                source_id=source.id,
                title=title,
                url=url,
                published_at=as_utc(
                    getattr(entry, "published_parsed", None)
                    or getattr(entry, "updated_parsed", None)
                ),
                summary=summary,
                content_hash=entry_hash(title, summary),
            )
            session.add(article)
            inserted += 1
        else:
            article.last_seen_at = now
    return inserted


def collect(sources_file: Path = SOURCES_FILE) -> FetchRun:
    definitions = [source for source in load_sources(sources_file) if source.enabled]
    with SessionLocal() as session:
        sources = sync_sources(session, definitions)
        run = FetchRun(sources_attempted=len(definitions))
        session.add(run)
        session.flush()

        failures = 0
        with httpx.Client(
            follow_redirects=True,
            headers={"User-Agent": USER_AGENT},
            timeout=REQUEST_TIMEOUT_SECONDS,
        ) as client:
            for definition in definitions:
                source = sources[definition.feed_url]
                try:
                    response = client.get(source.feed_url)
                    response.raise_for_status()
                    feed = feedparser.parse(response.content)
                    entries = list(feed.entries)
                    if feed.bozo and not entries:
                        raise ValueError(str(feed.bozo_exception))

                    inserted = save_entries(session, source, entries)
                    run.articles_found += len(entries)
                    run.articles_inserted += inserted
                    session.add(
                        SourceFetch(
                            run_id=run.id,
                            source_id=source.id,
                            status="success",
                            http_status=response.status_code,
                            entries_found=len(entries),
                            articles_inserted=inserted,
                        )
                    )
                except (httpx.HTTPError, ValueError) as error:
                    failures += 1
                    session.add(
                        SourceFetch(
                            run_id=run.id,
                            source_id=source.id,
                            status="failure",
                            error_message=str(error),
                        )
                    )

        run.finished_at = datetime.now(UTC)
        if failures == len(definitions):
            run.status = "failure"
            run.error_summary = "All configured sources failed."
        elif failures:
            run.status = "partial"
            run.error_summary = f"{failures} source(s) failed."
        else:
            run.status = "success"
        session.commit()
        session.refresh(run)
        return run


def main() -> None:
    parser = argparse.ArgumentParser(description="Collect curated AI news feeds.")
    parser.add_argument(
        "--sources-file",
        type=Path,
        default=SOURCES_FILE,
        help="Path to the TOML source registry.",
    )
    arguments = parser.parse_args()
    run = collect(arguments.sources_file)
    print(
        f"Run {run.id}: {run.status}; "
        f"sources={run.sources_attempted}; "
        f"found={run.articles_found}; "
        f"inserted={run.articles_inserted}"
    )
    if run.status == "failure":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
