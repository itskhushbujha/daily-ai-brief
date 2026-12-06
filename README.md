# Daily AI Brief

A local-first tool that collects AI news, drafts a seven-slide Instagram carousel, and publishes it on demand. Drafts use a local Ollama model; Instagram publishing uploads rendered images to Cloudinary so Meta can fetch them.

## Requirements

- macOS with PostgreSQL running and a `daily_ai_brief` database (or a `DATABASE_URL` in `.env`).
- Python 3, Node.js and npm.
- [Ollama](https://ollama.com/) running with the `llama3.2:latest` model, or another model configured in `.env`.
- For publishing: a Cloudinary account and an Instagram Professional account authorized for content publishing through a Meta app.

## Setup

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
npm install
npx playwright install chromium
.venv/bin/alembic upgrade head
ollama pull llama3.2
```

Ensure PostgreSQL and Ollama are running. Configure local settings in `.env` (you can start from `.env.example`):

```dotenv
DATABASE_URL=postgresql+psycopg:///daily_ai_brief
OLLAMA_URL=http://127.0.0.1:11434
OLLAMA_MODEL=llama3.2:latest

CLOUDINARY_CLOUD_NAME=your_cloud_name
CLOUDINARY_API_KEY=your_api_key
CLOUDINARY_API_SECRET=your_api_secret
INSTAGRAM_USER_ID=your_instagram_account_id
INSTAGRAM_ACCESS_TOKEN=your_access_token

# For a compatible Facebook Login token; omit for Instagram Login.
# INSTAGRAM_GRAPH_API_BASE_URL=https://graph.facebook.com/v24.0
```

Keep `.env` private. It and generated output are ignored by Git. Meta permissions and the correct API endpoint depend on the login flow; access tokens can expire and need renewal.

## Create and review a carousel

Render the sample edition without a database or Ollama:

```bash
npm run render:sample
```

The seven 1080 × 1350 PNGs are saved in `output/current/`.

To collect news and generate today's draft:

```bash
zsh scripts/run_daily_draft.sh
```

The result is saved in `output/drafts/YYYY-MM-DD/`, including `edition.json` and seven PNGs. A rerun refreshes an existing day's story selection. The script stops if the model cannot produce usable copy; check that Ollama is running and the configured model is installed. Review the copy against its sources before publishing.

To replace an existing draft's stories, collect first, then run the following with the desired date. It selects unused articles from five different sources published within the preceding seven days; it stops if there are too few. Existing Instagram posts are unaffected.

```bash
.venv/bin/python -m app.services.collector
.venv/bin/python -m app.services.create_edition --date YYYY-MM-DD --reselect
node scripts/render_carousel.mjs output/drafts/YYYY-MM-DD/edition.json
```

For individual steps:

```bash
.venv/bin/python -m app.services.collector
.venv/bin/python -m app.services.report
.venv/bin/python -m app.services.create_edition --date YYYY-MM-DD --refresh
node scripts/render_carousel.mjs output/drafts/YYYY-MM-DD/edition.json
```

## Publish to Instagram

Prepare JPEGs and a caption manifest without publishing:

```bash
.venv/bin/python -m app.services.publish_instagram output/drafts/YYYY-MM-DD
```

Review the slides and `output/drafts/YYYY-MM-DD/instagram/instagram-manifest.json`. To upload the local images to Cloudinary and publish a **real post** immediately:

```bash
.venv/bin/python -m app.services.publish_instagram output/drafts/YYYY-MM-DD --cloudinary --publish
```

Use `--caption "Your caption"` to supply a custom caption; editing the manifest alone does not change the caption used on the next run. A successful command prints the Instagram media ID. Avoid rerunning a successful publish command unless you intend to create another post.

Alternatively, the publisher supports S3-compatible storage using `--upload --publish`; configure the `INSTAGRAM_S3_*` settings and public asset base URL in `.env` first. Meta needs public HTTPS image URLs for either hosting method.

## Optional macOS schedules

Nothing is scheduled by default. If desired, `zsh scripts/install_collector_schedule.sh` schedules collection at 9:00 AM local time, while `zsh scripts/install_daily_publish_schedule.sh` schedules collection, generation, and **automatic Instagram publishing** at 9:30 AM local time. The Mac and its required services must be available. Logs are written to `logs/`.

## Database checks

```bash
.venv/bin/python -m app.db.healthcheck
.venv/bin/alembic current
```
