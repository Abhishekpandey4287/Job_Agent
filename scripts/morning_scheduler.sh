#!/bin/bash
# Turn the 07:45 morning schedule on or off without unloading launchd.
#
#   ./scripts/morning_scheduler.sh off
#   ./scripts/morning_scheduler.sh on
#   ./scripts/morning_scheduler.sh status
#
# Flag file: ~/Library/Application Support/job-search/scheduler.off
# Manual double-click of run_morning.command still runs when off.

set -u

mark_dir="${HOME}/Library/Application Support/job-search"
flag="${mark_dir}/scheduler.off"
mkdir -p "$mark_dir"

usage() {
  echo "Usage: $0 on|off|status|toggle"
  exit 1
}

status() {
  if [[ -f "$flag" ]]; then
    echo "Morning scheduler: OFF"
    echo "  (flag: $flag)"
    echo "  Auto-run at 07:45 will not start."
    echo "  Manual run_morning.command still works."
  else
    echo "Morning scheduler: ON"
    echo "  Auto-run at 07:45 is enabled."
  fi
}

cmd="${1:-}"
case "$cmd" in
  off)
    echo "disabled $(date '+%Y-%m-%d %H:%M:%S')" > "$flag"
    status
    ;;
  on)
    rm -f "$flag"
    status
    ;;
  status)
    status
    ;;
  toggle)
    if [[ -f "$flag" ]]; then
      rm -f "$flag"
    else
      echo "disabled $(date '+%Y-%m-%d %H:%M:%S')" > "$flag"
    fi
    status
    ;;
  *)
    usage
    ;;
esac
