import argparse
import json
import re
from datetime import UTC, date, datetime, time, timedelta
from html import unescape
from pathlib import Path

import httpx
from sqlalchemy import delete, select

from app.config import get_settings
from app.db.models import Article, Edition, EditionStory, Source
from app.db.session import SessionLocal


ROOT_DIRECTORY = Path(__file__).resolve().parents[2]
ACCENT_COLORS = ("purple", "cyan", "lime", "purple", "cyan")


def clean_text(value: str | None) -> str:
    text = re.sub(r"<[^>]+>", " ", value or "")
    return re.sub(r"\s+", " ", unescape(text)).strip()


def trim(value: str, length: int) -> str:
    return value if len(value) <= length else f"{value[: length - 1].rstrip()}…"


def parse_response(value: str) -> dict[str, str]:
    start = value.find("{")
    end = value.rfind("}")
    if start == -1 or end == -1:
        raise ValueError("The local model did not return JSON.")
    response = json.loads(value[start : end + 1])
    result = {
        "category": trim(clean_text(response["category"]).upper(), 60),
        "summary": trim(clean_text(response["summary"]), 260),
        "why_it_matters": trim(clean_text(response["why_it_matters"]), 260),
    }
    if any(not value or value.endswith("…") for value in result.values()):
        raise ValueError("The model returned empty or overly long copy.")
    return result


def fallback_copy(article: Article, source: Source) -> dict[str, str]:
    summary = clean_text(article.summary)
    return {
        "category": source.source_type.upper(),
        "summary": trim(summary or article.title, 260),
        "why_it_matters": "Review this source update before publishing the edition.",
    }


def find_preview_image(article_url: str) -> str | None:
    try:
        with httpx.Client(
            timeout=20,
            follow_redirects=True,
            headers={"User-Agent": "DailyAIBrief/1.0"},
        ) as client:
            response = client.get(article_url)
            response.raise_for_status()
    except httpx.HTTPError as error:
        print(f"Could not find a preview image for {article_url}: {error}")
        return None

    match = re.search(
        r'<meta[^>]+(?:property|name)=["\'](?:og:image|twitter:image)["\'][^>]+content=["\']([^"\']+)',
        response.text,
        flags=re.IGNORECASE,
    )
    if match is None:
        return None
    image_url = unescape(match.group(1)).strip()
    return image_url if image_url.startswith(("https://", "http://")) else None


def generate_copy(article: Article, source: Source) -> dict[str, str]:
    settings = get_settings()
    prompt = f"""You are the editor of Daily AI Brief. Use only the provided source information.
Return valid JSON with exactly these keys: category, summary, why_it_matters.
category: 1 to 3 uppercase words.
summary: one neutral sentence, at most 25 words and 200 characters.
why_it_matters: one cautious sentence, at most 20 words and 180 characters.
Do not invent facts, figures, or claims. Do not use markdown.

Source: {source.name}
Title: {article.title}
Feed summary: {clean_text(article.summary)}
"""
    with httpx.Client(timeout=120) as client:
        for attempt in range(3):
            response = client.post(
                f"{settings.ollama_url}/api/generate",
                json={
                    "model": settings.ollama_model,
                    "prompt": prompt + ("\nKeep every field short and complete." if attempt else ""),
                    "format": "json",
                    "stream": False,
                    "options": {"temperature": 0.2, "num_predict": 300},
                },
            )
            response.raise_for_status()
            try:
                return parse_response(response.json()["response"])
            except (KeyError, ValueError) as error:
                if attempt == 2:
                    raise error
                print(f"Retrying incomplete model copy for article {article.id}.", flush=True)
    raise RuntimeError("Could not generate model copy.")


def select_articles(edition_date: date) -> list[tuple[Article, Source]]:
    with SessionLocal() as session:
        selected_article_ids = select(EditionStory.article_id)
        end = datetime.combine(edition_date + timedelta(days=1), time.min, tzinfo=UTC)
        start = end - timedelta(days=7)
        rows = session.execute(
            select(Article, Source)
            .join(Source, Article.source_id == Source.id)
            .where(Article.status == "new", Article.id.not_in(selected_article_ids),
                   Article.published_at >= start, Article.published_at < end)
            .order_by(Article.published_at.desc().nulls_last(), Article.first_seen_at.desc())
        ).all()

        chosen = []
        source_ids = set()
        for article, source in rows:
            if source.id in source_ids:
                continue
            chosen.append((article, source))
            source_ids.add(source.id)
            if len(chosen) == 5:
                break
        return chosen


