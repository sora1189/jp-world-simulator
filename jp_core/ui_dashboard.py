"""09-01 local UI projection: authoritative, read-only, known individuals only."""
from .park_operations import ParkOperations
from .reproduction import visible

def overview(g):
    c=g.context()
    _,es=g.m.snapshot()
    sites=[]
    for raw in ParkOperations(g).overview()['sites']:
        sid=raw['site_id']
        animals=[]
        for e in sorted(es.values(),key=lambda x:x['entity_id']):
            if e['entity_type']=='dinosaur' and visible(e) and e['state'].get('site_id')==sid:
                s=e['state']
                animals.append({'id':e['entity_id'],'species':e['definition'].get('species_id','unknown'),
                    'name':e['name'],'alive':s.get('alive') is True,'health':s.get('health','unknown')})
        sites.append({'id':sid,'name':raw['site_name'],
            'land_rights':raw['land_rights'],'status':raw['status'],
            'facilities':raw['facilities'],'dinosaurs':animals,
            'missing_opening_prerequisites':raw['missing_opening_prerequisites'],
            'opening_authorized':raw['opening_authorized'],
            'visitor_admission_enabled':False})
    return {'date':c['date'],'company':'InGen','cash_cents':c['cash_cents'],
        'staff_count':c['staff_count'],'sites':sites,
        'map_accuracy':'schematic_only_no_geocoordinates',
        'opening_authorized':any(site['opening_authorized'] for site in sites),
        'visitor_admission_enabled':False,'read_only':True,'api_calls':0}

def page_html():
    return """<!doctype html><html lang="ja"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>InGen | Operations Console</title><style>
:root{color-scheme:dark;font-family:system-ui,'Yu Gothic',sans-serif;background:#101b1c;color:#eaf0e8}
*{box-sizing:border-box}body{margin:0}header{background:#1c302b;padding:27px 5%;border-bottom:1px solid #42634f}
h1{font-size:1.5rem;letter-spacing:.08em;margin:0}header p,small,.muted{color:#b7cabb}
main{padding:22px 5%;max-width:1200px;margin:auto}.stats,.sites{display:grid;gap:16px;grid-template-columns:repeat(auto-fit,minmax(270px,1fr))}
article{padding:20px;background:#20322f;border:1px solid #466251;border-radius:12px}
strong{display:block;font-size:1.45rem;margin:8px 0}h2{margin-top:26px;font-size:1.2rem}
.schematic{padding:14px;min-height:155px;display:flex;align-content:start;align-items:start;gap:9px;flex-wrap:wrap;border:2px dashed #577363;border-radius:10px}
.chip{background:#324b40;border-radius:6px;padding:8px 10px;font-size:.86rem}
.warn{color:#ffcf8e}#status{padding:8px 5%}footer{padding:18px 5%;color:#9db6aa;font-size:.85rem}
</style></head><body><header><h1>INGEN / OPERATIONS CONSOLE</h1>
<p>PROJECT JP — 経営概要・島別施設・既知個体（読み取り専用）</p></header>
<div id="status" role="status">データ取得中…</div><main>
<section class="stats" id="stats"></section><h2>島別の施設概念図</h2>
<p class="muted">地理的位置は示していません。島への所属のみを表示する概念図です。</p>
<section class="sites" id="sites"></section></main>
<footer>本画面は開園承認・安全認定を行いません。現段階で建設・支出・治療は操作できません。</footer>
<script>
'use strict';
const el=(tag,val,cls)=>{let n=document.createElement(tag);if(val!==undefined)n.textContent=String(val);if(cls)n.className=cls;return n};
function show(d){
document.getElementById('status').textContent='ゲーム日付: '+d.date;
let stats=document.getElementById('stats');stats.replaceChildren();
for(let [label,val] of [['企業',d.company],['残高 (USD)',(d.cash_cents/100).toLocaleString('en-US')],['社員数',d.staff_count],['開園許可','未承認']]){
 let card=el('article');card.append(el('small',label),el('strong',val));stats.append(card);}
let sites=document.getElementById('sites');sites.replaceChildren();
for(let s of d.sites){let card=el('article');card.append(el('h3',s.name+' / '+s.id),el('p','土地利用権: '+s.land_rights));
let diagram=el('div',undefined,'schematic');for(let f of s.facilities)diagram.append(el('span',f.name+' / '+f.status,'chip'));
if(!s.facilities.length)diagram.append(el('p','施設データなし'));card.append(diagram);
card.append(el('h3','既知の恐竜 '+s.dinosaurs.length+'個体'));
let ul=el('ul');for(let a of s.dinosaurs)ul.append(el('li',a.name+' / '+a.species+' / '+a.health));card.append(ul);
if(s.missing_opening_prerequisites.length)card.append(el('p','未充足: '+s.missing_opening_prerequisites.join(', '),'warn'));
card.append(el('small','開園は未承認。安全性の検証結果ではありません。'));sites.append(card);}}
fetch('/api/overview',{cache:'no-store'}).then(r=>{if(!r.ok)throw Error('HTTP '+r.status);return r.json()})
.then(show).catch(e=>document.getElementById('status').textContent='データ取得失敗: '+e.message);
</script></body></html>"""
