"""On-demand, private memory workbench. Uses the same writer, lock and sync policy as the CLI."""
import argparse
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import secrets
import time
import webbrowser

import quota
import capacity
import morning
import cycle
import episodic
import dialogue
import chronicle
import turns
import cloud
import hook
import memory
from observatory import timestamp
from recall import HALF_LIFE, validate_attribution, metrics
from formation import WINDOW
import journal
from store import now, read_store, save_store, write_lock

ROOT = Path(__file__).resolve().parent / 'studio'
KINDS = set(HALF_LIFE)
EDITS = {'create','edit','approve','forget','pin','reinforce','shelve','forgetEpisode','forgetPair'}


class Changed(Exception):
    pass


def checked(text, limit):
    if not isinstance(text,str) or not text.strip() or len(text)>limit or '\0' in text:
        raise ValueError('请检查空白字段或超长内容')
    if re.search(r'(?i)(?:\bBearer\s+\S+|-----BEGIN [ A-Z]*PRIVATE KEY|(?:api[_ -]?key|password|口令|令牌|密码|密钥)\s*[:：=]\s*\S+)',text):
        raise ValueError('私人记忆不能存放凭据')
    return text.strip()


def check_scope(sid):
    cfg=hook.read_json(memory.hook_config())
    if cfg.get('pending_restore') or (sid and not hook.session_access(memory.hook_config(),'status',sid)['scope_enabled']):
        raise PermissionError('记忆未启用或等待恢复')


def depending(data, row):
    return sorted((r['id'],cloud.digest(r)) for r in data['records']
                  if 'journal' in r and row['id'] in r['links'])


def change_token(data, row):
    if 'journal' in row or journal.source(row):
        sources=sorted(k for k,v in data.get('episodes',{}).items() if v.get('kept_as')==row['id'])
        return cloud.digest([row,depending(data,row),sources])
    return cloud.digest(row)


def present(data, row, active=None):
    public = {k:row[k] for k in ('id','title','kind','tags','text','source','version','created_at',
        'updated_at','last_reinforced','last_recalled_at','half_life_days','links','reinforcements',
        'facts','proposed_by','confirmed_by','confirmed_on','happened','pinned','origin_kind','considered_on','first_seen') if k in row}
    pending = not memory.visible(row)
    public.update(pending=pending,token=change_token(data,row))
    if 'evidence' in row:
        public['evidence_dates']=[m['at'] for m in row['evidence']]
    if journal.source(row):
        public['dependent_count']=len(depending(data,row))
    if 'journal' in row:
        public['journal']=dict(row['journal'], dependent_count=len(depending(data,row)),
                               active=row['id'] in active if active is not None else row in journal.active(data['records']))
        if cycle.meta(row):
            public['journal']['cycle']=cycle.public(cycle.meta(row))
    if pending:
        public.update(preview=data.get('_previews',{}).get(row['id']))
    else:
        public['weights']=metrics(row,datetime.now(timezone.utc))
    return public


