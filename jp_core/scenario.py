"""Load an independent scenario atomically; no AI or network needed."""
import json
from datetime import date
from pathlib import Path
from uuid import uuid4
from .world import SCHEMA_VERSION
DATA = Path(__file__).resolve().parent.parent / 'data'

def create_scenario(store, name, path=DATA/'scenario_1985.json'):
    data=json.loads(Path(path).read_text(encoding='utf-8'))
    date.fromisoformat(data['start_date'])
    entities=data['entities']; ids={e['entity_id'] for e in entities}
    if len(ids)!=len(entities): raise ValueError('Duplicate entity ID')
    for e in entities:
        for key,value in e['definition'].items():
            refs=[value] if key.endswith('_id') and value else value if key.endswith('_ids') else []
            if any(r not in ids for r in refs): raise ValueError(f'Unresolved reference: {e["entity_id"]} {key}')
    wid=str(uuid4()); conn=store.connection
    with conn:
        conn.execute('INSERT INTO worlds(world_id,name,current_date,schema_version) VALUES(?,?,?,?)',(wid,name,data['start_date'],SCHEMA_VERSION))
        conn.executemany('INSERT INTO entities(world_id,entity_id,entity_type,name,definition_json,state_json,provenance,certainty) VALUES(?,?,?,?,?,?,?,?)',[(wid,e['entity_id'],e['entity_type'],e['name'],json.dumps(e['definition'],ensure_ascii=False),json.dumps(e['state'],ensure_ascii=False),e['provenance'],e['certainty']) for e in entities])
        conn.execute('INSERT INTO events(world_id,game_date,event_type,payload_json) VALUES(?,?,?,?)',(wid,data['start_date'],'scenario_created',json.dumps({k:v for k,v in data.items() if k!='entities'},ensure_ascii=False)))
    return wid
