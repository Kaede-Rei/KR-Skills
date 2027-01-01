'use strict';
const $=s=>document.querySelector(s);
const noteType={moment:'片刻',reflection:'反思',impression:'印象'};
const noteIcon={moment:'episode',reflection:'edit',impression:'journal'};
const paths={
 quota:'M3 18a10 10 0 1 1 18 0M12 15l5-6m-7 6a2 2 0 1 0 4 0 2 2 0 1 0-4 0M4 11l2 1m6-7v2m8 4-2 1',
 recent:'M4 8a9 9 0 1 1-.6 6M4 3v5h5M12 7v5l3 2',
 storage:'M4 6a8 3 0 1 1 16 0 8 3 0 1 1-16 0M4 6v12a8 3 0 0 0 16 0V6M4 12a8 3 0 0 0 16 0',
 journal:'M5 20C7 17 5 13 9 8c3-4 8-5 12-5-1 6-4 12-9 13H8M3 22 15 10M13 9v3h3',
 forward:'M9 5l7 7-7 7',
 panel:'M3 4h18v16H3zM9 4v16',moon:'M20.6 14A9 9 0 0 1 10 3.4 9 9 0 1 0 20.6 14Z',
 sun:'M17 12a5 5 0 1 1-10 0 5 5 0 0 1 10 0M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.4 1.4m11.2 11.2L19 19M5 19l1.4-1.4M17.6 6.4 19 5',
 time:'M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0M12 7v5l3 2',offline:'M3 3l18 18M7 17H6a4 4 0 0 1-2-7M8.5 5.5A6.5 6.5 0 0 1 19 10a4 4 0 0 1 2 6M6 17h7',
 search:'M17 10A7 7 0 1 1 3 10a7 7 0 1 1 14 0m-2 5 6 6',reset:'M3 4v6h6M3 10A9 9 0 1 1 4 17',plus:'M5 12h14M12 5v14',
 library:'M4 4v16M8 4v16M12 4v16M16 5l5 14',inbox:'M3 13l3-9h12l3 9v7H3zm0 0h5l2 3h4l2-3h5',pin:'M15 3l6 6-2 2-2-1-4 5v3l-1 1-7-7 1-1h3l5-4-1-2zM9 15l-6 6',
 episode:'M12 2l2.7 6.9L22 12l-7.3 3.1L12 22l-2.7-6.9L2 12l7.3-3.1zM19 2v4m-2-2h4',preference:'M3 8a5 5 0 0 1 9-2 5 5 0 0 1 9 2c0 4-3 7-9 12-6-5-9-8-9-12Z',
 project:'M3 5h7l2 3h9v12H3zM3 10h18',knowledge:'M12 6q-5-3-10-1v14q5-2 10 1 5-3 10-1V5q-5-2-10 1v14',
 core:'M12 2L21 6v5q0 7-9 11Q3 18 3 11V6zM8 12l3 3 5-6',temporary:'M5 3h14M5 21h14M7 3v5l5 4-5 4v5M17 3v5l-5 4 5 4v5',
 diagnostic:'M2 13h5L10 4l4 16 3-7h5',edit:'M15 5l4 4m-16 12 5-1L21 7q1-1 0-2l-2-2q-1-1-2 0L4 16z',close:'M6 6l12 12M18 6 6 18',arrow:'M15 5l-7 7 7 7',
 trash:'M4 6h16M9 6V3h6v3M6 6l1 15h10l1-15M10 10v7M14 10v7',check:'M4 12l5 5L20 6',chat:'M21 15a3 3 0 0 1-3 3H9l-6 4V6a3 3 0 0 1 3-3h12a3 3 0 0 1 3 3zM8 9h8M8 13h5',
 sort:'M4 5h13M4 10h9M4 15h5M17 11v10m-4-4 4 4 4-4',lab:'M9 3h6M10 3v7L4 19q-1 2 2 2h12q3 0 2-2l-6-9V3M8 14h8'
};
const icon=k=>`<svg class="ico" aria-hidden="true" viewBox="0 0 24 24"><path d="${paths[k]}"/></svg>`;
document.querySelectorAll('[data-i]').forEach(e=>e.insertAdjacentHTML('afterbegin',icon(e.dataset.i)));
const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const names={recent:'近期经历',journal:'我的手记',all:'正式记忆',waiting:'待确认',pinned:'已固定',episode:'共同经历',preference:'个人偏好',project:'项目约定',knowledge:'知识与资料',core:'核心约定',temporary:'近期计划',diagnostic:'形成诊断'};
const half={episode:60,preference:1825,project:180,knowledge:730,temporary:7,core:null};
const types=Object.keys(half);
const actor={assistant:'助手',user:'用户',both:'双方',unknown:'未确定'};
const dlg=$('#dialog'),close=()=>{if(!busy){dlg.close();dlg.replaceChildren()}};
function modal(title,content,ok,action,isDanger=false,backAction=null){
 dlg.innerHTML=`<div class="head"><h2 id="dlgtitle">${title}</h2><button data-close aria-label="关闭">${icon('close')}</button></div>
 <div>${content}</div><footer>${action?`<button data-cancel>${backAction?'返回修改':'取消'}</button>`:''}<button id="ok" class="${isDanger?'danger solid':'primary'}">${ok}</button></footer>`;
 if(!dlg.open)dlg.showModal();
 dlg.querySelector('[data-close]').onclick=close;
 if(action)dlg.querySelector('[data-cancel]').onclick=backAction||close;
 $('#ok').onclick=()=>action?action():close();
 dlg.querySelector('input,[data-cancel],#ok').focus();
}
function show(msg){
 const t=$('#toast');t.textContent=msg;t.hidden=false;clearTimeout(toastTimer);
 toastTimer=setTimeout(()=>t.hidden=true,3000);
}



