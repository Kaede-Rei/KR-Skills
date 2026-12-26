const api=PluginAPI;
const phone=androidTarget(window.Capacitor);
// Host initialization may rediscover a newly installed ZIP once during start-up.
const owner=Symbol.for(channelName+'-instance');
window[owner]?.();
const bus=new BroadcastChannel(channelName);
let stopped=false, pending=0, running=false, again=false, chain=Promise.resolve(), current=null, interval;
const pulse=15000;
const send=type=>{if(!stopped)bus.postMessage(type);};
async function report(error) {
  const message=String(error?.message||error);
  console.warn('[日历与回顾]',message);
  await save('status',{ok:false,message,when:Date.now()}).catch(()=>{});
  send('status');
}
function queue(fn) {chain=chain.then(fn).catch(report);return chain;}
function schedule(ms=1250) {
  if(stopped)return;
  if(pending&&ms<=1500){clearTimeout(pending);pending=0;}
  if(!pending)pending=setTimeout(()=>{pending=0;void publish();},ms);
}
async function phoneJob(){
  if(stopped||!await get('phoneEnabled'))return;
  // A sync can complete after the startup snapshot but before a later task
  // notification. Never reuse the host's pre-sync records in a phone export.
  nativeStore.invalidate();
  const rows=await collect(api);
  const settings=await nativeStore.preferences();
  if(stopped||!await get('phoneEnabled'))return;
  const result=await writePhoneCalendar(phone.fs,rows,settings);
  await save('phoneStatus',result);
  send('status');
}
async function publish() {
  if(running){again=true;return;}
  running=true;
  try {
    do {
      again=false;
      if(stopped)break;
      if(phone.android){
        if(!phone.fs||!await get('phoneEnabled'))break;
        if(navigator.locks)await navigator.locks.request(channelName+'-phone-export',phoneJob);
        else await phoneJob();
        continue;
      }
      if(!(await get('file'))||!(await ownsFeed()))break;
      const job=async ()=>{
        const file=await get('file');
        if(!file || stopped) return;
        const rows=await collect(api);
        if(stopped || !(await get('file')) || !(await ownsFeed()))return;
        const result=await writeCalendar(file,rows,await nativeStore.preferences());
        await save('status',result);
        send('status');
      };
      if(navigator.locks) await navigator.locks.request(channelName+'-export',job);
      else await job();
    } while(!stopped&&again);
  } catch(e){
    if(phone.android){
      await save('phoneStatus',{ok:false,when:Date.now(),message:'本机日历更新失败 · '+String(e?.message||e)}).catch(()=>{});
      send('status');
    }else await report(e);
  } finally{running=false;}
}
function clearRetry(id){return storeOp('settings','readwrite',s=>s.delete('retry/'+id));}
async function recover(){
  await upgrade();
  const keys=await storeOp('settings','readonly',s=>s.getAllKeys());
  for(const key of keys)if(String(key).startsWith('retry/')){
    const row=await get(key);
    if(!row)continue;
    await nativeStore.importEntries([row],true);
    await clearRetry(row.id);
  }
  await save('upgradeError',null);
  send('native');
}
function start(task,when) {
  current={id:crypto.randomUUID(),taskId:task.id,title:task.title,start:when,kind:'timer',last:when};
  return save('current',current);
}
async function finish(record,at,interrupted=false) {
  // Recover only as far as the last heartbeat. Never count the time the app was closed.
  if(record && at-record.start>=1000) {
    const {id,taskId,title,start,kind}=record;
    const row={id,taskId,title,start,kind,end:at,interrupted};
    await save('retry/'+id,row);
    try{await nativeStore.put(row);await clearRetry(id);}
    catch(e){await report(e);}
  }
  await save('current',null);
  current=null;send('logs');schedule();
}
async function switchTo(task,when) {
  const gap=current&&when-current.last>pulse*5;
  if(current?.taskId===task?.id&&!gap)return;
  if(current)await finish(current,gap?current.last:when,!!gap);
  if(task?.id)await start(task,when);
  send('logs');
}
async function beat() {
  if(!current)return;
  const now=Date.now();
  if(now-current.last>pulse*5) {
    const old=current;
    await finish(old,old.last,true);
    await start({id:old.taskId,title:old.title},now);
  } else {
    current.last=now;
    await save('current',current);
  }
}
function change() {if(stopped)return;send('tasks');schedule();}
function dataChanged(){
  if(stopped)return;
  nativeStore.invalidate();
  send('native');
  schedule(current?15000:2400);
}
function leaving() {
  const at=Date.now();
  void queue(async()=>{if(current) await finish(current,Math.min(at,current.last+pulse),true);});
}
function nativeChanged(){
  if(stopped)return;
  nativeStore.invalidate();
  send('native');
  schedule(800);
}
// SP can restore a cloud snapshot during launch/resume without emitting a
// per-key plugin event. Bound the fallback to two checks, not a polling loop.
let catchUpTimers=[];
function phoneCatchUp(){
  if(stopped||!phone.android||!phone.fs)return;
  catchUpTimers.forEach(clearTimeout);
  catchUpTimers=[12000,45000].map(delay=>setTimeout(()=>{
    if(!stopped&&document.visibilityState!=='hidden')nativeChanged();
  },delay));
}
function onResume(){
  if(!stopped&&phone.android&&document.visibilityState!=='hidden'){
    nativeChanged();phoneCatchUp();
  }
}
function describePhone(){
  send({platform:true,android:phone.android,available:!!phone.fs,agent:!!agent,agentState:agent?.status()});
}
const agent=typeof createDesktopAgent==='function' && !phone.android &&
  (api.cfg?.platform==='desktop'||/Electron\//.test(navigator.userAgent))
  ? createDesktopAgent(api,nativeStore,nativeChanged,send) : null;
function run(){
  if(stopped)return;
  queue(async()=>{
    try{await recover();}
    catch(e){await save('upgradeError',String(e.message||e));send('native');}
    const prior=await get('current');
    if(prior)await finish(prior,prior.last,true);
  });
  api.registerHook('currentTaskChange',({current:task})=>{
    if(stopped)return;
    const at=Date.now();return queue(()=>switchTo(task,at));
  });
  for(const event of ['taskCreated','taskComplete','taskUpdate','taskDelete','finishDay','dayChange'])
    api.registerHook(event,change);
  api.registerHook('dataChanged',dataChanged);
  api.registerHook('persistedDataChanged',nativeChanged);
  bus.onmessage=async({data})=>{
    if(stopped)return;
    if(data==='platform'){
      describePhone();send({language:navigation.language()});
      if(phone.android)schedule(300);
      return;
    }
    if(data==='agent-bind'){agent?.connect();return;}
    if(data==='retry'){queue(recover);return;}
    if(['publish','logs','reload'].includes(data)){nativeStore.invalidate();schedule(150);}
    if(data!=='ics'&&data!=='backup')return;
    try{
      if(data==='ics') await api.downloadFile('SP-日历.ics',render(await collect(api),await nativeStore.preferences()));
      else await api.downloadFile('SP-记录-'+day(Date.now())+'.json',JSON.stringify({format:channelName,records:await entries()},null,2));
    } catch(e){send({downloadError:String(e.message||e)});}
  };
  describePhone();
  agent?.connect();
  document.addEventListener('visibilitychange',onResume);
  document.addEventListener('resume',onResume);
  window.addEventListener('online',onResume);
  phoneCatchUp();
  window.addEventListener('pagehide',leaving);
  interval=setInterval(()=>{if(current)queue(beat);},pulse);
  schedule(3000);
}
// SP 20.4 copies the label once when registering a menu item. Re-registering
// would duplicate the menu. Its bottom slot resolves a renamed entry by ID.
function installCalendarNav(api,onPhone,onLanguage){
 const names=new Set(['Calendar','日历','Calendar & History','日历与回顾']);
 const caption=lang=>onPhone?(lang==='zh'?'日历':'Calendar'):(lang==='zh'?'日历与回顾':'Calendar & History');
 const normalize=code=>/^zh($|[-_])/i.test(code)?'zh':'en';
 const read=()=>{
   try{return api.getCurrentLanguage?.()||api.cfg?.lang?.code;}catch{return null;}
 };
 // At startup SP may still be applying the saved language. Read its own
 // translated controls as well, never infer it from task/project titles.
 function chromeLanguage(){
   const labels=['.mobile-bottom-nav > .nav-button:first-child .nav-label','.nav-sidenav nav-item a[href$="/config"] .nav-label'];
   for(const selector of labels){
     const s=document.querySelector(selector)?.textContent.trim();
     if(/^(今天|今日|设置|設定|設置|全局设置|全域設定)$/.test(s))return 'zh';
     if(/^(Today|Settings|Global Settings)$/i.test(s))return 'en';
   }
 }
 let hookLang,frame,closed=false;
 let language=chromeLanguage()||normalize(read()||navigator.language);
 const registered=caption(language);
 api.registerMenuEntry({label:registered,icon:'calendar_month',onClick:()=>api.showIndexHtmlAsView()});
 const style=document.createElement('style');
 style.dataset.krCalendar='compact-nav';
 style.textContent=`
 .nav-sidenav .nav-list > li:has(> nav-list-tree [data-nav-btn="add-tag"]),
 .nav-sidenav .nav-list > li:has(> nav-list-tree [aria-controls="group-tags"]),
 .nav-sidenav .nav-list > li:has(> nav-view-group),
 .nav-sidenav .nav-list > li:has(> nav-item a:is([href$="/planner"],[href$="/schedule"],[href$="/habits"],[href$="/donate"],[href$="/boards"])),
 .nav-sidenav .nav-footer > ul > li:has(> nav-item a[href$="/donate"]),
 .nav-sidenav nav-mat-menu[data-kr-help] { display:none!important; }
 `;
 document.head.append(style);
 function relabel(container,label){
   if(!container)return;
   const walker=document.createTreeWalker(container,NodeFilter.SHOW_TEXT);
   for(let node=walker.nextNode();node;node=walker.nextNode()){
     const prev=node.nodeValue.trim();
     if(names.has(prev)&&prev!==label)node.nodeValue=node.nodeValue.replace(prev,label);
   }
   for(const attr of ['aria-label','title']){
     const prev=container.getAttribute(attr);
     if(names.has(prev)&&prev!==label)container.setAttribute(attr,label);
   }
 }
 function update(){
   frame=0;
   if(closed)return;
   const next=chromeLanguage()||hookLang||normalize(read()||navigator.language);
   if(next!==language){language=next;onLanguage(next);}
   const label=caption(language);
   for(const item of document.querySelectorAll('.nav-sidenav nav-mat-menu')){
     if(item.querySelector('mat-icon')?.textContent.trim()==='help_center')item.setAttribute('data-kr-help','');
   }
   const buttons=document.querySelectorAll('.nav-sidenav .nav-list > li > nav-item button,.mobile-bottom-nav button:has(plugin-icon),.mobile-bottom-nav-slot-menu button:has(plugin-icon)');
   for(const b of buttons){
     if(b.querySelector('mat-icon')?.textContent.trim()==='calendar_month')relabel(b,label);
   }
   if(location.href.includes('/plugins/kr-history-calendar/'))relabel(document.querySelector('page-title'),label);
 }
 function request(){if(!closed&&!frame)frame=requestAnimationFrame(update);}
 const observer=new MutationObserver(changes=>{
   if(changes.some(c=>c.target.parentElement?.closest('.nav-sidenav,.mobile-bottom-nav,page-title,.mobile-bottom-nav-slot-menu')||
     [...c.addedNodes].some(n=>n.nodeType===1&&(n.matches('.nav-sidenav,.mobile-bottom-nav,page-title,.mobile-bottom-nav-slot-menu')||n.querySelector('.nav-sidenav,.mobile-bottom-nav,page-title,.mobile-bottom-nav-slot-menu')))))request();
 });
 observer.observe(document.body,{subtree:true,childList:true,characterData:true});
 api.registerHook('languageChange',payload=>{
   if(closed)return;
   const code=typeof payload==='string'?payload:payload?.newLanguage||payload?.code||payload?.language||read();
   if(code)hookLang=normalize(code);
   request();
 });
 window.addEventListener('hashchange',request);
 document.addEventListener('visibilitychange',request);
 update();
 return {language:()=>language,dispose(){
   closed=true;
   observer.disconnect();cancelAnimationFrame(frame);
   window.removeEventListener('hashchange',request);
   document.removeEventListener('visibilitychange',request);
   style.remove();
   for(const n of document.querySelectorAll('[data-kr-help]'))n.removeAttribute('data-kr-help');
 }};
}
const navigation=installCalendarNav(api,phone.android||api.cfg?.platform==='android',language=>send({language}));
function dispose(){
  if(stopped)return;
  if(window[owner]===dispose)delete window[owner];
  stopped=true;
  navigation.dispose();
  agent?.dispose();
  document.removeEventListener('visibilitychange',onResume);
  document.removeEventListener('resume',onResume);
  window.removeEventListener('online',onResume);
  catchUpTimers.forEach(clearTimeout);
  window.removeEventListener('pagehide',leaving);
  clearInterval(interval);clearTimeout(pending);
  if(current)leaving();bus.close();
}
window[owner]=dispose;
api.onUnload?.(dispose);
if(api.onReady)api.onReady(run);else run();
