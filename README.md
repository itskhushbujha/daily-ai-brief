# Daily AI Brief

Local-first tooling for collecting curated AI news and preparing a daily Instagram carousel.

## Phase 1: RSS collector

The collector reads the curated public feeds in `sources.toml`, deduplicates article URLs, and records each collection run in PostgreSQL.

### Local setup

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
alembic upgrade head
```

### Run the collector

```bash
python -m app.services.collector
```

### Review the latest collection

```bash
python -m app.services.report
```

## Carousel preview

The carousel renderer creates seven local 1080×1350 PNG slides using the dark Daily AI Brief design system.

```bash
npm run render:sample
```

Images are written to `output/` and can be reviewed before any publishing action.

### Create a local draft edition

Ollama runs locally to select five fresh stories and prepare concise draft copy.

```bash
python -m app.services.create_edition
node scripts/render_carousel.mjs output/drafts/YYYY-MM-DD/edition.json
```

## Instagram publishing

The publisher turns the seven local PNG slides into JPEGs and creates an editable
caption manifest. This first command does not publish anything:

```bash
python -m app.services.publish_instagram output/drafts/YYYY-MM-DD
```

Upload the generated `instagram/` JPEGs to a public HTTPS directory (Meta needs
to fetch each image by URL), then set these private values in `.env`:

```dotenv
INSTAGRAM_ACCESS_TOKEN=...
INSTAGRAM_USER_ID=...
INSTAGRAM_ASSET_BASE_URL=https://cdn.example.com/daily-ai-brief/2026-12-05/instagram
```

The account must be an Instagram Professional account authorized for your Meta
app with the `instagram_business_content_publishing` permission. Review
`instagram/instagram-manifest.json`, then explicitly publish:

```bash
python -m app.services.publish_instagram output/drafts/YYYY-MM-DD --publish
```

Use `--caption "..."` to override the draft caption. Tokens are never stored in
the repository; `.env` is already ignored by Git.

### Daily local schedule

The collector can run at 9:00 AM local time using launchd on macOS.

```bash
zsh scripts/install_collector_schedule.sh
```

Its standard output and errors are stored in `logs/`.

### Database checks

```bash
python -m app.db.healthcheck
alembic current
```

## Publishing this repository

This project is suitable for a public repository after you confirm that `.env` is not added to Git. It intentionally excludes local database settings, generated slides, logs, dependencies, and virtual environments. Never commit Instagram passwords, access tokens, API keys, or downloaded source images.
