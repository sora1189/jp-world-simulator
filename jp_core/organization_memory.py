"""Executive-approved notes, separated from personal dialogue and simulation facts."""
import json
from .memory import terms
from .permissions import employee_context

def departments(gateway,speaker):
    gateway.context()
    _,es=gateway.m.snapshot()
    if speaker!='advisor':
        employee_context(gateway.context(),es,speaker)
    return sorted(e['entity_id'] for e in es.values()
                  if e['entity_type']=='organization' and e['definition'].get('parent_id')=='ingen'
                  and (e['state'].get('status')=='active' or
                       (speaker=='advisor' and e['state'].get('status')=='preparing'))
                  and (speaker=='advisor' or e['state'].get('head_id')==speaker))

def access_scope(gateway,speaker):
    # Exact current role set; unknown historical records are not automatically disclosed.
    return json.dumps(departments(gateway,speaker),separators=(',',':'))

def allowed(gateway,speaker):
    return ['ingen']+departments(gateway,speaker)

def propose_note(gateway,scope,body):
    if scope not in allowed(gateway,'advisor'):
        raise ValueError('有効な組織・部門を指定してください。')
    if type(body) is not str or not 1<=len(body.strip())<=500:
        raise ValueError('記録は1～500文字です。')
    return {'scope':scope,'body':body.strip(),'fingerprint':gateway.fingerprint(),
            'event_count':len(gateway.m.store.get_events(gateway.m.world_id))}

def approve_note(gateway,request):
    with gateway.m.transaction():
        current=propose_note(gateway,request['scope'],request['body'])
        if current!=request:
            raise ValueError('世界または記録が変化しました。再提案してください。')
        w,_=gateway.m.snapshot()
        gateway.m.event(w['current_date'],'organization_note',
                        {'scope':current['scope'],'body':current['body'],'source':'executive_confirmed_note'})
        return {'status':'recorded','scope':current['scope']}

def recall_notes(gateway,speaker,query='',limit=4,max_bytes=2500):
    if type(limit) is not int or not 1<=limit<=20 or type(max_bytes) is not int or not 2<=max_bytes<=12000:
        raise ValueError('Invalid note limits')
    scopes=allowed(gateway,speaker)
    day=gateway.context()['date']
    rows=gateway.m.conn.execute("""SELECT id,game_date,payload_json FROM events
        WHERE world_id=? AND event_type='organization_note' AND game_date<=? ORDER BY id DESC""",
        (gateway.m.world_id,day))
    q=terms(query)
    ranked=[]
    for row in rows:
        p=json.loads(row['payload_json'])
        if p.get('scope') not in scopes or p.get('source')!='executive_confirmed_note':
            continue
        overlap=len(q & terms(p['body']))
        if q and not overlap: continue
        ranked.append((overlap,row['id'],{'game_date':row['game_date'],'scope':p['scope'],'note':p['body']}))
    ranked.sort(key=lambda x:x[:2],reverse=True)
    out=[]
    for _,_,item in ranked:
        if len(json.dumps(out+[item],ensure_ascii=False).encode())<=max_bytes:
            out.append(item)
        if len(out)>=limit: break
    return out
