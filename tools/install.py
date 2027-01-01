"""Install selected skills as direct children of the destination without overwriting."""

import argparse
import os
from pathlib import Path
import runpy
import shutil
import sys

from catalog import DEFAULT_DEST, IGNORE, ROOT, discover, status


def link(source, target):
    if os.name == 'nt':
        import _winapi
        _winapi.CreateJunction(str(source), str(target))
    else:
        target.symlink_to(source, target_is_directory=True)


def main():
    skills = discover()
    groups = {p.relative_to(ROOT).parts[0] for p in skills.values() if p.parent != ROOT}
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--skill', action='append', choices=sorted(skills), default=[])
    parser.add_argument('--group', action='append', choices=sorted(groups), default=[])
    parser.add_argument('--all', action='store_true', help='select every skill')
    parser.add_argument('--dest', type=Path, default=DEFAULT_DEST)
    parser.add_argument('--dry-run', action='store_true')
    parser.add_argument('--copy', action='store_true', help='make standalone copies instead of links')
    parser.add_argument('--with-memory', action='store_true',
                        help='install or update gpt-chan hooks under the skill destination parent')
    hooks = runpy.run_path(str(ROOT / 'gpt-chan/scripts/install_hooks.py'))
    hooks['add_options'](parser)
    args = parser.parse_args()
    if args.with_memory and not (args.all or 'gpt-chan' in args.skill):
        parser.error('--with-memory requires --skill gpt-chan or --all')
    if not args.with_memory and (args.local_chats or args.memory_python or args.memory_store
                                 or args.private_root is not None or args.no_stop_retry or args.stage_dialogue is not None):
        parser.error('memory options require --with-memory')
    if not (args.skill or args.group or args.all):
        parser.error('select --skill, --group or --all')
    dest = args.dest.expanduser().resolve()
    if dest == ROOT or ROOT in dest.parents:
        parser.error('choose a destination outside the source repository')

    # Check the whole selection before creating anything.
    pending = []
    for name, source in skills.items():
        if not (args.all or name in args.skill or source.relative_to(ROOT).parts[0] in args.group):
            continue
        target = dest / name
        state = status(source, target)
        if state == 'missing':
            pending.append((source, target))
        elif state in ('linked', 'copy'):
            print(f'Keep {state}: {target}')
        else:
            parser.error(f'{target}: {state}. Inspect or back it up before installing.')

    if args.with_memory:
        hooks['configure'](args, dest.parent, dest / 'gpt-chan', preview=True)
    for source, target in pending:
        operation = 'copy' if args.copy else 'link'
        if args.dry_run:
            print(f'Would {operation} {source} -> {target}')
            continue
        dest.mkdir(parents=True, exist_ok=True)
        if args.copy:
            shutil.copytree(source, target, ignore=shutil.ignore_patterns(*IGNORE, '*.pyc'))
        else:
            link(source, target)
        if status(source, target) != ('copy' if args.copy else 'linked'):
            raise OSError(f'Check incomplete {operation}: {target}')
        print(f'{operation} {source} -> {target}')
    if args.with_memory:
        hooks['configure'](args, dest.parent, dest / 'gpt-chan')


if __name__ == '__main__':
    try:
        main()
    except (OSError, TypeError, ValueError) as error:
        sys.exit(str(error))