def state(path, data, sid, offline):
    cfg=hook.read_json(cloud.profile(path))
    auto=bool(cfg.get('auto') and memory.allow_auto() and not offline)
    clock=chronicle.summary(path,chronicle.fingerprint(sid) if sid else None)
    at=datetime.now(timezone.utc)
    topic_times=chronicle.compact(chronicle.load(path),at)
    clock['decisions']=turns.report(topic_times,at,chronicle.fingerprint(sid) if sid else None)
    clock['review_window']=turns.WINDOW
    clock['review_hours']=turns.TTL//3600
    subjects={name:chronicle.latest(topic_times,lambda e:e.get('topic')==chronicle.fingerprint('topic',name),at)
              for name in chronicle.TOPICS}
    clock['subjects']={k:v for k,v in subjects.items() if v}
    windows={}
    for e in reversed(topic_times):
        if not e.get('basis') or e['session'] in windows:
            continue
        windows[e['session']]=chronicle.latest(topic_times,lambda v:v['session']==e['session'],at)
        if len(windows)>=30:
            break
    clock['windows']=[dict(window=k[:6],value=v) for k,v in windows.items()]
    synced=data.get('_sync',{}).get('base')
    dirty=synced is None or synced!={k:cloud.digest(v) for k,v in cloud.entries(data).items()}
    dirty=dirty or data.get('_sync',{}).get('morning')!=(cloud.digest(data['morning']) if data.get('morning') else None)
    dirty=dirty or data.get('_sync',{}).get('episodes')!=cloud.digest(data.get('episodes'))
    dirty=dirty or data.get('_sync',{}).get('dialogue')!=cloud.digest(data.get('dialogue'))
    local=next((e['daily'] for e in reversed(topic_times) if e.get('daily')),None)
    # Expiry also applies to the read-only view, even before the next write.
    if data.get('episodes') or data.get('dialogue'):
        from copy import deepcopy
        data=deepcopy(data)
        dialogue.prune(data,at)
        episodic.prune(data,at)
        morning.prune(data)
    report=morning.status(data,at,local)
    report['ids']=list(data.get('morning',{}).get('review',{}))
    report['steps']=list(cycle.STEPS)
    report['cycle_ids']=list(data.get('morning',{}).get('cycle',{}).get('due',{}))
    report['period']=morning.period(at).date().isoformat()
    report['semantic']=memory.db.sql(memory.db.active(path))
    report['short_ids']=list(data.get('morning',{}).get('short',{}))
    episodes=[dict(episodic.public(r),token=cloud.digest(r)) for r in reversed(episodic.active(data,at))]
    active={r['id'] for r in journal.active(data['records'])}
    inbox=data.get('morning',{}).get('inbox',{})
    summaries=[dict(id=k,window=r['window'][:6],at=r['at'],end=r['end'],size=len(cloud.wire(r)),
                    token=cloud.digest(r),due=k in inbox) for k,r in reversed(dialogue.active(data,at))]
    buffer=dict(enabled=hook.read_json(memory.hook_config()).get('stage_dialogue') is True,
                count=len(summaries),days=dialogue.TTL.days,rows=summaries,bytes=sum(s['size'] for s in summaries))
    return dict(quota=quota.report(memory.hook_config().absolute(),offline),buffer=buffer,rows=[present(data,r,active) for r in data['records']],revision=data['revision'],
                episodes=episodes,morning=report,capacity=capacity.measure(data,path),clock=clock,auto=auto,connected=bool(cfg),dirty=dirty,offline=offline)


def pair_row(data,payload):
    key=checked(payload.get('id'),128)
    row=dict(dialogue.active(data,datetime.now(timezone.utc))).get(key)
    if not row or payload.get('token')!=cloud.digest(row):
        raise Changed()
    return row


