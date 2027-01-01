'use strict';
// Account observations and local prompt sizes have different units. Never
// apportion the shared percentage to a workspace or interpolate a reset.
const qTime=t=>fmt(new Date(t*1000).toISOString());
const qNum=n=>n.toLocaleString('en-US');
const qInput=t=>t.clock+t.extra+t.lookup+t.morning;
const qDelta=p=>p.length<2?'待第二次采样':'+'+(p.at(-1)[1]-p[0][1])+' 个百分点';
let sampling=false, sampleWatch;

function quotaRows(q){
 const last=q.history[0]?.points.at(-1);
 return [
  ['week','本周额度',q.current?'已用 '+last[1]+'% · 剩余 '+(100-last[1])+'%':'等待本周期读数'],
  ['traffic','记忆开销',q.local?q.local.turns+' 轮 · '+q.local.pages+' 次晨间读取':'规则与动态提示'],
  ['history','观测记录',q.history.reduce((n,x)=>n+x.points.length,0)+' 次采样 · 仅存本机']
 ]
}

async function refreshQuota(manual){
 if(sampling||!model)return;
 sampling=true;
 const original=model, before=model.quota.history[0]?.points.at(-1)[0];
 const button=$('[data-act=sampleQuota]');
 if(button){button.disabled=true;button.textContent='采样中…'}
 try{
  const q=await call({op:manual?'sampleQuota':'readQuota'});
  if(!model||original!==model)return;
  model.quota=q;
  if(manual&&q.status==='ok'&&before===q.history[0]?.points.at(-1)[0])show('15 秒内沿用刚才的读数')
 }catch(e){
  if(model===original)show('暂时无法刷新，请检查本机连接')
 }finally{
  sampling=false;
  if(model&&mode==='quota'){
   const detailPane=$('#detail'),scroll=detailPane.scrollTop;
   rows();
   if(selected==='week'){
    detail();detailPane.scrollTop=scroll;
    if(manual)$('[data-act=sampleQuota]')?.focus({preventScroll:true})
   }
  }
 }
}

function qPlot(c){
 const samples=c.points, first=c.reset-604800;
 const x=t=>Math.min(100,Math.max(0,100*(t-first)/604800));
 const ticks=[0,25,50,75,100];
 const path=samples.map(([t,v],i)=>i?'H'+x(t)+'V'+(100-v):'M'+x(t)+' '+(100-v)).join(' ');
 // Use real dates on the time axis. No extrapolation to the beginning or end of the week.
 return `<figure class="qChart" aria-label="周额度已用百分比，详细数值见观测记录">
 <div class="qPlot">
 ${[100,75,50,25,0].map(v=>`<span class="qLine" style="bottom:${v}%"><small>${v}%</small></span>`).join('')}
 <svg aria-hidden="true" viewBox="0 0 100 100" preserveAspectRatio="none"><path d="${path}" fill="none" stroke="currentColor" vector-effect="non-scaling-stroke" stroke-width="2"/></svg>
 ${samples.filter((_,i)=>!i||i===samples.length-1||samples[i-1][1]!==samples[i][1]).map(([t,v])=>`<i title="${qTime(t)} · 已用 ${v}%" style="left:${x(t)}%;bottom:${v}%"></i>`).join('')}
 </div><figcaption>${ticks.map(v=>`<span>${qTime(first+6048*v).slice(5,10).replace('-','/')}</span>`).join('')}</figcaption></figure>`
}

function quotaWeek(q){
 const c=q.current?q.history[0]:null,last=c?.points.at(-1);
 const info={
  waiting:'尚无读数，可立即采样或等待下一次合格私聊',
  no_cli:'未找到 Codex CLI，重新部署时可用 --quota-cli 指定本机程序',
  offline:'离线模式，只显示已保存的读数',
  running:'正在读取账户额度，读数稍后更新',
  no_week:'账户没有可确认的周窗口，短时额度和额外余额均不计入',
  off:'观测已停用，可在部署时加 --observe-quota 启用',
  error:'本机观测记录暂时不可用，记忆库独立运行',
  expired:'上个周期已结束，等待本周首次采样',
  unavailable:'最近一次读取失败，请检查 Codex 登录状态与网络'
 };
 const reason=info[q.status];
 const used=last?.[1];
 const action=q.can_sample?`<button class="primary" data-act="sampleQuota" ${sampling?'disabled':''}>${icon('reset')}${sampling?'采样中…':'立即采样'}</button>`:'';
 return `<div class="heading"><span class="tag">${icon('quota')}本周额度</span><span class="space"></span>${action}</div>
 ${reason?`<div role="status" class="preview">${icon('diagnostic')}<p>${reason}</p></div>`:''}
 ${c?`<div class="qHero"><div><div class="qAccount">${esc(c.plan)}　·　账户共享</div>
 <h2>${100-used}<span>%</span> <small>剩余</small></h2>
 <p>${qTime(c.reset)} 重置</p></div>
 <div class="qDial"><svg aria-hidden="true" viewBox="0 0 112 112"><circle cx="56" cy="56" r="48" stroke="var(--line)"/>
 <circle cx="56" cy="56" r="48" transform="rotate(-90 56 56)" pathLength="100" stroke="currentColor" stroke-linecap="${used?'round':'butt'}" stroke-dasharray="${used} 100"/></svg>
 <span>已用<b>${used}%</b></span></div></div>
 <div class="qTitle"><h3>已用额度</h3><span>${qDelta(c.points)}</span></div>
 ${qPlot(c)}
 <p class="footnote">首个读数 ${qTime(c.points[0][0])}　·　最近 ${qTime(last[0])}　·　共 ${c.points.length} 次</p>`:
 '<h2 class="intro">本周暂无有效读数</h2>'}
 <p class="footnote">ChatGPT 和 Codex 共用账户额度，只计算实际采样间的变化，无法从中单独扣出记忆开销</p>
 <button class="cycleOpen" data-act="quotaTraffic">${icon('diagnostic')}<span>本机记忆开销<small>常驻规则、动态提示与晨间整理</small></span>${q.local?q.local.turns+' 轮':''}${icon('forward')}</button>
 <p class="footnote">${q.enabled?'合格私聊触发，每 '+q.cadence+' 分钟至多一次自动采样，离线时暂停账户读取':'观测关闭时保留已有记录'}，不调用模型，不随 Dropbox 同步</p>`
}

