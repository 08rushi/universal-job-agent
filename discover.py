import argparse
import json
from profile import load_profile
from discovery.sources import JsonSource, GreenhouseSource, LeverSource
from discovery.pipeline import discover

def main():
    parser=argparse.ArgumentParser(description="Read-only job discovery")
    parser.add_argument("--profile",required=True)
    parser.add_argument("--json",action="append",default=[])
    parser.add_argument("--greenhouse",action="append",nargs=2,metavar=("BOARD","COMPANY"),default=[])
    parser.add_argument("--lever", action="append", nargs=3, metavar=("BOARD","COMPANY","REGION"), default=[])
    args=parser.parse_args()
    sources=[JsonSource(p) for p in args.json]+[GreenhouseSource(*p) for p in args.greenhouse]
    sources.extend(LeverSource(board, company, region=region) for board, company, region in args.lever)
    if not sources:
        parser.error("Provide at least one source")
    print(json.dumps(discover(sources,load_profile(args.profile)),indent=2,allow_nan=False))
if __name__=="__main__":
    main()