def mutate(data, op, payload):
    new=op=='create'
    key='entry-'+secrets.token_hex(10) if new else checked(payload.get('id'),128)
    if op=='forgetPair':
        pair_row(data,payload)
        dialogue.erase(data,key)
        return key
    if op=='forgetEpisode':
        row=data.get('episodes',{}).get(key)
        if not row or row.get('removed') or payload.get('token')!=cloud.digest(row):
            raise Changed()
        episodic.forget(data,key)
        return key
    row=memory.lookup(data,key,pending=True)
    if not new and (not row or payload.get('token')!=change_token(data,row)):
        raise Changed()
    if not new and not memory.visible(row) and op not in ('approve','forget'):
        raise ValueError('候选请先审阅')
    stamp=now()
    if row and 'journal' in row:
        if op=='shelve':
            row['journal']['shelved']=not row['journal']['shelved']
            row.update(updated_at=stamp,version=row['version']+1)
            return key
        if op!='forget':
            raise ValueError('手记与用户约定分开，只能收起、恢复或忘记')
    if op=='approve' and (memory.visible(row) or timestamp(row['created_at'])<=timestamp(stamp)-WINDOW):
        raise ValueError('不再是有效候选，请刷新')
    if op=='pin':
        if row['kind']=='core':
            raise ValueError('核心记录始终保留')
        row.update(pinned=not row.get('pinned',False),updated_at=stamp,version=row['version']+1)
    elif op in ('forget','reinforce'):
        neighbors=[r for r in data['records'] if key in r['links']]
        result=memory.modify(data,argparse.Namespace(command=op,id=key))
        if result.get('reinforced') is False:
            raise ValueError('24 小时内已强化过这条记忆')
        if op=='reinforce':
            row.update(updated_at=stamp,version=row['version']+1,confirmed_on=stamp,confirmed_by='user')
        else:
            for other in neighbors:
                other.update(updated_at=stamp,version=other['version']+1)
    elif op in ('create','edit','approve'):
        v=payload.get('fields')
        if not isinstance(v,dict) or v.get('kind') not in KINDS:
            raise ValueError('未知分类')
        props={k:v.get(k,'unknown') for k in ('proposed_by','confirmed_by')}
        props['happened']=v.get('happened') or ''
        props['confirmed_on']=v.get('confirmed_on') or ''
        if op in ('approve','create'):
            props.update(confirmed_by='user',confirmed_on=stamp)
        validate_attribution({k:x for k,x in props.items() if x})
        for k in ('confirmed_on','happened'):
            value=props[k]
            if not value:
                continue
            if len(value)==10:
                future=value>datetime.now().astimezone().date().isoformat()
            else:
                future=timestamp(value)>timestamp(stamp)
            if future:
                raise ValueError('事件或确认时间不能晚于现在，计划请记入正文')
        if props['confirmed_on'] and props['confirmed_by']=='unknown':
            raise ValueError('确认时间需要注明确认者')
        source=checked(v.get('source'),12000)
        if op=='approve':
            source+=' · 本人审阅候选并同意收录'
        args=argparse.Namespace(command='remember',id=key,kind=v['kind'],title=checked(v.get('title'),180),
            text=checked(v.get('text'),26000),source=source,tag=None,link=None,importance=None,**props)
        memory.modify(data,args)
        saved=memory.lookup(data,key)
        if op=='approve':
            saved['first_seen']=saved['created_at']

    else:
        raise ValueError('不支持的操作')
    return key


def api(path,payload,*,sid=None,offline=False):
    check_scope(sid)
    op=payload.get('op')
    if op=='readQuota':
        return quota.report(memory.hook_config().absolute(),offline)
    if op=='sampleQuota':
        config = memory.hook_config().absolute()
        if offline or not quota.account_allowed(quota.settings(config)):
            raise PermissionError('本次未开启账号观测')
        # Never wait for a CLI process while holding the memory writer lock.
        quota.sample(config)
        check_scope(sid)
        return quota.report(config)
    if op not in EDITS | {'read','readPair'}:
        raise ValueError('未知操作')
    with write_lock(path):
        data=read_store(path)
        if data.get('schema_version')!=2:
            raise ValueError('未找到已部署的记忆库，不会新建或迁移')
        if op=='read':
            return state(path,data,sid,offline)
        if op=='readPair':
            row=pair_row(data,payload)
            check_scope(sid)
            return dict(user=row['user'],assistant=row['assistant'])
        if payload.get('reviewed') is not True:
            raise ValueError('请先审阅改动')
        before=memory.lookup(data,payload.get('id'),pending=True)
        prior_anchor=before.get('last_recalled_at') if before else None
        key=mutate(data,op,payload)
        # Editing wording alone must not behave like a fresh rehearsal.
        if op=='edit' and prior_anchor:
            memory.lookup(data,key)['last_recalled_at']=prior_anchor
        check_scope(sid)
        save_store(path,data)
        cfg=hook.read_json(cloud.profile(path))
        status='local'
        if not offline and cfg.get('auto') and memory.allow_auto():
            try:
                status=memory.exchange(data,path,cfg,argparse.Namespace())['status']
            except Exception:
                status='pending'
        return {'saved':True,'id':key,'sync':status,'revision':data['revision']}


