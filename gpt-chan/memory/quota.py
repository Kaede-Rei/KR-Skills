"""Local counts and weekly account samples. No transcripts, secrets or model calls."""
from contextlib import closing, contextmanager
import json
import os
from pathlib import Path
import re
import sqlite3
import subprocess
import sys
import threading
import time

WEEK = 7 * 86400
KEEP = 8 * WEEK
CADENCE = 1800
TIMEOUT = 12
DB = 'quota.sqlite3'
PLANS = {'prolite': 'Pro 100', 'pro': 'Pro', 'plus': 'Plus', 'business': 'Business',
         'enterprise': 'Enterprise', 'edu': 'Edu', 'free': 'Free'}
COLUMNS = ('turns', 'clock', 'extra', 'lookup', 'morning', 'submitted', 'pages')
# Estimate only. A light proxy for Chinese, Latin, digits and punctuation in
# short prompts and JSON. No tokenizer download or model on the critical path.
PARTS = re.compile(r'[a-zA-Z]+|\d{1,3}|[\u3400-\u9fff]|[{}\[\]":,]{1,4}|[^\s\w]{1,2}|[^\s]', re.UNICODE)


def estimate(text):
    score = 0
    for m in PARTS.finditer(text):
        token = m[0]
        if token.isascii() and token.isalpha():
            score += 1 + (len(token)-1)//6
        elif '\u3400' <= token[0] <= '\u9fff':
            score += .80
        else:
            score += 1
    return round(score)


def resident(config):
    """Count the installed, managed section only. No file content in the report."""
    try:
        text = (config.parent.parent/'AGENTS.md').read_text('utf-8-sig')
        _, begin, body = text.partition('<!-- BEGIN gpt-chan:profile -->')
        block, end, _ = body.partition('<!-- END gpt-chan:profile -->')
        profile, marker, rules = block.partition('### 私人记忆')
        if begin and end and marker:
            return dict(profile=estimate(profile), memory=estimate(marker+rules))
    except (OSError, UnicodeError):
        pass
    return None


def parse_limits(result, now):
    groups = result.get('rateLimitsByLimitId') or {}
    bucket = groups.get('codex') if 'codex' in groups else result.get('rateLimits')
    if not isinstance(bucket, dict) or bucket.get('limitId') not in (None, 'codex'):
        return None
    for key in ('primary', 'secondary'):
        val = bucket.get(key)
        if not isinstance(val, dict) or val.get('windowDurationMins') != 10080:
            continue
        used, reset = val.get('usedPercent'), val.get('resetsAt')
        if (type(used) is int and 0 <= used <= 100 and type(reset) is int
                and now < reset <= now+WEEK+120):
            return used, reset, PLANS.get(bucket.get('planType'), 'Codex')
    return None


def read_account(cli, home, timeout=TIMEOUT):
    """Talk only to the installed CLI via its private stdio transport."""
    env = dict(os.environ, CODEX_HOME=str(home))
    with subprocess.Popen([cli, 'app-server', '--listen', 'stdio://'], cwd=home, env=env,
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                          creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0)) as proc:
        def send(message):
            proc.stdin.write(json.dumps(message).encode('ascii') + b'\n')
            proc.stdin.flush()

        timer = threading.Timer(timeout, proc.kill)
        timer.start()
        try:
            send(dict(id=1, method='initialize',
                      params={'clientInfo': {'name': 'gpt_chan_studio', 'version': '1.0.0'}}))
            ready = False
            for _ in range(128):
                line = proc.stdout.readline(1024*1024)
                if not line.endswith(b'\n'):
                    break
                message = json.loads(line)
                if 'method' in message or message.get('id') not in (1, 2):
                    continue
                if 'error' in message:
                    return 'unavailable', None
                if message['id'] == 1 and not ready:
                    send(dict(method='initialized'))
                    send(dict(id=2, method='account/rateLimits/read'))
                    ready = True
                elif ready and message['id'] == 2:
                    value = parse_limits(message['result'], int(time.time()))
                    return ('ok', value) if value else ('no_week', None)
            return 'unavailable', None
        finally:
            timer.cancel()
            try:
                proc.stdin.close()
                proc.wait(timeout=1)
            except (OSError, subprocess.TimeoutExpired):
                proc.kill()


