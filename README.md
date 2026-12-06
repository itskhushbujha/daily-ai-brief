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

To collect news and generate today's local carousel in one step, run
`zsh scripts/run_daily_draft.sh`. The seven PNGs are saved alongside
`edition.json` in `output/drafts/YYYY-MM-DD/`. This does not post to Instagram.

## Instagram publishing

The publisher turns the seven local PNG slides into JPEGs and creates an editable
caption manifest. This first command does not publish anything:

```bash
python -m app.services.publish_instagram output/drafts/YYYY-MM-DD
```

For automatic publishing, configure a public S3-compatible bucket (or upload the
generated `instagram/` JPEGs yourself). Meta needs public HTTPS URLs for every image.
Set these private values in `.env`:

```dotenv
INSTAGRAM_ACCESS_TOKEN=...
INSTAGRAM_USER_ID=...
INSTAGRAM_ASSET_BASE_URL=https://cdn.example.com/daily-ai-brief/2026-12-05/instagram
INSTAGRAM_S3_BUCKET=daily-ai-brief-assets
INSTAGRAM_S3_REGION=ap-south-1
INSTAGRAM_S3_PREFIX=daily-ai-brief
# Optional for Cloudflare R2, MinIO, or another S3-compatible service:
# INSTAGRAM_S3_ENDPOINT_URL=https://<account-id>.r2.cloudflarestorage.com
```

The account must be an Instagram Professional account authorized for your Meta
app with the `instagram_business_content_publishing` permission. Review
`instagram/instagram-manifest.json`, then explicitly publish:

```bash
python -m app.services.publish_instagram output/drafts/YYYY-MM-DD --publish
```

Use `--caption "..."` to override the draft caption. Tokens are never stored in
the repository; `.env` is already ignored by Git.

### Daily automatic publishing

Once `.env` contains the Instagram values, AWS/S3 credentials are available to
the shell (for example through `~/.aws/credentials`), and the bucket is publicly
served at `INSTAGRAM_ASSET_BASE_URL`, schedule the full pipeline:

```bash
zsh scripts/install_daily_publish_schedule.sh
```

It collects news, creates or refreshes today’s edition, renders the slides,
uploads them, and publishes the carousel at 9:30 AM local time. Logs are in
`logs/publisher.out.log` and `logs/publisher.err.log`. Test the same pipeline
once manually before enabling the schedule:

```bash
zsh scripts/run_daily_publish.sh
```

### Daily collection-only schedule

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