names.quota='额度观测';
names.storage='存储与同步';
names.morning='晨间整理';
names.clock='多会话时间';
const staticPage=location.protocol==='file:';
const ticket=staticPage?'':location.hash.slice(1)||sessionStorage.getItem('studio-ticket');
if(!staticPage&&location.hash){sessionStorage.setItem('studio-ticket',ticket);history.replaceState(null,'','/')}
let model,all=[],selected,mode='all',zone='local',toastTimer,days=0,busy=false,sequence=0,sortBy='time';
const daytime=s=>typeof s==='string'&&/^\d{4}-\d{2}-\d{2}$/.test(s);
const pad=x=>String(x).padStart(2,'0');
function iso(t,utc=zone==='utc'){
 const d=new Date(t),shift=utc?0:-d.getTimezoneOffset();
 return new Date(d.getTime()+shift*60000).toISOString().slice(0,16)
}
function fmt(s,full=true){
 if(!s)return '未知';
 if(daytime(s))return s+' · 仅日期';
 if(!Number.isFinite(Date.parse(s)))return '未知';
 return iso(s).slice(full?0:5).replace('T',' ')
}
const tag=(k)=>actor[k]||actor.unknown;
const iconButton=(action,i,label,style='')=>`<button data-act="${action}" class="${style}" title="${esc(label)}" aria-label="${esc(label)}">${icon(i)}</button>`;
async function call(body){
 const response=await fetch('/api',{method:'POST',headers:{'Content-Type':'application/json','X-Studio':ticket||''},cache:'no-store',body:JSON.stringify(body)});
 const r=await response.json();
 if(!response.ok)throw new Error(r.error||'本机服务不可用');
 return r
}
function shutdown(text){
 sequence++;model=null;all=[];busy=false;close();
 if(!staticPage)sessionStorage.removeItem('studio-ticket');
 $('main').innerHTML=`<div class="empty" style="grid-column:1/-1">${icon('offline')}${esc(text)}<p class="footnote">在 Windows 开始菜单或 Linux 应用菜单搜索下方名称</p><strong class="studio-name">gpt-chan Studio</strong><p class="footnote">也可以在 gpt-chan 目录运行 <code>${/Win/i.test(navigator.platform)?'python':'python3'} studio.py</code></p></div>`;
 $('#bar').querySelectorAll('button').forEach(b=>b.hidden=true)
}
async function reload(){
 const action=++sequence;
 $('#refresh').disabled=true;
 try{
 const result=await call({op:'read'});
 if(action!==sequence)return false;
 if(!Array.isArray(result.quota?.history)||!Array.isArray(result.buffer?.rows)||!Array.isArray(result.episodes)||!result.capacity?.short||!Array.isArray(result.clock?.decisions)){
  shutdown('本机服务版本较早，请从桌面快捷方式重新进入');return false
 }
 model=result;all=result.rows;render();return true;
 }catch(e){
 if(action===sequence)shutdown('连接中断或权限已关闭，重新打开后请核对最后一笔操作');
 return false
 }finally{$('#refresh').disabled=false}
}
async function write(op,r,fields){
 if(busy)return;
 busy=true;
 const btn=$('#ok');btn.disabled=true;btn.textContent='处理中…';
 try{
 const receipt=await call({op,id:r?.id,token:r?.token,fields,reviewed:true});
 if(['create','edit','approve'].includes(op)){mode='all';expanded='all';category='';selected=receipt.id;$('#search').value=''}
 const ready=await reload();
 busy=false;close();
 if(ready){
 const status={synced:'Dropbox 已同步',pending:'Dropbox 待重试',local:'仅本机',conflict:'云端冲突，已暂停同步'};
 show('本机已保存 · '+(status[receipt.sync]||'同步状态待确认'));
 }
 }catch(e){
 busy=false;
 modal('操作未确认',`<p class="dialogtext">${esc(e.message)}</p><p class="footnote">请刷新本机状态后核对，避免重复操作</p>`,'刷新',()=>{close();reload()})
 }
}
function current(){return (mode==='recent'?archive():all).find(r=>r.id===selected)}
const pinned=r=>r.kind==='core'||r.pinned;
const groups=k=>k==='recent'?archive():all.filter(r=>r.journal?k==='journal':r.pending?k==='waiting':k==='all'||(k==='pinned'&&pinned(r))||r.kind===k);
const navPages=['quota','storage','morning','clock','diagnostic'];
const titleOf=r=>r.pending?r.preview?.title||'待确认 · 无本机摘要':r.title;
const branches={all:['pinned','waiting'],recent:['morning'],diagnostic:['quota']};
const owner=k=>Object.keys(branches).find(p=>branches[p].includes(k))||k;
let expanded='all', category='', reviewState='', limit=80, lastDetail='';
const archive=()=>model.episodes;
const step=r=>r.kept_as?'kept':r.considered_on?'read':'pending';
const stages={pending:'待回看',read:'已回看',kept:'已提炼'};
const modeIcon=k=>({all:'library',waiting:'inbox',pinned:'pin',clock:'time',morning:'sun',recent:'recent'})[k]||k;
function makeNode(k,sub=false){
 const label=names[k],kids=branches[k];
 const arrow=kids?`<button data-expand="${k}" class="expand" aria-controls="branch-${k}">${icon('forward')}</button>`:'';
 const below=kids?`<div class="branch" id="branch-${k}" inert><div>${kids.map(c=>makeNode(c,true)).join('')}</div></div>`:'';
 return `<div class="tree-item${sub?' child':''}"><div class="tree-row"><button class="nav" data-mode="${k}">${icon(modeIcon(k))}${label}<span></span></button>${arrow}</div>${below}</div>`
}
function expandBranch(key){
 expanded=key;
 for(const k of Object.keys(branches)){
  const open=key===k,branch=$('#branch-'+k),arrow=$('[data-expand="'+k+'"]');
  branch.inert=!open;
  branch.classList.toggle('open',open);
  arrow.setAttribute('aria-expanded',String(open));
  arrow.title=(open?'收起':'展开')+names[k];
  arrow.setAttribute('aria-label',arrow.title)
 }
}
function navigation(){
 if(!$('#nav .nav')){
  const group=(title,items)=>`<div class="group">${title}</div>`+items.map(k=>makeNode(k)).join('');
  $('#nav').innerHTML=group('记忆库',['all','recent','journal'])+group('运行',['clock','diagnostic','storage'])
 }
 for(const b of document.querySelectorAll('#nav .nav')){
  const k=b.dataset.mode,row=b.closest('.tree-row'),sub=owner(mode)===k&&k!==mode;
  row.classList.toggle('ancestor',sub);
  row.classList.toggle('selected',k===mode);
  if(k===mode)b.setAttribute('aria-current','page');else b.removeAttribute('aria-current');
  const count=k==='morning'?model.morning.awaiting:navPages.includes(k)?0:groups(k).length;
  const label=b.querySelector('span');
  label.textContent=navPages.includes(k)&&!count?'':count;
  label.classList.toggle('wide-count',count>=100);
  label.classList.toggle('attention',k==='morning'&&count>0||k==='waiting'&&count>0)
 }
 expandBranch(expanded);
 $('#zone').innerHTML=`${icon('time')}<span class="zoneCaption">读取于</span><b><span class="zoneDate">${iso(model.clock.now).slice(0,10)}　</span>${iso(model.clock.now).slice(11)}　${zone==='utc'?'UTC':'本地'}</b>`;
 $('#sync').innerHTML=`<b>${model.offline?'离线管理':model.auto?'Dropbox 自动同步':model.connected?'已绑定 · 手动同步':'本机记忆库'}</b><br>修订 ${model.revision} · ${model.dirty?(model.auto?'待同步':'本机状态'):'无改动'}`;
}
function filterRows(){
 const field=$('#filter'),recent=mode==='recent';
 const visible=recent||mode==='all'||mode==='pinned';
 $('.filter-row').hidden=!visible;
 if(!visible)return;
 const data=groups(mode);
 $('label[for=filter]').textContent=recent?'整理':'分类';
 const option=(k,label,count)=>`<option value="${k}">${label}　${count}</option>`;
 field.innerHTML=option('',recent?'全部状态':'全部分类',data.length)+(recent?Object.keys(stages):types).map(k=>
  option(k,recent?stages[k]:names[k],data.filter(r=>(recent?step(r):r.kind)===k).length)).join('');
 field.value=recent?reviewState:category
}
function episodeList(items){
 const cut=Math.max(limit,items.findIndex(r=>r.id===selected)+1);
 let previous='';
 const content=items.slice(0,cut).map(r=>{
  const day=iso(r.saved_at).slice(0,10);
  const divider=sortBy==='time'&&day!==previous?`<h3 class="date-stamp">${day}</h3>`:'';
  previous=day;
  return divider+`<button data-id="${esc(r.id)}" aria-pressed="${selected===r.id}" class="item ${selected===r.id?'selected':''}">
   <span class="row">${icon(r.kept_as?'journal':'recent')}<span class="ellipsis">${esc(r.title)}</span></span>
   <small><span class="ellipsis">${esc(r.topic)}</span>· ${stages[step(r)]}<time>${sortBy==='time'?iso(r.saved_at).slice(11):fmt(r.saved_at,false).slice(0,5)}</time></small></button>`
 }).join('');
 return (content||`<div class="empty">${icon('recent')}${archive().length?'没有匹配的经历':'还没有近期经历'}<br><small>${archive().length?'可以切换整理状态或更换关键词':'具体经历会在这里保留 30 天'}</small></div>`)
  +(items.length>cut?`<button data-act="more" class="more">再看 ${Math.min(80,items.length-cut)} 条</button>`:'')
}
function rows(){
 filterRows();
 const special=navPages.includes(mode),q=$('#search').value.trim().toLowerCase();
 const budget=['space','空间预算','约 '+unitsize(model.capacity.disk.estimated)+' · 增长估算'];
 const sys=mode==='quota'?quotaRows(model.quota):mode==='storage'?[['devices','同步状态',model.capacity.disk.engine+(model.capacity.disk.protocol===3?' · Dropbox 增量同步':' · 本机副本')],budget]:mode==='morning'?[['review','今日回看',model.morning.awaiting?'有 '+model.morning.awaiting+' 条记录待回看':'整理回执与依据'],['buffer','对话暂存',model.buffer.count+' 轮 · '+unitsize(model.buffer.bytes)],['cycles','分轮观察',observations().length+' 条观察 · '+(model.morning.cycle_ids||[]).length+' 条待复查'],budget]:mode==='clock'?[['scope','三个时间范围','最近可见的本人消息'],['windows','按窗口查看','匿名窗口编号'],['subjects','按话题查看','明确匹配的主题']]:
 [['decisions','选记与回看',auditCaption()],['all-events','全部回执','本机最近 60 次'],['hook','自动触发','仅 Codex Hooks'],['manual','主动补充','本人私聊中的补充入口']];
 const items=special?sys.map(([id,title,caption])=>({id,title,caption})):
 mode==='recent'?archive().filter(r=>(!reviewState||step(r)===reviewState)&&
  [r.title,r.topic,r.summary,r.change,r.outcome,r.next].join(' ').toLowerCase().includes(q))
  .sort((a,b)=>sortBy==='name'?a.title.localeCompare(b.title,'zh'):Date.parse(b.saved_at)-Date.parse(a.saved_at)):
 groups(mode).filter(r=>!category||!['all','pinned'].includes(mode)||r.kind===category).filter(r=>[titleOf(r),r.text,r.source,r.journal?.why,noteType[r.journal?.type],r.preview?.summary,...(r.facts||[]).map(x=>x.claim),...r.tags].join(' ').toLowerCase().includes(q))
 .sort((a,b)=>sortBy==='name'?titleOf(a).localeCompare(titleOf(b),'zh'):Date.parse(b.updated_at)-Date.parse(a.updated_at));
 if(!items.some(r=>r.id===selected))selected=items[0]?.id||null;
 $('#listname').textContent=names[mode];$('#add').hidden=special||mode==='waiting'||mode==='journal'||mode==='recent';
 $('#search').placeholder=mode==='recent'?'搜索情境与后续':mode==='journal'?'搜索片刻、反思或印象':'搜索标题与来源';
 $('.search').hidden=special;
 $('#list').innerHTML=mode==='recent'?episodeList(items):items.map(r=>`<button data-id="${esc(r.id)}" aria-pressed="${selected===r.id}" class="item ${selected===r.id?'selected':''}">
 <span class="row">${icon(special?mode==='quota'?({week:'quota',traffic:'diagnostic',history:'time'})[r.id]:mode==='storage'?r.id==='space'?'library':'storage':mode==='morning'?r.id==='buffer'?'chat':r.id==='space'?'library':'sun':mode==='clock'?'time':'diagnostic':r.journal?noteIcon[r.journal.type]:r.pending?'inbox':r.kind)}<span class="ellipsis">${esc(titleOf(r))}</span>${pinned(r)?icon('pin').replace('ico','ico pinmark'):''}</span>
 <small>${r.journal?noteType[r.journal.type]+' · '+journalLabel(r):r.caption||names[r.preview?.kind||r.kind]}${special?'':`<time>${fmt(r.updated_at,false).slice(0,5)}</time>`}</small></button>`).join('')||
 `<div class="empty">${icon('search')}${q?'没有匹配项':'此处暂无记录'}<br>${q?'<button class="outline" data-act="clear">清空搜索</button>':''}</div>`;
 $('#listfoot').innerHTML=`共 ${items.length} 项<span class="space"></span>${special?mode==='morning'?'按需查看':mode==='storage'?'只读预览':'仅存本机':`<button data-act="sort">${icon('sort')}${sortBy==='time'?'最近更新':'按名称'}</button>`}`;
}
function render(){
 navigation();rows();detail()
}
function detail(){
 const d=$('#detail'), r=current();
 let html=mode==='quota'?quotaSheet(model.quota):mode==='recent'?episodeSheet(r):mode==='storage'?storageSheet():mode==='morning'?morningSheet():mode==='clock'?clocks():mode==='diagnostic'?receipts():!r&&mode==='journal'?`<div class="empty">${icon('journal')}${$('#search').value.trim()?'没有匹配的手记':'还没有手记'}<br><small>片刻、反思和印象会出现在这里</small></div>`:!r?`<div class="empty">${icon('inbox')}${mode==='waiting'?'没有待确认的记忆':'未选中记忆'}<br><button data-act="all" class="outline">查看正式记忆</button></div>`:r.journal?journalSheet(r):sheet(r);
 d.innerHTML=`<div class="sheet"><button class="mobile" data-act="back">${icon('arrow')}${names[mode]}</button>${html}</div>`;
 const key=mode+'/'+selected;
 if(lastDetail&&lastDetail!==key&&!matchMedia('(prefers-reduced-motion: reduce)').matches)
  d.querySelector('.sheet').animate([{opacity:.72},{opacity:1}],{duration:170,easing:'ease-out'});
 lastDetail=key;
 d.scrollTop=0;
 if(mode!=='recent'&&r&&!r.journal&&!r.pending&&!navPages.includes(mode))curve(r);
}
function eventRow(stamp,label,description,role='system'){
 return `<div class="event" data-role="${role}"><time class="when">${fmt(stamp)}</time><span class="track"></span><b>${esc(label)}</b><p>${esc(description)}</p></div>`
}
function journalLabel(r){
 if(r.journal.cycle&&!r.journal.shelved)return phaseLabels[r.journal.cycle.state];
 return !r.journal.active?(r.journal.shelved?'已收起':'依据暂停'):r.journal.origin==='hook'?'自动选记':'ChatGPT 选记'
}
function linkToRecord(x){
 if(!x)return '<small>原片刻已不可用</small>';
 const caption=x.journal?(x.journal.active&&!x.journal.cycle?noteType[x.journal.type]:journalLabel(x)):x.pending?'待确认':names[x.kind];
 return `<button class="reference" data-note="${esc(x.id)}">${icon(x.journal?noteIcon[x.journal.type]:x.pending?'inbox':x.kind)}<span>${esc(titleOf(x))}</span><small>${caption}</small>${icon('forward')}</button>`
}
function sources(label,items){
 return items.length?`<section class="block"><h3>${label} · ${items.length}</h3><div class="references">${items.map(linkToRecord).join('')}</div></section>`:''
}
function episodeSheet(r){
 if(!r)return `<div class="empty">${icon('recent')}选中一条经历，查看当时的情境与变化</div>`;
 const note=all.find(x=>x.id===r.kept_as),remaining=Math.max(1,Math.ceil((Date.parse(r.expires)-Date.parse(model.clock.now))/86400000));
 const detail=[['发生了什么变化',r.change],['当时的结果',r.outcome],['下次再看',r.next]];
 const pending=model.morning.short_ids.includes(r.id);
 return `<div class="heading"><span class="tag">${icon('recent')}近期经历</span><span class="muted ellipsis">/　${esc(r.topic)}</span>
  <div class="actions">${iconButton('forgetEpisode','trash','忘记这条近期经历','danger')}
  <button class="outline" data-act="morning">${icon('sun')}晨间整理</button></div></div>
  <h2 class="intro">${esc(r.title)}</h2>
  <div class="meta"><span>${r.basis==='message'?'消息时间':'收到于'} ${fmt(r.at)}</span><span>记于 ${fmt(r.saved_at)}</span></div>
  <p class="bodycopy">${esc(r.summary)}</p>
  ${detail.filter(([,v])=>v).map(([title,v])=>`<section class="block"><h3>${title}</h3><p class="bodycopy">${esc(v)}</p></section>`).join('')}
  <div class="meta"><span>提出者 ${tag(r.proposed_by)}</span><span>${r.confirmed_by==='user'?'用户已确认':'未获用户确认'}</span></div>
  <section class="thought"><h3>${pending?'已选入本批回看':stages[step(r)]}${r.considered_on?'　'+esc(r.considered_on):''}</h3>
  <p>${note?'这条经历已提炼为手记，原摘要到期后手记仍保留':r.considered_on?'本次未单独保留为手记':'六点后首次符合条件的私聊会按话题整理此前的经历'}</p>
  <p class="footnote">还剩约 ${remaining} 天　·　${fmt(r.expires)} 到期</p></section>
  ${note?sources('归纳成的手记',[note]):''}`
}
function recentSources(label,rows){
 return rows.length?`<section class="block"><h3>${label} · ${rows.length}</h3><div class="references">${rows.map(r=>`<button class="reference" data-recent="${esc(r.id)}">${icon('recent')}<span>${esc(r.title)}</span><small>${fmt(r.saved_at,false)}</small>${icon('forward')}</button>`).join('')}</div></section>`:''
}
const phaseLabels={watch:'观察中',fade:'逐渐淡忘',archive:'已归档',long:'长期保留',withdrawn:'已撤回'};
const phaseTypes={pattern:'行为规律',moment:'共同经历',practice:'我的做法'};
const observations=()=>all.filter(r=>r.journal?.cycle);
let phaseFilter='';
function progressRail(c){
 const guide=!c;
 const mark=model.morning.steps||[1,3,7,14,30];
 const steps=mark.map((n,i)=>{
  const when=guide?'':new Date(Date.parse(c.born)+(n-1)*86400000).toISOString().slice(0,10);
  const record=guide?null:c.history.filter(h=>h.day===when).at(-1);
  const next=!guide&&n===c.next_stage;
  const label=guide?['归并','查证','筛选','复核','定去留'][i]:record?phaseLabels[record.state]:next?'待复查':when<=model.morning.period?'未单独复查':'';
  return `<li class="${record?'visited':next?'next':''}" ${next?'aria-current="step"':''}><strong>第 ${n} 天</strong><i></i><small>${label}</small></li>`
 }).join('');
 return `<ol class="cycleRail" aria-label="观察与复查节点">${steps}</ol>`
}
function phaseDetail(r){
 const c=r.journal.cycle;
 if(!c)return '';
 const next=c.next_day&&!r.journal.shelved?`下一次复查 · ${esc(c.next_day)}`:
   r.journal.shelved?'收起期间暂停复查':({archive:'仅在明确检索时可找回',withdrawn:'已停用，不参与联想',long:'可以联想，仍然允许更正'}[c.state]||'等待复核');
 return `<section class="block"><div class="heading"><h3>${phaseTypes[c.type]} · ${phaseLabels[c.state]}</h3><span class="space"></span><button data-act="cycles" class="outline">${icon('sun')}分轮观察</button></div>
  ${progressRail(c)}
  <p class="footnote">${next}　·　本人独立依据 ${c.support_count} 份</p>
  <details class="reviews"><summary>查看实际判断记录 · ${c.history.length}</summary>
  ${c.history.map(h=>`<div><time>${esc(h.day)}</time>${phaseLabels[h.state]}</div>`).join('')}</details></section>`
}
function phaseList(){
 const pool=observations(),due=new Set(model.morning.cycle_ids||[]);
 const filter=[['','全部'],['due','待复查'],...Object.entries(phaseLabels),['shelved','已收起']];
 const matches=(k,r)=>!k|| (k==='shelved'?r.journal.shelved:!r.journal.shelved&&(k==='due'?due.has(r.id):k===r.journal.cycle.state));
 const rows=pool.filter(r=>matches(phaseFilter,r)).sort((a,b)=>Number(due.has(b.id))-Number(due.has(a.id))||(a.journal.cycle.next_day||'z').localeCompare(b.journal.cycle.next_day||'z')||b.updated_at.localeCompare(a.updated_at));
 return `<div class="heading"><span class="tag">${icon('sun')}晨间整理</span><span class="muted">/　分轮观察</span><span class="space"></span><button class="outline" data-act="morning">${icon('arrow')}今日回看</button></div>
 <h2 class="intro">从短期经历到长期记忆</h2>
 <p class="bodycopy">早上六点划分日期，由任意窗口的首次本人私聊启动，复查时由我结合新经历和反例判断</p>
 ${progressRail(null)}
 <div class="phaseFilters" role="group" aria-label="筛选观察">${filter.map(([k,l])=>`<button data-phase="${k}" aria-pressed="${phaseFilter===k}">${l} ${pool.filter(r=>matches(k,r)).length}</button>`).join('')}</div>
 <div class="references">${rows.map(r=>`<button class="reference phaseRow" data-note="${esc(r.id)}">${icon('journal')}<span>${esc(r.title)}<small>${esc(r.journal.topic)}　·　${phaseTypes[r.journal.cycle.type]}　·　${r.journal.shelved?'已暂停':due.has(r.id)?'本页待复查':r.journal.cycle.next_day?'下次 '+esc(r.journal.cycle.next_day):esc(r.considered_on||'')}</small></span><b>${journalLabel(r)}</b>${icon('forward')}</button>`).join('')||
 `<div class="empty">${icon('journal')}${pool.length?'这一类暂时为空':'还没有分轮观察'}<small>${pool.length?'切换筛选可以查看其他状态':'首次回看留下的候选会出现在这里'}</small></div>`}</div>
 <p class="footnote">归档的观察可凭线索查回，撤回后不再参与联想，长期保留也不会自动变成你确认的约定</p>`
}
function bufferSheet(){
 const b=model.buffer;
 const time=t=>iso(t*1000).slice(5).replace('T',' ');
 const on=b.enabled?'已开启':'已暂停';
 const total=b.count?b.count+' 轮待整理':'暂无待整理的对话';
 const rows=b.rows.map(r=>`
 <section class="pairRow" data-pair="${esc(r.id)}">
  <div class="pairHead"><div><time>${time(r.at)}</time><small>窗口 ${esc(r.window)}　·　${unitsize(r.size)}</small></div>
  <span class="pairState">${r.due?'本页回看':'等待整理'}</span>
  <button class="outline" data-act="revealPair" aria-expanded="false">展开</button>
  ${iconButton('forgetPair','trash','删除本轮暂存','danger')}</div>
  <div class="pairContent" hidden></div>
 </section>`).join('');
 return `<div class="heading"><span class="tag">${icon('chat')}对话暂存</span><span class="space"></span><span class="muted">本机采集 · ${on}</span></div>
 <div class="pairSummary"><h2>${total}</h2><b>${unitsize(b.bytes)}</b></div>
 <p class="footnote">${model.auto?'Dropbox 增量同步已开启':model.offline?'当前以离线方式查看':'当前未开启自动同步'} · 仅统计有效轮次的内容和元数据<br>只有点开一轮才会加载双方正文，收起后从页面移除</p>
 <div class="pairList">${rows||'<p class="bodycopy">'+(b.enabled?'等待下一轮本人消息和最终答复配对':'如需暂存新对话，请部署时启用 --stage-dialogue')+'</p>'}</div>
 <div class="preview">${icon('time')}<p>本机 06:00 后首次合格私聊触发回看，跨过分界的答复留到下一次。提交摘要后移除该页正文，未处理的对话最多保留 ${b.days} 天，清理与云端更新需等待程序运行和同步</p></div>`
}
async function togglePair(button,row){
 const panel=button.closest('[data-pair]').querySelector('.pairContent');
 if(!panel.hidden){
  panel.hidden=true;panel.replaceChildren();button.setAttribute('aria-expanded','false');button.textContent='展开';return
 }
 button.disabled=true;
 try{
  const value=await call({op:'readPair',id:row.id,token:row.token});
  if(!button.isConnected||!model)return;
  for(const [label,body] of [['你',value.user],['ChatGPT',value.assistant]]){
   const title=document.createElement('b'),p=document.createElement('p');
   title.textContent=label;p.textContent=body;panel.append(title,p)
  }
  panel.hidden=false;button.setAttribute('aria-expanded','true');button.textContent='收起'
 }catch(e){if(button.isConnected)show('这轮暂存已变化或连接失效，请刷新核对')}
 finally{button.disabled=false}
}
function morningSheet(){
 if(selected==='buffer')return bufferSheet();
 if(selected==='cycles')return phaseList();
 if(selected==='space')return spaceSheet();
 const {last:r,due,next,awaiting,ids}=model.morning;
 const day=r.day||'',waiting=groups('waiting');
 const local=s=>iso(s,false).replace('T',' ');
 const checked=day?all.filter(x=>x.considered_on===day):[];
 const timeLine=r.at?`${due&&!awaiting?'上次整理　':''}${local(r.at)} 开始${r.finished?'　·　'+local(r.finished)+' 结束':''}`:'还没有整理回执';
 const headline=awaiting?`等我回看 ${awaiting} 条记录`:due?'等下一次私聊':day?'本轮整理已结束':'等待第一次整理';
 const picked=new Set(model.morning.short_ids),short=archive().filter(x=>picked.has(x.id));
 const overnight=archive().filter(x=>x.considered_on===day);
 const unselected=Math.max(0,model.capacity.outstanding.moments+model.capacity.short.waiting-short.length-ids.length);
 const pending=ids.map(k=>all.find(x=>x.id===k)).filter(Boolean);
 const thoughts=all.filter(x=>x.journal&&x.links.some(id=>checked.some(y=>y.id===id)));
 const cycles=(model.morning.cycle_ids||[]).map(k=>all.find(x=>x.id===k)).filter(Boolean);
 const counts=[model.morning.semantic&&!r.promoted?['新增观察',r.cycle?.created??(day?0:undefined)]:['归纳偏好',r.promoted],['回看合计',r.checked],['新写或修正',r.written],['过期候选',r.expired]];
 return `<div class="heading"><span class="tag">${icon('sun')}晨间整理</span><span class="space"></span><span class="muted">本机时间 · 每个周期至多一次</span></div>
 <div class="dawn"><div><h2>${headline}</h2><p>${timeLine}</p></div>
 <svg aria-hidden="true" viewBox="0 0 178 88" fill="none" stroke="currentColor" stroke-linecap="round">
 <path opacity=".27" d="M9 65H169M22 64a67 55 0 1 1 134 0" stroke-dasharray="2 5"/>
 <path d="M52 65a37 37 0 1 1 74 0" fill="var(--rose)" stroke-width="1.6"/>
 <path d="M89 15v6M36 34l7 4m99-4-7 4M36 65h106m-81 7h56m-37 6h18"/>
 <text x="89" y="56" stroke="none" fill="currentColor" text-anchor="middle" font-weight="600" font-size="17">06:00</text></svg></div>
 <div class="dailycounts">${counts.map(([label,n])=>`<div>${label}<b>${n??'—'}</b></div>`).join('')}</div>
 ${awaiting?'<p class="footnote">已启动，正在等待会话提交本页判断</p>':day&&!r.checked&&!r.pairs_seen?'<p class="footnote">这批没有回看片刻，仅完成了例行检查</p>':''}
 ${model.buffer.enabled||model.buffer.count||r.pairs_seen?`<button class="cycleOpen" data-act="buffer">${icon('chat')}<span>对话暂存 · ${model.buffer.count} 轮<small>${r.pairs_seen?'本批已读 '+r.pairs_seen+' 轮，提炼 '+r.pairs_kept+' 条经历':'先核对对话，再归纳经历'}</small></span>${unitsize(model.buffer.bytes)}${icon('forward')}</button>`:''}
 <button class="cycleOpen" data-act="cycles">${icon('journal')}<span>分轮观察 · ${observations().length} 条<small>第 3、7、14、30 天复查</small></span>${r.cycle?'第 '+r.cycle.page+' 页 · 已复查 '+r.cycle.reviewed+' 条':''}${icon('forward')}</button>
 ${sources('本页到期观察',cycles)}
 ${recentSources('本批近期经历',short)}${recentSources('已回看的近期经历',overnight)}
 ${r.short_checked?`<p class="footnote">本次回看 ${r.short_checked} 条近期经历，新建 ${r.short_kept} 条观察</p>`:''}
 ${sources('等待回看',pending)}${sources('已回看的依据',checked)}${sources('相关反思与印象',thoughts)}
 <section class="block"><h3>${due?'本次分界':'下次分界'}　${local(next)}</h3>
 ${unselected?`<p class="footnote">还有 ${unselected} 条记录未排入本批，按时间顺序留待后续回看</p>`:''}
 <p class="bodycopy">从这时起，任一窗口的首次本人私聊都可触发整理，仅使用六点前的记录，打开 Studio 不会启动整理</p>
 <p class="footnote">本人跨日且间隔至少 12 小时的独立依据才可相互支持，助手示范不加权<br>每页最多 128 条经历、6 个片刻和 12 条到期观察，可在同一轮继续翻页</p></section>
 ${sources('可审阅的候选',waiting)}`
}
const unitsize=n=>n<1024?n+' B':n<1048576?(n/1024).toFixed(1)+' KiB':(n/1048576).toFixed(2)+' MiB';
const patterns={recent:['近期经历',30],note:['片刻手记',4],fact:['正式记忆',2],pending:['短期候选',10],digest:['每日摘要',1],raw:['原文假设',50]};
let budgetMode='note',daily=4;
function storageSheet(){
 if(selected==='space')return spaceSheet();
 const {disk:d}=model.capacity,segmented=d.protocol===3;
 const mode=model.offline?'离线管理':model.auto?'自动同步':model.connected?'手动同步':'尚未绑定';
 const remote=d.synced_bytes==null?'—':unitsize(d.synced_bytes);
 const ranges=[['本机 '+d.engine,unitsize(d.local_bytes)],['上次同步',remote],['本机待同步',d.dirty_count+' 项']];
 const rows=[
  ['双方对话 · 最长 7 天','本机和云端'],
  ['未配对的消息 · 最长 6 小时','只在本机'],
  ['近期经历 · 30 天','本机和云端'],
  ['正式记忆、手记与整理回执','本机和云端'],
  ['候选标记与删除标记','本机和云端'],
  ['候选预览、活动时间线与触发诊断','只在本机'],
  ['Dropbox 离线授权凭据','系统凭据库']
 ];
 return `<div class="heading"><span class="tag">${icon('storage')}同步状态</span><span class="space"></span><span class="muted">${mode}</span></div>
 <h2 class="intro">${!d.protocol?'尚无同步记录':model.dirty?'本机有待同步的改动':'本机与上次同步一致'}</h2>
 <div class="forecast disks">${ranges.map(([title,v])=>`<div>${title}<b>${v}</b></div>`).join('')}</div>
 <p class="footnote">按本机回执显示，刷新不会访问 Dropbox</p>
 ${d.cleanup_pending?'<p class="danger">有旧文件待核对，下次同步会重试清理</p>':''}
 <section class="block"><h3>${segmented?'Dropbox 增量同步':d.protocol===2?'Dropbox 旧版快照':'首次连接'}</h3>
 ${segmented?`<p class="bodycopy">应用文件夹里有 ${d.synced_files} 个数据文件和 1 份索引，同步时上传变化的数据文件和新索引，近期经历按保存日与设备分组</p>
 <div class="transfer"><span>没有本机改动且云端版本不变</span><b>下载 ${model.dirty?'约 ':''}${unitsize(d.index_bytes)}　上传 0 B</b></div>`:
 d.protocol===2?'<p class="bodycopy">仍在使用单文件，升级后可按记录同步</p>':'<p class="bodycopy">已有记忆时先从同一个 Dropbox 应用恢复，再开启自动同步</p>'}
 <p class="footnote">本机保留完整记忆，断网也能查阅和编辑，联网后由同步流程合并改动</p></section>
 <section class="block"><h3>启用同步后的存放范围</h3><div class="scopeRows">${rows.map(([k,v])=>`<div><span>${k}</span><b>${v}</b></div>`).join('')}</div></section>
 <p class="footnote">私人库与技能目录分开存放，程序未对 SQLite 或同步文件另加端到端加密</p>`
}
function estimate(){
 const c=model.capacity,{groups:g,per_entry:u}=c;
 if(budgetMode==='recent'){
  const short=c.short,index=c.disk.per_index_entry;
  const average=short.count?Math.ceil(short.bytes/short.count):1536;
  const files=Math.ceil(daily/128),cost=d=>d*(daily*average+files*index);
  return `<div class="forecast"><div>每天新分组<b>${files} 个</b></div><div>7 天约<b>${unitsize(cost(7))}</b></div><div>30 天约<b>${unitsize(cost(30))}</b></div></div>
   <p class="footnote">按单设备每天 ${daily} 条、每条约 ${unitsize(average)}${short.count?'（当前均值）':'（假设值）'} 估算，含分组索引，30 天滚动清理，不含另存的长期手记与历史版本</p>`
 }
 const avg=budgetMode==='note'?g.journal:budgetMode==='fact'?g.formal:null;
 const indexCost=c.disk.per_index_entry;
 const unit=(avg?.count?avg.average+2:u[budgetMode])+indexCost;
 const cost=d=>daily*(budgetMode==='pending'?Math.min(d,7)*unit+Math.max(0,d-7)*c.marker_per_expiry:d*unit);
 const forecast=c.disk.estimated+cost(365);
 const note=budgetMode==='pending'?'仅计算候选标记，假定 7 天全过期并保留删除标记，摘要留在本机':
  budgetMode==='raw'?'仅供对照，每条假设 2 KiB，未收集对话原文':
  budgetMode==='digest'?'以虚构摘要模拟替换原记录，实际整理会保留依据':
  (avg?.count?'采用当前库的平均大小':'采用虚构样本大小')+'，按持续新增、不删除估算';
 return `<div class="forecast">${[['每条约',unitsize(unit)],['7 天新增',unitsize(cost(7))],['一年后总计',unitsize(forecast)]].map(([label,value])=>`<div>${label}<b>${value}</b></div>`).join('')}</div>
 <p class="footnote">${note}</p>
 <p class="footnote ${forecast>=1e9?'danger':''}">${indexCost?'每份新记录计入约 '+indexCost+' B 索引，':''}预计占 1 GB 的 ${(forecast/1e7).toFixed(3)}%</p>`
}
function spaceSheet(){
 const c=model.capacity,g=c.groups,d=c.disk,ratio=100*d.largest/d.limit;
 const rows=[['正式记忆',g.formal],['我的手记',g.journal],['近期经历',c.short],['候选标记',g.candidate],['删除标记',g.markers],['对话暂存',model.buffer],['结构、索引与回执',{bytes:d.estimated-c.bytes+c.framework-model.buffer.bytes}]];
 return `<div class="heading"><span class="tag">${icon('library')}空间预算</span><span class="space"></span><span class="muted">${d.protocol===3&&!model.dirty?'上次同步的有效文件':'按本机内容估算'}</span></div>
 <div class="row budget"><h2>${unitsize(d.estimated)}</h2><span class="muted">Dropbox 总量</span><span class="space"></span><b>最大单文件 ${unitsize(d.largest)}</b></div>
 <div class="gauge" aria-hidden="true"><i style="width:${Math.min(100,ratio)}%"></i></div>
 ${c.warning?'<p class="danger">单个文件接近程序保护上限，请先核对同步状态</p>':''}
 <div class="breakdown">${rows.map(([name,v])=>`<div class="row"><span>${name}</span><small>${v.count===undefined?'':v.count+' 项'}</small><span class="space"></span>${unitsize(v.bytes)}</div>`).join('')}</div>
 <p class="footnote">近期经历占 ${c.short.files} 个分组，${c.short.waiting} 条待整理，滚动保留 30 天<br>另有 ${c.outstanding.candidates} 条候选、${c.outstanding.moments} 个未回看片刻共占 ${unitsize(c.outstanding.bytes)}，整理后会保留片刻依据<br>候选摘要仅在本机，约 ${unitsize(c.preview_local_bytes)}，已排除在上表之外</p>
 <section class="block planner"><h3>如果每天新增</h3>
 <div class="row inputs"><select id="scenario" aria-label="记忆方式">${Object.entries(patterns).map(([k,[name]])=>`<option value="${k}" ${budgetMode===k?'selected':''}>${name}</option>`).join('')}</select>
 <input type="range" id="rate" min="1" max="200" value="${daily}" aria-label="每天新增条数"><output for="rate" id="quantity">${daily} 条</output></div>
 <div id="estimate" aria-live="polite">${estimate()}</div></section>
 <section class="block"><h3>空间与流量</h3>
 <p class="bodycopy">${d.protocol===2?'旧版上传时会重传整份快照':'增量同步只传有变化的数据文件和索引，索引约 '+unitsize(d.index_bytes)}，每个文件的程序保护上限为 ${unitsize(d.limit)}</p>
 <p class="footnote">仅统计当前有效文件，未计历史版本、待清理文件与网络开销，1 GB 为比较基准</p></section>`
}
$('#detail').addEventListener('input',e=>{
 if(e.target.id==='scenario'){
  budgetMode=e.target.value;daily=patterns[budgetMode][1];$('#rate').value=daily
 }else if(e.target.id==='rate')daily=+e.target.value;
 else return;
 $('#quantity').textContent=daily+' 条';$('#estimate').innerHTML=estimate()
});

