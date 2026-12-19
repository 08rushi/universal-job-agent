#!/data/data/com.termux/files/usr/bin/sh
set -eu
umask 077
termux-wake-lock
if ! pgrep -x crond >/dev/null; then
  crond
fi