function quotaTraffic(q){
 const t=q.local,r=q.resident;
 const items=t?[['时间线索',t.clock],['联想与提醒',t.extra],['按需查阅',t.lookup],['晨间整理',t.morning]]:[];
 const total=t?qInput(t):0;
 return `<div class="heading"><span class="tag">${icon('diagnostic')}记忆开销</span><span class="space"></span><small>本机估算 · tokens</small></div>
 <h2 class="intro">${q.current?'本周期':'最近七天'}的动态输入</h2>
 ${t?`<p class="footnote">${qTime(t.start)} 至 ${qTime(t.end)}　·　${t.turns} 轮提示　·　${t.pages} 次晨间读取</p>
 <div class="qCount">约 <b>${qNum(total)}</b> tokens</div>
 <div class="qMeters">${items.map(([name,n])=>`<div><span>${name}</span><i><u style="width:${100*n/Math.max(1,total)}%"></u></i><b>${qNum(n)}</b></div>`).join('')}</div>
 <div class="preview">${icon('edit')}<p>另有约 <b>${qNum(t.submitted)}</b> tokens 的提炼与写入内容，和输入分开统计</p></div>`:
 '<p class="footnote">还没有可统计的本机用量</p>'}
 <section class="block"><h3>常驻规则</h3>
 ${r?`<div class="qRules"><div>人设与交流等规则<b>≈ ${qNum(r.profile)}</b></div><div>私人记忆规则<b>≈ ${qNum(r.memory)}</b></div></div>`:'<p class="footnote">未发现已部署的规则段</p>'}
 <p class="footnote">按当前 AGENTS.md 中 gpt-chan 管理段的单份长度估算，缓存命中与上下文复用情况未知，未逐轮累加</p></section>
 <section class="block"><h3>统计范围</h3>
 <p class="footnote">只计开启后本机生成的 Hook 提示、主要查询与提炼回执、提交的摘要等，按中英文和符号粗估长度，不含普通问答、推理或重复读取的历史上下文</p>
 <p class="footnote">本地存储和同步本身不调用模型，记录不含对话正文，数字不代表账单，也不折算成套餐百分比</p></section>`
}

function quotaHistory(q){
 return `<div class="heading"><span class="tag">${icon('time')}观测记录</span><span class="space"></span><small>保留 ${q.retention} 天</small></div>
 <h2 class="intro">每次读数</h2>
 <p class="footnote">按重置时间分段，套餐变化或用量回落时重新起算，未采样的时段留空</p>
 ${q.history.map((c,i)=>`<details class="qHistory" ${i?'':'open'}><summary>${esc(c.plan)} · ${qTime(c.reset)} 重置
 <small>${c.points.length} 次 · ${qDelta(c.points)}</small></summary>
 ${c.traffic?`<p class="footnote">首末读数间，本机收到 ${c.traffic.turns} 轮提示，动态输入约 ${qNum(c.traffic.inputs)} tokens，提交约 ${qNum(c.traffic.submitted)} tokens</p>`:''}
 <div class="qReceipt"><span>${zone==='utc'?'UTC':'本地时间'}</span><span>已用</span><span>剩余</span></div>
 ${c.points.slice().reverse().map(([t,v])=>`<div class="qReceipt"><span>${qTime(t)}</span><b>${v}%</b><span>${100-v}%</span></div>`).join('')}</details>`).join('')||'<p class="preview">暂无采样记录</p>'}`
}

function quotaSheet(q){
 clearTimeout(sampleWatch);
 if(q.status==='running'&&selected==='week'){
  sampleWatch=setTimeout(()=>{if(model&&mode==='quota'&&selected==='week')refreshQuota(false)},2000)
 }
 return selected==='history'?quotaHistory(q):selected==='traffic'?quotaTraffic(q):quotaWeek(q)
}