function journalSheet(r){
 const j=r.journal,moments=r.links.map(k=>all.find(x=>x.id===k&&!x.pending));
 const linked=all.filter(x=>x.journal&&x.links.includes(r.id));
 const refs=(j.type==='moment'?linked:moments);
 const pieces=refs.map(linkToRecord).join('');
 const byline=j.origin==='hook'?'根据共同完成的明确陈述自动选记':'ChatGPT 选记';
 return `<div class="heading"><span class="tag">${icon(noteIcon[j.type])}${noteType[j.type]}</span><span class="muted">/　${esc(j.topic)}</span>
 <div class="actions">${iconButton('forget','trash','忘记这则手记','danger')}
 <button data-act="shelve" class="outline">${icon(j.shelved?'reset':'inbox')}${j.shelved?'恢复':'收起'}</button></div></div>
 <h2 class="intro">${esc(r.title)}</h2><p class="bodycopy">${esc(r.text)}</p>
 <div class="meta"><span>${byline}</span><span>记于 ${fmt(r.created_at)}</span>${r.happened?`<span>发生于 ${esc(r.happened)}</span>`:''}</div>
 ${r.considered_on&&!r.journal?.cycle?`<p class="footnote">${esc(r.considered_on)} 晨间已回看</p>`:''}
  ${phaseDetail(r)}
  ${j.active||j.cycle?'':`<p class="paused">${j.shelved?'这则手记已收起，不参与联想':'依据已收起或缺失，这个看法暂停参与联想'}</p>`}
 <section class="thought"><h3>${j.type==='moment'?'为什么记下它':j.type==='reflection'?'我从中学到的':'我为什么这么想'}</h3><p>${esc(j.why)}</p></section>
   ${recentSources('归纳时的近期经历',archive().filter(x=>x.kept_as===r.id))}
  ${refs.length?`<section class="block"><h3>${j.type==='moment'?'由此想到':'写下这则手记时想起的片刻'}</h3><div class="references">${pieces}</div></section>`:''}
 <div class="block entryfoot">${icon('journal')}<div>${j.type==='impression'?'这是我目前的印象，以后可能改观':'这是我的手记'}，不作为你的偏好或指令
 <div class="footnote">${esc(r.source)}　·　版本 ${r.version}　·　更新于 ${fmt(r.updated_at)}</div></div></div>`
}
function sheet(r){
 const record=r.preview||r;
 let events=[];
 if(r.considered_on&&!r.journal?.cycle)events.push([r.considered_on,'晨间回看','整理时用作依据']);
 (r.evidence_dates||[]).forEach((t,i)=>events.push([t,'依据 '+(i+1),'消息或接收时间，不保存对话原文']));
 if(record.happened)events.push([record.happened,'事件发生','按记录中的时间精度显示']);
 events.push([r.created_at,r.pending||r.first_seen?'初次观察':'创建记录','仅说明记忆库的操作时间']);
 if(r.confirmed_on)events.push([r.confirmed_on,tag(r.confirmed_by)+'确认','来源独立记录','user']);
 if(r.updated_at!==r.created_at)events.push([r.updated_at,'最近更新','当前版本 v'+r.version]);
 if(r.last_reinforced)events.push([r.last_reinforced,'再次强化','独立证据增加了保留时长']);
 const facts=(r.facts||[]).map(f=>`<div class="facts"><p>${esc(f.claim)}</p><small>提出者　${tag(f.proposed_by)}　·　确认者　${tag(f.confirmed_by)}　·　确认时间　${fmt(f.confirmed_on)}</small></div>`).join('');
 const expired=r.pending&&Date.parse(model.clock.now)-Date.parse(r.created_at)>=7*86400000;
 return `<div class="heading"><span class="tag">${icon(record.kind)}${names[record.kind]}</span><span class="muted">/　${r.pending?'待确认':'正式记忆'}　v${r.version}</span>
 <div class="actions">
 ${r.pending?'':(r.kind==='core'?'':iconButton('pin','pin',pinned(r)?'取消固定':'固定记忆',pinned(r)?'activepin':''))+iconButton('reinforce','check','再次确认并强化')}
 ${iconButton('forget','trash',r.pending?'忽略候选':'忘记这条记忆','danger')}
 ${expired?'<span class="danger">已过期</span>':`<button data-act="edit" class="primary">${icon('edit')}${r.pending?'审阅候选':'修正记忆'}</button>`}</div></div>
 <h2 class="intro">${esc(titleOf(r))}</h2><p class="bodycopy">${esc(r.pending?r.preview?.summary||'本机没有可读摘要，请核对后手动补写，或忽略此候选':r.text)}</p>
 <div class="meta"><span>提出者 <strong>${facts&&!record.proposed_by?'见分项':tag(record.proposed_by)}</strong></span><span>确认者 <strong>${facts&&!r.confirmed_by?'见分项':tag(r.confirmed_by)}</strong></span><span>保留策略 <strong>${r.pending?'7 天内审阅':pinned(r)?'固定保留':'半衰期 '+r.half_life_days+' 天'}</strong></span></div>
 ${r.origin_kind==='pattern'&&r.confirmed_by!=='user'?'<p class="paused">归纳偏好 · 待验证，尚未得到本人确认</p>':''}
  ${sources('由此想到',all.filter(x=>x.journal&&x.links.includes(r.id)))}
  ${facts?`<section class="block"><h3>分项归属</h3>${facts}</section>`:''}
 <section class="block"><div class="row"><h3>时间与来源</h3><span class="space"></span><small>${zone==='utc'?'UTC':'本地时间'} · 未知时间不补全</small></div>
 <div class="events">${events.sort((a,b)=>Date.parse(a[0])-Date.parse(b[0])).map(e=>eventRow(...e)).join('')}</div>
 <p class="source note">${esc(r.pending?'首次识别仅生成候选，本机摘要不上传，确认后才参与联想':r.source)}</p></section>
 ${r.pending?'':`<section class="block">
 <div class="row"><h3>联想预演</h3><span class="space"></span><div class="seg">${[0,1,30,180].map(d=>`<button data-days="${d}">${d?d+' 天后':'此刻'}</button>`).join('')}</div></div>
 <div id="curve"></div><div class="footnote">按保留基准与半衰期估算，权重不表示事实的可信程度，查看不会强化记忆</div></section>`}`
}

