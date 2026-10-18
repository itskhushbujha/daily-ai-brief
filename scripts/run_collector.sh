#!/bin/zsh
set -euo pipefail

cd "$(dirname "$0")/.."
mkdir -p logs
source .venv/bin/activate
exec python -m app.services.collector
