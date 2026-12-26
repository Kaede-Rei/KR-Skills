"""Deploy a personal gpt-chan checkout on Windows or Linux. No memory transfers."""
import argparse
import os
from pathlib import Path
import subprocess
import sys
import venv

import install_hooks
import install_profile

SKILL = Path(__file__).resolve().parents[1]


def python_for(args, home, old):
    root = home / 'gpt-chan' / 'runtime'
    managed = root / ('Scripts/python.exe' if os.name == 'nt' else 'bin/python')
    if args.memory_python or old.get('memory_python'):
        # Calling resolve() on a Linux venv symlink loses its packages.
        python = Path(args.memory_python or old['memory_python']).expanduser().absolute()
        if python == managed:
            return managed, root
        if not python.is_file() and not args.uninstall:
            raise ValueError('Missing interpreter. Supply --memory-python to change it.')
        return python, None
    if args.local_only:
        return Path(sys.executable), None
    return managed, root


def prepare(python, root, args):
    if not python.is_file():
        if args.check or not root:
            raise ValueError('Missing gpt-chan runtime')
        if root.is_symlink() or root.is_junction() or (root.exists() and any(root.iterdir())):
            raise ValueError('Refusing to replace an existing runtime directory')
        venv.create(root, with_pip=True)
    # An explicitly selected interpreter must never silently receive packages.
    interpreter = [str(python), '-I', '-B', '-X', 'utf8']
    probe = 'import sys; assert sys.version_info >= (3, 12)'
    if not args.local_only:
        probe += ('; import dropbox,keyring; from importlib.metadata import version;'
                  ' assert version("dropbox").split(".")[0]=="12";'
                  ' assert version("keyring").split(".")[0] in ("25","26")')
    command = [*interpreter, '-c', probe]
    if subprocess.run(command, capture_output=True).returncode:
        if args.check or args.local_only or not root:
            raise ValueError('Check Python 3.12+ and requirements-dropbox.txt for the chosen interpreter')
        subprocess.run([*interpreter, '-m', 'pip', 'install', '--disable-pip-version-check',
                        '-r', str(SKILL / 'memory/requirements-dropbox.txt')], check=True)
        subprocess.run(command, check=True)


def deploy(args):
    if sys.version_info < (3, 12):
        raise ValueError('Python 3.12+ required')
    home = args.codex_home.expanduser().resolve()
    target = home / 'skills/gpt-chan'
    if home.is_relative_to(SKILL):
        raise ValueError('Codex home must be outside the skill')
    linked = target.is_dir() and target.samefile(SKILL)
    if not linked and (os.path.lexists(target) or args.check or args.uninstall):
        raise ValueError('Check the existing skill location before proceeding: ' + str(target))
    _, old = install_hooks.load(home / 'gpt-chan/hooks-config.json')
    python, root = python_for(args, home, old)
    action = 'check' if args.check else 'uninstall' if args.uninstall else 'install'
    if install_profile.configure(home, target, python, action=action, dry_run=True):
        print('Would update' if args.dry_run else 'Preparing', home / 'AGENTS.md')
    # Validate hook groups and paths before creating a link or installing packages.
    args.memory_python = python if python.exists() else Path(sys.executable)
    install_hooks.configure(args, home, target, action=action, preview=True)
    if not args.uninstall and not args.dry_run:
        prepare(python, root, args)
    if not linked and not args.dry_run:
        target.parent.mkdir(parents=True, exist_ok=True)
        if os.name == 'nt':
            import _winapi
            _winapi.CreateJunction(str(SKILL), str(target))
        else:
            target.symlink_to(SKILL, target_is_directory=True)
    if args.dry_run and not python.exists():
        print('Would prepare', python)
        args.memory_python = Path(sys.executable)
    else:
        args.memory_python = python
    install_hooks.configure(args, home, target, action=action)
    if not args.dry_run and not args.check:
        if install_profile.configure(home, target, python, action=action):
            print('Updated', home / 'AGENTS.md')
    if args.uninstall:
        print('The skill, local settings, Python environment and data are preserved.')
    else:
        print('Skill', target)
        print('Memory interpreter', python)
        print('No Dropbox connection or data transfer was requested.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--codex-home', type=Path,
                        default=Path(os.getenv('CODEX_HOME') or Path.home() / '.codex'))
    parser.add_argument('--local-only', action='store_true', help='no Dropbox packages required')
    action = parser.add_mutually_exclusive_group()
    action.add_argument('--dry-run', action='store_true')
    action.add_argument('--check', action='store_true')
    action.add_argument('--uninstall', action='store_true', help='remove managed rules and hooks only')
    install_hooks.add_options(parser)
    deploy(parser.parse_args())


if __name__ == '__main__':
    try:
        main()
    except (OSError, TypeError, ValueError, subprocess.CalledProcessError) as exc:
        sys.exit(str(exc))