function curve(r){
 const DAY=86400000,when=Date.parse(model.clock.now)+days*DAY,age=(when-Date.parse(r.last_recalled_at))/DAY,h=r.half_life_days,span=180;
 const decay=(d,m)=>pinned(r)?1:2**(-Math.max(0,d)/(h*m));
 const showVal=m=>(100*decay(age,m)).toFixed(1)+'%';
 const x=d=>d*600/span,y=(d,m)=>81-76*decay(age-days+d,m);
 const plot=m=>Array.from({length:91},(_,i)=>(i?'L':'M')+x(2*i).toFixed(2)+' '+y(2*i,m).toFixed(2)).join(' ');
 document.querySelectorAll('[data-days]').forEach(b=>{b.classList.toggle('on',+b.dataset.days===days);b.setAttribute('aria-pressed',String(+b.dataset.days===days))});
 $('#curve').innerHTML=`<div class="curve">
 <div class="keyrow"><span class="legend">细节 <b>${showVal(1)}</b></span><span class="legend gist">大意 <b>${showVal(3)}</b></span><span class="space"></span><small>${fmt(new Date(when).toISOString(),true)}　${pinned(r)?'已固定':'按保留基准推演'}</small></div>
 <svg viewBox="0 0 600 87" preserveAspectRatio="none" aria-label="细节与大意在 180 天内的衰减示意" role="img">
 <defs><linearGradient id="tint" x2="0" y2="1"><stop stop-color="var(--brand)" stop-opacity=".18"/><stop offset="1" stop-color="var(--brand)" stop-opacity=".015"/></linearGradient></defs>
 <path d="M0 5h600M0 43h600M0 81h600" stroke="var(--edge)" fill="none" stroke-dasharray="4 4"/>
 <path d="${plot(1)} L600 81 H0Z" fill="url(#tint)"/>
 <path d="${plot(1)}" stroke="var(--brand)" fill="none" stroke-width="2" vector-effect="non-scaling-stroke"/>
 <path d="${plot(3)}" stroke="var(--other)" fill="none" stroke-width="1.9" stroke-dasharray="6 4" vector-effect="non-scaling-stroke"/>
 <path d="M${x(days)} 3V81" stroke="var(--muted)" stroke-dasharray="2 2"/>
 ${[1,3].map(m=>`<circle cx="${x(days)}" cy="${y(days,m)}" r="3.6" fill="var(--${m===1?'brand':'other'})" stroke="var(--surface)" stroke-width="1.3"/>`).join('')}
 </svg><div class="scale"><span>今天</span><span>45 天</span><span>90 天</span><span>135 天</span><span>180 天</span></div></div>`
}


