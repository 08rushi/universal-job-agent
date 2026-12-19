#!/data/data/com.termux/files/usr/bin/sh
set -eu
umask 077
cd "$HOME/universal-job-agent"
test -d private
log=private/scheduler.log
if test -f "$log" && test "$(wc -c < "$log")" -ge 262144; then
  mv -f "$log" "$log.1"
fi
exec python operations.py --cron >> "$log" 2>/dev/null
