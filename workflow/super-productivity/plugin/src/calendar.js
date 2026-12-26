// All-day dates are civil dates. Timed events retain instants, exported as UTC.
const pad = n=>String(n).padStart(2,'0');
function day(t) {
  const d=new Date(t);
  return d.getFullYear()+'-'+pad(d.getMonth()+1)+'-'+pad(d.getDate());
}
function shift(date,n) {
  const d=new Date(date+'T12:00:00');
  d.setDate(d.getDate()+n);
  return day(d);
}
const validDay = s=>typeof s==='string' && /^\d{4}-\d{2}-\d{2}$/.test(s) && day(s+'T12:00:00')===s;
const clock = t=>pad(new Date(t).getHours())+':'+pad(new Date(t).getMinutes());
const instant = t=>Number.isSafeInteger(t) && t>0 && t<253402300799999;
function elapsed(ms) {
  if(ms<60000) return Math.max(1,Math.round(ms/1000))+' 秒';
  const mins=Math.round(ms/60000);
  return (mins>=60?Math.floor(mins/60)+' 小时 ':'')+(mins%60?mins%60+' 分钟':'');
}
function validEntry(e) {
  return e && typeof e.id==='string' && /^[a-zA-Z0-9_-]{1,80}$/.test(e.id) &&
    ['manual','timer'].includes(e.kind) && typeof e.title==='string' && !!e.title.trim() &&
    instant(e.start) && instant(e.end) && e.end>e.start && (!e.taskId||typeof e.taskId==='string');
}
const defaults={plan:true,done:true,work:true};
const mark={plan:'计划',done:'完成',timer:'计时',manual:'补记',total:'用时'};
function makeRows(active,archive,projects,records) {
  if(![active,archive,projects,records].every(Array.isArray)) throw Error('应用数据暂不可用');
  const live=new Set(active.map(t=>t.id));
  const byId=new Map([...archive,...active].map(t=>[t.id,t]));
  const project=new Map(projects.map(t=>[t.id,t.title]));
  const rows=[];
  for (const t of byId.values()) {
    if(!t.id || typeof t.title!=='string') continue;
    const base={taskId:t.id, title:t.title, project:project.get(t.projectId)||'',id:'task-'+encodeURIComponent(t.id)};
    if (t.isDone && instant(t.doneOn)) {
      rows.push({...base,kind:'done',date:day(t.doneOn),at:t.doneOn});
    } else if (!t.isDone && live.has(t.id)) {
      if(instant(t.dueWithTime)) {
        const estimate=Number.isFinite(t.timeEstimate)&&t.timeEstimate>0?t.timeEstimate:0;
        rows.push({...base,kind:'plan',date:day(t.dueWithTime),start:t.dueWithTime,
           end:t.dueWithTime+(estimate||1800000),assumed:!estimate});
      } else if(validDay(t.dueDay)) rows.push({...base,kind:'plan',date:t.dueDay});
    }
    // Only the leaf gets a daily time total. It is never a second work interval.
    if(!t.subTaskIds?.length) for(const [date,ms] of Object.entries(t.timeSpentOnDay||{})) {
      if (validDay(date) && Number.isFinite(ms) && ms>0)
        rows.push({...base,id:'total-'+base.id+'-'+date,date,kind:'total',ms});
    }
  }
  for(const r of records) if (validEntry(r)) {
    const t=byId.get(r.taskId);
    rows.push({...r, id:'log-'+r.id, logId:r.id, storedTitle:r.title, date:day(r.start),
      title:r.kind==='timer'&&t?.title?t.title:r.title,project:project.get(t?.projectId)||''});
  }
  return rows.sort((a,b)=>a.date.localeCompare(b.date)||(a.start||a.at||0)-(b.start||b.at||0)||a.id.localeCompare(b.id));
}
function daysOf(rows) {
  const days=new Map();
  for(const row of rows) {
    let d=row.date, last=row.end?day(row.end-1):row.date;
    do {
      if(!days.has(d)) days.set(d,[]);
      days.get(d).push(row);
      d=shift(d,1);
    } while(d<=last);
  }
  return days;
}
function icalText(s) {
  return String(s).replace(/[\u0000-\u0008\u000b\u000c\u000e-\u001f\u007f]/g,'')
    .replace(/\\/g,'\\\\').replace(/\r\n|\r|\n/g,'\\n').replace(/([,;])/g,'\\$1');
}
function fold(s) {
  const enc=new TextEncoder();
  let out='',n=0;
  for(const c of s) {
    const len=enc.encode(c).byteLength;
    if(n+len>75){out+='\r\n ';n=1;}
    n+=len;out+=c;
  }
  return out;
}
const utc=t=>new Date(t).toISOString().replace(/[-:]/g,'').replace(/\.\d+Z$/,'Z');
const prod='PRODID:-//KR//SP History Calendar 1//ZH';
function render(rows,prefs=defaults,previous='',now=Date.now()) {
  if (previous && (!previous.startsWith('BEGIN:VCALENDAR\r\n'+prod+'\r\n') || !previous.endsWith('END:VCALENDAR\r\n')))
    throw Error('目标文件含其他内容，请新建空白 ICS 文件');
  const old=new Map();
  for(const m of previous.matchAll(/BEGIN:VEVENT\r\nUID:([^\r]+(?:\r\n [^\r]+)*)\r\nDTSTAMP:(\d{8}T\d{6}Z)\r\nSEQUENCE:(\d+)\r\n([\s\S]*?)END:VEVENT\r\n/g))
    old.set(m[1].replace(/\r\n /g,''),{stamp:m[2],seq:Number(m[3]),body:m[4]});
  const list=['BEGIN:VCALENDAR',prod,'VERSION:2.0','CALSCALE:GREGORIAN','X-WR-CALNAME:SP 日历'];
  const ids=new Set();
  for(const e of rows) {
    if(e.kind==='total'||!(prefs[e.kind==='done'?'done':e.kind==='plan'?'plan':'work']))continue;
    const uid=e.id+'@kr.sp.local';
    if(ids.has(uid)) throw Error('日历编号重复，未导出');
    ids.add(uid);
    const lines=[];
    if(e.start) lines.push('DTSTART:'+utc(e.start),'DTEND:'+utc(Math.max(e.end,e.start+1000)));
    else lines.push('DTSTART;VALUE=DATE:'+e.date.replace(/-/g,''),'DTEND;VALUE=DATE:'+shift(e.date,1).replace(/-/g,''));
    lines.push('SUMMARY:'+icalText('['+mark[e.kind]+'] '+e.title));
    const info=[e.project,e.at?'完成于 '+e.date+' '+clock(e.at):'',e.assumed?'未设预估，日历暂占 30 分钟':'',e.interrupted?'记录中断，结束时间取最后一次本机检查':''].filter(Boolean);
    if(info.length)lines.push('DESCRIPTION:'+icalText(info.join('\n')));
    lines.push('TRANSP:'+(e.kind==='plan'&&e.start?'OPAQUE':'TRANSPARENT'));
    const body=lines.map(fold).join('\r\n')+'\r\n',prior=old.get(uid);
    const same=prior?.body===body;
    list.push('BEGIN:VEVENT',fold('UID:'+uid),'DTSTAMP:'+(same?prior.stamp:utc(now)),
       'SEQUENCE:'+(prior?prior.seq+(same?0:1):0),body+'END:VEVENT');
  }
  return list.concat('END:VCALENDAR','').join('\r\n');
}