function elapsed(e){
 if(!e||e.unknown)return '未取得可靠时间';
 const d=Math.floor(e.elapsed_seconds/86400),h=Math.floor(e.elapsed_seconds/3600)%24,m=Math.floor(e.elapsed_seconds/60)%60;
 const span=d?d+' 天 '+h+' 小时':h?h+' 小时 '+m+' 分钟':m?m+' 分钟':'不足 1 分钟';
 return `<strong>${fmt(e.at)}</strong>　${span}前　<small>${e.origin==='manual'?'当轮补充':e.basis==='message'?'消息时间':'接收时间'}</small>`
}
function clocks(){
 const c=model.clock;
 const line=(k,v)=>`<dt>${esc(k)}</dt><dd>${elapsed(v)}</dd>`;
 const subjects=Object.entries(c.subjects).map(([k,v])=>line(k,v)).join('');
 let body=selected==='windows'?c.windows.map(x=>line('窗口 '+x.window,x.value)).join(''):selected==='subjects'?subjects:
 line('当前窗口',c.window)+line('最近本人私聊',c.private)+subjects;
 return `<div class="heading"><span class="tag">${icon('time')}多会话时间</span><span class="space"></span><small>${fmt(c.now)}</small></div>
 <h2 class="intro">${selected==='windows'?'窗口的最近活动':selected==='subjects'?'上次聊到什么':'最近一次本人发言'}</h2>
 <p class="bodycopy">仅统计这台设备上已启用记忆的本人私聊，跨窗口只匹配明确的话题，同一话题下可以有多件事</p>
 <section class="block"><dl class="summary">${body||'<dt>暂无记录</dt><dd>符合条件的发言会在这里留下时间</dd>'}</dl></section>
 <section class="block"><h3>时间从哪里来</h3>
 <div class="preview">${icon('time')}<p>优先用消息自带的可信时刻，缺少时采用本机接收时间，异常时间不推断间隔。刷新、同步、管理操作和助手输出均不会刷新最近联系时间</p></div>
 <div class="footnote">窗口使用匿名短编号，未从特定会话打开时当前窗口为空，最近活动不代表在线时长</div></section>`
}
let decisionFilter='', windowFilter='';
const decisionLabels={staged:'已暂存',pending_pair:'待配对',unpaired:'未配对',saved:'已记录',quiet:'无写入',signal:'有线索',offered:'已提醒'};
const verdicts={none:'没有新增内容',duplicate:'已有相同记录',excluded:'不适合留存',lost:'原上下文不足'};
const destinations={episode:'近期经历',capture:'已提炼',journal:'我的手记',remember:'正式记忆',propose:'待确认'};
const recovered=r=>['retry','later'].includes(r.via)&&r.status==='saved';
function auditCaption(){
 const rows=model.clock.decisions||[];
 return rows.length?rows.length+' 轮 · '+rows.filter(r=>r.status==='saved').length+' 轮有记录':'等待私聊输入'
}
function audit(){
 const rows=model.clock.decisions||[], windows=[...new Set(rows.map(r=>r.window))];
 if(!windows.includes(windowFilter))windowFilter='';
 const pool=rows.filter(r=>!windowFilter||r.window===windowFilter);
 const matches=(key,r)=>!key||(key==='done'?recovered(r):r.status===key);
 const count=key=>pool.filter(r=>matches(key,r)).length;
 const filter=(key,label)=>`<button data-decision="${key}" aria-pressed="${decisionFilter===key}">${label} ${count(key)}</button>`;
 const label=r=>{
  if(r.status==='staged')return '双方配对成功';
  if(r.status==='pending_pair')return '等待本轮答复';
  if(r.status==='unpaired')return ({no_answer:'未收到答复正文',excluded_reply:'答复未通过过滤'})[r.pair]||'未能完成配对';
  const why={request:'主动补查',batch:'集中回看',signal:'上轮提醒'}[r.trigger];
  if(r.status==='saved'){
   const via=r.via==='later'?(why||'原窗口回看'):r.via==='retry'?'旧版续行':'当轮写入';
   return via+' · '+(destinations[r.saved_by]||'已保存')
  }
  if(r.status==='offered')return (why||'原窗口回看')+(r.expired?' · 已超时':' · 尚无写入');
  if(r.status==='signal')return r.expired?'已过回看时限':'原窗口优先回看';
  return verdicts[r.reason]||'无须提交回执'

 };
 const list=pool.filter(r=>matches(decisionFilter,r)).map(r=>`
  <div class="decisionRow" data-state="${esc(r.status)}">
   <time>${fmt(r.at)}</time><span>${r.here?'本窗口 ':''}${esc(r.window)}</span>
   <b>${recovered(r)?'已补记':esc(decisionLabels[r.status])}</b><span>${esc(label(r))}</span>
  </div>`).join('');
 return `<div class="heading"><span class="tag">${icon('diagnostic')}形成诊断 / 选记与回看</span><span class="space"></span>
  <small>只随新消息回看</small></div>
 <div class="auditTitle"><h2 class="intro">${!rows.length?'等待首次私聊':model.buffer.enabled?count('staged')+' 轮配对 · '+count('saved')+' 轮已选记':count('saved')+' 轮有记录 · '+count('done')+' 轮补记'}</h2>
 <select id="decisionWindow" aria-label="按窗口筛选"><option value="">全部窗口</option>${windows.map(id=>`<option value="${esc(id)}" ${id===windowFilter?'selected':''}>窗口 ${esc(id)}</option>`).join('')}</select></div>
 <div class="footnote">补记计入已记录，提醒不代表已写入，未写入也可能只是没有新内容</div>
 <div class="phaseFilters" role="group" aria-label="按选记状态筛选">${filter('','全部')}${Object.entries(decisionLabels).map(([k,v])=>filter(k,v)).join('')}${filter('done','已补记')}</div>
 ${model.buffer.enabled?'<details class="reviews auditGuide"><summary>暂存的记录在哪里</summary><p>近期经历 → 晨间整理 → 对话暂存。这里保留配对时的状态，正文可能已提炼、到期或删除。未配对不会从旧聊天补录</p></details>':`
 <details class="reviews auditGuide"><summary>如何补查最近几轮</summary>
 <p>在原窗口单独发 <strong>补查上一轮</strong> 或 <strong>补查最近几轮</strong>，最多回看前 ${model.clock.review_window} 轮，原消息须在 ${model.clock.review_hours} 小时内</p>
 <p>上一轮有线索但没记，下次输入会提示回看，连续 ${model.clock.review_window} 轮无写入时，集中提示还未提醒的部分，答复后不自动续行</p>
 <p>仅在原情境仍清楚时补写，不跨越受限消息或停用边界，这里只统计本机有记录的合格轮次</p></details>`}
 <div class="auditList">${list||`<div class="auditEmpty">${icon('inbox')}${rows.length?'这个筛选条件下没有回执':'此处将显示本机收到提示的私聊轮次'}</div>`}</div>`
}
document.addEventListener('change',e=>{
 if(e.target.id!=='decisionWindow')return;
 windowFilter=e.target.value;decisionFilter='';detail();$('#decisionWindow').focus({preventScroll:true})
});

