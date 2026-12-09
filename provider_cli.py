"""Explicit opt-in synthetic live probes; no job or candidate data."""
import argparse
import json
from coordination import Coordinator,DEFAULT_DB
from ai_gateway import probe as gemini_probe
from antigravity_gateway import probe as antigravity_probe
from chatgpt_gateway import accept

def execute(coordinator, live=False, cloud_response=None, cloud_db="private/cloud_probes.sqlite"):
    adapters={}
    if live:
        adapters.update(gemini=gemini_probe,antigravity=antigravity_probe)
    if cloud_response is not None:
        adapters["chatgpt"]=lambda:accept(cloud_db,cloud_response)
    return coordinator.run_all(adapters)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--db",default=str(DEFAULT_DB))
    parser.add_argument("--live",action="store_true",help="Consume account quota for synthetic probes")
    parser.add_argument("--history",action="store_true")
    parser.add_argument("--cloud-response",help="JSON response to an issued challenge")
    args=parser.parse_args()
    from pathlib import Path
    if args.live and Path(args.db).resolve()!=DEFAULT_DB:
        parser.error("Live probes must use the shared provider ledger")
    c=Coordinator(args.db)
    if args.history:
        result=c.history()
    else:
        result=execute(c,args.live,json.loads(args.cloud_response) if args.cloud_response else None)
    print(json.dumps(result))

if __name__=="__main__":
    main()
