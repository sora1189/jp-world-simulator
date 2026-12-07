"""Deterministic Japanese reporting; no extra AI call or invented facts."""
import json
from decimal import Decimal

STATUS={'completed':'完了','running':'進行中','not_started':'未開始','active':'稼働中','preparing':'準備中','not_established':'未設立','not_built':'未建設','unknown':'不明',None:'不明'}
TOPIC={'overview':'経営・財務','finance':'財務','research':'研究開発','facility':'施設','organization':'組織','inventory':'在庫'}
RESOURCE={'lab_supplies':'研究用資材','building_materials':'建設資材'}
def dollars(cents):
    return f'${Decimal(cents)/100:,.2f}'
def inventory(data):
    return '、'.join(f'{RESOURCE.get(k,k)} {v}個' for k,v in data.items()) or '登録在庫なし'
def render_data(data):
    if isinstance(data,list):
        lines=[]
        for e in data:
            state=STATUS.get(e['status'],e['status'])
            progress=f"（進捗 {e['progress']}%）" if e['progress'] is not None else ''
            lines.append(f"・{e['name']}：{state}{progress}")
        return '\n'.join(lines) or '該当する情報はありません。'
    if 'cash_cents' in data and 'entities' not in data:
        return f"現在の日付：{data['date']}\n保有資金：{dollars(data['cash_cents'])}"
    if 'cash_cents' in data:
        lines=[f"現在の日付：{data['date']}",f"保有資金：{dollars(data['cash_cents'])}",f"職員数：{data['staff_count']}人",f"在庫：{inventory(data['inventory'])}"]
        for kind,title in [('research','研究'),('facility','施設'),('organization','組織')]:
            entities=[e for e in data['entities'] if e['type']==kind and e['id']!='ingen']
            if entities:
                lines.append(title+'：\n'+render_data(entities))
        return '\n'.join(lines)
    return inventory(data)
def render(result,raw=False):
    if raw or result['status'] not in ('report','report_many'):
        return json.dumps(result,ensure_ascii=False,indent=2)
    if result['status']=='report_many':
        sections=[f"【{TOPIC[t]}】\n{render_data(d)}" for t,d in result['result'].items()]
        return 'InGen 経営報告\n'+'\n\n'.join(sections)
    return 'InGen 状況報告\n'+render_data(result['result'])
