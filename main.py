import argparse
from pathlib import Path
from engine import Ledger, CONFIG

def main():
    parser = argparse.ArgumentParser(description="Job agent dry-run foundation")
    parser.add_argument("--db", default=str(Path(__file__).parent / "private" / "jobs.sqlite"))
    parser.add_argument("--agent", choices=CONFIG["agents"], required=True)
    args = parser.parse_args()
    path = Path(args.db)
    path.parent.mkdir(parents=True, exist_ok=True)
    ledger = Ledger(path)
    ledger.record_run(args.agent, "dry-run")
    print("Dry run recorded; no job discovery or submission performed.")

if __name__ == "__main__":
    main()
