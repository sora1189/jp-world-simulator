"""Explicit executive commands; agreements must already have been accepted in the scenario."""
import argparse
import json
from jp_core.world import WorldStore
from jp_core.management import Management


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--db', default='jp_new_phase02.db')
    p.add_argument('world_id')
    subs = p.add_subparsers(dest='cmd', required=True)
    h = subs.add_parser('hire-agreed'); h.add_argument('person'); h.add_argument('cents', type=int); h.add_argument('reference')
    a = subs.add_parser('appoint'); a.add_argument('person'); a.add_argument('department')
    l = subs.add_parser('land-agreed'); l.add_argument('location'); l.add_argument('rights', choices=['owned','leased']); l.add_argument('cents', type=int); l.add_argument('reference')
    r = subs.add_parser('receipt'); r.add_argument('category', choices=['sales','equity']); r.add_argument('cents', type=int); r.add_argument('reference')
    b = subs.add_parser('buy-stock'); b.add_argument('resource'); b.add_argument('quantity', type=int); b.add_argument('unit_price', type=int); b.add_argument('reference')
    subs.add_parser('ledger')
    s = subs.add_parser('start'); s.add_argument('entity'); s.add_argument('--days', type=int, required=True); s.add_argument('--daily-cost-cents', type=int, required=True); s.add_argument('--staff', type=int, default=1); s.add_argument('--resource-units-per-day', type=int, default=0)
    args = p.parse_args()
    store = WorldStore(args.db)
    try:
        m = Management(store, args.world_id)
        if args.cmd == 'hire-agreed': result = m.hire(args.person,args.cents,args.reference)
        elif args.cmd == 'appoint': result = m.appoint(args.person,args.department)
        elif args.cmd == 'land-agreed': result = m.record_land_agreement(args.location,args.rights,args.cents,args.reference)
        elif args.cmd == 'receipt': result = m.receipt(args.cents,args.reference,args.category)
        elif args.cmd == 'buy-stock': result = m.buy_stock(args.resource,args.quantity,args.unit_price,args.reference)
        elif args.cmd == 'start': result = m.start_project(args.entity,args.days,args.daily_cost_cents,args.staff,args.resource_units_per_day)
        else: result = m.ledger()
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except ValueError as exc:
        p.error(str(exc))
    finally:
        store.close()

if __name__ == '__main__':
    main()
