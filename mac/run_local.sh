#!/bin/bash
# Mac run: LinkedIn + Google only. Writes to the same Google Sheet as the GitHub run.
set -euo pipefail
REPO="$(cd "$(dirname "$0")/.." && pwd)"
CONF="$HOME/.jobhunt/config"
source "$CONF"                                     # SHEET_ID and SERVICE_ACCOUNT_FILE
cd "$REPO"
git pull --quiet --rebase || echo "git pull failed; running with the current code"
export GOOGLE_SERVICE_ACCOUNT_JSON="$(cat "$SERVICE_ACCOUNT_FILE")"
export SHEET_ID RUN_LOCAL=1 USE_INDEED=0 USE_LINKEDIN=1 USE_GOOGLE=1
echo "=== $(date) ==="
"$REPO/.venv/bin/python" -m checker.main --local