def settings(config):
    try:
        obj = json.loads(config.read_text(encoding='utf-8-sig'))
        if obj.get('observe_quota') is True and not obj.get('pending_restore'):
            return obj
    except (ValueError, OSError, AttributeError):
        pass
    return {}


def available(cli):
    return bool(cli and Path(cli).is_absolute() and Path(cli).is_file()
                and os.access(cli, os.X_OK) and (os.name != 'nt' or Path(cli).suffix.lower() == '.exe'))


@contextmanager
def ledger(config, write=False):
    path = config.with_name(DB)
    if path.is_symlink() or path.resolve().is_relative_to(Path(__file__).resolve().parents[1]):
        raise OSError('Invalid quota location')
    if not write and not path.exists():
        yield None
        return
    uri = path.as_uri() + ('?mode=rwc' if write else '?mode=ro')
    with closing(sqlite3.connect(uri, uri=True, timeout=.10)) as db, db:
        if write:
            db.execute('BEGIN IMMEDIATE')
            db.execute('CREATE TABLE IF NOT EXISTS samples (ts INTEGER PRIMARY KEY, used INTEGER, reset INTEGER, plan TEXT)')
            db.execute('CREATE TABLE IF NOT EXISTS probe (id INTEGER PRIMARY KEY, ts INTEGER, status TEXT)')
            db.execute('CREATE TABLE IF NOT EXISTS traffic (ts INTEGER PRIMARY KEY,' +
                       ','.join(k+' INTEGER DEFAULT 0' for k in COLUMNS)+')')
        yield db


def account_allowed(cfg):
    return bool(cfg) and cfg.get('deployment_mode') != 'local'


def reserve(db, ts, manual=False):
    """One in-flight request per host, across all Studio / Hook processes."""
    last = db.execute('SELECT ts,status FROM probe WHERE id=1').fetchone()
    if last:
        delay = TIMEOUT+5 if last[1] == 'running' else 15 if manual else CADENCE
        if 0 <= ts-last[0] < delay:
            return False
    db.execute("INSERT OR REPLACE INTO probe VALUES (1,?,'running')", (ts,))
    return True


def finish(config, ticket, status, sample=None):
    now = int(time.time())
    with ledger(config, True) as db:
        if not db.execute("UPDATE probe SET status=? WHERE id=1 AND ts=? AND status='running'",
                          (status, ticket)).rowcount:
            return
        if sample:
            used, reset, plan = sample
            db.execute('INSERT OR REPLACE INTO samples VALUES (?,?,?,?)', (now, used, reset, plan))
        prune(db, now)


def prune(db, ts):
    db.execute('DELETE FROM samples WHERE ts<?', (ts-KEEP,))
    db.execute('DELETE FROM traffic WHERE ts<?', (ts-KEEP,))


def sample(config, ticket=None):
    cfg = settings(config)
    if not account_allowed(cfg):
        return
    if ticket is None:
        ticket = int(time.time())
        with ledger(config, True) as db:
            if not reserve(db, ticket, manual=True):
                return
    else:
        with ledger(config) as db:
            if db is None or db.execute('SELECT ts,status FROM probe WHERE id=1').fetchone() != (ticket,'running'):
                return
    try:
        cli = cfg.get('quota_cli')
        status, value = (read_account(cli, config.parent.parent) if available(cli)
                         else ('no_cli', None))
    except Exception:
        status, value = 'unavailable', None
    if settings(config) == cfg:
        finish(config, ticket, status, value)


