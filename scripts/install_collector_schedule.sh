#!/bin/zsh
set -euo pipefail

project_directory="$(cd "$(dirname "$0")/.." && pwd)"
template_path="$project_directory/scripts/com.daily-ai-brief.collector.plist"
destination_path="$HOME/Library/LaunchAgents/com.daily-ai-brief.collector.plist"

mkdir -p "$HOME/Library/LaunchAgents" "$project_directory/logs"
sed "s|__PROJECT_DIRECTORY__|$project_directory|g" "$template_path" > "$destination_path"
launchctl bootout "gui/$(id -u)/com.daily-ai-brief.collector" 2>/dev/null || true
launchctl bootstrap "gui/$(id -u)" "$destination_path"
echo "Daily collector scheduled for 9:00 AM."
