"""One offline library per device. The SQLite file never goes to Dropbox."""
from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
import tempfile

FORMAT=1
MARKER={'gpt_chan_sqlite':FORMAT}
DDL="""
CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS records (
    id TEXT PRIMARY KEY, kind TEXT NOT NULL, updated TEXT NOT NULL,
    position INTEGER NOT NULL, payload TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS by_kind ON records(kind,updated);
CREATE TABLE IF NOT EXISTS tombstones (id TEXT PRIMARY KEY,value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS previews (id TEXT PRIMARY KEY,value TEXT NOT NULL);
"""


SHORT_TABLE="CREATE TABLE IF NOT EXISTS episodes (id TEXT PRIMARY KEY,value TEXT NOT NULL)"


DIALOGUE_TABLE="CREATE TABLE IF NOT EXISTS dialogue (id TEXT PRIMARY KEY,value TEXT NOT NULL)"


def encode(v):
    return json.dumps(v,ensure_ascii=False,allow_nan=False,separators=(',',':'))


def private(path):
    p=path.resolve()
    if (p.is_relative_to(Path(__file__).resolve().parents[1]) or
            any((parent/'.git').exists() for parent in p.parents)):
        raise ValueError('私人库不能放入技能目录或 Git 工作区')


def sql(path):
    return path.suffix.lower()=='.sqlite3'


def sidecar(path):
    # Stable locks, credentials and local clocks across the cutover.
    return path.with_suffix('.json') if sql(path) else path


def active(path):
    if sql(path):
        legacy=sidecar(path)
        if legacy.exists() and (not path.exists() or active(legacy)!=path):
            raise ValueError('同名旧库或迁移标记仍在，请通过原 JSON 路径核对并完成迁移')
        return path
    if path.suffix=='.json' and not path.exists() and path.with_suffix('.sqlite3').exists():
        raise ValueError('检测到同名 SQLite，未新建第二份记忆库')
    if path.suffix=='.json' and path.is_file() and path.stat().st_size<=80:
        try:
            marker=json.loads(path.read_text('utf-8-sig'))
        except ValueError:
            return path
        if marker==MARKER:
            target=path.with_suffix('.sqlite3')
            if not target.is_file() or target.is_symlink():
                raise ValueError('已迁移的 SQLite 库缺失，请核对路径，未回退到空库')
            return target
    return path


def connect(path, *, create=False):
    private(path)
    if path.is_symlink():
        raise ValueError('请使用实际的私人库路径')
    if create:
        path.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
        if not path.exists():
            with path.open('xb'):
                pass
        if os.name!='nt':
            os.chmod(path,0o600)
    uri=path.resolve().as_uri()+('?mode=rw' if create else '?mode=ro')
    db=sqlite3.connect(uri,uri=True,timeout=8)
    try:
        db.execute('PRAGMA trusted_schema=OFF')
        db.execute('PRAGMA temp_store=MEMORY')
        if create:
            db.execute('PRAGMA secure_delete=ON')
            db.execute('PRAGMA synchronous=FULL')
            if path.stat().st_size==0:
                db.executescript('BEGIN IMMEDIATE;'+DDL+'PRAGMA user_version=1; COMMIT;')
        if db.execute('PRAGMA user_version').fetchone()[0]!=FORMAT:
            raise ValueError('本地 SQLite 库版本不受支持')
        return db
    except Exception:
        db.close()
        raise


def read(path, *, verify=False):
    try:
        with closing(connect(path)) as db:
            db.execute('BEGIN')
            if verify and db.execute('PRAGMA integrity_check').fetchall()!=[('ok',)]:
                raise ValueError('SQLite 完整性检查未通过')
            meta={k:json.loads(v) for k,v in db.execute('SELECT * FROM settings')}
            rows=[]
            for key,payload in db.execute('SELECT id,payload FROM records ORDER BY position'):
                row=json.loads(payload)
                if key!=row['id']:
                    raise ValueError('记录与主键不匹配')
                rows.append(row)
            if meta.pop('row_count',-1)!=len(rows):
                raise ValueError('记忆数量与事务回执不匹配')
            meta['records']=rows
            meta['tombstones']=dict(db.execute('SELECT * FROM tombstones'))
            previews={k:json.loads(v) for k,v in db.execute('SELECT * FROM previews')}
            if meta.pop('has_previews',False) or previews:
                meta['_previews']=previews
            if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='episodes'").fetchone():
                episodes={k:json.loads(v) for k,v in db.execute('SELECT * FROM episodes')}
                if episodes:
                    meta['episodes']=episodes
            if meta.pop('episode_count',0)!=len(meta.get('episodes',{})):
                raise ValueError('短期经历条目数不符')
            if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='dialogue'").fetchone():
                pairs={k:json.loads(v) for k,v in db.execute('SELECT * FROM dialogue')}
                if pairs:
                    meta['dialogue']=pairs
            if meta.pop('dialogue_count',0)!=len(meta.get('dialogue',{})):
                raise ValueError('对话暂存条目数不符')
            return meta
    except sqlite3.Error as e:
        raise ValueError('无法读取 SQLite 私人库，请检查文件完整性和访问权限') from e


