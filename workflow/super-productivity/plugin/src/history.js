// SP is the source of truth for all completed intervals. Keyed values are
// independent sync entities, so adding records never rewrites a shared index.
function historyStore(api){
 const prefix='cal1/', item=prefix+'log/', seed=prefix+'v1/', pref=prefix+'show/', filter=prefix+'filter/', writer=prefix+'writer';
 const idPattern=/^[a-zA-Z0-9_-]{1,80}$/;
 const pending=new Set();
 let cached=null;
 function invalidate(){cached=null;}
 function requireAPI(){
   for(const name of ['persistDataSynced','loadSyncedData','listSyncedDataKeys'])
     if(typeof api[name]!=='function')throw Error('此版本缺少 SP 同步接口，请升级到 20.4.0 或更高版本');
 }
 async function read(key){
   requireAPI();
   const value=await api.loadSyncedData(key);
   if(value==null)return null;
   try{return JSON.parse(value);}catch{throw Error('SP 历史格式异常，已暂停日历导出');}
 }
 async function saveNative(key,value){
   requireAPI();
   const encoded=JSON.stringify(value);
   await api.persistDataSynced(encoded,key);
   // A pending write may already be readable but not listed. This check is
   // local to the SP instance and never treated as acknowledgement by a peer.
   pending.add(key);
   invalidate();
   if(await api.loadSyncedData(key)!==encoded)throw Error('SP 回读与刚保存的值不同，请刷新后核对');
 }
 function clean(e){
   if(!validEntry(e)||e.end-e.start>31*86400000||e.title.length>64000)
     throw Error('时段格式异常，请检查记录或备份文件');
   const result={id:e.id,title:e.title,kind:e.kind,start:e.start,end:e.end};
   if(e.taskId)result.taskId=e.taskId;
   if(e.interrupted)result.interrupted=true;
   return result;
 }
 function verify(e,id){
   if(e?.id!==id||!idPattern.test(id))throw Error('SP 历史编号异常，已暂停导出');
   return e.deleted===true?null:clean(e);
 }
 async function snapshot(){
   requireAPI();
   const keys=await api.listSyncedDataKeys(prefix);
   if(!Array.isArray(keys))throw Error('SP 暂时无法列出历史记录');
   const all=new Set(keys);
   for(const k of pending){if(all.has(k))pending.delete(k);else all.add(k);}
   const ids=new Map();
   for(const k of all){
     if(k.startsWith(seed)&&!ids.has(k.slice(seed.length)))ids.set(k.slice(seed.length),k);
     else if(k.startsWith(item))ids.set(k.slice(item.length),k);
   }
   const list=Array.from(ids);
   const out=[];
   for(let i=0;i<list.length;i+=24){
     const part=await Promise.all(list.slice(i,i+24).map(async([id,k])=>{
        const raw=await read(k);
        if(raw===null)throw Error('正在接收 SP 数据，请稍后刷新');
        return verify(raw,id);
     }));
     for(const entry of part)if(entry)out.push(entry);
   }
   return out;
 }
 function entries(){
   if(!cached){
     const result=snapshot();
     cached=result;
     result.catch(()=>{if(cached===result)invalidate();});
   }
   return cached;
 }
 async function one(id){
   const raw=await read(item+id)??await read(seed+id);
   return raw===null?null:verify(raw,id);
 }
 async function checkPrevious(id,before){
   if(!before)return;
   const live=await one(id);
   if(!live||['title','start','end','kind','taskId'].some(k=>(live[k]||null)!==((k==='title'?before.storedTitle||before.title:before[k])||null)))
     throw Error('记录已在其他窗口或设备改变，请关闭后重新打开');
 }
 async function put(e,before){
   const data=clean(e);
   await checkPrevious(e.id,before);
   await saveNative(item+e.id,data);
 }
 async function remove(id,before){
   if(!idPattern.test(id))throw Error('记录编号无效');
   await checkPrevious(id,before);
   // Explicit marker masks the v1 seed even if an old device comes online later.
   await saveNative(item+id,{id,deleted:true});
 }
 async function importEntries(data,legacy=false) {
   const rows=data.map(clean);
   let count=0;
   for(const entry of rows){
     const primary=await read(item+entry.id);
     if(primary!==null){
       // A manually selected backup may explicitly restore a deleted interval.
       if(legacy||primary.deleted!==true)continue;
       await put(entry);
     }else{
       if(await read(seed+entry.id)!==null)continue;
       await saveNative((legacy?seed:item)+entry.id,entry);
     }
     count++;
   }
   return count;
 }
 async function flags(root,initial){
   const state={...initial};
   await Promise.all(Object.keys(initial).map(async key=>{
     const val=await read(root+key);
     if(typeof val==='boolean')state[key]=val;
   }));
   return state;
 }
 async function preferences(){
   const values=await flags(pref,defaults);
   // Concurrent edits can legitimately switch off every category. Never
   // re-enable a category on someone's behalf.
   return values;
 }
 const options=()=>flags(filter,{plan:true,done:true,timer:true,total:true});
 return {entries,put,remove,importEntries,invalidate,preferences,options,
   setPreference:(k,v)=>saveNative(pref+k,!!v),setFilter:(k,v)=>saveNative(filter+k,!!v),
   publisher:()=>read(writer),setPublisher:v=>saveNative(writer,v),
   async seedPrefs(old){
     if(!old)return;
     for(const key of Object.keys(defaults))
       if(typeof old[key]==='boolean' && await read(pref+key)===null)await saveNative(pref+key,old[key]);
   },
   async sync(){
     if(typeof api.triggerSync!=='function')throw Error('请使用 SP 主界面的同步按钮');
     await api.triggerSync();
     invalidate();
   }
 };
}
