"""Make a temporary passcode for the stats dashboard (frontend/dashboard.html).

Run:  python3 scripts/new_passcode.py [--minutes 30]
Needs your AWS credentials (that is what proves you are the owner) and infra/outputs.json
from `cdk deploy`. A new passcode replaces the old one. Five wrong guesses burn it.
"""
import argparse
import json
import os
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--minutes", type=int, default=30, help="how long the passcode works (default 30)")
    args = ap.parse_args()
    out = json.loads((ROOT / "infra" / "outputs.json").read_text())["BingeBotStack"]
    if "StatsTableName" not in out:
        raise SystemExit("No StatsTableName in infra/outputs.json. Run: cd infra && cdk deploy --outputs-file outputs.json")
    os.environ["BINGEBOT_TABLE"] = out["StatsTableName"]
    from bingebot import stats
    code, expires = stats.mint_passcode(args.minutes)
    print(f"Dashboard passcode: {code}")
    print(f"Valid until {datetime.fromtimestamp(expires):%H:%M:%S} ({args.minutes} min). Five wrong tries burn it.")


if __name__ == "__main__":
    main()
