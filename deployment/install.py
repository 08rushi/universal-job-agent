"""Install or remove only this project's Termux boot and Cronie entries."""
import argparse
import os
from pathlib import Path
import subprocess

ENTRY = '*/5 * * * * sh "$HOME/universal-job-agent/deployment/termux-tick.sh"'


def manage(home, remove, run=subprocess.run, *, verify=None):
    current = run(["crontab", "-l"], capture_output=True, text=True,
                  env={**os.environ, "LC_ALL": "C"}, timeout=15)
    if current.returncode and not (current.returncode == 1 and not current.stdout
                                   and current.stderr.startswith("no crontab for ")):
        raise RuntimeError("Cannot read existing crontab")
    lines = current.stdout.splitlines()
    if any("termux-tick.sh" in line and line.strip() != ENTRY for line in lines):
        raise ValueError("Review custom scheduler entries first")
    keep = [line for line in lines if line.strip() != ENTRY]
    source = home / "universal-job-agent/deployment/termux-boot.sh"
    boot = home / ".termux/boot/universal-job-agent"
    if boot.is_symlink() or (boot.exists() and boot.read_bytes() != source.read_bytes()):
        raise ValueError("Review existing boot script first")
    created = False
    written = False
    updated = None
    try:
        if not remove:
            keep.append(ENTRY)
            boot.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            if not boot.exists():
                with boot.open("xb") as stream:
                    created = True
                    stream.write(source.read_bytes())
            boot.chmod(0o700)
        if keep != lines:
            updated = "".join(line + "\n" for line in keep)
            run(["crontab", "-"], input=updated, text=True, check=True, timeout=15)
            written = True
        if not remove and verify is not None and not verify():
            raise RuntimeError("Installation could not be verified")
        if remove:
            boot.unlink(missing_ok=True)
    except (OSError, RuntimeError, subprocess.SubprocessError) as exc:
        ambiguous = isinstance(exc, subprocess.TimeoutExpired) and updated is not None
        if (written or ambiguous) and not remove:
            latest = run(["crontab", "-l"], capture_output=True, text=True,
                         env={**os.environ, "LC_ALL": "C"}, timeout=15)
            absent = (latest.returncode == 1 and not latest.stdout
                      and latest.stderr.startswith("no crontab for "))
            if latest.returncode and not absent:
                raise RuntimeError("Cannot verify current cron state. Inspect manually.")
            if latest.stdout == updated:
                run(["crontab", "-"], input=current.stdout, text=True, check=True, timeout=15)
            elif latest.stdout != current.stdout:
                raise RuntimeError("Concurrent cron edit. Inspect manually.")
        if created:
            boot.unlink(missing_ok=True)
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--remove", action="store_true")
    args = parser.parse_args()
    os.umask(0o077)
    root = Path.home() / "universal-job-agent"
    if Path(__file__).resolve().parents[1] != root.resolve():
        parser.error("Expected checkout in ~/universal-job-agent")
    if not args.remove:
        subprocess.run(["python", "operations.py", "--check"], cwd=root, check=True)
    manage(Path.home(), args.remove)
