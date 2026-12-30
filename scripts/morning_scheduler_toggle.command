#!/bin/bash
# Double-click to toggle the 07:45 auto morning run on/off.
cd "$(dirname "$0")" || exit 1
./morning_scheduler.sh toggle
echo ""
read -r -p "Press Return to close…"
