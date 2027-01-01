"""Immutable Dropbox objects and one revision-guarded commit point. No directory listing."""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
import json
import re
import secrets

import cloud

ROOT='/gpt-chan/v3'
LIMIT=32*1024*1024  # per index or object; never a limit on the entire library
FAMILIES={'memories','episodes','journal','candidates','deletions','morning','short','dialogue'}


def parts(doc):
    result={}
    for r in doc['records']:
        kind=('journal' if 'journal' in r else 'candidates' if r.get('auto_state')=='candidate'
              else 'episodes' if r.get('kind')=='episode' else 'memories')
        result[cloud.digest(['record',r['id']])[:32]]=(kind,r)
    # Shard the tombstone map, never re-upload the entire history on one expiry.
    for key,value in doc['tombstones'].items():
        slot=cloud.digest(['deletions',cloud.digest(key)[:2]])[:32]
        result.setdefault(slot,('deletions',{}))[1][key]=value
    import dialogue
    for slot,rows in dialogue.groups(doc):
        result[cloud.digest(['dialogue',*slot])[:32]]=('dialogue',rows)
    import episodic
    for slot,rows in episodic.groups(doc):
        result[cloud.digest(['short',*slot])[:32]]=('short',rows)
    if doc.get('morning'):
        result[cloud.digest('morning')[:32]]=('morning',doc['morning'])
    return result


def address(spec):
    if (not isinstance(spec,list) or len(spec)!=5 or not all(isinstance(spec[j],str) for j in (0,1,3,4))
            or spec[0] not in FAMILIES
            or not re.fullmatch('[0-9a-f]{64}',spec[1]) or type(spec[2])!=int or not 0<spec[2]<=LIMIT
            or not re.fullmatch('[0-9a-f]{32}',spec[3]) or not re.fullmatch('[a-zA-Z0-9_-]{1,128}',spec[4])):
        raise cloud.SyncError('云端文件描述无效')
    return f'{ROOT}/{spec[0]}/{spec[3]}.json'


def validate_index(header):
    if set(header)!={'schema_version','files'} or header['schema_version']!=3 or not isinstance(header['files'],dict):
        raise cloud.SyncError('云端索引格式无效')
    names=set()
    for slot,spec in header['files'].items():
        name=address(spec)
        if not re.fullmatch('[a-f0-9]{32}',slot) or name in names:
            raise cloud.SyncError('云端索引重复或损坏')
        names.add(name)


def assemble(parts_by_slot):
    doc=dict(schema_version=2,records=[],tombstones={})
    for _,(family,payload) in sorted(parts_by_slot.items()):
        if family=='deletions':
            doc['tombstones'].update(payload)
        elif family=='short':
            if not isinstance(payload,dict) or set(doc.get('episodes',{})).intersection(payload):
                raise cloud.SyncError('短期经历分组无效')
            doc.setdefault('episodes',{}).update(payload)
        elif family=='dialogue':
            if not isinstance(payload,dict) or set(doc.get('dialogue',{})).intersection(payload):
                raise cloud.SyncError('对话暂存分组无效')
            doc.setdefault('dialogue',{}).update(payload)
        elif family=='morning':
            doc['morning']=payload
        else:
            doc['records'].append(payload)
    doc['records'].sort(key=lambda r:r['id'])
    cloud._validate_snapshot(doc)
    if parts(doc)!=parts_by_slot:
        raise cloud.SyncError('索引与记忆归属不一致')
    return doc


def fetch(backend,path):
    try:
        meta,response=backend.client.files_download(path)
    except backend.sdk.exceptions.ApiError as e:
        if e.error.is_path() and e.error.get_path().is_not_found():
            return None,None,0
        raise
    with response:
        if meta.size>LIMIT:
            raise cloud.SyncError('单个云端对象过大，未覆盖')
        raw=response.content
        if len(raw)!=meta.size:
            raise cloud.SyncError("下载长度不符，未覆盖")
        return json.loads(raw.decode('utf8')),meta.rev,meta.size


def read(backend):
    backend.index=None
    backend.rewrite=False
    header,rev,total=fetch(backend,cloud.REMOTE)
    backend.downloaded_bytes=total
    backend.stats=dict(download_files=0,upload_files=0,download_bytes=total,upload_bytes=0)
    if rev is None:
        return None,None
    if not isinstance(header,dict):
        raise cloud.SyncError('云端索引格式无效')
    state=getattr(backend,'local',None)
    last=(state or {}).get('_sync',{})
    if header.get('schema_version')!=3:
        if last.get('protocol')==3:
            raise cloud.SyncError('云端格式回退，请先核对，未覆盖')
        backend.rewrite=bool(getattr(backend,'upgrade',False))
        return header,rev
    validate_index(header)
    backend.index=header
    files=header['files']
    backend.downloaded_bytes=total+sum(d[2] for d in files.values())
    local=parts(state) if state else {}
    if (state and last.get('rev')==rev and last.get('index')==cloud.digest(header)
            and last.get('account')==backend.account and last.get('protocol')==3):
        # The remote version is exactly our merge base, only local changes exist.
        backend.rewrite=not same(local,files)
        return deepcopy(cloud.snapshot(state)),rev

    def load(slot):
        spec=files[slot]
        if slot in local and spec[0]==local[slot][0] and cloud.digest(local[slot][1])==spec[1]:
            return slot,local[slot],0
        obj,revision,size=fetch(backend,address(spec))
        if revision!=spec[4] or size!=spec[2] or cloud.digest(obj)!=spec[1]:
            raise cloud.SyncError('云端记忆缺失或与索引不符，未覆盖')
        return slot,(spec[0],obj),size
    out={}
    with ThreadPoolExecutor(max_workers=4) as pool:
        for slot,value,size in pool.map(load,files):
            out[slot]=value
            backend.stats['download_files']+=int(size>0)
            backend.stats['download_bytes']+=size
    return assemble(out),rev


