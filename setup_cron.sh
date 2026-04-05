#!/bin/bash
# Sets up a daily cron job that runs the land tracker at 08:00.
# Run once:  bash setup_cron.sh

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PYTHON="$(which python3)"
CRON_CMD="0 8 * * * cd \"$SCRIPT_DIR\" && $PYTHON run.py >> \"$SCRIPT_DIR/data/cron.log\" 2>&1"

# Check if the cron entry already exists
if crontab -l 2>/dev/null | grep -qF "land-tracker-carmel"; then
    echo "Cron job already exists:"
    crontab -l | grep "land-tracker-carmel"
    echo ""
    echo "To remove it, run:  bash setup_cron.sh --remove"
    exit 0
fi

if [ "$1" = "--remove" ]; then
    crontab -l 2>/dev/null | grep -vF "land-tracker-carmel" | crontab -
    echo "Cron job removed."
    exit 0
fi

# Add the cron entry
(crontab -l 2>/dev/null; echo "# land-tracker-carmel"; echo "$CRON_CMD") | crontab -

echo "Cron job installed. Will run daily at 08:00."
echo ""
echo "Current crontab:"
crontab -l