class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass

    def send_data(self,code,obj,mime="application/json"):
        buf=obj if isinstance(obj,bytes) else json.dumps(obj,ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header('Content-Type',mime)
        self.send_header('Content-Security-Policy',"default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; font-src 'self'; img-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
        self.send_header('Cache-Control','no-store')
        self.send_header('Referrer-Policy','no-referrer')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Content-Length',str(len(buf)))
        self.end_headers()
        self.wfile.write(buf)

    def do_GET(self):
        if self.headers.get('Host')!=self.server.hostport:
            return self.send_data(403,{})
        static={'/':('index.html','text/html; charset=utf-8'),'/studio.js':('studio.js','text/javascript; charset=utf-8'),
                '/quota.js':('quota.js','text/javascript; charset=utf-8'),
                '/studio.css':('studio.css','text/css; charset=utf-8'),'/dragon-girl.webp':('dragon-girl.webp','image/webp')}
        if self.path in static:
            name,mime=static[self.path]
            return self.send_data(200,(ROOT/name).read_bytes(),mime)
        if re.fullmatch(r'/fonts/maple-mono-cn(?:-medium|-semibold)?-italic\.woff2',self.path):
            f=memory.hook_config().parent/'studio-fonts'/Path(self.path).name
            if f.is_file():
                return self.send_data(200,f.read_bytes(),'font/woff2')
        self.send_data(404,{})

    def do_POST(self):
        s=self.server
        if (self.path!='/api' or self.headers.get('Host')!=s.hostport
                or self.headers.get('Origin')!='http://'+s.hostport
                or not secrets.compare_digest(self.headers.get('X-Studio','').encode(),s.ticket.encode())
                or self.headers.get_content_type()!='application/json'):
            return self.send_data(403,{'error':'请从本机启动器重新打开'})
        try:
            size=int(self.headers.get('Content-Length',-1))
            if size<1 or size>196608:
                raise ValueError('请求尺寸不正确')
            req=json.loads(self.rfile.read(size).decode())
            if not isinstance(req,dict):
                raise ValueError('无效请求')
            s.active=time.monotonic()
            if req.get('op')=='close':
                s.stopping=True
                return self.send_data(200,{'closed':True})
            result=api(s.store,req,sid=s.sid,offline=s.offline)
            self.send_data(200,result)
        except Changed:
            self.send_data(409,{'error':'这条记录已被另一个窗口修改，请刷新后重新核对'})
        except (ValueError,TypeError,KeyError,TimeoutError,PermissionError) as err:
            self.send_data(400,{'error':str(err) if type(err) in (ValueError,PermissionError) else '请检查输入与本机状态'})
        except Exception:
            self.send_data(500,{'error':'读取或保存异常，请刷新核对后再试'})

    def setup(self):
        super().setup()
        self.connection.settimeout(10)


class Studio(ThreadingHTTPServer):
    daemon_threads=False
    allow_reuse_address=False

    def __init__(self,path,offline,sid):
        super().__init__(('127.0.0.1',0),Handler)
        self.hostport='127.0.0.1:'+str(self.server_port)
        self.ticket=secrets.token_urlsafe(32)
        self.active=time.monotonic()
        self.stopping=False
        self.store,self.offline,self.sid=path,offline,sid
        self.timeout=.5

    def url(self):
        return 'http://'+self.hostport+'/#'+self.ticket


def serve(path,offline=False,sid=None):
    check_scope(sid)
    if not path.is_file():
        raise ValueError('未找到当前记忆库，不会创建空白副本')
    with Studio(path,offline,sid) as s:
        if not webbrowser.open(s.url()):
            raise ValueError('无法打开默认浏览器')
        while not s.stopping and time.monotonic()-s.active < 1800:
            s.handle_request()
    return {'closed':True}
