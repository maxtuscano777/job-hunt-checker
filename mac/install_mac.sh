#!/bin/bash
# One-time setup on your Mac. Run from the repo folder:  bash mac/install_mac.sh
set -euo pipefail
REPO="$(cd "$(dirname "$0")/.." && pwd)"
mkdir -p "$HOME/.jobhunt" "$HOME/Library/LaunchAgents" "$HOME/Library/Logs"

if [ ! -f "$HOME/.jobhunt/config" ]; then
  read -rp "Path to your service-account .json file: " SA
  SA="${SA/#\~/$HOME}"
  cp "$SA" "$HOME/.jobhunt/service-account.json"
  chmod 600 "$HOME/.jobhunt/service-account.json"
  cat > "$HOME/.jobhunt/config" <<CONF
SHEET_ID=1NYcDb0w2opMpyylDWBH0lwZbbCaEUVA8WwUAt85lbx4
SERVICE_ACCOUNT_FILE=$HOME/.jobhunt/service-account.json
CONF
fi

# JobSpy needs Python 3.10+; the Mac's built-in python3 is often 3.9.
PY=""
for c in python3.13 python3.12 python3.11 python3.10 python3; do
  if command -v "$c" >/dev/null && "$c" -c 'import sys; sys.exit(sys.version_info < (3, 10))'; then PY="$c"; break; fi
done
if [ -z "$PY" ]; then
  echo "Python 3.10+ not found. Install it with:  brew install python@3.12   then run this again."; exit 1
fi
"$PY" -m venv "$REPO/.venv"
"$REPO/.venv/bin/pip" install -q --upgrade pip
"$REPO/.venv/bin/pip" install -q -r "$REPO/requirements.txt"
chmod +x "$REPO/mac/run_local.sh"

PLIST="$HOME/Library/LaunchAgents/com.jobhunt.checker.plist"
sed -e "s#__REPO__#$REPO#g" -e "s#__HOME__#$HOME#g" "$REPO/mac/com.jobhunt.checker.plist" > "$PLIST"
launchctl unload "$PLIST" 2>/dev/null || true
launchctl load "$PLIST"
echo "Installed. Runs at :47 past every even hour while the Mac is awake (a missed run happens on wake)."
echo "Log: ~/Library/Logs/jobhunt.log    Run now: bash mac/run_local.sh"