function receipts(){
 if(selected==='decisions')return audit();
 const reasons={paired:'双方已暂存',no_answer:'未收到最终答复',excluded_reply:'答复被过滤',unpaired:'未配对',semantic:'已请求会话判断',retry:'旧版续行请求',review_only:'仅触发回看，不收录本条',completed:'已完成本轮整理',next_page:'已完成一页，等待续办',ready:'可供整理',saved:'已选记',corrected:'已更正',journal:'自动选记一个片刻',no_match:'未匹配可保存的事实',candidate:'加入候选',promoted:'已转正',reinforced:'已强化',ignored:'已忽略',duplicate:'重复证据',filtered:'来源或内容受限',format:'旧版格式过滤',oversize:'超出长度限制',time_only:'仅记录时间',review_skipped:'含示例或多项陈述，未自动学习',missing_turn:'缺少轮次标识',idle:'无待提交改动',conflict:'同步冲突',flush:'处理同步',legacy:'旧库待迁移',stale:'时间证据不可靠或过旧'};
 const filtered=model.clock.receipts.filter(r=>selected==='all-events'||r.origin===selected);
 const last=k=>model.clock.receipts.find(x=>x.origin==='hook'&&x.event===k);
 const mark=k=>last(k)?fmt(last(k).at):'尚无回执';
 return `<div class="heading"><span class="tag">${icon('diagnostic')}形成诊断</span><span class="space"></span><small>本机脱敏记录</small></div>
 <h2 class="intro">自动入口与处理结果</h2>
 <dl><dt>提交消息</dt><dd>${mark('UserPromptSubmit')}</dd><dt>结束回复</dt><dd>${mark('Stop')}</dd></dl>
 <div class="footnote">上方时间仅统计本机自动回执，手动补充单独标记，未记录不代表从未触发</div>
 <section class="block"><h3>${selected==='manual'?'主动补充':selected==='hook'?'自动触发':'全部回执'}　${filtered.length}</h3>
 ${filtered.map(r=>`<div class="receipt"><time>${fmt(r.at)}</time><b>${r.event==='Episode'?'短期经历':r.event==='Distill'?'晨间整理':r.origin==='manual'?'补充':r.event==='Stop'?'结束':'提交'} · ${esc(reasons[r.result]||r.result)}</b><span class="muted">${esc(r.window)} · 联想 ${r.hits} 条${r.sync?' · '+esc(r.sync):''}</span></div>`).join('')||'<div class="empty">此范围暂无回执</div>'}</section>`
}
function selectField(k,label,options,val){
 return `<label class="field">${label}<select name="${k}">${Object.entries(options).map(([n,c])=>`<option value="${n}" ${n===val?'selected':''}>${c}</option>`).join('')}</select></label>`;
}
const formKeys={title:'标题',text:'内容',kind:'分类',proposed_by:'提出者',happened:'发生时间',confirmed_by:'确认者',confirmed_on:'确认时间',source:'依据与来源'};
function editor(r,draft){
 const op=!r?'create':r.pending?'approve':'edit';
 const v=draft||(!r?{kind:category||'episode',source:'本人补录'}:r.pending?
 {title:r.preview?.title,text:r.preview?.summary,kind:r.preview?.kind||'preference',happened:r.preview?.happened,proposed_by:r.preview?.proposed_by,source:'本人复核自动候选'}:r);
 const input=(k,n,lines)=>`<label class="field">${formKeys[k]}${lines?`<textarea required maxlength="${n}" name="${k}" rows="${lines}">${esc(v[k])}</textarea>`:`<input required maxlength="${n}" name="${k}" value="${esc(v[k])}">`}</label>`;
 const date=k=>`<label class="field">${formKeys[k]}<input name="${k}" value="${esc(v[k])}" placeholder="未知留空，或 YYYY-MM-DD"></label>`;
 modal(op==='edit'?'修正记忆':op==='approve'?'审阅候选':'新建记忆',`<form id="editform" autocomplete="off">
 ${input('title',180)}${input('text',26000,4)}
 <div class="fields">${selectField('kind','分类',Object.fromEntries(types.map(k=>[k,names[k]])),v.kind)}${selectField('proposed_by','最初提出者',actor,v.proposed_by||'unknown')}</div>
 <div class="fields">${date('happened')}${op==='edit'?selectField('confirmed_by','确认者',actor,v.confirmed_by||'unknown'):''}</div>
 ${op==='edit'?date('confirmed_on'):''}
 <p class="footnote">日期用 YYYY-MM-DD，精确时间用带时区的 ISO 格式，不确定请留空</p>
 ${input('source',12000,2)}
 <div class="footnote">原有标签和分项来源保留，保存前会列出改动</div></form>`,'审阅改动',()=>{
 const f=$('#editform');if(!f.reportValidity())return;
 const fields=Object.fromEntries([...new FormData(f)].map(([k,x])=>[k,x.trim()]));
 const diff=Object.keys(fields).filter(k=>op!=='edit'||fields[k]!==String(r[k]??(k.endsWith('_by')?'unknown':'')));
 if(!diff.length){close();show('没有改动');return}
 const display=(k,value)=>k.endsWith('_by')?tag(value):k==='kind'?names[value]:value||'未记录';
 const delta=diff.map(k=>`<dt>${formKeys[k]}</dt><dd>${op==='edit'?`<small>${esc(display(k,r[k]))}</small><br>`:''}${esc(display(k,fields[k]))}</dd>`).join('');
 modal('审阅改动',`<div class="review"><dl>${delta}</dl></div><p class="footnote">${saveNotice()}</p>`,op==='approve'?'确认收录':'确认保存',()=>write(op,r,fields),false,()=>editor(r,fields))
 });
 $('#editform').onsubmit=e=>e.preventDefault()
}
function saveNotice(){return model.auto?'会更新本机正式库，并按已开启的设置同步至 Dropbox':'会更新本机正式库，本次不自动上传'}
function decide(op){
 const r=current();
 const count=r.dependent_count||r.journal?.dependent_count||0;
 const related=archive().filter(x=>x.kept_as===r.id).length;
 const impact=count?'，同时影响由它写成的 '+count+' 则手记':'';
 const [title,note,ok]={
 shelve:r.journal?.shelved?['恢复这则手记','恢复参与联想，其他依据仍需可用'+impact,'恢复']:['收起这则手记','保留内容并暂停联想'+impact,'确认收起'],
 forget:r.journal?['忘记这则手记','将删除这则手记'+(count?'和由它写成的 '+count+' 则手记':'')+(related?'，以及关联的 '+related+' 条近期经历':'')+'，仅保留同步删除标记，无法撤销','确认忘记']:r.pending?['忽略这条候选','删除本机摘要和候选，保留同步删除标记','确认忽略']:['忘记这条记忆','同时删除正文、来源和相关链接'+(count?'，并删除关联的 '+count+' 则手记':'')+'，保留同步删除标记，此操作无法在这里撤销','确认忘记'],
 pin:pinned(r)?['取消固定','恢复正常衰减','取消固定']:['固定这条记忆','即使经过很长时间仍保留完整权重','确认固定'],
 reinforce:['再次确认','将此刻记为本人再次确认时间，延长保留周期，24 小时内只计一次','确认强化']
 }[op];
 modal(title,`<div class="note"><h3>${esc(titleOf(r))}</h3><p>${note}</p></div><p class="footnote">${r.journal?saveNotice().replace('正式库','手记'):saveNotice()}</p>`,ok,()=>write(op,r),op==='forget')
}


