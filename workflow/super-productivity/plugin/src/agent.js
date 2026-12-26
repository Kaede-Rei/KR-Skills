// Desktop only. Only static desktopSource is sent to the SP Node API.
// Accept a fixed set of typed operations, never code, arbitrary file paths or API calls.
function agentOperations(api,store,changed){
 const fail=code=>{throw Object.assign(Error(code),{agentCode:code});};
 const text=value=>{
   if(typeof value!=='string'||!value.trim()||value.trim().length>300)fail('INVALID_TITLE');
   return value.trim();
 };
 const identity=id=>{
   if(typeof id!=='string'||!/^[-a-zA-Z0-9_]{1,80}$/.test(id))fail('INVALID_ID');
   return id;
 };
 const matched=(row,r)=>{
   if(!row)fail('NOT_FOUND');
   if(row.title!==r.expectTitle)fail('TITLE_MISMATCH');
 };
 async function revision(values){
   const data=new TextEncoder().encode(JSON.stringify(values));
   const hash=await crypto.subtle.digest('SHA-256',data);
   return Array.from(new Uint8Array(hash),v=>v.toString(16).padStart(2,'0')).join('').slice(0,24);
 }
 async function summarize(row){
   const {id,title,start,end}=row;
   return {id,title,start,end,revision:await revision([id,title,start,end,row.taskId])};
 }
 async function history(r){
   store.invalidate();
   const rows=(await store.entries()).filter(e=>e.kind==='manual');
   if(r.action==='history.list'){
     const query=(r.query||'').toLowerCase();
     const offset=r.offset??0,limit=r.limit??30;
     if(!Number.isSafeInteger(offset)||offset<0||!Number.isSafeInteger(limit)||limit<1||limit>200)fail('PAGE');
     const found=rows.filter(e=>e.title.toLowerCase().includes(query)&&
       (!r.from||e.end>r.from)&&(!r.to||e.start<r.to)).sort((a,b)=>b.start-a.start||a.id.localeCompare(b.id));
     return {total:found.length,offset,entries:await Promise.all(found.slice(offset,offset+limit).map(summarize))};
   }
   const creating=r.action==='history.create';
   const id=creating?crypto.randomUUID():identity(r.id);
   const old=rows.find(e=>e.id===id);
   if(!creating&&!old)fail('NOT_FOUND');
   if(r.action==='history.get')return summarize(old);
   if(!creating){
     matched(old,r);
     const snapshot=await summarize(old);
     if(r.action==='history.delete'&&r.confirm!==true)return {preview:true,entry:snapshot};
     if(snapshot.revision!==r.revision)fail('STALE_ENTRY');
   }
   const removing=r.action==='history.delete';
   let row;
   if(removing)await store.remove(id,old);
   else{
     row={...old,id,kind:'manual',title:text(r.title??old?.title),
       start:r.start??old?.start,end:r.end??old?.end};
     if(!validEntry(row)||row.end>Date.now()||row.end-row.start>31*86400000)fail('INVALID_RANGE');
     if(rows.some(e=>e.id!==id&&e.title===row.title&&e.start===row.start&&e.end===row.end))fail('DUPLICATE');
     await store.put(row,old);
   }
   changed();
   store.invalidate();
   const found=(await store.entries()).find(e=>e.id===id);
   if(removing){
     if(found)fail('VERIFY_FAILED');
     return {verified:true,deletedId:id};
   }
   if(!found||found.kind!=='manual'||found.title!==row.title||found.start!==row.start||found.end!==row.end)
     fail('VERIFY_FAILED');
   return {verified:true,entry:await summarize(found)};
 }
 async function contents(p,state){
   const belongs=x=>x?.projectId===p.id;
   const unique=items=>Array.from(new Set(items)).sort();
   const taskIds=unique([...p.taskIds,...p.backlogTaskIds,...Object.values(state.tasks).filter(belongs).map(x=>x.id)]);
   const noteIds=unique([...p.noteIds,...Object.values(state.notes).filter(belongs).map(x=>x.id)]);
   const repeatIds=Object.values(state.taskRepeatCfgs).filter(belongs).map(x=>x.id).sort();
   const archivedIds=(await api.getArchivedTasks()).filter(belongs).map(x=>x.id).sort();
   return {id:p.id,title:p.title,isArchived:!!p.isArchived,taskIds,backlogTaskIds:p.backlogTaskIds,
     noteIds,repeatIds,archivedIds,revision:await revision([p.id,p.title,taskIds,noteIds,repeatIds,archivedIds])};
 }
 async function project(r){
   const state=await api.getAppState();
   const projects=Object.values(state.projects).filter(Boolean);
   const create=r.action==='project.create';
   let id=create?null:identity(r.id);
   const p=projects.find(e=>e.id===id);
   if(!create&&!p)fail('NOT_FOUND');
   if(r.action==='project.get')return contents(p,state);
   if(!create){
     if(id==='INBOX_PROJECT')fail('INBOX');
     if(p.isArchived)fail('ARCHIVED');
     matched(p,r);
   }
   if(r.action==='project.delete'){
     const snapshot=await contents(p,state);
     if(r.confirm!==true)return {preview:true,project:snapshot};
     const nonempty=['taskIds','noteIds','repeatIds','archivedIds'].some(k=>snapshot[k].length);
     if(nonempty&&r.withContents!==snapshot.revision)fail('HAS_CONTENTS');
     if(r.withContents&&r.withContents!==snapshot.revision)fail('STALE_PROJECT');
     await api.deleteProject(id);
     if((await api.getAppState()).projects[id])fail('VERIFY_FAILED');
     return {verified:true,deletedId:id};
   }
   const title=text(r.title);
   if(projects.some(e=>e.id!==id&&e.title.trim().toLowerCase()===title.toLowerCase()))fail('DUPLICATE');
   if(create)id=identity(await api.addProject({title}));
   else await api.updateProject(id,{title});
   const result=(await api.getAppState()).projects[id];
   if(!result||result.id!==id||result.title!==title)fail('VERIFY_FAILED');
   return {verified:true,project:{id,title}};
 }
 return async r=>{
   switch(r.action){
    case 'ping':return {protocol:1,version:'1.4.1'};
    case 'history.list':case 'history.get':case 'history.create':case 'history.update':case 'history.delete':
      return history(r);
    case 'project.get':case 'project.create':case 'project.rename':case 'project.delete':
      return project(r);
    default:fail('ACTION');
   }
 };
}

