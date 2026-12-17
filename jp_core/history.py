"""Read-only historical facts from the authoritative event ledger."""
import json
from datetime import date
from .memory import terms
from .reporting import dollars, RESOURCE

def summarize(kind,p,names):
    name=lambda key:names.get(p.get(key),'不明')
    if kind=='scenario_created': return '世界の初期化'
    if kind=='project_started': return f"{name('entity_id')}を開始（予定{p['days']}日、担当{p['staff']}人）"
    if kind=='project_completed': return f"{name('entity_id')}が完了"
    if kind=='person_hired': return f"{name('person_id')}の採用を記録"
    if kind=='department_head_appointed': return f"{name('person_id')}を{name('department_id')}の責任者に任命"
    if kind=='cash_transaction':
        category=p.get('category')
        if category=='stock_purchase':
            desc=f"{RESOURCE.get(p['resource'],p['resource'])}を{p['quantity']}個購入"
        elif category=='land_agreement':
            desc=f"{name('location_id')}の土地契約（"+{'owned':'所有','leased':'賃借'}.get(p.get('rights'),'不明')+'）'
        else:
            desc={'hire':'採用費','sales':'売上入金','equity':'出資入金'}.get(category,'取引')
        return f"{desc}：資金増減 {dollars(p['delta_cents'])}、取引直後残高 {dollars(p['cash_cents'])}"
    if kind=='advance_blocked':
        return '時間進行停止：資材不足' if 'shortages' in p else '時間進行停止：資金不足'
    if kind=='unexpected_nest_discovered': return '飼育職員が想定外の卵を発見'
    if kind=='unexpected_dinosaur_discovered': return '飼育職員が未登録の恐竜を発見：'+name('dinosaur_id')
    if kind=='unexpected_sex_observed': return '飼育職員が恐竜の性別の異常を確認'
    return None

KINDS=('scenario_created','project_started','project_completed','person_hired','department_head_appointed','cash_transaction','advance_blocked','unexpected_nest_discovered','unexpected_dinosaur_discovered','unexpected_sex_observed')

def history(gateway,query='',start=None,end=None,limit=12,max_bytes=3000):
    context=gateway.context()
    if type(limit) is not int or not 1<=limit<=50 or type(max_bytes) is not int or not 2<=max_bytes<=12000:
        raise ValueError('Invalid history bounds')
    for value in (start,end):
        if value is not None and date.fromisoformat(value).isoformat()!=value:
            raise ValueError('Use YYYY-MM-DD')
    if start and end and start>end: raise ValueError('Invalid date range')
    names={e['entity_id']:e['name'] for e in gateway.m.store.get_entities(gateway.m.world_id)}
    sql='SELECT id,game_date,event_type,payload_json FROM events WHERE world_id=? AND game_date<=? AND event_type IN ('+','.join('?' for _ in KINDS)+')'
    args=[gateway.m.world_id,context['date'],*KINDS]
    if start: sql+=' AND game_date>=?'; args.append(start)
    if end: sql+=' AND game_date<=?'; args.append(end)
    rows=gateway.m.conn.execute(sql+' ORDER BY id DESC LIMIT 2000',args)
    q=terms(query)
    ranked=[]
    for row in rows:
        summary=summarize(row['event_type'],json.loads(row['payload_json']),names)
        if summary is None: continue
        overlap=len(q & terms(summary))
        if q and not overlap: continue
        ranked.append((overlap,row['id'],{'game_date':row['game_date'],'source':'正式イベント台帳','summary':summary}))
    ranked.sort(key=lambda x:x[:2],reverse=True)
    result=[]
    for _,_,item in ranked:
        if len(json.dumps(result+[item],ensure_ascii=False).encode())<=max_bytes:
            result.append(item)
        if len(result)>=limit: break
    return result
