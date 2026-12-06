#!/bin/zsh
set -euo pipefail

project_directory="$(cd "$(dirname "$0")/.." && pwd)"
template_path="$project_directory/scripts/com.daily-ai-brief.publisher.plist"
destination_path="$HOME/Library/LaunchAgents/com.daily-ai-brief.publisher.plist"

mkdir -p "$HOME/Library/LaunchAgents" "$project_directory/logs"
sed "s|__PROJECT_DIRECTORY__|$project_directory|g" "$template_path" > "$destination_path"
launchctl bootout "gui/$(id -u)/com.daily-ai-brief.publisher" 2>/dev/null || true
launchctl bootstrap "gui/$(id -u)" "$destination_path"
echo "Daily Instagram publishing scheduled for 9:30 AM."
