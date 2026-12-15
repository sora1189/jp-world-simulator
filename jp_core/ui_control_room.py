"""09-02 primary control-room web UI. No external JS, remote maps or write commands."""
def page_html():
    return """<!doctype html>
<html lang="ja"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>InGen — 中央コントロールセンター</title>
<style>
:root{color-scheme:dark;font-family:system-ui,"Yu Gothic",sans-serif;background:#0b1215;color:#e6ece9}
*{box-sizing:border-box}body{margin:0;min-height:100vh}
header{padding:15px 24px;background:#142422;border-bottom:1px solid #466358;display:flex;justify-content:space-between;align-items:center;gap:10px}
h1{font-size:1.12rem;letter-spacing:.13em;margin:0;color:#e9f0e6}h2{font-size:1rem;margin:0 0 10px}h3{font-size:.9rem;margin:14px 0 9px}
small,.muted{color:#a0b7af;font-size:.78rem}.status{font-size:.8rem;color:#bad0be}
.layout{max-width:1500px;margin:auto;display:grid;grid-template-columns:270px minmax(300px,1fr) 265px;min-height:calc(100vh - 72px)}
nav,.right{padding:17px 15px;background:#15201f}nav{border-right:1px solid #31463e}.right{border-left:1px solid #31463e}
.group-title{font-size:.72rem;font-weight:650;letter-spacing:.1em;color:#90bba7;margin:15px 5px 8px;text-transform:uppercase}
.contact{display:block;width:100%;text-align:left;padding:11px 12px;border:1px solid transparent;background:transparent;border-radius:8px;color:#e9ece8;margin:3px 0;font-size:.91rem;cursor:pointer}
.contact:hover:not(:disabled){background:#273b36}.contact.active{background:#234737;border-color:#578b66}
.contact:disabled{color:#899b97;opacity:.68;cursor:not-allowed}.contact small{display:block;margin-top:4px;font-size:.7rem}
main{min-width:0;display:flex;flex-direction:column;background:#0d1819}
.conversation-head{padding:22px 27px;border-bottom:1px solid #31483d}
.conversation-head p{margin:7px 0 0;color:#a9c4b5;font-size:.85rem}
.message-list{flex:1;min-height:220px;overflow:auto;max-height:calc(100vh - 310px);padding:20px 25px}
.bubble{max-width:86%;margin:12px 0;padding:13px 17px;white-space:pre-wrap;overflow-wrap:anywhere;line-height:1.6;background:#22312e;border:1px solid #41574f;border-radius:12px}
.bubble.player{margin-left:auto;background:#23473c;border-color:#438465}
.bubble .msg-date{font-size:.68rem;opacity:.68;margin-top:6px}
.composer{padding:16px 25px;border-top:1px solid #31483d;background:#142321}
form{display:flex;gap:9px}textarea{width:100%;min-height:58px;max-height:140px;resize:vertical;background:#0f1b1c;border:1px solid #50675e;border-radius:8px;padding:12px;color:#eff4ec;font:inherit}
button.send{align-self:end;background:#397c61;color:white;border:0;border-radius:8px;padding:13px 17px;font-weight:700;cursor:pointer}
button.send:disabled,textarea:disabled{opacity:.48;cursor:not-allowed}
.note{margin:10px 0 0;color:#a8bcb2;font-size:.75rem;line-height:1.55}
.panel{background:#1d302b;border:1px solid #3c5e4b;border-radius:10px;padding:13px;margin:10px 0}
.panel strong{font-size:1.12rem;display:block;margin:5px 0 0}.warn{color:#f0c68b}
.divider{height:1px;background:#324940;margin:16px 0}.statusline{padding:8px 13px;color:#9fbdab;font-size:.8rem}
@media(max-width:960px){.layout{grid-template-columns:225px 1fr}.right{grid-column:1/-1;border-left:0;border-top:1px solid #31463e}.message-list{max-height:60vh}}
@media(max-width:630px){header{padding:15px}.layout{display:block}nav{border:0;border-bottom:1px solid #31463e}.message-list{min-height:270px;max-height:48vh}.conversation-head{padding:16px}.composer{padding:14px}}
</style></head><body>
<header><div><h1>INGEN / OPERATIONS CONSOLE</h1>
<small>ISLA NUBLAR — CENTRAL CONTROL ROOM</small></div>
<div class="status" id="world-status">管制データ接続中</div></header>
<div class="layout">
<nav aria-label="連絡先"><h2>COMMUNICATIONS</h2>
<div class="group-title">中央コントロールセンター</div><div id="control-contacts"></div>
<div class="group-title">部門責任者への連絡</div><div id="departments"></div>
<div class="group-title">その他の在職者</div><div id="employees"></div>
<div class="group-title">採用前の人物</div><div id="candidates"></div>
<div class="group-title">サイトB — 遠隔通信</div><div id="sorna"></div></nav>
<main><section class="conversation-head"><h2 id="speaker-name">中央管制・経営補佐</h2>
<p id="speaker-description">こちらは仮想の経営補佐窓口です。実在のInGen社員ではありません。</p></section>
<section id="messages" class="message-list" aria-live="polite">
<p class="muted">連絡先を読み込んでいます。</p></section>
<section class="composer"><form id="chat-form">
<textarea id="chat-message" maxlength="2000" placeholder="担当者に相談・報告を依頼…" aria-label="チャットメッセージ"></textarea>
<button id="chat-send" type="submit" class="send">送信</button></form>
<p class="note" id="chat-mode">Geminiを明示的に設定した場合だけ実際のAI会話を開始します。</p>
<p class="note">会話の返答は提案です。購入・採用・研究開始などのゲーム操作はこの画面だけで確定しません。</p></section></main>
<aside class="right" aria-label="管制概要"><h2>OPERATIONS STATUS</h2>
<div class="panel"><small>ゲーム内日付</small><strong id="game-date">--</strong></div>
<div class="panel"><small>InGen資金（USD）</small><strong id="cash">--</strong></div>
<div class="panel"><small>在職職員数（企業設定）</small><strong id="staff-count">--</strong></div>
<div class="panel"><small>パーク営業状況</small><strong class="warn">開園未承認</strong></div>
<div class="divider"></div><h3>NUBlAR / 概況</h3>
<p id="nublar-status" class="muted">施設情報を取得中</p>
<div class="divider"></div><h3>SITE B / ISLA SORNA</h3>
<p class="muted">ソルナは遠隔報告・連絡のみ。地図は表示しません。通信先の接続は次の工程で検証します。</p>
<div class="divider"></div><h3>システム表示について</h3>
<p class="muted">現役職員と現在の正式な部門責任者だけを連絡対象にします。未採用人物の肩書を勝手に作りません。</p>
<a href="/legacy-dashboard" style="color:#a3d1b3">従来の島別概要を見る</a></aside>
</div>
<script>
'use strict';
let selected='advisor',selectedName='中央管制・経営補佐',gemini=false,contacts=null,busy=false;
const id=x=>document.getElementById(x);
const el=(tag,text,cls)=>{let n=document.createElement(tag);if(text!==undefined)n.textContent=String(text);if(cls)n.className=cls;return n};
async function getJson(path,opts){let r=await fetch(path,{cache:'no-store',...opts});let v=await r.json();if(!r.ok)throw Error(v.error||('HTTP '+r.status));return v}
function addContact(parent,label,info,speaker,enabled){
 let b=el('button',undefined,'contact');
 b.type='button';b.disabled=!enabled;b.dataset.speaker=speaker||'';
 b.append(el('span',label),el('small',info));
 if(enabled)b.addEventListener('click',()=>openSpeaker(speaker,label,info));
 parent.append(b);return b;
}
function refreshSelected(){
 for(let b of document.querySelectorAll('.contact'))b.classList.toggle('active',b.dataset.speaker===selected&&!!b.dataset.speaker);
}
function appendBubble(side,text,date){
 let b=el('div',text,'bubble '+(side==='player'?'player':'speaker'));
 if(date)b.append(el('div',date,'msg-date'));
 id('messages').append(b);id('messages').scrollTop=id('messages').scrollHeight;
}
function setBusy(v){
 busy=v;id('chat-message').disabled=!gemini||busy;id('chat-send').disabled=!gemini||busy;
}
async function openSpeaker(speaker,name,info){
 selected=speaker;selectedName=name;id('speaker-name').textContent=name;
 id('speaker-description').textContent=info;
 refreshSelected();id('messages').replaceChildren(el('p','会話履歴を取得中…','muted'));
 setBusy(false);
 try{
   const hist=await getJson('/api/history?speaker_id='+encodeURIComponent(speaker));
   if(selected!==speaker)return;
   id('messages').replaceChildren();
   if(!hist.messages.length)id('messages').append(el('p','この相手との記録済みの会話はありません。','muted'));
   for(let m of hist.messages)appendBubble(m.side,m.text,m.date);
 }catch(e){id('messages').replaceChildren(el('p','履歴の取得に失敗: '+e.message,'warn'))}
}
async function initialize(){
 try{
  let [d,o]=await Promise.all([getJson('/api/contacts'),getJson('/api/overview')]);
  contacts=d;gemini=!!d.gemini_enabled;
  id('world-status').textContent='ゲーム内 '+o.date+' / '+(gemini?'Gemini会話利用可':'会話機能は未接続');
  id('game-date').textContent=o.date;
  id('cash').textContent=(o.cash_cents/100).toLocaleString('en-US');
  id('staff-count').textContent=o.staff_count;
  let n=o.sites.find(s=>s.id==='nublar');
  id('nublar-status').textContent=n?n.facilities.length+'施設を登録 / '+n.dinosaurs.length+'既知個体 / '+n.status:'データなし';
  id('chat-mode').textContent=gemini?'Geminiとの読み取り専用会話が有効です。質問は外部AIへ送信されます。':'チャットを利用するには --gemini-model とローカル環境変数 GEMINI_API_KEY を設定して起動してください。';
  id('control-contacts').replaceChildren();id('departments').replaceChildren();id('employees').replaceChildren();id('candidates').replaceChildren();id('sorna').replaceChildren();
  addContact(id('control-contacts'),d.desk.name,'仮想経営補佐（実在社員ではない）','advisor',true);
  for(let department of d.departments){
    addContact(id('departments'),department.name,
      department.contactable?department.head_name+' / 正式責任者':'責任者未配置 / '+department.status,
      department.speaker_id,department.contactable);
  }
  let heads=new Set(d.departments.filter(x=>x.contactable).map(x=>x.speaker_id));
  let other=d.people.filter(p=>!heads.has(p.speaker_id));
  if(!other.length)id('employees').append(el('p','現在の連絡可能な一般職員なし','muted'));
  for(let person of other)addContact(id('employees'),person.name,person.display_role,person.speaker_id,true);
  if(!d.candidates.length)id('candidates').append(el('p','候補者なし','muted'));
  for(let c of d.candidates)addContact(id('candidates'),c.name,'在職未確認（この画面では連絡不可）',null,false);
  addContact(id('sorna'),d.site_b.name,'遠隔連絡先は未設定',null,false);
  await openSpeaker('advisor',d.desk.name,'仮想の経営補佐窓口／実在する職員ではありません');
 }catch(e){id('world-status').textContent='管制データ取得失敗';id('messages').replaceChildren(el('p',e.message,'warn'));}
}
id('chat-form').addEventListener('submit',async event=>{
 event.preventDefault();if(busy||!gemini)return;
 let message=id('chat-message').value.trim();if(!message)return;
 let speaker=selected,name=selectedName;setBusy(true);
 id('chat-message').value='';appendBubble('player',message);
 try{
  const answer=await getJson('/api/chat',{method:'POST',headers:{'Content-Type':'application/json','X-JP-Chat':'1'},
     body:JSON.stringify({speaker_id:speaker,message})});
  if(selected===speaker)appendBubble('speaker',answer.reply);
 }catch(e){if(selected===speaker)appendBubble('speaker','通信失敗: '+e.message);id('chat-message').value=message;}
 finally{setBusy(false);}
});
initialize();
</script></body></html>"""
