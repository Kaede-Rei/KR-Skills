// Same-origin host and plugin view share one isolated store. No app DB access.
const channelName='kr-sp-history-v1';
let connection;
function db() {
  if(!connection) connection=new Promise((resolve,reject)=>{
    const r=indexedDB.open(channelName,1);
    r.onupgradeneeded=()=>{ r.result.createObjectStore('logs',{keyPath:'id'});r.result.createObjectStore('settings'); };
    r.onsuccess=()=>resolve(r.result);
    r.onerror=()=>reject(r.error);
  });
  return connection;
}
async function storeOp(name,mode,fn) {
  const d=await db();
  return new Promise((resolve,reject)=>{
    const tx=d.transaction(name,mode);
    tx.onabort=()=>reject(tx.error||Error('无法保存本地记录'));
    const r=fn(tx.objectStore(name));
    tx.oncomplete=()=>resolve(r?.result);
  });
}
const get=k=>storeOp('settings','readonly',s=>s.get(k));
const save=(k,v)=>storeOp('settings','readwrite',s=>s.put(v,k));
// This DB contains only v1 migration input, device permissions, the active
// timer's crash checkpoint and (rarely) an unsent final timer after an error.
const legacyRows=()=>storeOp('logs','readonly',s=>s.getAll());
const nativeStore=historyStore(PluginAPI);
const entries=()=>nativeStore.entries();
async function collect(api) {
  const args=await Promise.all([api.getTasks(),api.getArchivedTasks(),api.getAllProjects(),entries()]);
  return makeRows(...args);
}
async function device(){
  return storeOp('settings','readwrite',s=>{
    const r=s.get('deviceId');
    r.onsuccess=()=>{if(!r.result)s.put(crypto.randomUUID(),'deviceId');};
    return r;
  }).then(id=>id||get('deviceId'));
}
async function ownsFeed(){
  const writer=await nativeStore.publisher();
  return !!writer?.id && writer.id===await device();
}
async function registerWriter(){
  const ua=navigator.userAgent;
  const label=/Windows/i.test(ua)?'Windows':/Android/i.test(ua)?'Android':/Linux/i.test(ua)?'Linux':'其他设备';
  await nativeStore.setPublisher({id:await device(),label});
}
async function upgrade(){
  if(await get('migrated11'))return;
  const rows=await legacyRows();
  const count=await nativeStore.importEntries(rows,true);
  await nativeStore.seedPrefs(await get('prefs'));
  if(await get('file')&&await nativeStore.publisher()===null)await registerWriter();
  await save('migrated11',{count,at:Date.now()});
}
async function writeCalendar(file,rows,settings) {
  if(!file || !/\.ics$/i.test(file.name)) throw Error('请先选择 .ics 文件');
  if(await file.queryPermission({mode:'readwrite'})!=='granted') throw Error('需要重新授权日历文件');
  const previous=await (await file.getFile()).text();
  const updated=render(rows,settings,previous);
  if(updated!==previous) {
    const stream=await file.createWritable();
    try {await stream.write(updated);await stream.close();}
    catch(e){try {await stream.abort();}catch{} throw e;}
    if(await (await file.getFile()).text()!==updated) throw Error('日历回读不一致，请检查文件同步');
  }
  return {ok:true,when:Date.now(),name:file.name,count:(updated.match(/BEGIN:VEVENT\r\n/g)||[]).length};
}
