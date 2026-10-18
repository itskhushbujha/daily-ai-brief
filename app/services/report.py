import argparse

from sqlalchemy import func, select

from app.db.models import Article, FetchRun, Source, SourceFetch
from app.db.session import SessionLocal


def truncate(value: str, length: int = 90) -> str:
    return value if len(value) <= length else f"{value[: length - 1]}…"


def main() -> None:
    parser = argparse.ArgumentParser(description="Show a local Daily AI Brief report.")
    parser.add_argument("--limit", type=int, default=10, help="Number of articles to show.")
    arguments = parser.parse_args()

    with SessionLocal() as session:
        latest_run = session.scalar(
            select(FetchRun).order_by(FetchRun.started_at.desc()).limit(1)
        )
        new_article_count = session.scalar(
            select(func.count(Article.id)).where(Article.status == "new")
        )

        if latest_run is None:
            print("No collection runs have been recorded yet.")
            return

        print(
            f"Latest run {latest_run.id}: {latest_run.status}; "
            f"found={latest_run.articles_found}; "
            f"inserted={latest_run.articles_inserted}"
        )
        print(f"New articles awaiting review: {new_article_count}")
        print()
        print("Source results")

        source_results = session.execute(
            select(Source.name, SourceFetch.status, SourceFetch.entries_found)
            .join(SourceFetch, SourceFetch.source_id == Source.id)
            .where(SourceFetch.run_id == latest_run.id)
            .order_by(Source.name)
        )
        for name, status, entries_found in source_results:
            print(f"- {name}: {status}; entries={entries_found}")

        print()
        print("Newest articles")
        articles = session.scalars(
            select(Article)
            .where(Article.status == "new")
            .order_by(
                Article.published_at.desc().nulls_last(), Article.first_seen_at.desc()
            )
            .limit(arguments.limit)
        )
        for article in articles:
            published_at = article.published_at.isoformat() if article.published_at else "unknown"
            print(f"- [{published_at}] {truncate(article.title)}")
            print(f"  {article.url}")


if __name__ == "__main__":
    main()
