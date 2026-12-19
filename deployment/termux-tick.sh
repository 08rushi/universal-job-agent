#!/data/data/com.termux/files/usr/bin/sh
set -eu
umask 077
ROOT="$HOME/universal-job-agent"
cd "$ROOT"
mkdir -p private
exec python scheduler.py >> private/scheduler.log 2>&1