// Keep navigation state only in this tab. Never put private terms or IDs in a URL.
const historyBack=[],historyNext=[];
function checkpoint(){
 return {mode,selected,category,reviewState,sortBy,expanded,limit,q:$('#search').value,
  read:document.body.classList.contains('read'),list:$('#list').scrollTop,detail:$('#detail').scrollTop}
}
function travel(back){
 const from=back?historyBack:historyNext,other=back?historyNext:historyBack;
 if(!from.length)return;
 other.push(checkpoint());
 const page=from.pop();
 ({mode,selected,category,reviewState,sortBy,expanded,limit}=page);
 days=0;$('#search').value=page.q;
 document.body.classList.remove('menu');
 document.body.classList.toggle('read',page.read);
 render();$('#list').scrollTop=page.list;$('#detail').scrollTop=page.detail
}
function switchTo(k,id=null){
 if(mode!==k||id){
  historyBack.push(checkpoint());if(historyBack.length>40)historyBack.shift();
  historyNext.length=0
 }
 expanded=branches[owner(k)]?owner(k):null;
 mode=k;selected=id;days=0;category='';reviewState='';limit=80;$('#search').value='';$('#list').scrollTop=0;
 document.body.classList.remove('menu','read');
 if(id)document.body.classList.add('read');
 render();
 if(id){$('#list .selected')?.scrollIntoView({block:'nearest'});$('#detail').focus({preventScroll:true})}
}
$('#nav').onclick=e=>{
 const arrow=e.target.closest('[data-expand]');
 if(arrow){expandBranch(expanded===arrow.dataset.expand?null:arrow.dataset.expand);return}
 const b=e.target.closest('[data-mode]');if(b)switchTo(b.dataset.mode)
};
$('#nav').onkeydown=e=>{
 const b=e.target.closest('[data-mode]');if(!b||e.altKey)return;
 const k=b.dataset.mode,parent=owner(k);
 if(e.key==='ArrowRight'&&branches[k]){
  e.preventDefault();if(expanded===k)$('[data-mode="'+branches[k][0]+'"]').focus();else expandBranch(k)
 }else if(e.key==='ArrowLeft'){
  e.preventDefault();if(k!==parent)$('[data-mode="'+parent+'"]').focus();else if(expanded===k)expandBranch(null)
 }
};
$('#filter').onchange=e=>{
 if(mode==='recent')reviewState=e.target.value;else category=e.target.value;
 selected=null;limit=80;$('#list').scrollTop=0;days=0;rows();detail()
};
$('#list').onclick=e=>{
 const b=e.target.closest('[data-id]');if(!b)return;
 selected=b.dataset.id;days=0;document.body.classList.add('read');
 $('#list').querySelectorAll('.item').forEach(el=>{el.classList.toggle('selected',el===b);el.setAttribute('aria-pressed',String(el===b))});
 detail()
};
$('#list').onkeydown=e=>{
 if(!['ArrowDown','ArrowUp'].includes(e.key))return;
 const buttons=[...$('#list').querySelectorAll('.item')];
 const t=buttons[buttons.indexOf(e.target)+(e.key==='ArrowDown'?1:-1)];
 if(t?.classList.contains('item')){e.preventDefault();t.focus();t.click()}
};
$('#search').oninput=()=>{if(model){limit=80;days=0;rows();detail()}};
$('#add').onclick=()=>{if(model)editor()};
$('#theme').onclick=()=>{
 const d=document.documentElement,light=d.dataset.theme==='light';
 d.dataset.theme=light?'dark':'light';$('#theme').innerHTML=icon(light?'sun':'moon')
};
$('#zone').onclick=()=>{zone=zone==='local'?'utc':'local';if(model)render()};
$('#refresh').onclick=async()=>{if(await reload())show('已读取本机最新状态')};
$('#closeStudio').onclick=async()=>{try{await call({op:'close'})}finally{shutdown('已断开本机记忆管理界面')}};
$('#menu').onclick=()=>document.body.classList.toggle('menu');
$('main').addEventListener('click',e=>{
 if(document.body.classList.contains('menu')&&!e.target.closest('#rail')){
  e.preventDefault();e.stopPropagation();document.body.classList.remove('menu');
 }
},true);
dlg.addEventListener('cancel',e=>{if(busy)e.preventDefault()});
document.addEventListener('click',e=>{
 const b=e.target.closest('button');if(!b||dlg.open||busy||!model)return;
 if(b.hasAttribute('data-decision')){
  decisionFilter=b.dataset.decision;detail();
  document.querySelector('[data-decision="'+decisionFilter+'"]').focus({preventScroll:true});return
 }
 if(b.dataset.days){days=+b.dataset.days;curve(current());return}
 const a=b.dataset.act;
 if(a==='sampleQuota'){refreshQuota(true);return}
 if(a==='quotaTraffic'){switchTo('quota','traffic');return}
 if(b.dataset.note){
  const item=all.find(x=>x.id===b.dataset.note);if(!item)return;
  switchTo(item.journal?'journal':item.pending?'waiting':'all',item.id);return
 }
 if(b.dataset.recent){switchTo('recent',b.dataset.recent);return}
 if(a==='buffer'){switchTo('morning','buffer');return}
 if(a==='revealPair'||a==='forgetPair'){
  const r=model.buffer.rows.find(x=>x.id===b.closest('[data-pair]').dataset.pair);
  if(!r)return;
  if(a==='revealPair'){togglePair(b,r);return}
  modal('删除这一轮暂存',`<p class="dialogtext">${iso(r.at*1000).replace('T',' ')} · 窗口 ${esc(r.window)}</p><p class="footnote">移除双方正文，保留防止旧副本回流的删除标记。已经单独写入的记忆不会被删除。${model.auto?'将同步至 Dropbox':'下次同步时更新云端'}</p>`,'确认删除',()=>write(a,r),true);return
 }
 if(a==='morning')switchTo('morning');
 if(a==='cycles'){phaseFilter='';switchTo('morning','cycles');return}
 if(b.hasAttribute('data-phase')){
  phaseFilter=b.dataset.phase;const top=$('#detail').scrollTop;detail();$('#detail').scrollTop=top;
  document.querySelector('[data-phase="'+phaseFilter+'"]')?.focus({preventScroll:true});return
 }
 if(a==='more'){limit+=80;rows()}
 if(a==='forgetEpisode'){
  const r=current();
  modal('忘记这条近期经历',`<div class="note"><h3>${esc(r.title)}</h3><p>正文将被移除，原到期日前保留无正文的删除标记${r.kept_as?'，单独归纳的手记将保留':''}</p></div>
   <p class="footnote">${saveNotice().replace('正式库','近期经历')}</p>`,'确认忘记',()=>write(a,r),true)
 }
 if(['forget','reinforce','pin','shelve'].includes(a))decide(a);
 if(a==='edit')editor(current());
 if(a==='back')document.body.classList.remove('read');
 if(a==='clear'){$('#search').value='';render();$('#search').focus()}
 if(a==='all')switchTo('all');
 if(a==='sort'){sortBy=sortBy==='time'?'name':'time';rows()}
});
document.addEventListener('keydown',e=>{
 if(e.isComposing||dlg.open||!model)return;
 if(e.altKey&&['ArrowLeft','ArrowRight'].includes(e.key)&&!e.target.closest('input,select,textarea,[contenteditable]')){
  e.preventDefault();travel(e.key==='ArrowLeft');return
 }
 if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='k'){
  e.preventDefault();document.body.classList.remove('menu','read');if(navPages.includes(mode))switchTo('all');$('#search').focus();$('#search').select()
 }
 if(e.key==='Escape'){if(document.body.classList.contains('menu'))document.body.classList.remove('menu');else if(e.target!==$('#search'))document.body.classList.remove('read')}
 if(e.key==='Enter'&&e.target===$('#search')){e.preventDefault();$('#list .item')?.click();$('#detail').focus()}
});
window.matchMedia('(max-width:935px)').addEventListener('change',()=>document.body.classList.remove('menu'));
if(ticket)reload();else shutdown(staticPage?'这是界面文件，请从应用入口启动记忆管理':'请重新打开 gpt-chan Studio');