def write(path,data, *, initial=False):
    private(path)
    if not initial and not path.exists():
        # A failed first download or first write must not leave an unopenable shell.
        path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
        with tempfile.TemporaryDirectory(dir=path.parent,prefix='.db-import-') as tmp:
            candidate=Path(tmp)/'initial.sqlite3'
            write(candidate,data,initial=True)
            if read(candidate,verify=True)!=data or path.exists():
                raise ValueError('新库回读失败或路径已被占用，未覆盖')
            os.replace(candidate,path)
        return
    if data.get('schema_version')!=2:
        raise ValueError('只接受已校验的第二版记录')
    settings={k:v for k,v in data.items() if k not in ('records','tombstones','_previews','episodes','dialogue')}
    settings.update(dialogue_count=len(data.get('dialogue',{})),episode_count=len(data.get('episodes',{})),row_count=len(data['records']),has_previews='_previews' in data)
    try:
        with closing(connect(path,create=True)) as db, db:
            db.execute('BEGIN IMMEDIATE')
            db.execute(SHORT_TABLE)
            db.execute(DIALOGUE_TABLE)
            if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='pairing'").fetchone():
                import dialogue
                db.execute("DELETE FROM pairing WHERE t <= CAST(strftime('%s','now') AS INTEGER) - ?",(dialogue.PAIR_SECONDS,))
            version=db.execute("SELECT value FROM settings WHERE key='revision'").fetchone()
            if version and (initial or int(version[0])+1!=data['revision']):
                raise ValueError('本地库已被其他窗口修改，请刷新')
            for table,mapping in [('settings',settings),('tombstones',data['tombstones']),
                                  ('previews',data.get('_previews',{})),('episodes',data.get('episodes',{})),
                                  ('dialogue',data.get('dialogue',{}))]:
                key='key' if table=='settings' else 'id'
                existing=dict(db.execute('SELECT * FROM '+table))
                db.executemany(f'DELETE FROM {table} WHERE {key}=?',[(k,) for k in existing.keys()-mapping.keys()])
                for k,value in mapping.items():
                    v=value if table=='tombstones' else encode(value)
                    if existing.get(k)!=v:
                        db.execute(f'INSERT OR REPLACE INTO {table} VALUES (?,?)',(k,v))
            old=dict(db.execute('SELECT id,position FROM records'))
            for i,r in enumerate(data['records']):
                key=r['id']
                old.pop(key,None)
                db.execute('''INSERT INTO records VALUES (?,?,?,?,?)
                    ON CONFLICT(id) DO UPDATE SET kind=excluded.kind,updated=excluded.updated,
                    position=excluded.position,payload=excluded.payload
                    WHERE records.payload<>excluded.payload OR records.position<>excluded.position''',
                    (key,r['kind'],r['updated_at'],i,encode(r)))
            db.executemany('DELETE FROM records WHERE id=?',[(k,) for k in old])
    except sqlite3.Error as e:
        raise ValueError('SQLite 事务未提交，请检查空间和文件权限') from e


def upgrade(path):
    """Run under the stable lock. Verify byte-equivalent fields before retiring the JSON."""
    from store import read_store,atomic_write,validate,migrate
    private(path)
    path=active(path)
    if sql(path) and path.exists():
        d=validate(read(path,verify=True))
        with closing(connect(path,create=True)) as conn, conn:
            conn.execute(SHORT_TABLE)
        return dict(status='current',records=len(d['records']),verified=True,store=str(path))
    if not sql(path) and path.suffix!='.json':
        raise ValueError('只支持 JSON 迁移或 .sqlite3 新库')
    target=path.with_suffix('.sqlite3')
    data=read_store(path)
    if not path.exists():
        migrate(data)
    if data['schema_version']!=2:
        raise ValueError('请先核实旧版资料，迁移到第二版后重试')
    private(target)
    if not target.exists():
        target.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
        with tempfile.TemporaryDirectory(dir=target.parent,prefix='.db-import-') as tmp:
            candidate=Path(tmp)/'stage.sqlite3'
            write(candidate,data,initial=True)
            if validate(read(candidate,verify=True))!=data:
                raise ValueError('迁移回读不一致，保留原库')
            if target.exists():
                raise ValueError('目标库已存在，拒绝覆盖')
            os.replace(candidate,target)
    if validate(read(target,verify=True))!=data:
        raise ValueError('两份本地资料不同，保留原文件，请核对')
    if path!=target:
        # Old clients fail closed. No second plaintext history or credentials here.
        atomic_write(path,MARKER)
    return dict(status='migrated',records=len(data['records']),verified=True,store=str(target))
