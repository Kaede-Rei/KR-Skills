"""Maintain gpt-chan command hooks in Codex user settings without changing trust."""
import argparse
import copy
import json
import os
from pathlib import Path
import re
import shlex
import secrets
import sys
import tempfile


EVENTS = ('UserPromptSubmit', 'Stop')
LABEL = 'gpt-chan memory'
SKILL = Path(__file__).absolute().parents[1]


def command(python, hook, config, windows=os.name == 'nt'):
    args = [str(python), '-I', '-B', '-X', 'utf8', str(hook), '--config', str(config)]
    if not windows:
        return shlex.join(args)
    # Codex can use PowerShell -Command or cmd /C. Quote command arguments
    # for both. A quoted executable alone is a string literal in PowerShell.
    if any(re.search(r'[%!$`"\r\n]', arg) for arg in args):
        raise ValueError('Windows hook paths contain shell expansion characters')
    if re.fullmatch(r'[A-Za-z]:[\\/][\w.\\/:-]+', str(python)):
        return f'{python} -I -B -X utf8 "{hook}" --config "{config}"'
    ps = Path(os.environ['SystemRoot']) / 'System32/WindowsPowerShell/v1.0/powershell.exe'
    if not re.fullmatch(r'[A-Za-z]:[\\/][\w.\\/:-]+', str(ps)):
        raise ValueError('Cannot safely invoke Windows PowerShell')
    quoted = ' '.join("'" + arg.replace("'", "''") + "'" for arg in args)
    return f'{ps} -NoProfile -NonInteractive -Command "& {quoted}"'


def managed(item):
    cmd = item.get('command')
    return (item.get('type') == 'command' and item.get('statusMessage') == LABEL
            and isinstance(cmd, str) and '--config' in cmd and 'hooks-config.json' in cmd
            and '/memory/hook.py' in cmd.replace('\\', '/'))


def merge(document, handler):
    """Keep the order of unrelated handlers, including those in a mixed group."""
    result = copy.deepcopy(document)
    hooks = result.setdefault('hooks', {})
    if not isinstance(hooks, dict):
        raise ValueError('hooks.json requires a hooks object')
    for event in EVENTS:
        groups = hooks.get(event, [])
        if not isinstance(groups, list):
            raise ValueError(f'Invalid {event} hooks')
        output = []
        installed = False
        for group in groups:
            items = group.get('hooks') if isinstance(group, dict) else None
            if not isinstance(items, list) or not all(isinstance(item, dict) for item in items):
                raise ValueError(f'Invalid {event} hook group')
            keep = [item for item in items if not managed(item)]
            if len(keep) == len(items):
                output.append(group)
                continue
            if keep:
                output.append(dict(group, hooks=keep))
            if handler and not installed:
                output.append({'hooks': [handler]})
                installed = True
        if handler and not installed:
            output.append({'hooks': [handler]})
        if output:
            hooks[event] = output
        elif groups:
            del hooks[event]
    return result


def unique_keys(pairs):
    data = dict(pairs)
    if len(data) != len(pairs):
        raise ValueError('Duplicate JSON keys, refusing to discard configuration')
    return data


def load(path):
    if path.is_symlink():
        raise ValueError(f'Refusing to replace symlink: {path}')
    raw = path.read_bytes() if path.exists() else None
    data = json.loads(raw.decode('utf-8-sig'), object_pairs_hook=unique_keys) if raw is not None else {}
    if not isinstance(data, dict):
        raise ValueError(f'Expected JSON object: {path}')
    return raw, data


def save(path, data, previous):
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    tmp = None
    try:
        with tempfile.NamedTemporaryFile('w', encoding='utf8', dir=path.parent,
                                         prefix='.gpt-chan-', delete=False) as f:
            tmp = Path(f.name)
            json.dump(data, f, ensure_ascii=False, indent=2)
            f.write('\n')
            f.flush()
            os.fsync(f.fileno())
        if load(path)[0] != previous:
            raise ValueError(f'File changed while updating, retry: {path}')
        os.replace(tmp, path)
    finally:
        if tmp is not None:
            tmp.unlink(missing_ok=True)


def codex_cli(given=None, previous=None, *, windows=os.name == 'nt'):
    """Pin an absolute native path at setup. Never look up executables from a chat's cwd."""
    name = 'codex.exe' if windows else 'codex'

    def valid(path):
        return (path.is_absolute() and path.name.casefold() == name and path.is_file()
                and os.access(path, os.X_OK))

    if given is not None:
        path = Path(given).expanduser()
        if not valid(path):
            raise ValueError(f'--quota-cli 需要可执行的 {name} 绝对路径')
        return str(path)
    if previous and valid(Path(previous)):
        return previous
    # Ignore implicit Windows cwd and empty/relative entries in PATH.
    for entry in os.get_exec_path():
        folder = Path(entry.strip('"'))
        if folder.is_absolute() and folder.resolve() != Path.cwd().resolve() and valid(folder/name):
            return str(folder/name)
    return None


