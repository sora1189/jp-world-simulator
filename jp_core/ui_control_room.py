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
.panel strong{font-size:1.12rem;display:block;margin:5px 0 0}
.world-select{width:100%;padding:10px 8px;background:#10251d;border:1px solid #58866e;
 border-radius:7px;color:#e3f1e7;font:inherit;margin-top:9px}
.world-select:disabled{opacity:.55;cursor:default}
.backup-btn{margin:10px 0 0;background:#355f4a;color:#f2fff4;padding:10px 12px;
 border:1px solid #609873;border-radius:7px;cursor:pointer;width:100%;font:inherit}
.backup-btn:disabled{opacity:.5;cursor:default}
.backup-files{padding-left:18px;font-size:.74rem;line-height:1.5;overflow-wrap:anywhere}
.transfer-result{white-space:pre-wrap;overflow-wrap:anywhere;border:1px solid #47674c;
 border-radius:7px;padding:10px;margin-top:9px;background:#172b25;font-size:.76rem}
.warn{color:#f0c68b}
.tabs{display:flex;gap:8px;margin-top:12px;flex-wrap:wrap}.tab{background:#273e34;color:#d2e8d8;border:1px solid #57715e;border-radius:6px;padding:7px 13px;cursor:pointer}
.tab:hover{background:#355845}
button:focus-visible,select:focus-visible,textarea:focus-visible,input:focus-visible,
svg [role="button"]:focus-visible{outline:3px solid #f0d38a;outline-offset:3px}
[hidden]{display:none!important}
.map-panel{padding:22px 26px;overflow:auto}.map-svg{width:100%;max-height:520px;background:#142523;border:1px dashed #587e65;border-radius:11px}
.map-panel .reference-list{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:5px}
.map-panel .reference-list button{text-align:left;border:1px solid #355544;background:#1e342d;color:#d0e6d4;border-radius:5px;padding:7px;cursor:pointer}
.order-panel{padding:15px 25px;border-top:1px solid #344b3d;background:#1a3029}.order-panel form{display:flex;gap:8px}
.order-panel input{flex:1;min-width:0;background:#10231f;color:#e9f6e9;border:1px solid #5b7968;border-radius:6px;padding:11px;font:inherit}
.order-panel button{background:#416a52;color:#fff;border:0;padding:10px 14px;border-radius:6px;cursor:pointer}
.order-panel button:disabled{opacity:.45;cursor:default}.order-preview{margin-top:8px;padding:9px;background:#27372e;border:1px solid #4b6851;border-radius:7px;white-space:pre-wrap;overflow-wrap:anywhere;font-size:.84rem}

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
<p id="speaker-description">こちらは仮想の経営補佐窓口です。実在のInGen社員ではありません。</p>
<div class="tabs"><button type="button" class="tab" id="view-chat" aria-pressed="true" aria-controls="messages">通信・指示</button>
<button type="button" class="tab" id="view-map" aria-pressed="false" aria-controls="map-panel">ヌブラル参考区画図</button></div></section>
<section class="map-panel" id="map-panel" hidden><h2>ISLA NUBLAR / 参照区画図</h2>
<p class="note">1985年の島の実施設配置ではありません。以前の手動トレース資料（2026年11月27日）から区画候補の画像内相対位置だけを表示。衛星座標・フェンスの完成・動物の現在位置は示しません。</p>
<svg id="map-svg" class="map-svg" viewBox="430 185 360 505" role="img" aria-label="ヌブラル島の参考画像上にトレースされた16区画の相対位置をプロット"></svg>
<p id="map-detail" class="note">番号をクリックすると候補区画名が表示されます。</p>
<h3>参考区画の一覧（安全・稼働未確認）</h3><div class="reference-list" id="reference-list"></div>
<h3>実際のゲーム内施設（位置情報未検証）</h3><ul id="map-game-facilities"></ul>
<p class="note">ソルナ島の地図は用意していません。</p></section>
<section id="messages" class="message-list" aria-live="polite">
<p class="muted">連絡先を読み込んでいます。</p></section>
<section class="composer" id="chat-composer"><form id="chat-form">
<textarea id="chat-message" maxlength="2000" placeholder="担当者に相談・報告を依頼…" aria-label="チャットメッセージ"></textarea>
<button id="chat-send" type="submit" class="send">送信</button></form>
<p class="note" id="chat-mode">Geminiを明示的に設定した場合だけ実際のAI会話を開始します。</p>
<p class="note">会話の返答は提案です。購入・採用・研究開始などのゲーム操作はこの画面だけで確定しません。</p></section>
<section class="order-panel" id="order-panel">
<h3>経営者への正式指示（会話とは別）</h3>
<form id="order-form"><input id="order-input" maxlength="2000" aria-label="経営指示" placeholder="例：資金状況を確認 / 1日進めて / 研究用資材を10個購入して">
<button type="submit" id="order-draft">候補を作成</button></form>
<p class="note">命令を作成しても実行されません。費用・数量・日数の候補を確認し、別の「承認して実行」を押した場合のみゲーム世界が変化します。会話文からの自動実行はありません。</p>
<div class="order-preview" id="order-preview" role="status" aria-live="polite">未提出。通常はオフラインの簡易命令解析を使用します。</div>
<div class="tabs"><button type="button" id="order-approve" hidden>承認して実行</button>
<button type="button" id="order-reject" hidden>候補を破棄</button></div>
</section></main>
<aside class="right" aria-label="管制概要"><h2>WORLD / SAVE</h2>
<div class="panel"><small>現在のゲーム世界（この保存ファイル内のみ）</small>
<select id="world-select" class="world-select" aria-label="保存済み世界を選択" disabled><option>一覧を取得中</option></select>
<p class="note" id="world-mode">世界の切り替えではセーブは変更されません。未確定の承認候補は破棄されます。</p></div>
<div class="panel"><small>セーブ全体のバックアップ</small>
<button type="button" id="backup-create" class="backup-btn" disabled>バックアップを作成</button>
<p class="note" id="backup-status">保存先の設定を確認中…</p>
<ul id="backup-list" class="backup-files"></ul>
<p class="note">指定したDBと同じフォルダーの jp_backups 内に、DB別の保存先を作ります。既存のファイルは上書きしません。</p>
</div>
<div class="panel"><small>復元・世界線の分岐（元のセーブは保護）</small>
<label for="restore-picker" class="note">復元する既存バックアップ</label>
<select id="restore-picker" class="world-select" disabled><option>バックアップなし</option></select>
<button type="button" id="restore-preview" class="backup-btn" disabled>復元候補を検査</button>
<button type="button" id="branch-preview" class="backup-btn" disabled>現在の世界線を別ファイルに複製</button>
<p class="note">復元・複製は必ず新しい独立したDBファイルを作ります。現在使用中のセーブと元バックアップは上書きしません。生成したDBへ移る場合はサーバーを別途起動してください。</p>
<div class="transfer-result" id="transfer-result" aria-live="polite">操作を選択してください。</div>
<button type="button" id="transfer-confirm" class="backup-btn" hidden>確認して新しいファイルを作成</button>
<button type="button" id="transfer-reject" class="backup-btn" hidden>候補を破棄</button>
</div>
<div class="panel"><small>内部QA / データ診断</small>
<button type="button" id="qa-run" class="backup-btn">現在の世界を診断</button>
<p class="note" id="qa-status">未実施。内部データの検査は一般公開の許可ではありません。</p>
<ul id="qa-results" class="backup-files"></ul>
</div>
<h2>OPERATIONS STATUS</h2>
<div class="panel"><small>ゲーム内日付</small><strong id="game-date">--</strong></div>
<div class="panel"><small>InGen資金（USD）</small><strong id="cash">--</strong></div>
<div class="panel"><small>在職職員数（企業設定）</small><strong id="staff-count">--</strong></div>
<div class="panel"><small>パーク営業状況</small><strong class="warn" id="park-opening-status">開園未承認</strong></div>
<div class="divider"></div><h3>NUBLAR / 概況</h3>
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
let worldRevision=0,currentWorldId=null,worldCount=1,worldSwitching=false,orderBusy=false;
let backupBusy=false,backupEnabled=false,restoreCount=0,transferPending=null;
let qaBusy=false;
function updateTransferControl(){
 const safe=!backupBusy&&!busy&&!orderBusy&&!worldSwitching;
 id('restore-picker').disabled=!backupEnabled||restoreCount===0||!safe;
 id('restore-preview').disabled=!backupEnabled||restoreCount===0||!safe;
 id('branch-preview').disabled=!backupEnabled||!safe;
}
function updateBackupControl(){
 const b=document.getElementById('backup-create');
 if(b)b.disabled=!backupEnabled||backupBusy||busy||orderBusy||worldSwitching;
 updateTransferControl();
}
function updateWorldControl(){const picker=document.getElementById('world-select');
 if(picker)picker.disabled=busy||worldSwitching||orderBusy||backupBusy||worldCount<2;
 updateBackupControl();}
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
 updateWorldControl();
}
async function openSpeaker(speaker,name,info){
 const revision=worldRevision;
 showMode(false);
 selected=speaker;selectedName=name;id('speaker-name').textContent=name;
 id('speaker-description').textContent=info;
 refreshSelected();id('messages').replaceChildren(el('p','会話履歴を取得中…','muted'));
 setBusy(false);
 try{
   const hist=await getJson('/api/history?speaker_id='+encodeURIComponent(speaker));
   if(selected!==speaker||revision!==worldRevision)return;
   id('messages').replaceChildren();
   if(!hist.messages.length)id('messages').append(el('p','この相手との記録済みの会話はありません。','muted'));
   for(let m of hist.messages)appendBubble(m.side,m.text,m.date);
 }catch(e){if(selected===speaker&&revision===worldRevision)
    id('messages').replaceChildren(el('p','履歴の取得に失敗: '+e.message,'warn'));}
}
let selectedOrder=null,mapLoaded=false;
async function refreshBackups(){
 const list=id('backup-list');
 try{
  const d=await getJson('/api/backups');
  backupEnabled=!!d.enabled;
  id('backup-status').textContent=d.reason+(d.enabled?' / '+d.backups.length+'件を表示':'');
  list.replaceChildren();
  const picker=id('restore-picker'),previous=picker.value;
  picker.replaceChildren();
  restoreCount=d.backups.length;
  for(const item of d.backups){
   list.append(el('li',item.filename+' ('+Math.round(item.bytes/1024)+' KiB)'));
   const option=el('option',item.filename);
   option.value=item.filename;picker.append(option);
  }
  if(d.backups.some(x=>x.filename===previous))picker.value=previous;
  if(!d.backups.length)picker.append(el('option','復元用バックアップがありません'));
  if(d.truncated)list.append(el('li','直近100件を表示しています。'));
 }catch(e){
  backupEnabled=false;
  restoreCount=0;
  id('backup-status').textContent='一覧の取得失敗: '+e.message;
  list.replaceChildren();
 }
 updateBackupControl();
}
id('qa-run').addEventListener('click',async()=>{
 if(qaBusy)return;
 const generation=worldRevision;
 qaBusy=true;id('qa-run').disabled=true;
 id('qa-status').textContent='現在の世界データを読み取り専用で診断しています…';
 id('qa-results').replaceChildren();
 try{
  const report=await getJson('/api/qa/diagnostics');
  if(generation!==worldRevision)return;
  id('qa-status').textContent=
   (report.diagnostic_status==='pass'?'内部データ検査：合格':'内部データ検査：要確認')+
   ' / '+report.passed_count+' / '+report.checks.length+
   '件。一般公開の準備が完了したわけではありません。';
  for(const item of report.checks){
   if(!item.passed)id('qa-results').append(el('li',item.description+'：要確認'));
  }
  if(report.failed_count===0)id('qa-results').append(
    el('li','DBと現在の画面表示の整合性を確認。未完成機能は引き続き対象外。'));
  id('qa-results').append(
    el('li','公開前に必要な追加確認：'+
      report.release_gates.filter(g=>g.status!=='passed').length+'項目'));
 }catch(e){
  if(generation===worldRevision)id('qa-status').textContent='診断失敗: '+e.message;
 }finally{qaBusy=false;id('qa-run').disabled=false;}
});
function clearTransfer(message){
 transferPending=null;
 id('transfer-confirm').hidden=true;
 id('transfer-reject').hidden=true;
 if(message)id('transfer-result').textContent=message;
}
async function beginTransfer(kind){
 if(backupBusy||busy||orderBusy||worldSwitching||!backupEnabled)return;
 const file=id('restore-picker').value;
 if(kind==='restore'&&restoreCount===0)return;
 clearTransfer('復元・複製対象を検査しています…');
 backupBusy=true;updateWorldControl();
 try{
  const path=kind==='restore'?'/api/saves/restore/preview':'/api/saves/clone/preview';
  const body=kind==='restore'?{filename:file}:{};
  const v=await getJson(path,{method:'POST',
   headers:{'Content-Type':'application/json','X-JP-Chat':'1'},body:JSON.stringify(body)});
  transferPending=v.token;
  id('transfer-result').textContent=
   (kind==='restore'?'バックアップからの復元':'現在の世界線の複製')+'：\n'+
   v.worlds.map(w=>w.name+' / '+w.date+' / '+w.world_id).join('\n')+
   '\n\n元セーブは変更せず、新しい独立DBファイルに保存します。';
  id('transfer-confirm').hidden=false;id('transfer-reject').hidden=false;
 }catch(e){clearTransfer('候補検証に失敗: '+e.message);}
 finally{backupBusy=false;updateWorldControl();}
}
id('restore-picker').addEventListener('change',()=>{
 clearTransfer('復元するバックアップを変更しました。候補をもう一度検査してください。');
});
id('restore-preview').addEventListener('click',()=>beginTransfer('restore'));
id('branch-preview').addEventListener('click',()=>beginTransfer('clone'));
id('transfer-confirm').addEventListener('click',async()=>{
 if(!transferPending||backupBusy||worldSwitching||orderBusy||busy)return;
 if(!window.confirm('新しい独立DBを作成します。元のセーブは上書きしません。続けますか？'))return;
 const token=transferPending;clearTransfer('新しいDBの作成と整合性検査中…');
 backupBusy=true;updateWorldControl();
 try{
  const result=await getJson('/api/saves/transfer/confirm',{method:'POST',
   headers:{'Content-Type':'application/json','X-JP-Chat':'1'},
   body:JSON.stringify({token})});
  id('transfer-result').textContent='新しいDBの作成成功（元セーブは変更なし）：\n'+
   result.relative_path+'\n対象の世界ID：\n'+
   result.worlds.map(w=>w.world_id).join('\n')+
   '\nサーバーの再起動時に --db と --world-id でこのファイルを選択してください。';
 }catch(e){clearTransfer('実行に失敗: '+e.message);}
 finally{backupBusy=false;updateWorldControl();}
});
id('transfer-reject').addEventListener('click',async()=>{
 if(!transferPending||backupBusy)return;
 const token=transferPending;clearTransfer('候補を破棄しました。');
 backupBusy=true;updateWorldControl();
 try{await getJson('/api/saves/transfer/reject',{method:'POST',
   headers:{'Content-Type':'application/json','X-JP-Chat':'1'},
   body:JSON.stringify({token})});}
 catch(e){id('transfer-result').textContent='候補の破棄に失敗: '+e.message;}
 finally{backupBusy=false;updateWorldControl();}
});
id('backup-create').addEventListener('click',async()=>{
 if(backupBusy||!backupEnabled||busy||orderBusy||worldSwitching)return;
 if(!window.confirm('現在開いているSQLiteセーブ全体（すべての世界線）を新しいファイルにバックアップしますか？'))return;
 backupBusy=true;updateWorldControl();id('backup-status').textContent='バックアップを検証して保存中…';
 try{
  const result=await getJson('/api/backups/create',{method:'POST',
   headers:{'Content-Type':'application/json','X-JP-Chat':'1'},body:'{}'});
  await refreshBackups();
  id('backup-status').textContent='バックアップ成功: '+result.backup.filename+
    ' / '+result.world_count+'世界を含みます。';
 }catch(e){id('backup-status').textContent='バックアップ失敗: '+e.message;}
 finally{backupBusy=false;updateWorldControl();}
});
async function refreshWorlds(){
 const data=await getJson('/api/worlds'),picker=id('world-select');
 currentWorldId=data.selected_world_id;
 const current=data.worlds.find(w=>w.world_id===currentWorldId);
 picker.replaceChildren();
 for(let w of data.worlds){
   const option=el('option',w.name+' / '+w.current_date+(w.selectable?'':'（選択不可）'));
   option.value=w.world_id;option.disabled=!w.selectable;picker.append(option);
 }
 picker.value=currentWorldId;
 worldCount=data.worlds.filter(w=>w.selectable).length;
 updateWorldControl();
 id('world-mode').textContent=(current?'選択中: '+current.name+' / ':'')+
   '表示先だけを切替。旧世界の未承認指示は失効。復元・分岐は下の専用欄で新規ファイルを作成。削除は未実装。';
}
id('world-select').addEventListener('change',async()=>{
 const picker=id('world-select'),next=picker.value;
 if(worldSwitching||orderBusy||backupBusy||busy){picker.value=currentWorldId;return;}
 if(next===currentWorldId)return;
 worldSwitching=true;updateWorldControl();
 try{
  const selectedResult=await getJson('/api/worlds/select',{method:'POST',
    headers:{'Content-Type':'application/json','X-JP-Chat':'1'},
    body:JSON.stringify({world_id:next})});
  worldRevision++;
  id('qa-status').textContent='世界を変更したため、再診断が必要です。';
  id('qa-results').replaceChildren();
  selectedOrder=null;
  clearTransfer('世界の切替により復元・複製の確認候補は失効しました。');
  id('order-approve').hidden=true;id('order-reject').hidden=true;
  orderState({status:'discarded',message:'世界の切替により承認候補を失効させました。'});
  id('order-input').value='';
  mapLoaded=false;
  id('map-svg').replaceChildren();
  await initialize('advisor');
 }catch(e){id('world-mode').textContent='世界の切替に失敗: '+e.message;}
 finally{worldSwitching=false;updateWorldControl();picker.value=currentWorldId;}
});
async function loadMap(){
 const revision=worldRevision;
 const d=await getJson('/api/nublar-map');
 if(revision!==worldRevision)return;
 const svg=id('map-svg'),ns='http://www.w3.org/2000/svg';
 svg.replaceChildren();
 function svgNode(tag,attrs,text){let n=document.createElementNS(ns,tag);
  for(let [k,v] of Object.entries(attrs))n.setAttribute(k,String(v));
  if(text!==undefined)n.textContent=String(text);return n;}
 for(let a of d.areas){
   const g=svgNode('g',{'role':'button','tabindex':'0','aria-label':a.name});
   g.append(svgNode('circle',{cx:a.x,cy:a.y,r:8,fill:'#c8b986',stroke:'#1a2620','stroke-width':1.5}),
     svgNode('text',{x:a.x+10,y:a.y+4,fill:'#e9f0d9','font-size':13},a.id.replace('fence-both-','').replace('-south-triceratops','')));
   const label=()=>{id('map-detail').textContent=a.name+' — 画像内の参考位置。区画の安全・完成・実際の使用は未確認。';};
   g.addEventListener('click',label);
   g.addEventListener('keydown',e=>{
     if(e.key==='Enter'||e.key===' '){e.preventDefault();label();}
   });
   svg.append(g);
 }
 const list=id('reference-list');list.replaceChildren();
 for(let a of d.areas){
   const b=el('button',a.name);b.type='button';
   b.addEventListener('click',()=>id('map-detail').textContent=a.name+' / 位置：参考画像の座標 '+a.x+', '+a.y+' / ゲーム内施設には未接続。');
   list.append(b);
 }
 id('map-game-facilities').replaceChildren();
 for(let f of d.game_facilities)id('map-game-facilities').append(el('li',f.name+' / '+f.status+'（位置情報未検証）'));
 mapLoaded=true;
}
function showMode(isMap){
 id('view-chat').setAttribute('aria-pressed',String(!isMap));
 id('view-map').setAttribute('aria-pressed',String(isMap));
 id('map-panel').hidden=!isMap;
 id('messages').hidden=isMap;
 id('chat-composer').hidden=isMap;
 id('order-panel').hidden=isMap;
 if(isMap&&!mapLoaded)loadMap().catch(e=>id('map-detail').textContent='参照図の取得失敗: '+e.message);
}
id('view-chat').addEventListener('click',()=>showMode(false));
id('view-map').addEventListener('click',()=>showMode(true));
function orderState(data){id('order-preview').textContent=JSON.stringify(data,null,2);}
id('order-form').addEventListener('submit',async e=>{
 e.preventDefault();
 const value=id('order-input').value.trim();
 if(!value)return;
 selectedOrder=null;id('order-approve').hidden=true;id('order-reject').hidden=true;
 orderBusy=true;updateWorldControl();
 id('order-draft').disabled=true;orderState({status:'interpreting'});
 try{
  const result=await getJson('/api/orders/propose',{method:'POST',
   headers:{'Content-Type':'application/json','X-JP-Chat':'1'},body:JSON.stringify({instruction:value})});
  orderState(result);
  if(result.proposal.status==='approval_required'){
   selectedOrder=result.proposal.token;
   id('order-approve').hidden=false;id('order-reject').hidden=false;
  }
 }catch(e){orderState({error:e.message});}
 finally{orderBusy=false;updateWorldControl();id('order-draft').disabled=false;}
});
id('order-approve').addEventListener('click',async()=>{
 if(!selectedOrder)return;
 if(!window.confirm('この指示を実際にゲーム世界で実行しますか？ 購入・時間進行等は世界状態を変更します。'))return;
 const token=selectedOrder;selectedOrder=null;id('order-approve').hidden=true;id('order-reject').hidden=true;
 orderBusy=true;updateWorldControl();
 try{
  const r=await getJson('/api/orders/confirm',{method:'POST',
   headers:{'Content-Type':'application/json','X-JP-Chat':'1'},body:JSON.stringify({token})});
  orderState(r);
  await initialize(selected);
 }catch(e){orderState({error:e.message});}
 finally{orderBusy=false;updateWorldControl();}
});
id('order-reject').addEventListener('click',async()=>{
 if(!selectedOrder)return;
 const token=selectedOrder;selectedOrder=null;id('order-approve').hidden=true;id('order-reject').hidden=true;
 orderBusy=true;updateWorldControl();
 try{orderState(await getJson('/api/orders/reject',{method:'POST',
   headers:{'Content-Type':'application/json','X-JP-Chat':'1'},body:JSON.stringify({token})}));}
 catch(e){orderState({error:e.message});}
 finally{orderBusy=false;updateWorldControl();}
});
async function initialize(preferredSpeaker='advisor'){
 try{
  let [d,o]=await Promise.all([getJson('/api/contacts'),getJson('/api/overview')]);
  contacts=d;gemini=!!d.gemini_enabled;
  await refreshWorlds();
  await refreshBackups();
  id('world-status').textContent='ゲーム内 '+o.date+' / '+(gemini?'Gemini会話利用可':'会話機能は未接続');
  id('game-date').textContent=o.date;
  id('cash').textContent=(o.cash_cents/100).toLocaleString('en-US');
  id('staff-count').textContent=o.staff_count;
  id('park-opening-status').textContent=o.opening_authorized?
    'B-01：経営上の開園許可あり／来園者未受入':'開園未承認';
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
  const previous=d.people.find(p=>p.speaker_id===preferredSpeaker);
  if(previous)await openSpeaker(previous.speaker_id,previous.name,previous.display_role);
  else await openSpeaker('advisor',d.desk.name,'仮想の経営補佐窓口／実在する職員ではありません');
 }catch(e){id('world-status').textContent='管制データ取得失敗';id('messages').replaceChildren(el('p',e.message,'warn'));}
}
id('chat-form').addEventListener('submit',async event=>{
 event.preventDefault();if(busy||!gemini)return;
 let message=id('chat-message').value.trim();if(!message)return;
 let speaker=selected,revision=worldRevision;setBusy(true);
 id('chat-message').value='';appendBubble('player',message);
 try{
  const answer=await getJson('/api/chat',{method:'POST',headers:{'Content-Type':'application/json','X-JP-Chat':'1'},
     body:JSON.stringify({speaker_id:speaker,message})});
  if(selected===speaker&&revision===worldRevision)appendBubble('speaker',answer.reply);
 }catch(e){if(selected===speaker&&revision===worldRevision){appendBubble('speaker','通信失敗: '+e.message);id('chat-message').value=message;}}
 finally{setBusy(false);}
});
initialize();
</script></body></html>"""
