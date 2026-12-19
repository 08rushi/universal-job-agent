#!/bin/sh
# Run in Linux CI with an isolated HOME and no device or account access.
set -eu
umask 077
HOME=$(mktemp -d)
export HOME
trap 'rm -rf -- "$HOME"' EXIT
root="$HOME/universal-job-agent"
mkdir -p "$HOME/bin" "$root"
git archive HEAD | tar -x -C "$root"
cd "$root"
export PATH="$HOME/bin:$PATH" ANDROID_ROOT=/fixture
printf '%s\n' '#!/bin/sh' 'exit 0' > "$HOME/bin/termux-wake-lock"
printf '%s\n' '#!/bin/sh' 'touch "$HOME/daemon"' > "$HOME/bin/crond"
printf '%s\n' '#!/bin/sh' 'test -f "$HOME/daemon"' > "$HOME/bin/pgrep"
cat > "$HOME/bin/crontab" <<'SH'
#!/bin/sh
set -eu
case "$1" in
  -l) cat "$HOME/tab" ;;
  -) cat > "$HOME/tab" ;;
  *) exit 1 ;;
esac
SH
chmod 700 "$HOME"/bin/*
echo '0 1 * * * existing' > "$HOME/tab"
mkdir private
echo '{"skills":["react"],"experience_years":3}' > private/profile.json
echo '[]' > private/jobs.json
echo '{"enabled":true,"host_role":"primary","sources":[{"kind":"json","path":"private/jobs.json"}]}' > private/scheduler.json
python - <<'PY'
from unittest.mock import patch
from android_deploy import ROOT, activate
# Only the physical device check is stubbed. Run real preflight, rehearsal and installer.
with patch("android_deploy.validate_target"):
    assert activate(ROOT, first_install=True)["installed"]
    assert activate(ROOT)["installed"]
PY
test "$(grep -c termux-tick "$HOME/tab")" = 1
sh "$HOME/.termux/boot/universal-job-agent"
sh deployment/termux-tick.sh
sh deployment/termux-tick.sh
python - <<'PY'
from production import inspect_host
from android_deploy import ROOT
state = inspect_host(ROOT)
assert state["termux_installed"] and state["last_tick"]["recent"]
assert state["last_tick"]["state"] in ("early", "already_reported")
assert not state["pilot_verified"]
PY
python deployment/install.py --remove
test "$(cat "$HOME/tab")" = '0 1 * * * existing'
test ! -e "$HOME/.termux/boot/universal-job-agent"
