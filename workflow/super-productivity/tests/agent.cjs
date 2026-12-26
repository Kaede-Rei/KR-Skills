/* Offline test of the same plugin code packaged for the desktop. No SP profile or network. */
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const source = ['calendar','history','agent'].map(name =>
  fs.readFileSync(path.join(__dirname,'../plugin/src',name+'.js'),'utf8')).join('\n');
const {historyStore,agentOperations,makeRows,render} =
  new Function('crypto',source+'\nreturn {historyStore,agentOperations,makeRows,render}')(require('node:crypto').webcrypto);
const saved=new Map();
const state={tasks:{},projects:{INBOX_PROJECT:{id:'INBOX_PROJECT',title:'Inbox'}},notes:{},taskRepeatCfgs:{}};
const api={
  loadSyncedData:async k=>saved.get(k)??null,
  persistDataSynced:async(v,k)=>saved.set(k,v),
  listSyncedDataKeys:async()=>[...saved.keys()],
  getAppState:async()=>structuredClone(state),
  getArchivedTasks:async()=>[],
  addProject:async p=>{
    state.projects.p={id:'p',...p,taskIds:[],backlogTaskIds:[],noteIds:[]};
    return 'p';
  },
  updateProject:async(id,p)=>Object.assign(state.projects[id],p),
  deleteProject:async id=>{delete state.projects[id];}
};
const store=historyStore(api);
const perform=agentOperations(api,store,()=>store.invalidate());
const call=(action,params={})=>perform({action,...params});
const error=(op,code)=>assert.rejects(op,e=>e.agentCode===code);
// Match SP's desktop call shape using only a throwaway home, not a live SP profile.
async function transport(){
 const os=require('node:os'),vm=require('node:vm');
 const home=fs.mkdtempSync(path.join(os.tmpdir(),'kr-calendar-'));
 const root=path.join(home,'SP-Agent');
 const text=fs.readFileSync(path.join(__dirname,'../plugin/src/desktop.cjs'),'utf8')+'\nreturn await desktopIO(args);';
 const write=(n,b)=>fs.writeFileSync(path.join(root,n),JSON.stringify(b));
 const localRequire=name=>({fs,path,os:{...os,homedir:()=>home}})[name];
 const run=(...args)=>vm.runInNewContext('(async function(){\n'+text+'\n})()', {args,require:localRequire,JSON});
 let tick,disabled=false;
 const factory=new Function('crypto','get','setInterval','clearInterval','desktopSource',
   source+'\nreturn createDesktopAgent')(require('node:crypto').webcrypto,
   async key=>key==='agentDisabled'&&disabled,fn=>{tick=fn;return 1;},()=>{tick=null;},text);
 const plugin={...api,executeNodeScript:async ({script,args})=>{
   assert.equal(script,text);
   return {success:true,result:JSON.parse(JSON.stringify(await run(...args)))};
 }};
 const host=factory(plugin,store,()=>store.invalidate(),()=>{});
 try{
   await host.connect();
   assert.equal(host.status(),'SETUP');
   fs.mkdirSync(root,{mode:0o700});
   write('kr-sp-agent-v1.json',{protocol:'kr-sp-agent-v1'});
   assert.equal((await run('probe','../secret')).error,'NONCE');
   const emit=(id,ms)=>write('req-'+id+'.json',
     {protocol:1,nonce:id,action:'ping',expires:Date.now()+ms});
   emit('a'.repeat(32),-1);
   emit('b'.repeat(32),8000);
   await host.connect();
   assert.equal(host.status(),'READY');
   const reply=path.join(root,'res-'+'b'.repeat(32)+'.json');
   for(let i=0;i<100&&!fs.existsSync(reply);i++)await new Promise(resolve=>setTimeout(resolve,15));
   assert.ok(fs.existsSync(path.join(root,'req-'+'a'.repeat(32)+'.json')));
   assert.ok(!fs.existsSync(path.join(root,'req-'+'b'.repeat(32)+'.json')));
   const response=JSON.parse(fs.readFileSync(reply,'utf8'));
   assert.ok(response.ok&&response.data.protocol===1&&response.nonce==='b'.repeat(32));
   disabled=true;
   await host.connect();
   assert.equal(host.status(),'OFF');
   assert.equal(tick,null);
 }finally{
   host.dispose();
   if(fs.existsSync(root)){
     for(const n of fs.readdirSync(root))fs.unlinkSync(path.join(root,n));
     fs.rmdirSync(root);
   }
   fs.rmdirSync(home);
 }
}
(async()=>{
 await transport();
 const start=Date.parse('2026-01-10T23:15+08:00'),end=start+3600000;
 const a={title:'测试 🐉',start,end};
 await store.put({...a,id:'timer',kind:'timer'});
 await error(call('history.get',{id:'timer'}),'NOT_FOUND');
 const entry=(await call('history.create',a)).entry;
 assert.equal((await call('history.list',{query:'测试'})).total,1);
 await error(call('history.create',a),'DUPLICATE');
 await error(call('history.create',{...a,end:start}),'INVALID_RANGE');
 const {id,revision}=entry;
 const changed=(await call('history.update',{id,revision,expectTitle:a.title,title:'研讨',start:start+1000})).entry;
 assert.equal(changed.end,end);
 assert.equal((await call('history.list',{from:end})).total,0);
 const feed=async()=>render(makeRows([],[],[],await historyStore(api).entries()));
 assert.ok((await feed()).includes('[补记] 研讨'));
 await error(call('history.delete',{id,revision,expectTitle:'研讨',confirm:true}),'STALE_ENTRY');
 const preview=await call('history.delete',{id,expectTitle:'研讨'});
 assert.ok(preview.preview);
 await call('history.delete',{id,revision:preview.entry.revision,expectTitle:'研讨',confirm:true});
 assert.deepEqual(JSON.parse(saved.get('cal1/log/'+id)),{id,deleted:true});
 assert.ok(!(await feed()).includes('[补记] 研讨'));
 assert.deepEqual((await historyStore(api).entries()).map(x=>x.id),['timer']);
 await error(call('project.delete',{id:'INBOX_PROJECT',expectTitle:'Inbox',confirm:true}),'INBOX');
 const p=(await call('project.create',{title:'测试项目'})).project;
 await error(call('project.create',{title:p.title}),'DUPLICATE');
 await error(call('project.rename',{id:p.id,expectTitle:'旧',title:'新'}),'TITLE_MISMATCH');
 await call('project.rename',{id:p.id,expectTitle:p.title,title:'新'});
 state.tasks.x={id:'x',projectId:p.id};
 const data={id:p.id,expectTitle:'新'};
 const contents=(await call('project.delete',data)).project;
 assert.deepEqual(contents.taskIds,['x']);
 await error(call('project.delete',{...data,confirm:true}),'HAS_CONTENTS');
 state.notes.n={id:'n',projectId:p.id};
 await error(call('project.delete',{...data,confirm:true,withContents:contents.revision}),'HAS_CONTENTS');
 state.tasks={};state.notes={};
 assert.equal((await call('project.delete',{...data,confirm:true})).deletedId,p.id);
 await error(call('project.get',{id:p.id}),'NOT_FOUND');
 await error(call('arbitrary.operation'),'ACTION');
 console.log('PASS manual entry CRUD, timer isolation, stale revisions, ICS, project CRUD and deletion guards');
})().catch(e=>{console.error(e);process.exitCode=1;});
