#!/bin/sh
set -eu
# Isolate HOME and replace all device commands with local fixtures.
HOME=$(mktemp -d)
export HOME
trap 'rm -rf -- "$HOME"' EXIT
mkdir -p "$HOME/universal-job-agent/private" "$HOME/bin"
export PATH="$HOME/bin:$PATH"
for command in termux-wake-lock crond python; do
  printf '%s\n' '#!/bin/sh' 'echo "$0 $*" >> "$HOME/events"' 'echo ok' > "$HOME/bin/$command"
done
printf '%s\n' '#!/bin/sh' 'test -e "$HOME/running"' > "$HOME/bin/pgrep"
chmod +x "$HOME"/bin/*
sh deployment/termux-boot.sh
touch "$HOME/running"
sh deployment/termux-boot.sh
test "$(grep -c /crond "$HOME/events")" = 1
log="$HOME/universal-job-agent/private/scheduler.log"
head -c 262144 /dev/zero > "$log"
sh deployment/termux-tick.sh
test -s "$log.1"
grep -q '^ok$' "$log"
grep -q 'python operations.py' "$HOME/events"
