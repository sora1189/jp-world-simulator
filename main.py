import argparse,json
from collections import Counter
from jp_core.world import WorldStore
from jp_core.scenario import create_scenario

def main():
    p=argparse.ArgumentParser(); p.add_argument('--db',default='jp_new_phase02.db'); sub=p.add_subparsers(dest='cmd',required=True)
    c=sub.add_parser('create'); c.add_argument('--name',default='InGen 1985')
    sub.add_parser('list'); s=sub.add_parser('show'); s.add_argument('world_id'); s.add_argument('--type')
    args=p.parse_args(); db=WorldStore(args.db)
    try:
        if args.cmd=='create':
            w=create_scenario(db,args.name); result={'world':db.get_world(w),'counts':dict(Counter(e['entity_type'] for e in db.get_entities(w)))}
        elif args.cmd=='list': result=[dict(r) for r in db.connection.execute('SELECT * FROM worlds ORDER BY created_at,world_id')]
        else:
            w=db.get_world(args.world_id)
            if not w: p.error('Unknown world ID')
            result={'world':w,'entities':db.get_entities(args.world_id,args.type),'events':db.get_events(args.world_id)}
        print(json.dumps(result,ensure_ascii=False,indent=2))
    finally: db.close()
if __name__=='__main__': main()
