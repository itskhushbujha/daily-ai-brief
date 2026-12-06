#!/bin/zsh
set -euo pipefail

project_directory="$(cd "$(dirname "$0")/.." && pwd)"
cd "$project_directory"
edition_date="$(date +%F)"
.venv/bin/python -m app.services.collector
.venv/bin/python -m app.services.create_edition --date "$edition_date" --refresh
node scripts/render_carousel.mjs "output/drafts/$edition_date/edition.json"
echo "Carousel ready in output/drafts/$edition_date"