def select_existing_edition_articles(edition_date: date) -> list[tuple[Article, Source]]:
    with SessionLocal() as session:
        return session.execute(
            select(Article, Source)
            .join(Source, Article.source_id == Source.id)
            .join(EditionStory, EditionStory.article_id == Article.id)
            .join(Edition, Edition.id == EditionStory.edition_id)
            .where(Edition.edition_date == edition_date)
            .order_by(EditionStory.position)
        ).all()


def create_edition(edition_date: date, refresh: bool = False, reselect: bool = False) -> Path:
    existing_selection = select_existing_edition_articles(edition_date)
    if existing_selection and not (refresh or reselect):
        raise RuntimeError(
            f"An edition already exists for {edition_date.isoformat()}. Use --refresh to rebuild its local draft."
        )

    if reselect:
        with SessionLocal() as session:
            existing = session.scalar(select(Edition).where(Edition.edition_date == edition_date))
            if existing and existing.status != "draft":
                raise RuntimeError("Only draft editions can have their stories replaced.")
    selected = existing_selection if existing_selection and not reselect else select_articles(edition_date)
    if len(selected) < 5:
        raise RuntimeError("At least five unselected articles from different sources published in the last seven days are required.")

    stories = []
    for position, (article, source) in enumerate(selected, start=1):
        try:
            copy = generate_copy(article, source)
        except (httpx.HTTPError, KeyError, ValueError, json.JSONDecodeError) as error:
            raise RuntimeError(
                f"Could not generate complete copy for article {article.id}. "
                "Ensure Ollama is running and the configured model is available, then retry. "
                f"Details: {error}"
            ) from error

        stories.append(
            {
                "article_id": article.id,
                "source": source.name.upper(),
                "category": copy["category"],
                "title": article.title,
                "summary": copy["summary"],
                "impact": copy["why_it_matters"],
                "visual_label": copy["category"],
                "image_url": find_preview_image(article.url),
                "accent": ACCENT_COLORS[position - 1],
            }
        )

    output_directory = ROOT_DIRECTORY / "output" / "drafts" / edition_date.isoformat()
    output_directory.mkdir(parents=True, exist_ok=True)
    draft_file = output_directory / "edition.json"
    payload = {
        "edition_date": edition_date.strftime("%b %d, %Y").upper(),
        "tagline": "REAL NEWS. BIG IDEAS.",
        "stories": [{key: value for key, value in story.items() if key != "article_id"} for story in stories],
    }
    with SessionLocal() as session:
        existing = session.scalar(
            select(Edition).where(Edition.edition_date == edition_date)
        )
        if existing is not None and not reselect:
            draft_file.write_text(json.dumps(payload, indent=2) + "\n")
            return draft_file
        if existing is not None:
            if existing.status != "draft":
                raise RuntimeError("Only draft editions can have their stories replaced.")
            session.execute(delete(EditionStory).where(EditionStory.edition_id == existing.id))
            edition = existing
        else:
            edition = Edition(edition_date=edition_date, output_directory=str(output_directory))
            session.add(edition)
            session.flush()
        for position, story in enumerate(stories, start=1):
            session.add(
                EditionStory(
                    edition_id=edition.id,
                    article_id=story["article_id"],
                    position=position,
                    category=story["category"],
                    summary=story["summary"],
                    why_it_matters=story["impact"],
                )
            )
        session.commit()
    draft_file.write_text(json.dumps(payload, indent=2) + "\n")
    return draft_file


def main() -> None:
    parser = argparse.ArgumentParser(description="Create a local Daily AI Brief draft edition.")
    parser.add_argument("--date", type=date.fromisoformat, default=date.today())
    parser.add_argument(
        "--refresh",
        action="store_true",
        help="Rebuild the local draft file for an existing edition without changing its stories.",
    )
    parser.add_argument(
        "--reselect", action="store_true",
        help="Replace an existing draft's stories with unselected articles.",
    )
    arguments = parser.parse_args()
    draft_file = create_edition(arguments.date, refresh=arguments.refresh, reselect=arguments.reselect)
    print(f"Created draft edition: {draft_file}")


if __name__ == "__main__":
    main()
