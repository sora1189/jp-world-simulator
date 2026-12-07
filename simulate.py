"""CLI for Phase 03 prototype. Use the same DB as main.py."""
import argparse
import json
from jp_core.world import WorldStore
from jp_core.simulation import Simulation

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--db",default="jp_new_phase02.db")
    subs=parser.add_subparsers(dest="command",required=True)
    start=subs.add_parser("start")
    start.add_argument("world_id")
    start.add_argument("entity_id")
    start.add_argument("--days",type=int,required=True)
    start.add_argument("--daily-cost-cents",type=int,required=True)
    start.add_argument("--staff",type=int,default=1)
    advance=subs.add_parser("advance")
    advance.add_argument("world_id")
    units=advance.add_mutually_exclusive_group(required=True)
    units.add_argument("--days",type=int)
    units.add_argument("--weeks",type=int)
    units.add_argument("--periods30",type=int,help="30-day periods, not calendar months")
    args=parser.parse_args()
    db=WorldStore(args.db)
    try:
        sim=Simulation(db,args.world_id)
        if args.command=="start":
            result=sim.start_project(args.entity_id,args.days,args.daily_cost_cents,args.staff)
        else:
            days=args.days if args.days is not None else args.weeks*7 if args.weeks is not None else args.periods30*30
            result=sim.advance(days)
        print(json.dumps(result,ensure_ascii=False,indent=2))
    except ValueError as exc:
        parser.error(str(exc))
    finally:
        db.close()

if __name__=="__main__":
    main()
