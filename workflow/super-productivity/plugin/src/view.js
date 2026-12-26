const api=window.PluginAPI;
await initialLanguage();
const localizeUI=captureUI();
localizeUI();
// SP injects its live design tokens into the iframe, including the theme
// mode. Native date pickers should use SP's choice even if the OS differs.
const root=document.documentElement;
function applyHostMode(){
 const css=getComputedStyle(root);
 const mode=css.getPropertyValue('--is-dark-theme').trim();
 root.style.colorScheme=mode==='1'?'dark':mode==='0'?'light':api.cfg?.theme||'light dark';
 const brand=css.getPropertyValue('--c-primary').trim().toLowerCase();
 root.classList.toggle('paper', ['#c87154','#f0a07c'].includes(brand));
}
applyHostMode();
const themeVars=document.getElementById('injected-theme-vars');
if(themeVars)new MutationObserver(applyHostMode).observe(themeVars,{childList:true,characterData:true,subtree:true});
const bus=new BroadcastChannel(channelName);
const $=id=>document.getElementById(id);
const el=(tag,text,cls)=>{const node=document.createElement(tag);if(text!=null)node.textContent=text;if(cls)node.className=cls;return node;};
const tint=(node,kind)=>{node.style.setProperty('--color','var(--'+kind+')');return node;};
let date=day(Date.now()), rows=[], month, editing=null, refreshId=0, refreshTimer;
const filterButtons=new Map();
const shown=new Set(['plan','done','timer','manual','total']);
function tell(text=''){$('message').textContent=text;$('message').hidden=!text;}
function error(e){tell(trError(e));}
window.addEventListener('unhandledrejection',e=>error(e.reason));
function select(newDate){
  if(validDay(newDate))date=newDate;
  month=date.slice(0,7)+'-01';
  draw();
}
function turn(n){
  const first=new Date(month+'T12:00:00');
  first.setMonth(first.getMonth()+n);
  const last=new Date(first);last.setMonth(last.getMonth()+1,0);
  first.setDate(Math.min(+date.slice(8),last.getDate()));
  select(day(first));
}
$('prev').onclick=()=>turn(-1);
$('next').onclick=()=>turn(1);
$('today').onclick=()=>select(day(Date.now()));
$('jump').onchange=e=>select(e.target.value);
for(const [kinds,title] of [[['plan'],'计划'],[['done'],'完成'],[['timer','manual'],'工作时段'],[['total'],'工时汇总']]){
 const b=el('button',t(title));b.prepend(tint(el('i'),kinds[0]));
 b.setAttribute('aria-pressed','true');
 filterButtons.set(kinds[0],{kinds,b,title});
 b.onclick=async()=>{
   const on=!shown.has(kinds[0]);
   await nativeStore.setFilter(kinds[0],on);
   for(const k of kinds) on?shown.add(k):shown.delete(k);
   b.setAttribute('aria-pressed',String(on));draw();
 };
 $('filters').append(b);
}
function draw(){
 const map=daysOf(rows.filter(e=>shown.has(e.kind)));
 // Per-day totals and known sessions remain separate in the agenda. Don't
 // repeat the same task on the grid once per time statistic.
 function visibleInCell(all){
   const timed=new Set(all.filter(e=>e.logId&&e.taskId).map(e=>e.taskId));
   return all.filter(e=>e.kind!=='total'||!timed.has(e.taskId));
 }
 const first=new Date(month+'T12:00:00'),offset=(first.getDay()+6)%7;
 const today=day(Date.now());
 $('new').hidden=date>today;
 const count=Math.ceil((new Date(first.getFullYear(),first.getMonth()+1,0).getDate()+offset)/7)*7;
 $('month').textContent=english?first.toLocaleDateString('en-US',{month:'long',year:'numeric'}):first.getFullYear()+'年 '+(first.getMonth()+1)+'月';
 const grid=$('grid');
 grid.replaceChildren();
 for(let i=0;i<count;i++){
   const d=shift(month,i-offset), data=visibleInCell(map.get(d)||[]).sort((a,b)=>Number(a.kind==='total')-Number(b.kind==='total'));
   const cell=el('button',null,'cell'+(d===today?' today':'')+(d.slice(0,7)!==date.slice(0,7)?' out':''));
   cell.setAttribute('aria-label',english?d+', '+data.length+(data.length===1?' entry':' entries'):d+'，'+data.length+' 条');
   cell.setAttribute('aria-pressed',String(d===date));
   if(d===today)cell.setAttribute('aria-current','date');
   cell.dataset.date=d;
   cell.append(el('b',Number(d.slice(8))));
   const dots=el('div',null,'dots');
   for(const k of new Set(data.map(e=>e.kind==='manual'?'timer':e.kind)))dots.append(tint(el('i'),k));
   cell.append(dots);
   for(const e of data.slice(0,2))cell.append(tint(el('span',e.title,'line'),e.kind));
   if(data.length>2)cell.append(el('small','+'+(data.length-2)));
   cell.title=data.slice(0,8).map(e=>(english&&e.kind==='manual'?'Logged':t(mark[e.kind]))+' · '+e.title).join('\n');
   cell.onclick=()=>select(d);
   grid.append(cell);
 }
 const selected=map.get(date)||[],dateObj=new Date(date+'T12:00:00');
 $('date').textContent=english?dateObj.toLocaleDateString('en-US',{weekday:'short',month:'short',day:'numeric'}):(dateObj.getMonth()+1)+'月'+dateObj.getDate()+'日  周'+'日一二三四五六'[dateObj.getDay()];
 $('jump').value=date;
 const isWork=e=>!!e.logId;
 const work=selected.filter(isWork);
 const lo=+new Date(date+'T00:00:00'),hi=+new Date(shift(date,1)+'T00:00:00');
 let duration=0,edge=lo;
 for(const e of work.slice().sort((a,b)=>a.start-b.start)){
   const end=Math.min(e.end,hi);
   duration+=Math.max(0,end-Math.max(e.start,edge));
   edge=Math.max(edge,end);
 }
 const brief=[];
 if(duration)brief.push((english?'Logged ':'时段 ')+durationLabel(duration).trim());
 else {
   const total=selected.filter(e=>e.kind==='total').reduce((n,e)=>n+e.ms,0);
   if(total)brief.push((english?'Tracked ':'工时 ')+durationLabel(total).trim());
 }
 if(selected.some(e=>e.kind==='done'))brief.push((english?'Done ':'完成 ')+selected.filter(e=>e.kind==='done').length);
 if(selected.some(e=>e.kind==='plan'))brief.push((english?'Planned ':'计划 ')+selected.filter(e=>e.kind==='plan').length);
 $('overview').textContent=brief.join(' · ');
 $('overview').hidden=!brief.length;
 const list=$('list');list.replaceChildren();
 if(!selected.length){
   const any=daysOf(rows).get(date)?.length;
   list.append(el('div',any?t('该日记录已被上方筛选隐藏'):date>today?t('当天没有已排期的任务'):t('当天暂无记录'),'empty'));
 }
 for(const [label,test] of [[t('工作时段'),isWork],[t('完成记录'),e=>e.kind==='done'],[t('计划'),e=>e.kind==='plan'],[t('SP 每日工时 · 单独汇总'),e=>e.kind==='total']]){
   const group=selected.filter(test);
   if(!group.length)continue;
   if(group.length!==selected.length)list.append(el('h3',t(label)));
   for(const e of group){
     const item=tint(el(e.logId?'button':'div',null,'event'),e.kind);
     const info=el('div'),marker=el('span',(english&&e.kind==='manual'?'Logged':t(mark[e.kind])));marker.prepend(el('i'));
     info.append(marker,el('strong',e.title));
     const meta=[e.project];
     if(e.start)meta.push((e.start<lo?t('前日 '):'')+clock(e.start)+' – '+(e.end>hi?t('跨日 '):'')+clock(e.end),e.assumed?t('暂占 30 分钟'):durationLabel(e.end-e.start));
     if(e.ms)meta.push(durationLabel(e.ms));
     if(e.interrupted)meta.push(t('计时中断，请核对'));
     if(meta.some(Boolean))info.append(el('small',meta.filter(Boolean).join(' · ')));
     item.append(el('time',e.start?clock(e.start):e.at?clock(e.at):e.ms?t('合计'):t('全天')),info);
     if(e.logId){item.append(el('span','›','glyph'));item.onclick=()=>edit(e);}
     list.append(item);
   }
 }
}
async function refresh(){
 const id=++refreshId;
 const [result,filters,settings,migration,problem]=await Promise.all([
   collect(api),nativeStore.options(),nativeStore.preferences(),get('migrated11'),get('upgradeError')
 ]);
 if(id!==refreshId)return;
 rows=result;
 for(const [key,{kinds,b}] of filterButtons){
    const on=filters[key];
    for(const k of kinds)on?shown.add(k):shown.delete(k);
    b.setAttribute('aria-pressed',String(on));
 }
 for(const c of choices)c.checked=settings[c.value];
 const size=rows.filter(e=>e.logId).length;
 const done=rows.filter(e=>e.kind==='done').length;
 $('nativeState').textContent=(english?done+' completed · '+size+' time '+(size===1?'entry':'entries'):'已完成 '+done+' 项 · 时段 '+size+' 段')+
  (migration?.count?(english?' · Migrated '+migration.count:' · 已迁入 '+migration.count+' 段'):'');
 if(problem){$('settings').open=true;tell(t('旧版记录迁入未完成，点「同步」重试')+' · '+trError(problem));}
 await status();
 const current=await get('current');
 $('live').hidden=!current;
 $('live').textContent=current?(english?'Tracking · ':'计时中 · ')+current.title:'';
 draw();
}
const localInput=t=>day(t)+'T'+clock(t);
function edit(e=null){
 editing=e;
 $('editTitle').textContent=e?t('修改时段'):t('补记一段时间');
 $('remove').hidden=!e;
 $('remove').dataset.confirm='';$('remove').textContent=t('删除记录');
 $('title').value=e?.title||'';
 const yesterday=day(Date.now())>date, until=yesterday?+new Date(date+'T19:00:00'):Date.now();
 $('start').value=localInput(e?.start||until-3600000);
 $('end').value=localInput(e?.end||until);
 $('editError').textContent='';
 $('editor').showModal();
 $('title').focus();
}
$('new').onclick=()=>edit();
for(const b of document.querySelectorAll('[data-close]')) b.onclick=()=>b.closest('dialog').close();
async function changed() {
 bus.postMessage('logs');
 $('editor').close();
 tell();
 await refresh();
}
$('edit').onsubmit=async ev=>{
 ev.preventDefault();
 const start=+new Date($('start').value),end=+new Date($('end').value);
 const title=$('title').value.trim();
 if(!title||!instant(start)||!instant(end)||end<=start||end>Date.now()||end-start>31*86400000){
   $('editError').textContent=t('请填入事项和已过去的有效时段，单段最长 31 天');
   return;
 }
 try{
   const item={id:editing?.logId||crypto.randomUUID(),kind:'manual',start,end,title};
   if(editing?.taskId)item.taskId=editing.taskId;
   await nativeStore.put(item,editing);
   date=day(start);month=date.slice(0,7)+'-01';
   await changed();
 }catch(e){$('editError').textContent=trError(e);}
};
$('remove').onclick=async()=>{
 if(!editing)return;
 if(!$('remove').dataset.confirm){$('remove').dataset.confirm='yes';$('remove').textContent=t('确认删除这段？');return;}
 try{
   await nativeStore.remove(editing.logId,editing);
   await changed();
 }catch(e){$('editError').textContent=trError(e);}
};
const choices=Array.from(document.querySelectorAll('#options input'));
const options=()=>Object.fromEntries(choices.map(b=>[b.value,b.checked]));
let platform={android:false,available:false};
const phoneWeb=()=>/Android/i.test(navigator.userAgent)&&!platform.android;
function agentStatus(){
 const enabled=platform.agent===true;
 $('agentRow').hidden=!enabled;
 if(!enabled)return;
 const code=platform.agentState||'CHECKING';
 const ok=code==='READY';
 $('agentBind').hidden=ok||code==='CHECKING';
 $('agentOff').hidden=code==='OFF';
 const labels={READY:'本机目录读写已验证',CHECKING:'正在检查本机目录',OFF:'本机 Agent 已断开',
   SETUP:'请先用 Skill 初始化专用目录',NODE:'检查桌面插件的 Node.js 授权'};
 $('agentState').textContent=t(labels[code]||'目录检查失败')+' · '+code;
}
async function agentToggle(disabled){
 await save('agentDisabled',disabled);
 platform.agentState='CHECKING';
 agentStatus();
 bus.postMessage('agent-bind');
}
$('agentBind').onclick=()=>agentToggle(false);
$('agentOff').onclick=()=>agentToggle(true);
async function status() {
 agentStatus();
 const android=platform.android||phoneWeb();
 $('desktopIntro').hidden=$('desktopGuide').hidden=$('source').hidden=android;
 $('phoneGuide').hidden=!android;
 if(android){
   const [on,state]=await Promise.all([get('phoneEnabled'),get('phoneStatus')]);
   $('phoneDetails').hidden=!platform.available;
   $('choose').disabled=!platform.available;
   $('choose').hidden=!!on||!platform.available;
   $('choose').textContent=t('启用本机更新');
   $('linked').hidden=!on;
   $('now').disabled=!platform.available;
   let info=platform.available?t('启用后，手机收到 SP 同步时自动更新本机文件，无需电脑在线'):
     phoneWeb()?t('请用 Android 版 SP 开启本机更新。网页版可查看记录或手动下载文件'):t('当前 SP 未提供 Android 文件接口，可手动下载或用电脑导出');
   $('phoneIntro').textContent=info;
   let msg=!platform.available?t('本机自动更新不可用'):!on?t('尚未启用手机日历'):!state?t('正在更新本机日历…'):
     state.ok?(english?'Saved '+state.count+(state.count===1?' event':' events'):'本机已写入 '+state.count+' 条')+' · '+day(state.when)+' '+clock(state.when):trError(state.message);
   $('state').textContent=$('syncState').textContent=msg;
   $('syncState').classList.toggle('error',!!on&&state?.ok===false);
   $('settings').classList.toggle('needs-attention',!!on&&state?.ok===false);
   return;
 }
 const file=await get('file'),s=await get('status');
 const writer=await nativeStore.publisher();
 const isHere=writer?.id && writer.id===await device();
 $('source').textContent=writer?.id?t('日历导出设备 · ')+(isHere?t('本机'):t(writer.label)||t('另一台设备')):t('还没有设备负责导出文件');
 $('linked').hidden=!file||!isHere;
 $('choose').textContent=file?t('重新选择目录'):t('选择同步目录');
 let msg=file&&isHere?t('等待写入 ')+file.name:writer?.id&&!isHere?t('由另一台设备更新 ICS'):t('尚未绑定日历文件');
 if(file&&isHere&&s)msg=s.ok?(english?'Saved '+s.count+(s.count===1?' event':' events'):'已写入 '+s.count+' 条')+' · '+day(s.when)+' '+clock(s.when):trError(s.message);
 if(!window.showDirectoryPicker) msg+=t(' · 自动写文件请在电脑 Edge 或 Chrome 设置');
 $('state').textContent=$('syncState').textContent=msg;
 $('choose').disabled=!window.showDirectoryPicker;
 $('settings').classList.toggle('needs-attention',!!file&&isHere&&s?.ok===false);
}
$('file').onclick=async()=>{bus.postMessage('platform');await status();$('sync').showModal();};
async function updatePhone(){
  if(!platform.android||!platform.available)return;
  await save('phoneStatus',null);
  await save('phoneEnabled',true);
  await status();
  bus.postMessage('publish');
}
$('choose').onclick=async()=>{
 if(platform.android)return updatePhone();
 try{
   const dir=await window.showDirectoryPicker({mode:'readwrite',id:'kr-sp-cal'});
   const file=await dir.getFileHandle('SP-日历.ics',{create:true});
   const result=await writeCalendar(file,await collect(api),options());
   await save('file',file);
   await registerWriter();
   await save('status',result);
   await status();
 }catch(e){if(e.name!=='AbortError') $('syncState').textContent=t('无法绑定')+' · '+trError(e);}
};
$('off').onclick=async()=>{
 if(platform.android){
   await save('phoneEnabled',false);
   await status();
   $('syncState').textContent=t('本机更新已停用，已保留原文件');
   return;
 }
 if(await ownsFeed())await nativeStore.setPublisher({id:null});
 await save('file',null);await save('status',null);await status();
 $('syncState').textContent=t('自动更新已停用，保留原文件');
};
$('now').onclick=async()=>{
 if(platform.android)return updatePhone();
 try{
   const file=await get('file');
   if(!await ownsFeed())throw Error(t('其他设备已接管日历导出'));
   if(!file||await file.requestPermission({mode:'readwrite'})!=='granted')throw Error(t('请重新选择目录并授权'));
   $('syncState').textContent=t('正在更新…');
   await save('status',await writeCalendar(file,await collect(api),options()));
   await status();
 }catch(e){$('syncState').textContent=trError(e);}
};
for(const c of choices)c.onchange=async()=>{
 if(!choices.some(b=>b.checked)){c.checked=true;$('syncState').textContent=t('至少选择一种内容');return;}
 await nativeStore.setPreference(c.value,c.checked);
 bus.postMessage('publish');
};
$('manual').onclick=()=>bus.postMessage('ics');
$('backup').onclick=()=>bus.postMessage('backup');
$('restore').onclick=()=>$('json').click();
$('json').onchange=async ev=>{
 const file=ev.target.files[0];ev.target.value='';
 if(!file)return;
 try{
   if(file.size>32000000)throw Error(t('文件过大'));
   const obj=JSON.parse(await file.text());
   if(obj.format!==channelName||!Array.isArray(obj.records)||!obj.records.every(e=>validEntry(e)&&e.end<=Date.now()&&e.end-e.start<=31*86400000))
     throw Error(t('请选择本插件导出的有效 JSON 记录'));
   const added=await nativeStore.importEntries(obj.records);
   bus.postMessage('logs');
   await refresh();
   tell(english?'Restored '+added+' · Skipped '+(obj.records.length-added):'已恢复 '+added+' 条，跳过 '+(obj.records.length-added)+' 条重复记录');
 }catch(e){error(e);}
};
function reload(){
 nativeStore.invalidate();
 if(!refreshTimer)refreshTimer=setTimeout(()=>{refreshTimer=0;refresh().catch(error);},320);
}
$('native').onclick=async()=>{
 $('native').disabled=true;
 $('nativeHint').textContent=t('正在请求 SP 同步…');
 tell();
 try{
   bus.postMessage('retry');
   await nativeStore.sync();
   bus.postMessage('reload');
   await refresh();
   $('nativeHint').textContent=t('已请求同步 · 传输结果请看 SP 同步状态');
 }catch(e){$('nativeHint').textContent=t('同步请求未完成');error(e);}
 finally{$('native').disabled=false;}
};
document.addEventListener('visibilitychange',()=>{if(!document.hidden)reload();});
bus.onmessage=({data})=>{
 if(data?.language){
   if(english===!/^zh($|[-_])/i.test(data.language))return;
   useLanguage(data.language);
   localizeUI();
   for(const {b,title} of filterButtons.values())b.lastChild.textContent=t(title);
   $('nativeHint').textContent='';
   if($('editor').open){
     $('editTitle').textContent=editing?t('修改时段'):t('补记一段时间');
     $('remove').textContent=$('remove').dataset.confirm?t('确认删除这段？'):t('删除记录');
   }
   refresh().catch(error);
 }else if(data?.platform){platform=data;status().catch(error);}
 else if(data?.agentState){platform.agentState=data.agentState;agentStatus();}
 else if(data?.downloadError){tell(trError(data.downloadError));$('syncState').textContent=trError(data.downloadError);}
 else if(data==='native')reload();
 else if(data==='status') status().catch(error);
 else if(!refreshTimer)refreshTimer=setTimeout(()=>{refreshTimer=0;refresh().catch(error);},650);
};
window.addEventListener('pagehide',()=>bus.close());
bus.postMessage('platform');
select(date);
try{
 await refresh();
}catch(e){$('nativeState').textContent=t('SP 读取失败');error(e);}
