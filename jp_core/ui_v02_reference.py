"""Reference-layout UI based on the user's 2026-12-15 HTML demo v0.2.

This is an opt-in second local view. It consumes exactly the same trusted
localhost read/approval/save APIs as the existing control room. No fake game
economy, fictional installed paddocks, live AI by default or external JS.
"""
def page_html():
    return r'''<!doctype html><html lang="ja"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>InGen / Jurassic Park — 経営管制室 UI v0.2参考</title>
<style>
:root{color-scheme:dark;font-family:"Segoe UI",Meiryo,system-ui,sans-serif;background:#0b100e;color:#dbe6df}
*{box-sizing:border-box}body{margin:0;font-size:14px;background:#0b100e}
button,input,select{font:inherit;color:inherit}button{cursor:pointer;background:#172620;border:1px solid #30463b;border-radius:7px;padding:9px 12px}
button:hover:not(:disabled),button.active{background:#244438;border-color:#5eaf8a;color:#a5f0ca}
button:disabled{opacity:.46;cursor:not-allowed}button:focus-visible,input:focus-visible,select:focus-visible,
.pin:focus-visible{outline:3px solid #f0d38a;outline-offset:3px}
[hidden]{display:none!important}small,.muted{color:#95ab9d;font-size:.8rem}
header{height:64px;display:flex;align-items:center;gap:17px;padding:0 22px;background:#101713;border-bottom:1px solid #284236}
header strong{font-size:17px;letter-spacing:.04em}.brand{color:#8ed2ac;font-weight:800;letter-spacing:3px}
.spacer{flex:1}.metrics{display:flex;gap:19px;align-items:center}.metrics b{display:block;font-size:14px;white-space:nowrap}
.metrics small{font-size:10px}.shell{height:calc(100dvh - 116px);display:grid;
grid-template-columns:minmax(270px,32fr) minmax(330px,42fr) minmax(260px,26fr);
gap:12px;padding:13px;min-height:480px}
.panel{border:1px solid #263b31;border-radius:13px;background:#111c17;display:flex;flex-direction:column;
min-height:0;overflow:hidden;box-shadow:0 8px 26px #0003}
.bar{display:flex;align-items:center;gap:8px;padding:12px 14px;background:#16231d;
border-bottom:1px solid #293e33;color:#a7d1b6;font-size:12px;font-weight:700}
.mapfilters{padding:10px 12px;background:#121e18;border-bottom:1px solid #30463b;font-size:12px}
.mapfilters label{cursor:pointer;display:flex;align-items:center;gap:8px}.mapfilters input{accent-color:#6ab28b}
.mapwrap{flex:1;min-height:220px;position:relative;overflow:hidden;background:radial-gradient(ellipse at center,#193a35,#102522 72%);touch-action:none;cursor:grab}
.mapwrap.dragging{cursor:grabbing}.mapwrap svg{display:block;width:100%;height:100%}
.pin{cursor:pointer;outline:none}.pin:hover .pin-body,.pin:focus .pin-body{stroke:#fff;stroke-width:3}
.maptools{position:absolute;top:10px;left:10px;display:flex;gap:5px}.maptools button{padding:6px 9px}
.maplegend{position:absolute;bottom:9px;left:10px;font-size:10px;line-height:1.5;
color:#a6c8b6;background:#10231ee0;padding:7px 9px;border-radius:6px;pointer-events:none}
.detail{padding:13px;border-top:1px solid #2c4436;min-height:105px;max-height:190px;overflow:auto}
.detail h3{margin:0 0 7px;color:#b9e3c9;font-size:14px}.detail p{margin:5px 0;color:#9eb6a7;font-size:12px;line-height:1.5}
.detail ul{padding-left:19px;font-size:12px}.detail button{font-size:11px;padding:5px 7px;margin:4px}
.tabs{display:flex;gap:5px;padding:9px 12px;border-bottom:1px solid #283a31;flex-wrap:wrap}
.tabs button{font-size:12px;padding:7px 10px;background:transparent;border:1px solid transparent}
.tabs button[aria-selected=true]{background:#20382d;border-color:#355b48;color:#c5efcf}
.feed{overflow:auto;flex:1;padding:18px;min-height:180px;scrollbar-color:#41584a transparent}
.entry{border:1px solid #2a4034;background:#14241c;border-radius:10px;padding:15px;line-height:1.7;margin-bottom:13px}
.entry h3{font-size:15px;margin:4px 0 9px;color:#cce8d6}.entry p{margin:7px 0}.tag{color:#8dc8a4;font-size:11px;letter-spacing:.05em}
.composer{padding:12px;border-top:1px solid #2b4035;display:flex;gap:8px;background:#101a15;align-items:flex-start}
.composer input{min-width:0;flex:1;background:#0c1510;border:1px solid #2a4034;border-radius:9px;padding:12px}
.composer input:focus{border-color:#65a986}.composer button{background:#234c38;color:#b6f1ce}
.note{margin:5px 13px 12px;color:#9eb5a5;font-size:11px;line-height:1.55}
.approval{border-top:1px solid #375542;padding:10px 12px;background:#193126;font-size:12px}
.approval pre{white-space:pre-wrap;overflow-wrap:anywhere;font-size:11px;max-height:150px;overflow:auto}
.approval button{margin-right:6px}.warn{color:#efc18b}
.people{overflow:auto;flex:1;padding:7px;min-height:0}
.group{font-size:10px;color:#87ae98;letter-spacing:.09em;text-transform:uppercase;padding:13px 10px 5px}
.person{display:flex;align-items:center;gap:10px;width:100%;text-align:left;border:0;background:transparent;
padding:11px 9px;border-bottom:1px solid #23352a;border-radius:7px}
.avatar{width:40px;height:40px;flex-shrink:0;display:grid;place-items:center;background:#31483a;border:1px solid #496655;
border-radius:10px;font-family:Georgia,serif;font-size:16px;color:#c1d4b6}
.person b{display:block;font-size:13px;margin-bottom:5px}.person small{display:block;font-size:11px}
.person .chev{margin-left:auto;color:#709180}.chatlog{flex:1;overflow:auto;padding:12px}
.bubble{padding:10px 12px;background:#21362a;border-radius:9px;margin:10px 0;line-height:1.7;white-space:pre-wrap;overflow-wrap:anywhere}
.bubble.mine{background:#31513e;margin-left:20px}.chat-head{padding:10px 12px;border-bottom:1px solid #30463b;display:flex;gap:10px;align-items:center}
.chat-head button{padding:6px 9px}.chat-form{display:flex;padding:10px;border-top:1px solid #2c4336;gap:7px}
.chat-form input{background:#0c1510;min-width:0;flex:1;padding:10px;border:1px solid #496451;border-radius:7px}
.foot{height:52px;display:flex;align-items:center;gap:7px;padding:0 15px;border-top:1px solid #24392e;background:#0e1711}
.foot button{padding:7px 11px;font-size:12px}.status{font-size:11px;color:#8da893}
.save-drawer{position:fixed;inset:70px 14px 62px auto;width:min(450px,calc(100vw - 28px));
background:#15251b;border:1px solid #4c7054;border-radius:14px;padding:15px 18px;overflow:auto;
box-shadow:0 20px 60px #000b;z-index:10}.save-drawer h2{font-size:17px;margin:6px 0 16px}
.save-drawer h3{margin:16px 0 7px;font-size:13px;color:#c1e4cd}
.save-drawer p{color:#b7cabd;font-size:12px;line-height:1.6}.save-drawer select{width:100%;padding:8px;background:#10251d;border:1px solid #4d7960}
.save-drawer button{margin:5px 5px 5px 0}.save-drawer ul{font-size:11px;overflow-wrap:anywhere}
.save-drawer pre{white-space:pre-wrap;overflow-wrap:anywhere;font-size:11px}
.save-drawer .close{float:right}.save-drawer section{border-top:1px solid #3b5b43;padding:9px 0}
@media(max-width:960px){header{padding:0 10px;gap:9px}.metrics{gap:9px}
.shell{grid-template-columns:minmax(220px,30fr) minmax(270px,40fr) minmax(220px,30fr);gap:7px;padding:7px}
.feed{padding:10px}.entry{padding:11px}}
@media(max-width:760px){header{height:auto;min-height:64px;flex-wrap:wrap;padding:10px}
.shell{height:auto;display:flex;flex-direction:column}.panel{min-height:350px}.mapwrap{height:400px;flex:auto}
.feed,.people,.chatlog{max-height:440px}.foot{height:auto;flex-wrap:wrap;padding:10px}.metrics{flex-wrap:wrap}}
@media(max-width:630px){.shell{padding:7px}.metrics{gap:12px}.foot{gap:5px}.save-drawer{inset:8px 8px 8px 8px;width:auto}}
</style></head><body>
<header><span class="brand">InGen</span><strong>ジュラシック・パーク経営シミュレーター</strong>
<span class="spacer"></span><div class="metrics">
<div><small>ゲーム内日時</small><b id="v-date">--</b></div>
<div><small>保有資金 / USD</small><b id="v-cash">--</b></div>
<div><small>職員 / 恐竜</small><b id="v-count">-- / --</b></div></div>
<button type="button" id="v-header-events">◈ イベント</button>
<button type="button" id="v-header-settings" aria-controls="v-save-drawer" aria-expanded="false">⚙ 管理</button>
</header>
<div class="shell">
<section class="panel" aria-label="ヌブラル島の参考マップ">
<div class="bar">◎ ワールドマップ <span class="spacer"></span><small>ISLA NUBLAR</small></div>
<div class="mapfilters"><label><input type="checkbox" id="v-show-reference">参考区画候補を表示（16件・実施設ではない）</label></div>
<div class="mapwrap" id="v-mapwrap"><svg id="v-map" viewBox="0 0 938 952" role="img" aria-label="仮の島外形と手動資料に基づく参考区画">
<defs><radialGradient id="v-land"><stop stop-color="#526a3e"/><stop offset="1" stop-color="#253f2d"/></radialGradient></defs>
<g id="v-landscape">
<path d="M475 65 Q390 83 353 146 Q301 184 248 244 Q215 293 240 347 Q205 401 237 455 Q203 530 245 583 Q248 660 315 704 Q340 770 400 804 Q435 872 478 910 Q533 875 555 816 Q621 771 650 706 Q749 662 789 590 Q843 527 835 447 Q867 372 809 303 Q768 232 697 193 Q658 110 588 102 Q528 70 475 65Z" fill="url(#v-land)" stroke="#789277" stroke-width="3"/>
<text x="270" y="160" fill="#bce9c9" font-size="21">ISLA NUBLAR</text>
<g id="v-pins"></g></g><text x="90" y="835" fill="#9bb5ad" font-size="18">PACIFIC OCEAN</text></svg>
<div class="maptools"><button type="button" id="v-zoom-in" aria-label="地図を拡大">＋</button>
<button type="button" id="v-zoom-out" aria-label="地図を縮小">−</button>
<button type="button" id="v-zoom-reset">全島</button></div>
<div class="maplegend">島の外形は仮の模式図<br>参考区画は未建設・位置未検証<br>ホイールで拡大／ドラッグで移動</div>
</div>
<div class="detail"><h3 id="v-map-title">1985年・ヌブラル島</h3>
<p id="v-map-detail">島内の実施設位置は登録されていません。</p>
<ul id="v-map-facilities"></ul></div></section>

<main class="panel" aria-label="経営・ストーリーの操作">
<div class="bar">▤ <span id="v-center-title">ストーリー</span><span class="spacer"></span>
<button type="button" id="v-day-one" title="実行には別途承認が必要">＋1日</button>
<button type="button" id="v-day-week" title="実行には別途承認が必要">＋1週</button>
<button type="button" id="v-day-month" title="実行には別途承認が必要">＋1月</button></div>
<div class="tabs" id="v-tabs" role="tablist" aria-label="管制室のタブ">
<button type="button" data-tab="story" role="tab" aria-selected="true">ストーリー</button>
<button type="button" data-tab="overview" role="tab" aria-selected="false">経営状況</button>
<button type="button" data-tab="research" role="tab" aria-selected="false">研究</button>
<button type="button" data-tab="events" role="tab" aria-selected="false">イベント</button>
<button type="button" data-tab="history" role="tab" aria-selected="false">履歴</button></div>
<div class="feed" id="v-feed" aria-live="polite"></div>
<form class="composer" id="v-order-form"><input id="v-order-input" maxlength="2000"
aria-label="経営者の指示" placeholder="例：資金状況を確認 / 1日進めて / 研究用資材を3個購入して">
<button type="submit" id="v-order-draft">候補を作成</button></form>
<div class="approval" id="v-order-preview" role="status" aria-live="polite" hidden>
<strong>経営補佐からの報告</strong><p id="v-order-text" style="white-space:pre-wrap;line-height:1.8"></p>
<details id="v-order-raw" hidden><summary>技術的な結果を見る</summary><pre id="v-order-json"></pre></details>
<button type="button" id="v-order-approve" hidden>承認して実行</button>
<button type="button" id="v-order-reject" hidden>候補を破棄</button></div>
<p class="note">送信時は実行せず指示候補を検査します。費用・日付を変える操作には、別途明示承認が必要です。</p>
</main>

<section class="panel" aria-label="人物と部門の連絡先">
<div class="bar">▱ 人物チャット <span class="spacer"></span><small>CONTACTS</small></div>
<div class="people" id="v-people"></div>
<div id="v-chat-panel" hidden style="flex:1;min-height:0;display:flex;flex-direction:column">
<div class="chat-head"><button type="button" id="v-chat-back">‹ 一覧に戻る</button><strong id="v-chat-name">--</strong></div>
<div id="v-chat-log" class="chatlog" aria-live="polite"></div>
<form id="v-chat-form" class="chat-form">
<input id="v-chat-input" maxlength="2000" aria-label="人物へのチャット" placeholder="メッセージを入力…" disabled>
<button id="v-chat-send" type="submit" disabled>↗</button></form>
<p class="note" id="v-chat-note">Geminiを設定した場合にのみAIへ送信します。</p></div>
<p class="note" id="v-people-note">正式な在職者だけが会話可能。未採用の候補やサイトBへの通信は未開通です。</p>
</section></div>
<footer class="foot">
<button type="button" data-footer-tab="story">▤ ストーリー</button>
<button type="button" id="v-footer-map">◎ マップ</button>
<button type="button" data-footer-tab="overview">▥ 経営</button>
<button type="button" data-footer-tab="research">◇ 研究</button>
<button type="button" data-footer-tab="history">◷ 履歴</button>
<button type="button" id="v-footer-world" aria-controls="v-save-drawer" aria-expanded="false">⑂ 世界線</button>
<span class="spacer"></span><span class="status" id="v-status">● LOCAL / データ接続中</span>
<a href="/" style="color:#a4d3b8;font-size:12px">従来の管制室</a>
</footer>

<aside class="save-drawer" id="v-save-drawer" role="dialog" aria-label="世界線とセーブ管理" hidden>
<button type="button" class="close" id="v-close-drawer">閉じる ×</button><h2>WORLD / SAVE</h2>
<section><h3>現在の世界線</h3><select id="v-world-select" aria-label="保存済みの世界を選択" disabled></select>
<p id="v-world-note">世界データを取得中…</p></section>
<section><h3>全DBバックアップ</h3><button type="button" id="v-backup-create" disabled>バックアップを作成</button>
<p id="v-backup-note">バックアップは既存セーブを上書きしません。</p>
<ul id="v-backup-list"></ul></section>
<section><h3>バックアップから復元・世界線分岐</h3>
<select id="v-restore-select" aria-label="復元するバックアップ" disabled></select>
<button type="button" id="v-restore-preview" disabled>復元候補を検査</button>
<button type="button" id="v-clone-preview" disabled>現在の世界を別ファイルに分岐</button>
<p>復元・分岐は新しいSQLiteファイルへ保存します。現在の世界や元のバックアップを上書きしません。</p>
<pre id="v-transfer-note" role="status" aria-live="polite"></pre>
<button type="button" id="v-transfer-confirm" hidden>確認して新しいDBを作成</button>
<button type="button" id="v-transfer-reject" hidden>候補を破棄</button></section>
<section><h3>内部QA・状態確認</h3><button type="button" id="v-qa-run">現在の世界を診断</button>
<p id="v-qa-note">内部整合性と一般公開可否は別判定です。</p>
<p>パーク：開園未承認。サイトBの地図・実通信は未実装。</p></section>
</aside>
<script>
'use strict';
const V=id=>document.getElementById(id);
const E=(tag,value,cls)=>{const n=document.createElement(tag);if(value!==undefined)n.textContent=String(value);if(cls)n.className=cls;return n};
const NS='http://www.w3.org/2000/svg';
const S=(tag,attrs)=>{const n=document.createElementNS(NS,tag);for(const key in attrs)n.setAttribute(key,String(attrs[key]));return n};
async function api(path,opts){const r=await fetch(path,{cache:'no-store',...opts});
 const d=await r.json();if(!r.ok)throw Error(d.error||'HTTP '+r.status);return d}
function post(path,body){return api(path,{method:'POST',headers:{'Content-Type':'application/json','X-JP-Chat':'1'},body:JSON.stringify(body)})}
let view='story',overviewData=null,contactsData=null,worldId=null,gemini=false,openingData=null;
let mapData=null,showCandidates=false,selectedPin=null,mapZoom=1,panX=0,panY=0;
let currentToken=null,transferToken=null,pendingWorld=false,working=false,activeSpeaker=null;
let localActions=[];
function setStatus(message){V('v-status').textContent='● LOCAL / '+message}
function setWorking(flag){working=flag;
 V('v-order-draft').disabled=flag;V('v-world-select').disabled=flag||pendingWorld||Number(V('v-world-select').dataset.selectableCount||0)<2;
 V('v-backup-create').disabled=flag||!V('v-backup-create').dataset.enabled;
 V('v-restore-select').disabled=flag||!V('v-restore-select').dataset.enabled;
 V('v-restore-preview').disabled=flag||!V('v-restore-select').dataset.enabled;
 V('v-clone-preview').disabled=flag||!V('v-clone-preview').dataset.enabled}
function addEntry(container,title,description,tag){
 const card=E('article',undefined,'entry');
 card.append(E('div',tag||'INGEN / WORLD STATE','tag'),E('h3',title),E('p',description));
 container.append(card);return card
}
function renderView(){
 V('v-center-title').textContent={story:'ストーリー',overview:'経営状況',research:'研究・開発',events:'イベント',history:'この画面の操作履歴'}[view];
 for(const b of document.querySelectorAll('[data-tab]'))b.setAttribute('aria-selected',String(b.dataset.tab===view));
 const feed=V('v-feed');feed.replaceChildren();
 if(!overviewData){addEntry(feed,'管制データを取得しています','接続に失敗した場合は下部の状態表示を確認してください。');return}
 const o=overviewData;
 if(view==='story'){
  addEntry(feed,'InGen — 現在の世界',o.date+'。会社の資金 $'+(o.cash_cents/100).toLocaleString('en-US')+
    '、在職職員 '+o.staff_count+'名。'+(openingData?.authorization_recorded?
     'ヌブラル島の経営上の開園許可は記録済みですが、来園者の受入れは未実装です。':
     'パークの開園は未承認です。'),'保存済み世界の現在値');
  addEntry(feed,'経営補佐からの案内','資金・研究の確認や日付進行は指示候補を作り、必要な操作のみ明示承認してください。AI応答で世界は変更されません。');
  for(const action of localActions.slice(-12))addEntry(feed,action.title,action.text,action.date);
 }else if(view==='overview'){
  addEntry(feed,'InGen 経営状況','資金：$'+(o.cash_cents/100).toLocaleString('en-US')+
    ' / 在職職員：'+o.staff_count+'名 / ゲーム内日付：'+o.date);
  for(const site of o.sites){
   addEntry(feed,site.name,site.status+' / 登録施設：'+site.facilities.length+
    ' / 既知の恐竜：'+site.dinosaurs.length+' / 開園承認：'+
     (site.opening_authorized?'経営上の許可あり（来園者未受入）':'なし'));
  }
 }else if(view==='research'){
  addEntry(feed,'研究・開発の確認','研究進捗は正式な経営指示「研究状況を確認」で参照できます。試作画面に架空の進捗率は表示しません。');
  const b=E('button','研究状況を確認する指示を入力');
  b.type='button';b.addEventListener('click',()=>{V('v-order-input').value='研究状況を確認';V('v-order-input').focus()});feed.append(b);
 }else if(view==='events'){
  addEntry(feed,'イベント・開園状態',openingData?.authorization_recorded?
    '経営上の開園許可が記録されています。ただし現段階では来園者・観光売上は発生しません。':
    '正式な開園許可は未承認です。来園者・観光売上はまだ実装されていません。');
  if(openingData){
   const names={land_rights:'土地利用権',infrastructure:'必要施設・警備',
      power_planning:'電力計画（実測ではない）',containment_review:'フェンス点検（自己申告）'};
   addEntry(feed,'ヌブラル島の開園審査',
    '現在の状態：'+openingData.status+'。'+
    openingData.checks.map(c=>(names[c.id]||c.id)+'：'+
      (c.ready?'確認条件を満たす':'未達成')).join('／')+
    '。未達条件は警告であり、経営者の明示承認で開園可能。実際のフェンス安全・電力実測は未認証です。','B-01 / 経営上の許可');
   if(openingData.can_authorize){
    const b=E('button',openingData.missing_requirements.length?'警告を承知で強行開園を申請する':'開園許可の候補を作成する');
    b.type='button';b.addEventListener('click',()=>{V('v-order-input').value='ヌブラル島を開園して';
      V('v-order-form').requestSubmit()});feed.append(b);
   }else if(openingData.can_close){
    const b=E('button','経営上の開園許可を取り消す（休園）');
    b.type='button';b.addEventListener('click',()=>{V('v-order-input').value='ヌブラル島を休園して';
      V('v-order-form').requestSubmit()});feed.append(b);
   }
  }
  for(const site of o.sites){
   if(site.missing_opening_prerequisites.length)
    addEntry(feed,site.name+'：未達成条件',site.missing_opening_prerequisites.join('、'),'現在の正式状態');
  }
 }else{
  addEntry(feed,'この画面で行った操作','このリストはブラウザを開いてからの操作表示です。DBの恒久的なイベントログを代替しません。');
  for(const action of localActions)addEntry(feed,action.title,action.text,action.date);
 }
}
function changeTab(next){view=next;renderView()}
document.querySelectorAll('[data-tab]').forEach(b=>b.addEventListener('click',()=>changeTab(b.dataset.tab)));
document.querySelectorAll('[data-footer-tab]').forEach(b=>b.addEventListener('click',()=>changeTab(b.dataset.footerTab)));
V('v-header-events').addEventListener('click',()=>changeTab('events'));
function mapTransform(){V('v-landscape').setAttribute('transform',
 'translate('+(469*(1-mapZoom)+panX)+' '+(476*(1-mapZoom)+panY)+') scale('+mapZoom+')')}
function adjustZoom(factor){mapZoom=Math.max(1,Math.min(4,mapZoom*factor));mapTransform()}
V('v-zoom-in').addEventListener('click',()=>adjustZoom(1.2));
V('v-zoom-out').addEventListener('click',()=>adjustZoom(1/1.2));
V('v-zoom-reset').addEventListener('click',()=>{mapZoom=1;panX=0;panY=0;mapTransform()});
V('v-mapwrap').addEventListener('wheel',e=>{e.preventDefault();adjustZoom(e.deltaY<0?1.15:1/1.15)},{passive:false});
let drag=null;
V('v-map').addEventListener('pointerdown',e=>{if(e.target.closest('.pin'))return;
 drag={x:e.clientX,y:e.clientY};V('v-map').setPointerCapture(e.pointerId);
 V('v-mapwrap').classList.add('dragging')});
V('v-map').addEventListener('pointermove',e=>{if(!drag)return;const bbox=V('v-map').getBoundingClientRect();
 const factor=1/Math.min(bbox.width/938,bbox.height/952);
 panX+=(e.clientX-drag.x)*factor;panY+=(e.clientY-drag.y)*factor;drag={x:e.clientX,y:e.clientY};mapTransform()});
for(const event of ['pointerup','pointercancel','lostpointercapture'])
 V('v-map').addEventListener(event,()=>{drag=null;V('v-mapwrap').classList.remove('dragging')});
function renderMap(){
 const pins=V('v-pins');pins.replaceChildren();
 if(!mapData)return;
 V('v-map-facilities').replaceChildren();
 if(!mapData.game_facilities.length)V('v-map-facilities').append(E('li','実施設：位置データなし'));
 for(const f of mapData.game_facilities)V('v-map-facilities').append(E('li',f.name+' / '+f.status+'（配置未検証）'));
 if(!showCandidates){
  V('v-map-title').textContent='1985年・ヌブラル島';
  V('v-map-detail').textContent='稼働中のパドック位置は登録されていません。参考区画候補は表示切替で確認できます。';
  return;
 }
 for(const a of mapData.areas){
  const g=S('g',{class:'pin',role:'button',tabindex:0,'aria-label':a.name});
  const pin=S('circle',{class:'pin-body',cx:a.x,cy:a.y,r:9,fill:'#e8b75b',stroke:'#19332b','stroke-width':2});
  g.append(pin);const label=S('text',{x:a.x+12,y:a.y+5,fill:'#e6e9d3','font-size':15});
  label.textContent=a.id.replace('fence-both-','').replace('-south-triceratops','');g.append(label);
  const pick=()=>{selectedPin=a;V('v-map-title').textContent=a.name;
    V('v-map-detail').textContent='参考画像の相対位置 '+a.x+', '+a.y+
      '。未建設・フェンス安全未確認・ゲーム内実施設の位置ではありません。'};
  g.addEventListener('click',pick);g.addEventListener('keydown',e=>{
   if(e.key==='Enter'||e.key===' '){e.preventDefault();pick()}});
  pins.append(g);
 }
 V('v-map-title').textContent='参考区画候補（全'+mapData.areas.length+'件）';
 V('v-map-detail').textContent='表示中のピンは手動トレースの参考候補であり、運営中の恐竜や施設を示しません。';
}
V('v-show-reference').addEventListener('change',e=>{showCandidates=e.target.checked;selectedPin=null;renderMap()});
V('v-footer-map').addEventListener('click',()=>{V('v-show-reference').focus()});
function appendChat(who,text){
 const b=E('div',text,'bubble'+(who==='player'?' mine':''));
 V('v-chat-log').append(b);V('v-chat-log').scrollTop=V('v-chat-log').scrollHeight}
function contactsGroup(title,parent){const label=E('div',title,'group');parent.append(label)}
function contactButton(parent,name,description,speaker,enabled){
 const b=E('button',undefined,'person');b.type='button';b.disabled=!enabled;
 const initials=name==='中央管制・経営補佐（仮想窓口）'?'AI':name.slice(0,2);
 const details=E('span');details.append(E('b',name),E('small',description));
 b.append(E('span',initials,'avatar'),details,E('span','›','chev'));
 if(enabled)b.addEventListener('click',()=>openChat(speaker,name));
 parent.append(b)}
function renderContacts(){
 const root=V('v-people');root.replaceChildren();if(!contactsData)return;
 const d=contactsData;contactsGroup('中央管制室',root);
 contactButton(root,d.desk.name,'仮想補佐 / 実在社員ではない','advisor',true);
 contactsGroup('部門責任者',root);
 for(const dep of d.departments)contactButton(root,dep.name,
  dep.contactable?dep.head_name+' / 正式責任者':'責任者未配置',dep.speaker_id,dep.contactable);
 const heads=new Set(d.departments.filter(x=>x.contactable).map(x=>x.speaker_id));
 contactsGroup('その他の在職者',root);
 for(const person of d.people.filter(x=>!heads.has(x.speaker_id)))
  contactButton(root,person.name,person.display_role,person.speaker_id,true);
 contactsGroup('採用候補（現在は連絡不可）',root);
 for(const person of d.candidates)contactButton(root,person.name,'在職未確認',null,false);
 contactsGroup('SITE B — 遠隔通信未開通',root);
 contactButton(root,d.site_b.name,'遠隔連絡先が存在しません',null,false);
}
async function openChat(speaker,name){
 activeSpeaker=speaker;V('v-people').hidden=true;V('v-people-note').hidden=true;
 V('v-chat-panel').hidden=false;V('v-chat-name').textContent=name;
 V('v-chat-log').replaceChildren(E('p','会話履歴を確認中…','muted'));
 const currentWorld=worldId;
 try{
  const history=await api('/api/history?speaker_id='+encodeURIComponent(speaker));
  if(activeSpeaker!==speaker||worldId!==currentWorld)return;
  V('v-chat-log').replaceChildren();
  if(!history.messages.length)appendChat('speaker','この人物との記録済みの会話はありません。');
  for(const msg of history.messages)appendChat(msg.side,msg.text);
 }catch(e){if(activeSpeaker===speaker)V('v-chat-log').replaceChildren(E('p','履歴の取得失敗: '+e.message,'warn'))}
 V('v-chat-input').disabled=!gemini;V('v-chat-send').disabled=!gemini;
 V('v-chat-note').textContent=gemini?'Geminiへの会話送信が有効（外部APIを使用）':
   'Gemini未設定のため送信不可。実際の会話や応募者面談を捏造しません。';
}
function closeChat(){activeSpeaker=null;V('v-chat-panel').hidden=true;
 V('v-people').hidden=false;V('v-people-note').hidden=false}
V('v-chat-back').addEventListener('click',closeChat);
V('v-chat-form').addEventListener('submit',async e=>{e.preventDefault();
 if(!activeSpeaker||!gemini||working)return;
 const message=V('v-chat-input').value.trim();if(!message)return;
 const speaker=activeSpeaker,origin=worldId;
 V('v-chat-input').disabled=true;V('v-chat-send').disabled=true;
 V('v-chat-input').value='';appendChat('player',message);
 try{const reply=await post('/api/chat',{speaker_id:speaker,message});
  if(activeSpeaker===speaker&&origin===worldId)appendChat('speaker',reply.reply)}
 catch(err){if(activeSpeaker===speaker){appendChat('speaker','通信失敗: '+err.message);V('v-chat-input').value=message}}
 finally{V('v-chat-input').disabled=!gemini;V('v-chat-send').disabled=!gemini}
});
// All narrative statements come from the approved command and SQLite before/after snapshots.
function yenlessMoney(cents){
 return Number.isFinite(cents)?'$'+(cents/100).toLocaleString('en-US',{minimumFractionDigits:2,maximumFractionDigits:2}):'未確認';
}
function japaneseDate(value){
 const match=String(value||'').match(/^(\d{4})-(\d{2})-(\d{2})$/);
 return match?Number(match[1])+'年'+Number(match[2])+'月'+Number(match[3])+'日':String(value||'日付未確認');
}
function summarizeDaily(result,before,after){
 const r=result.result||{}, days=Number.isInteger(r.advanced_days)?r.advanced_days:0;
 const date=japaneseDate(after?.date||result.date||r.current_date);
 const lines=[days>0?'経営補佐より、'+date+'の業務報告です。'+days+'日分の時間が経過しました。':
  '経営補佐より、'+date+'の報告です。今回は時間進行を完了できませんでした。'];
 if(before&&after&&Number.isFinite(before.cash_cents)&&Number.isFinite(after.cash_cents)){
  const delta=after.cash_cents-before.cash_cents;
  lines.push('InGenの保有資金は'+yenlessMoney(after.cash_cents)+'です。'+
   (delta<0?'直前から'+yenlessMoney(-delta)+'減少しました。':
   delta>0?'直前から'+yenlessMoney(delta)+'増加しました。':'直前からの資金変動はありません。'));
 }
 if(after&&Number.isInteger(after.staff_count)){
  const count=after.sites?.reduce((n,site)=>n+(site.dinosaurs?.length||0),0);
  lines.push('在職職員は'+after.staff_count+'名'+
   (Number.isInteger(count)?'、確認済みの恐竜は'+count+'頭です。':'です。'));
 }
 const stops={
  insufficient_funds:'資金が不足しているため、時間進行は停止しました。財務状況を確認してください。',
  insufficient_resources:'必要な資材が不足しているため、時間進行は停止しました。資材在庫を確認してください。',
  project_completed:'研究または建設が完了条件に達したため、時間進行を停止しました。対象の詳細は研究・施設情報で確認してください。'
 };
 if(r.stop_reason)lines.push(stops[r.stop_reason]||'時間進行が停止しました。詳細を確認してください。');
 if(Number.isInteger(r.requested_days)&&days<r.requested_days)
  lines.push('指定'+r.requested_days+'日間のうち、処理できたのは'+days+'日間です。');
 lines.push('パークの正式な開園はまだ承認されていません。');
 return lines.join(String.fromCharCode(10,10));
}
function summarizeQuery(topic,value){
 const labels={overview:'経営全体',finance:'財務',inventory:'資材在庫',
  research:'研究',facility:'施設',organization:'組織'};
 if(topic==='finance'&&value&&Number.isFinite(value.cash_cents))
  return '財務報告：保有資金は'+yenlessMoney(value.cash_cents)+'、ゲーム内日付は'+value.date+'です。';
 if(topic==='overview'&&value&&Number.isFinite(value.cash_cents))
  return '経営報告：'+value.date+'時点の資金は'+yenlessMoney(value.cash_cents)+
   '、在職職員は'+value.staff_count+'名です。';
 if(topic==='inventory'&&value&&typeof value==='object'&&!Array.isArray(value)){
  const names={lab_supplies:'研究用資材',building_materials:'建設資材'};
  const inventory=Object.entries(value).map(([k,v])=>(names[k]||k)+'：'+v);
  return '在庫報告：'+(inventory.length?inventory.join('、')+'。':'記録なし。');
 }
 if(Array.isArray(value)){
  if(!value.length)return (labels[topic]||'対象')+'の登録記録はありません。';
  const items=value.slice(0,5).map(v=>v.name+'（'+(v.status||'状態未登録')+
   (v.progress==null?'':'、進捗'+v.progress+'%')+'）');
  return (labels[topic]||'対象')+'の状況：'+items.join('、')+
   (value.length>5?'など全'+value.length+'件。':'。');
 }
 return (labels[topic]||'対象')+'の照会が完了しました。詳細データは折りたたみ欄で確認できます。';
}
function narrateOrder(data,before,after){
 if(data.error)return '経営補佐：処理に失敗しました。'+data.error;
 if(data.status==='checking')return '経営補佐：ご指示を確認しています。まだ世界の状態は変更していません。';
 if(data.status==='rejected')return '経営補佐：指示候補を破棄しました。ゲーム世界の状態は変更していません。';
 if(data.status==='executed'){
  if(data.action==='advance')return summarizeDaily(data,before,after);
  if(data.action==='park_open')
   return '経営補佐：ヌブラル島のゲーム内の経営上の開園許可を記録しました。これは電気柵の物理的な安全認証ではなく、来園者の受け入れ・観光収益はまだ始まりません。';
  if(data.action==='park_close')
   return '経営補佐：ヌブラル島の経営上の開園許可を取り消しました。休園状態を世界データに記録しました。';
  const names={start:'研究・建設計画の開始',buy_stock:'資材の購入',appoint:'部門責任者の任命'};
  const delta=before&&after?after.cash_cents-before.cash_cents:null;
  return '経営補佐：'+(names[data.action]||'経営指示')+'を実行しました。'+
   (after?'現在の保有資金は'+yenlessMoney(after.cash_cents)+'です。':'')+
   (Number.isFinite(delta)&&delta!==0?'資金は'+yenlessMoney(Math.abs(delta))+
    (delta<0?'減少':'増加')+'しました。':'');
 }
 const p=data.proposal||{},v=p.preview||{};
 if(p.status==='blocked'||data.status==='blocked')
  return '経営補佐：開園・休園の条件が未達成のため、実行候補は作成されませんでした。イベント画面の審査項目を確認してください。世界は変更していません。';
 if(p.status==='approval_required'){
  if(p.action==='park_open')
   return '経営補佐：ヌブラル島の経営上の開園許可を提案します。許可は来園者の受け入れや物理的な安全認証を意味しません。承認するまで世界は変更しません。';
  if(p.action==='park_close')
   return '経営補佐：ヌブラル島の開園許可を取り消す案です。確認して承認するまで休園処理は行われません。';
  if(p.action==='advance')
   return '経営補佐：'+v.days+'日分の時間進行をご提案します。給与・維持費・研究費は実行時の世界状態で計算します。まだ実行していません。ご確認のうえ承認してください。';
  if(p.action==='buy_stock')
   return '経営補佐：資材'+v.quantity+'個を'+yenlessMoney(v.cost_cents)+'で購入する案です。まだ発注・支払いは行っていません。';
  if(p.action==='start')
   return '経営補佐：研究・建設計画の開始案です。予定期間'+v.days+'日、計画費用'+yenlessMoney(v.project_cost_cents)+'（別途経費は含みません）。まだ実行していません。';
  return '経営補佐：指示候補を作成しました。正式な承認があるまで世界は変更されません。';
 }
 if(p.status==='unsupported')
  return '経営補佐：この指示は現在のシステムでは未対応です。世界の状態は変更していません。';
 if(p.status==='report_many')
  return '経営補佐からの報告です。'+String.fromCharCode(10)+
   Object.entries(p.result||{}).map(([k,v])=>summarizeQuery(k,v)).join(String.fromCharCode(10));
 if(p.status==='report')
  return '経営補佐からの報告です。'+String.fromCharCode(10)+
   summarizeQuery(data.interpretation?.args?.topic,p.result);
 return '経営補佐：結果を受け取りました。詳しい項目は「技術的な結果を見る」で確認できます。';
}
function showOrder(data,before,after){
 V('v-order-preview').hidden=false;
 V('v-order-text').textContent=narrateOrder(data,before,after);
 const details=V('v-order-raw');
 details.hidden=data.status==='checking';
 details.open=false;
 if(!details.hidden)V('v-order-json').textContent=JSON.stringify(data,null,2);
}
function resetApproval(){currentToken=null;V('v-order-approve').hidden=true;V('v-order-reject').hidden=true}
V('v-order-form').addEventListener('submit',async e=>{e.preventDefault();if(working)return;
 const instruction=V('v-order-input').value.trim();if(!instruction)return;resetApproval();
 setWorking(true);showOrder({status:'checking',instruction});
 try{const result=await post('/api/orders/propose',{instruction});showOrder(result);
  if(result.proposal.status==='approval_required'){
   currentToken=result.proposal.token;V('v-order-approve').hidden=false;V('v-order-reject').hidden=false;
  }}catch(err){showOrder({error:err.message})}finally{setWorking(false)}
});
for(const item of [['v-day-one','1日進めて'],['v-day-week','1週間進めて'],['v-day-month','1か月進めて']]){
 V(item[0]).addEventListener('click',()=>{V('v-order-input').value=item[1];
  V('v-order-form').requestSubmit()})
}
function recordAction(title,text){
 localActions.push({title,text,date:overviewData?overviewData.date:'--'});
 changeTab('story');
 V('v-feed').scrollTop=V('v-feed').scrollHeight;
}
V('v-order-approve').addEventListener('click',async()=>{
 if(!currentToken||working)return;
 if(!window.confirm('この指示を実行して世界データを変更しますか？'))return;
 const token=currentToken,before=overviewData;resetApproval();setWorking(true);
 try{const response=await post('/api/orders/confirm',{token});
   await refreshAll();
   const report=narrateOrder(response,before,overviewData);
   showOrder(response,before,overviewData);
   recordAction(response.action==='advance'?'経営補佐 — 日次報告':'経営補佐 — 業務報告',report)}
 catch(err){showOrder({error:err.message})}finally{setWorking(false)}
});
V('v-order-reject').addEventListener('click',async()=>{
 if(!currentToken||working)return;const token=currentToken;resetApproval();setWorking(true);
 try{const r=await post('/api/orders/reject',{token});showOrder(r);
   recordAction('操作候補を破棄','ゲーム世界の状態は変更されていません。')}
 catch(err){showOrder({error:err.message})}finally{setWorking(false)}
});
function openDrawer(){V('v-save-drawer').hidden=false;
 V('v-footer-world').setAttribute('aria-expanded','true');
 V('v-header-settings').setAttribute('aria-expanded','true');
 V('v-close-drawer').focus()}
function closeDrawer(){V('v-save-drawer').hidden=true;
 V('v-footer-world').setAttribute('aria-expanded','false');
 V('v-header-settings').setAttribute('aria-expanded','false')}
V('v-footer-world').addEventListener('click',openDrawer);
V('v-header-settings').addEventListener('click',openDrawer);
V('v-close-drawer').addEventListener('click',closeDrawer);
document.addEventListener('keydown',e=>{if(e.key==='Escape'&&!V('v-save-drawer').hidden)closeDrawer()});
function clearTransfer(note){transferToken=null;V('v-transfer-confirm').hidden=true;V('v-transfer-reject').hidden=true;
 if(note)V('v-transfer-note').textContent=note}
async function readWorlds(){
 const result=await api('/api/worlds'),sel=V('v-world-select');sel.replaceChildren();
 worldId=result.selected_world_id;
 for(const w of result.worlds){const option=E('option',w.name+' / '+w.current_date);option.value=w.world_id;
  option.disabled=!w.selectable;sel.append(option)}
 sel.value=worldId;V('v-world-note').textContent='選択中：'+(result.worlds.find(w=>w.world_id===worldId)||{}).name+
  '。別世界に切り替えると未承認の操作候補は失効します。';
 sel.dataset.selectableCount=String(result.worlds.filter(w=>w.selectable).length);
 sel.disabled=Number(sel.dataset.selectableCount)<2}
async function readBackups(){
 const result=await api('/api/backups'),list=V('v-backup-list'),sel=V('v-restore-select');
 list.replaceChildren();const previous=sel.value;sel.replaceChildren();
 V('v-backup-note').textContent=result.reason+' / '+result.backups.length+'件';
 for(const file of result.backups){
  list.append(E('li',file.filename+'（'+Math.round(file.bytes/1024)+' KiB）'));
  const option=E('option',file.filename);option.value=file.filename;sel.append(option)}
 if(result.backups.some(f=>f.filename===previous))sel.value=previous;
 const backupsOk=result.enabled&&result.backups.length>0;
 V('v-backup-create').dataset.enabled=result.enabled?'1':'';
 V('v-restore-select').dataset.enabled=backupsOk?'1':'';
 V('v-clone-preview').dataset.enabled=result.enabled?'1':'';
 V('v-backup-create').disabled=!result.enabled;
 V('v-restore-select').disabled=!backupsOk;V('v-restore-preview').disabled=!backupsOk;
 V('v-clone-preview').disabled=!result.enabled;
}
V('v-world-select').addEventListener('change',async()=>{
 const target=V('v-world-select').value;if(working||pendingWorld)return;
 pendingWorld=true;setWorking(true);
 try{await post('/api/worlds/select',{world_id:target});
  resetApproval();clearTransfer('世界線を切り替えました。以前の確認候補は無効です。');
  closeChat();localActions=[];await refreshAll()}
 catch(err){V('v-world-note').textContent='切替失敗: '+err.message}
 finally{pendingWorld=false;setWorking(false);V('v-world-select').value=worldId}
});
V('v-backup-create').addEventListener('click',async()=>{
 if(working||!V('v-backup-create').dataset.enabled)return;
 if(!window.confirm('現在のSQLite DB全体の新しいバックアップを作成しますか？'))return;
 setWorking(true);try{const result=await post('/api/backups/create',{});
  await readBackups();V('v-backup-note').textContent='バックアップ成功：'+result.backup.filename}
 catch(err){V('v-backup-note').textContent='作成失敗: '+err.message}finally{setWorking(false)}
});
V('v-restore-select').addEventListener('change',()=>clearTransfer('別のバックアップを選択しました。再検査してください。'));
async function previewTransfer(kind){
 if(working)return;clearTransfer('新しい独立DBへの候補を検証中…');setWorking(true);
 try{const result=kind==='restore'?
   await post('/api/saves/restore/preview',{filename:V('v-restore-select').value}):
   await post('/api/saves/clone/preview',{});
   transferToken=result.token;
   V('v-transfer-note').textContent=(kind==='restore'?'復元':'分岐')+'：'+
    result.worlds.map(w=>w.name+' / '+w.date).join('、')+
    '。現在のセーブを上書きせず新しいファイルを作ります。';
   V('v-transfer-confirm').hidden=false;V('v-transfer-reject').hidden=false;
 }catch(err){clearTransfer('候補検証失敗: '+err.message)}finally{setWorking(false)}
}
V('v-restore-preview').addEventListener('click',()=>previewTransfer('restore'));
V('v-clone-preview').addEventListener('click',()=>previewTransfer('clone'));
V('v-transfer-confirm').addEventListener('click',async()=>{
 if(!transferToken||working)return;
 if(!window.confirm('元DBを保護し、新しい独立DBを作成しますか？'))return;
 const token=transferToken;clearTransfer('新しいDBを作成中…');setWorking(true);
 try{const result=await post('/api/saves/transfer/confirm',{token});
  V('v-transfer-note').textContent='独立DB作成成功：'+result.relative_path+
   ' / 世界ID：'+result.worlds.map(w=>w.world_id).join(', ')+'。新DBで遊ぶにはサーバーを別途起動してください。'}
 catch(err){clearTransfer('作成失敗: '+err.message)}finally{setWorking(false)}
});
V('v-transfer-reject').addEventListener('click',async()=>{
 if(!transferToken||working)return;
 const token=transferToken;clearTransfer('候補を破棄しました。');setWorking(true);
 try{await post('/api/saves/transfer/reject',{token})}
 catch(err){V('v-transfer-note').textContent='候補破棄失敗: '+err.message}finally{setWorking(false)}
});
V('v-qa-run').addEventListener('click',async()=>{
 if(working)return;setWorking(true);V('v-qa-note').textContent='読み取り専用で診断中…';
 try{const result=await api('/api/qa/diagnostics');
  V('v-qa-note').textContent='内部QA '+result.passed_count+' / '+result.checks.length+
   '項目、失敗 '+result.failed_count+'。一般公開許可ではありません。未完了 '+result.release_gates.length+'件。'}
 catch(err){V('v-qa-note').textContent='診断失敗: '+err.message}finally{setWorking(false)}
});
async function refreshAll(){
 const [o,c,w,b,m,opening]=await Promise.all([
  api('/api/overview'),api('/api/contacts'),api('/api/worlds'),api('/api/backups'),
  api('/api/nublar-map'),api('/api/park/opening')]);
 overviewData=o;contactsData=c;gemini=!!c.gemini_enabled;worldId=w.selected_world_id;
 mapData=m;openingData=opening;
 V('v-date').textContent=o.date;
 V('v-cash').textContent='$'+(o.cash_cents/100).toLocaleString('en-US');
 V('v-count').textContent=o.staff_count+' / '+o.sites.reduce((n,s)=>n+s.dinosaurs.length,0);
 renderContacts();renderMap();renderView();await readWorlds();await readBackups();
 setStatus('正式な世界データに接続 / '+(gemini?'Gemini明示接続':'AI未接続'));
}
refreshAll().catch(err=>{setStatus('データ取得失敗');V('v-feed').replaceChildren(E('p','接続失敗: '+err.message,'warn'))});
</script></body></html>'''