def same(items,files):
    return items.keys()==files.keys() and all(
        (files[k][0],files[k][1])==(group,cloud.digest(v)) for k,(group,v) in items.items())


def put(backend,path,raw,rev=None):
    if len(raw)>LIMIT:
        raise cloud.SyncError('单个同步文件过大，未提交索引')
    mode=backend.sdk.files.WriteMode
    try:
        result=backend.client.files_upload(raw,path,mode=mode.update(rev) if rev else mode.add,
                                             strict_conflict=True,autorename=False,mute=True)
    except backend.sdk.exceptions.ApiError as e:
        if e.error.is_path() and e.error.get_path().reason.is_conflict():
            raise cloud.Changed from None
        raise
    backend.stats['upload_bytes']+=len(raw)
    backend.stats['upload_files']+=int(path!=cloud.REMOTE)
    return result.rev


def queue(backend,specs):
    """Persist only opaque locators. Never delete before reconciling a committed index."""
    from store import atomic_write
    dest=getattr(backend,'queue_path',None)
    backend.cleanup=list({address(s):s for s in specs}.values())
    if dest:
        if backend.cleanup:
            atomic_write(dest,dict(binding=cloud.digest(backend.account),files=backend.cleanup))
        else:
            dest.unlink(missing_ok=True)


def pending(backend):
    dest=getattr(backend,'queue_path',None)
    if dest and dest.exists():
        task=json.loads(dest.read_text('utf8'))
        if task.get('binding')!=cloud.digest(backend.account):
            raise cloud.SyncError('待处理的文件属于其他云端绑定')
        return task['files']
    return getattr(backend,'cleanup',[])


def collect(backend):
    # Only remove versions created by this protocol, with a matching parent rev.
    keep={address(s) for s in backend.index['files'].values()}
    retry=[]
    for spec in pending(backend):
        path=address(spec)
        if path in keep:
            continue
        try:
            backend.client.files_delete_v2(path,parent_rev=spec[4])
        except backend.sdk.exceptions.ApiError as exc:
            if not (exc.error.is_path_lookup() and exc.error.get_path_lookup().is_not_found()):
                retry.append(spec)
        except Exception:
            retry.append(spec)
    queue(backend,retry)
    backend.stats['cleanup_pending']=len(retry)


def write(backend,doc,rev):
    doc=cloud.snapshot(doc)
    cloud._validate_snapshot(doc)
    if not hasattr(backend,'stats'):
        backend.stats=dict(upload_bytes=0,upload_files=0,download_bytes=0,download_files=0)
    prior=getattr(backend,'index',None)
    if prior is None and rev and not getattr(backend,'upgrade',False):
        if doc.get('dialogue'):
            raise cloud.SyncError('双向暂存须先升级到增量同步')
        # A legacy client can keep its single file until the owner requests migration.
        raw=cloud.wire(doc)
        if len(raw)>cloud.MAX_BYTES:
            raise cloud.SyncError('旧快照过大，请升级到增量同步')
        return put(backend,cloud.REMOTE,raw,rev)
    files={}
    old=prior['files'] if prior else {}
    garbage=list(pending(backend))
    for k,(family,value) in sorted(parts(doc).items()):
        stamp=cloud.digest(value)
        if k in old and old[k][:2]==[family,stamp]:
            files[k]=old[k]
            continue
        raw=cloud.wire(value)
        if prior is None:
            # An interrupted first upload can resume without retransmitting verified objects.
            cached=next((s for s in garbage if s[:3]==[family,stamp,len(raw)]),None)
            if cached:
                check,version,size=fetch(backend,address(cached))
                backend.stats['download_files']+=int(size>0)
                backend.stats['download_bytes']+=size
                if version==cached[4] and size==len(raw) and check==value:
                    files[k]=cached
                    continue
        spec=[family,stamp,len(raw),secrets.token_hex(16),'new']
        spec[4]=put(backend,address(spec),raw)
        files[k]=spec
        garbage.append(spec)
        queue(backend,garbage)
        if prior is None:
            # Never replace a legacy snapshot until every new payload round-trips.
            check,version,size=fetch(backend,address(spec))
            backend.stats['download_files']+=1
            backend.stats['download_bytes']+=size
            if version!=spec[4] or size!=len(raw) or check!=value:
                raise cloud.SyncError('首次上传回读不一致，未发布新索引')
    header={'schema_version':3,'files':files}
    validate_index(header)
    garbage.extend(s for k,s in old.items() if files.get(k)!=s)
    queue(backend,garbage)
    blob=cloud.wire(header)
    final=put(backend,cloud.REMOTE,blob,rev)
    backend.index=header
    backend.downloaded_bytes=len(blob)+sum(v[2] for v in files.values())
    return final


def receipt(backend,doc,rev):
    state=cloud._sync_state(doc,backend.account,rev)
    if getattr(backend,'segmented',False) is True and backend.index is not None:
        state.update(protocol=3,index=cloud.digest(backend.index),files=len(backend.index['files']),
                     bytes=backend.downloaded_bytes)
    return state
