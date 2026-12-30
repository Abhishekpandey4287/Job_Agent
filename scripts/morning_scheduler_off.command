#!/bin/bash
# Double-click to turn OFF the 07:45 auto morning run.
cd "$(dirname "$0")" || exit 1
./morning_scheduler.sh off
echo ""
read -r -p "Press Return to close…"