def count(config, cfg, **amounts):
    ts = int(time.time())
    with ledger(config, True) as db:
        keys = ','.join(COLUMNS)
        add = ','.join(f'{k}={k}+excluded.{k}' for k in COLUMNS)
        db.execute(f'INSERT INTO traffic(ts,{keys}) VALUES (?{",?"*len(COLUMNS)}) '
                   f'ON CONFLICT(ts) DO UPDATE SET {add}', (ts, *(amounts.get(k,0) for k in COLUMNS)))
        prune(db, ts)
        launch = amounts.get('turns') and account_allowed(cfg) and reserve(db, ts)
    if launch:
        # No network or waiting under a memory lock. Child never inherits hook I/O.
        opts = {'creationflags': subprocess.CREATE_NO_WINDOW} if os.name == 'nt' else {'start_new_session': True}
        try:
            subprocess.Popen([sys.executable, '-I', '-B', '-X', 'utf8', str(Path(__file__).resolve()),
                              str(config), str(ts)], cwd=config.parent, stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, close_fds=True, **opts)
        except OSError:
            finish(config, ts, 'unavailable')


def note_context(config, context):
    cfg = settings(config)
    if cfg and context:
        clock, _, extra = context.partition('\n')
        count(config, cfg, turns=1, clock=estimate(clock), extra=estimate(extra))


def note_cli(config, command, output, size=0):
    cfg = settings(config)
    if cfg:
        if command in ('morning','distill'):
            count(config, cfg, morning=estimate(output), submitted=size, pages=int(command=='morning'))
        else:
            count(config, cfg, lookup=estimate(output), submitted=size)


def sessions(rows):
    """The CLI recomputes reset timestamps with a few seconds of jitter.
    A decrease can be a manual reset or an account switch. Never bridge it."""
    groups = []
    for ts, used, reset, plan in rows:
        prev = groups[-1] if groups else None
        if (not prev or ts >= prev['reset'] or abs(reset-prev['reset']) > 120
                or prev['plan'] != plan or used < prev['points'][-1][1]):
            groups.append(dict(plan=plan, reset=reset, points=[]))
        groups[-1]['points'].append([ts, used])
    return groups


def report(config, offline=False, now=None):
    now = int(time.time()) if now is None else now
    cfg = settings(config)
    status = 'waiting'
    rows = []
    totals = None
    history = []
    try:
        with ledger(config) as db:
            if db is not None:
                rows = list(db.execute('SELECT * FROM samples WHERE ts BETWEEN ? AND ? ORDER BY ts',
                                       (now-KEEP, now)))
                history = sessions(rows)
                for group in history:
                    first, last_ts = group['points'][0][0], group['points'][-1][0]
                    if first < last_ts:
                        # Same interval as the two account readings. No interpolation.
                        values = db.execute('SELECT sum(turns),sum(clock+extra+lookup+morning),sum(submitted) '
                                            'FROM traffic WHERE ts>? AND ts<=?', (first,last_ts)).fetchone()
                        if values[0] is not None:
                            group['traffic'] = dict(turns=values[0], inputs=values[1], submitted=values[2])
                last = db.execute('SELECT ts,status FROM probe WHERE id=1').fetchone()
                if last:
                    status = last[1]
                    if status == 'running' and now-last[0] > TIMEOUT+5:
                        status = 'unavailable'
                start = max(now-WEEK, rows[-1][2]-WEEK) if rows and rows[-1][2]>now else now-WEEK
                totals = db.execute('SELECT min(ts),max(ts),'+','.join(f'sum({k})' for k in COLUMNS)+
                                    ' FROM traffic WHERE ts BETWEEN ? AND ?', (start, now)).fetchone()
    except (OSError, sqlite3.Error):
        status = 'error'
    local = None
    if totals and totals[0] is not None:
        local = dict(start=totals[0], end=totals[1], **dict(zip(COLUMNS, totals[2:])))
    current = bool(history and history[-1]['reset'] > now)
    if status == 'ok' and not current:
        status = 'expired'
    enabled = bool(cfg)
    if not enabled:
        status = 'off'
    elif offline or not account_allowed(cfg):
        status = 'offline'
    elif not available(cfg.get('quota_cli')):
        status = 'no_cli'
    return dict(status=status, enabled=enabled, cadence=CADENCE//60, retention=KEEP//86400,
                current=current, history=history[::-1], local=local, resident=resident(config),
                can_sample=status not in ('off','offline','no_cli','error','running'))


if __name__ == '__main__':
    sample(Path(sys.argv[1]), int(sys.argv[2]))
