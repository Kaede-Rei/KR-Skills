"""Deploy gpt-chan. Cloud access and first download require explicit options."""
import argparse
import os
from pathlib import Path
import subprocess
import sys
import venv

import install_hooks
import install_profile
import install_studio
import readiness

SKILL = Path(__file__).resolve().parents[1]


def python_for(args, home, old):
    root = home / 'gpt-chan' / 'runtime'
    managed = root / ('Scripts/python.exe' if os.name == 'nt' else 'bin/python')
    upgrade = (old.get('deployment_mode') == 'local' and not args.local_only)
    if args.memory_python or (old.get('memory_python') and not upgrade):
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
    probe = 'import sys,sqlite3; assert sys.version_info >= (3, 12) and sqlite3.sqlite_version_info >= (3,24)'
    if subprocess.run([*interpreter,'-c',probe],capture_output=True).returncode:
        raise ValueError('需要 Python 3.12+ 并启用标准库 sqlite3，SQLite 版本至少 3.24')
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
    args.full_deployment = True
    # Fresh personal full deployment only. Preserve explicit choices on updates.
    if (not old and args.local_chats and not args.local_only and not args.check
            and not args.uninstall and args.observe_quota is None):
        args.observe_quota = True
    if args.check or args.uninstall:
        # A check follows the installed mode when no cloud action was requested.
        if old.get('deployment_mode') == 'local' and not (args.check_cloud or args.restore_first):
            args.local_only = True
    else:
        if args.local_only:
            args.deployment_mode = 'local'
        elif not old or old.get('deployment_mode') == 'local':
            args.deployment_mode = 'cloud'
        if args.start_empty:
            args.hold_for_restore = False
        elif not old and not args.local_only:
            args.hold_for_restore = True
    python, root = python_for(args, home, old)
    action = 'check' if args.check else 'uninstall' if args.uninstall else 'install'
    # Emit a write receipt before any subsequent cloud check can fail.
    def report_profile(message):
        print(message, flush=True)

    install_profile.configure(home, target, python, action=action, dry_run=True,
                              report=report_profile if args.dry_run or args.check else None)
    # Validate hook groups and paths before creating a link or installing packages.
    args.memory_python = python if python.exists() else Path(sys.executable)
    install_hooks.configure(args, home, target, action=action, preview=True)
    if not args.uninstall and not args.dry_run:
        prepare(python, root, args)
        # Check real imports, storage and review protocol before changing rules or Hooks.
        subprocess.run([str(python), '-I', '-B', '-X', 'utf8', str(SKILL / 'scripts/check_cycle.py')],
                       check=True)
        if args.restore_first and old and not args.check:
            store = args.memory_store or old.get('store')
            current = readiness.memory_command(home, python, store, 'status')
            if readiness.eligible(current):
                args.hold_for_restore = True
            elif not current['has_sync_state']:
                raise ValueError('本地已有记录、候选、删除标记或旧库，不能覆盖。原设置保持不变')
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
        install_profile.configure(home, target, python, action=action, report=report_profile)
    install_studio.configure(home, target, python, action, args.dry_run)
    if args.uninstall:
        print('The skill, local settings, Python environment and data are preserved.')
    else:
        print('Skill', target)
        print('Memory interpreter', python)
        if args.dry_run:
            meter = old.get('observe_quota') if args.observe_quota is None else args.observe_quota
            if meter or args.quota_cli:
                print('额度观测 · 仅本机计数' if args.local_only else
                      '额度观测 · 本机计数与 Codex 周额度只读采样 · 不调用模型 · 关闭用 --no-observe-quota')
            else:
                print('额度观测 · 未开启 · 可加 --observe-quota')
            staging=old.get('stage_dialogue') is True if args.stage_dialogue is None else args.stage_dialogue
            if staging:
                print('对话暂存 · 已选择开启 · SQLite 合格私聊双方正文随已有授权同步，06:00 后回看，Stop 不自动续行')
            else:
                print('按需选记 · SQLite 私聊 · 无新增无需回执，Stop 不自动续行，原窗口随新消息回看')
                print('对话暂存 · 未开启 · 仅在本人授权后添加 --stage-dialogue')
            print('仅预演，不连接 Dropbox，不读取或写入记忆库')
        else:
            readiness.inspect_deployment(args, home, python)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--codex-home', type=Path,
                        default=Path(os.getenv('CODEX_HOME') or Path.home() / '.codex'))
    parser.add_argument('--local-only', action='store_true', help='no Dropbox packages required')
    parser.add_argument('--upgrade-local', action='store_true', help='verify and migrate the local JSON library to SQLite')
    parser.add_argument('--enable-auto', action='store_true', help='after --restore-first allow future automatic sync')
    parser.add_argument('--check-cloud', action='store_true', help='verify access and snapshot read-only')
    parser.add_argument('--connect', metavar='APP_KEY', help='pair this device in your browser')
    initial = parser.add_mutually_exclusive_group()
    initial.add_argument('--restore-first', action='store_true', help='wait for and restore a cloud snapshot into a fresh store')
    initial.add_argument('--start-empty', action='store_true', help='skip the initial wait, never clear existing data')
    action = parser.add_mutually_exclusive_group()
    action.add_argument('--dry-run', action='store_true')
    action.add_argument('--check', action='store_true')
    action.add_argument('--uninstall', action='store_true', help='remove managed rules, hooks and Studio shortcut')
    install_hooks.add_options(parser)
    args = parser.parse_args()
    if (args.upgrade_local or args.enable_auto) and (args.check or args.uninstall):
        parser.error('Migration and automatic sync require deployment')
    if args.enable_auto and not args.restore_first:
        parser.error('--enable-auto requires --restore-first')
    if args.connect is not None:
        import re
        if not re.fullmatch(r'[A-Za-z0-9_-]+', args.connect):
            parser.error('Invalid Dropbox App key')
        if args.check or args.uninstall:
            parser.error('--connect requires deployment')
    if (args.connect or args.restore_first or args.check_cloud) and (args.local_only or args.uninstall):
        parser.error('Cloud options cannot be used with --local-only or --uninstall')
    deploy(args)


if __name__ == '__main__':
    try:
        main()
    except (OSError, TypeError, ValueError, subprocess.CalledProcessError) as exc:
        sys.exit(str(exc))