function createDesktopAgent(api,store,changed,notify){
 const perform=agentOperations(api,store,changed);
 let stopped=false,busy=false,timer,epoch=0,state='CHECKING';
 const status=()=>state;
 function change(next){
   if(state!==next){state=next;notify({agentState:state});}
 }
 async function io(...args){
   const result=await api.executeNodeScript({script:desktopSource,args,timeout:5000});
   if(!result?.success)return {error:'NODE'};
   return result.result||{error:'RESPONSE'};
 }
 async function scan(session){
   if(stopped||session!==epoch||busy)return;
   busy=true;
   try{
     const answer=await io('take');
     if(stopped||session!==epoch)return;
     if(answer.error){change(answer.error);return;}
     const req=answer.request;
     if(!req||req.expires<=Date.now())return;
     const nonce=req.nonce;
     let reply;
     try{reply={nonce,ok:true,data:await perform(req)};}
     catch(e){reply={nonce,ok:false,error:e?.agentCode||'PLUGIN_ERROR'};}
     const result=await io('send',nonce,reply);
     if(session===epoch&&!stopped)change(result.sent?'READY':result.error||'RESPONSE');
   }catch{if(session===epoch&&!stopped)change('NODE');}
   finally{busy=false;}
 }
 async function connect(){
   const session=++epoch;
   clearInterval(timer);
   change('CHECKING');
   try{
     if(await get('agentDisabled')){change('OFF');return;}
     if(session!==epoch||stopped)return;
     const answer=await io('probe',crypto.randomUUID().replaceAll('-',''));
     if(session!==epoch||stopped)return;
     if(!answer.ready){change(answer.error||'RESPONSE');return;}
     change('READY');
     const poll=()=>{if(state==='READY')void scan(session);};
     timer=setInterval(poll,1250);
     poll();
   }catch{if(session===epoch&&!stopped)change('NODE');}
 }
 return {connect,status,dispose(){stopped=true;epoch++;clearInterval(timer);}};
}
