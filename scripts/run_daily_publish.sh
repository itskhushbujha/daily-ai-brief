#!/bin/zsh
set -euo pipefail

project_directory="$(cd "$(dirname "$0")/.." && pwd)"
cd "$project_directory"
mkdir -p logs

edition_date="$(date +%F)"
.venv/bin/python -m app.services.collector
.venv/bin/python -m app.services.create_edition --date "$edition_date" --refresh
node scripts/render_carousel.mjs "output/drafts/$edition_date/edition.json"
.venv/bin/python -m app.services.publish_instagram "output/drafts/$edition_date" --cloudinary --publish