def add_options(parser):
    roots = parser.add_mutually_exclusive_group()
    roots.add_argument('--local-chats', action='store_true',
                       help='enable ordinary local conversations in all workspaces')
    roots.add_argument('--private-root', type=Path, action='append',
                       help='private directory, repeat to replace the full allowed list')
    roots.add_argument('--clear-private-roots', dest='private_root', action='store_const', const=[],
                       help='remove all directory-based opt-ins')
    parser.add_argument('--observe-quota', action=argparse.BooleanOptionalAction, default=None,
                        help='Record local memory counters and sample the shared Codex weekly limit')
    parser.add_argument('--quota-cli', type=Path, help='Absolute Codex CLI path for weekly sampling')
    parser.add_argument('--stage-dialogue',action=argparse.BooleanOptionalAction,default=None,
                        help='Stage eligible new prompt/final answer pairs in SQLite for morning review and authorized sync')
    parser.add_argument('--no-stop-retry',action='store_true',help=argparse.SUPPRESS)  # legacy no-op
    parser.add_argument('--memory-python', type=Path, help='Python executable for the memory hooks')
    parser.add_argument('--memory-store', type=Path, help='private .sqlite3 or legacy .json file outside Git and the skill')


def configure(args, home, skill, action='install', preview=False):
    home = home.expanduser().resolve()
    path = home / 'hooks.json'
    config = home / 'gpt-chan' / 'hooks-config.json'
    raw, old = load(path)
    checks = []
    handler = None
    if action != 'uninstall':
        config_raw, settings = load(config)
        new = dict(settings)
        new.pop('stop_retry',None)  # Never carry a continuation preference into a new deployment.
        meter = getattr(args, 'observe_quota', None)
        cli = getattr(args, 'quota_cli', None)
        if cli is not None:
            if meter is False:
                raise ValueError('--quota-cli conflicts with --no-observe-quota')
            meter = True
        if meter is not None:
            new['observe_quota'] = meter
        if new.get('observe_quota') is True and (action == 'install' or cli is not None):
            new['quota_cli'] = codex_cli(cli, settings.get('quota_cli'))
        elif meter is False:
            new.pop('quota_cli', None)
        stage=getattr(args,'stage_dialogue',None)
        if stage is not None and new.get('stage_dialogue') is not stage:
            new['stage_dialogue']=stage
            # In-flight replies cannot cross a change of consent.
            new['stage_generation']=secrets.token_hex(12)
        if getattr(args, 'deployment_mode', None):
            new['deployment_mode'] = args.deployment_mode
        if getattr(args, 'hold_for_restore', None) is not None:
            new['pending_restore'] = args.hold_for_restore
        if args.local_chats or args.private_root is not None:
            new['local_chats'] = args.local_chats
        roots = args.private_root
        if args.local_chats:
            roots = []
        if roots is None:
            roots = settings.get('private_roots', [])
        if not isinstance(roots, list) or not all(isinstance(p, (str, Path)) and str(p) for p in roots):
            raise ValueError('Invalid private_roots')
        roots = list(dict.fromkeys(Path(p).expanduser().resolve() for p in roots))
        for root in roots:
            if not root.is_dir() or root.parent == root:
                raise ValueError(f'Expected a specific private directory: {root}')
        new['private_roots'] = list(map(str, roots))
        # Never resolve a venv Python symlink to the base interpreter.
        python = Path(args.memory_python or settings.get('memory_python') or sys.executable).expanduser().absolute()
        if not python.is_file():
            raise ValueError(f'Python executable missing: {python}')
        new['memory_python'] = str(python)
        if args.memory_store or 'store' in settings:
            store = Path(args.memory_store or settings['store']).expanduser().resolve()
            if store.is_dir() or store.is_relative_to(skill.resolve()) or store.is_relative_to(SKILL.resolve()):
                raise ValueError('Choose a private file outside the skill')
            if any((p/'.git').exists() for p in store.parents):
                raise ValueError('Private memory cannot be stored in a Git working tree')
            new['store'] = str(store)
        hook = skill / 'memory' / 'hook.py'
        entry = SKILL / 'memory' / 'hook.py' if preview or args.dry_run else hook
        if not entry.is_file():
            raise ValueError(f'Memory hook missing: {entry}')
        handler = dict(type='command', command=command(python, hook, config),
                       statusMessage=LABEL, timeout=20)
        if new != settings:
            checks.append((config, new, config_raw))
    updated = merge(old, handler)
    if updated != old and (handler or 'hooks' in old):
        checks.append((path, updated, raw))
    if action == 'check':
        if checks:
            raise ValueError('Missing or outdated gpt-chan hooks. Run update.')
        if not preview:
            print(f'Configured {path} (review trust separately in /hooks)')
        return
    for file, content, before in checks:
        if not (preview or args.dry_run):
            save(file, content, before)
        if not preview:
            print('Would update' if args.dry_run else 'Updated', file)
    if not preview and not checks:
        print('No changes', path)
    if not preview and handler and not args.dry_run and not getattr(args, 'full_deployment', False):
        print('Review new or changed definitions in Codex /hooks. Trust is not modified.')
        if not new['private_roots'] and not new.get('local_chats'):
            print('No private roots. Only explicitly enabled sessions are eligible.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['install', 'update', 'check', 'uninstall'],
                        default='install', nargs='?')
    parser.add_argument('--codex-home', type=Path,
                        default=Path(os.getenv('CODEX_HOME') or Path.home() / '.codex'))
    parser.add_argument('--dry-run', action='store_true')
    add_options(parser)
    args = parser.parse_args()
    home = args.codex_home.expanduser().resolve()
    deployed = home / 'skills' / 'gpt-chan'
    skill = deployed if deployed.is_dir() and deployed.samefile(SKILL) else SKILL
    configure(args, home, skill, args.action)


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, TypeError) as exc:
        sys.exit(str(exc))
