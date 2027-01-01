"""Deploy all KR-Skills and the personal gpt-chan profile on one Windows or Linux host."""
import argparse
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

from catalog import DEFAULT_DEST, ROOT, discover
from doctor import aliases


# Do not let a sparse checkout redefine what --all means.
SKILLS = (
    'collaboration/advisor-message',
    'collaboration/project-management',
    'engineering/embedded/mcu-c-architecture',
    'engineering/robotics/robot-desktop-ui',
    'gpt-chan',
    'research/paper-deep-read',
    'workflow/mini-step-plan',
    'workflow/repo-analysis-intake',
    'workflow/super-productivity',
)


def inventory(root):
    found = discover(root)
    paths = {path.relative_to(root).as_posix() for path in found.values()}
    missing = set(SKILLS) - paths
    extra = paths - set(SKILLS)
    if missing:
        raise ValueError('Incomplete KR-Skills checkout. Missing: ' + ', '.join(sorted(missing)))
    if extra:
        raise ValueError('Review unlisted skills before deployment: ' + ', '.join(sorted(extra)))
    for path in found.values():
        if not (path / 'agents/openai.yaml').is_file():
            raise ValueError(f'Incomplete skill: {path}')
    # Also catch sparse checkouts retaining the entry points but omitting scripts/assets.
    if (root / '.git').exists() and shutil.which('git'):
        listing = subprocess.check_output(
            ['git', '--no-optional-locks', '-C', str(root), 'ls-files', '-t', '-z', '--', *SKILLS, 'tools'],
            env=dict(os.environ, GIT_NO_LAZY_FETCH='1', GIT_TERMINAL_PROMPT='0'))
        for item in listing.split(b'\0'):
            if item:
                path = item[2:].decode('utf-8')
                if item.startswith(b'S ') or not (root / path).is_file():
                    raise ValueError(f'Incomplete checkout. Check tracked file: {path}')
    return found


def optional_checks():
    """Check file presence only. No requests, account access, bridge messages or API probes."""
    git = '已找到 Git' if shutil.which('git') else '未在 PATH 找到 Git'
    marker = Path.home() / 'SP-Agent/kr-sp-agent-v1.json'
    bridge = '发现本机桥接标记' if marker.is_file() else '未发现本机桥接标记'
    print('\n可选功能仅检查本机文件，未验证账号与服务')
    print(f'- SP {bridge}。桌面端启用本机 REST API 后，用 sp.py status 检查。'
          '补记另需本人审阅插件并验证 bridge status')
    print(f'- 机器人界面参考已随包提供。{git}，使用时再核对 SerialArm-Core main')
    print('- 飞书身份、项目入口与 04 声线素材按需在本机核对，本次未接入')


def run(home, script, *options):
    # Explicitly pass both the target argument and environment. Never inherit another home.
    subprocess.run([sys.executable, '-B', '-X', 'utf8', str(ROOT / script), *options],
                   env=dict(os.environ, CODEX_HOME=str(home)), check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--codex-home', type=Path, default=DEFAULT_DEST.parent)
    parser.add_argument('--connect', metavar='APP_KEY', help='authorize Dropbox during deployment only')
    parser.add_argument('--check-cloud', action='store_true',
                        help='explicitly check the Dropbox snapshot during the final verification')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--dry-run', action='store_true', help='preview without installing')
    mode.add_argument('--check', action='store_true', help='verify installed links, rules and hooks')
    mode.add_argument('--uninstall', action='store_true', help='remove managed rules and hooks only')
    profile_options = parser.add_argument_group('gpt-chan')
    source = profile_options.add_mutually_exclusive_group()
    source.add_argument('--restore-first', action='store_true', help='wait for a cloud restore')
    source.add_argument('--start-empty', action='store_true', help='start without a cloud restore')
    profile_options.add_argument('--local-only', action='store_true', help='skip Dropbox dependencies')
    profile_options.add_argument('--stage-dialogue',action=argparse.BooleanOptionalAction,default=None,
                                 help='Enable or disable private dialogue staging on this device')
    profile_options.add_argument('--observe-quota',action=argparse.BooleanOptionalAction,default=None,
                                 help='Collect local memory counts and read the weekly Codex limit')
    profile_options.add_argument('--quota-cli',metavar='PATH')
    profile_options.add_argument('--no-stop-retry',action='store_true',help=argparse.SUPPRESS)
    profile_options.add_argument('--upgrade-local', action='store_true', help='migrate local JSON to SQLite')
    profile_options.add_argument('--enable-auto', action='store_true', help='allow future sync after --restore-first')
    profile_options.add_argument('--memory-python', metavar='PATH')
    profile_options.add_argument('--memory-store', metavar='PATH')
    scope = profile_options.add_mutually_exclusive_group()
    scope.add_argument('--local-chats', action='store_true')
    scope.add_argument('--private-root', action='append', default=[], metavar='PATH')
    scope.add_argument('--clear-private-roots', action='store_true')
    args = parser.parse_args()
    if (args.upgrade_local or args.enable_auto) and (args.check or args.uninstall):
        parser.error('Migration and automatic sync require deployment')
    if args.enable_auto and not args.restore_first:
        parser.error('--enable-auto requires --restore-first')
    if args.connect is not None:
        if not re.fullmatch(r'[A-Za-z0-9_-]+', args.connect):
            parser.error('Invalid Dropbox App key format')
        if args.check or args.uninstall or args.local_only:
            parser.error('--connect requires deployment with Dropbox support')
    if args.check_cloud and (args.uninstall or args.dry_run):
        parser.error('--check-cloud requires a full deployment or --check')
    if args.check_cloud and args.local_only:
        parser.error('--check-cloud cannot be used with --local-only')
    if sys.version_info < (3, 12):
        parser.error('Python 3.12+ required')
    home = args.codex_home.expanduser().resolve()
    dest = home / 'skills'
    if home.is_relative_to(ROOT) or dest.resolve().is_relative_to(ROOT):
        parser.error('Choose a Codex home outside this repository')
    profile = ['gpt-chan/scripts/deploy.py', '--codex-home', str(home)]
    if args.stage_dialogue is not None:
        profile.append('--stage-dialogue' if args.stage_dialogue else '--no-stage-dialogue')
    if args.observe_quota is not None:
        profile.append('--observe-quota' if args.observe_quota else '--no-observe-quota')
    if args.quota_cli:
        profile.extend(['--quota-cli', args.quota_cli])
    if args.no_stop_retry:
        profile.append('--no-stop-retry')
    for flag in ('local_only', 'local_chats', 'clear_private_roots', 'restore_first', 'start_empty'):
        if getattr(args, flag):
            profile.append('--' + flag.replace('_', '-'))
    for key in ('memory_python', 'memory_store'):
        if getattr(args, key) is not None:
            profile.extend(['--' + key.replace('_', '-'), getattr(args, key)])
    for path in args.private_root:
        profile.extend(['--private-root', path])
    if args.uninstall:
        run(home, *profile, '--uninstall')
        return

    skills = inventory(ROOT)
    duplicates = sorted(aliases(dest, skills))
    if duplicates:
        raise ValueError(f'Unexpected additional entry: {duplicates[0]}')
    install = ('tools/install.py', '--dest', str(dest), '--all')
    if not args.check:
        print(f'预演 {len(skills)} 项技能与 gpt-chan 配置 → {home}', flush=True)
        run(home, *install, '--dry-run')
        changes = [flag for flag, enabled in (('--upgrade-local',args.upgrade_local),('--enable-auto',args.enable_auto)) if enabled]
        run(home, *profile, *changes, '--dry-run')
        if args.dry_run:
            print('仅完成预演，未部署')
            return
        # Prepare the runtime before installing unrelated links. A failed dependency
        # install must not leave the other eight skills enabled unexpectedly.
        connect = ['--connect', args.connect] if args.connect else []
        run(home, *profile, *connect, *changes)
        run(home, *install)
    run(home, 'tools/doctor.py', '--dest', str(dest), '--require-all')
    check = ['--check', '--check-cloud'] if args.check_cloud else ['--check']
    run(home, *profile, *check)
    print(f'已核对 {len(skills)} 项技能入口和 gpt-chan 配置')
    optional_checks()


if __name__ == '__main__':
    try:
        main()
    except subprocess.CalledProcessError as exc:
        sys.exit(exc.returncode)
    except (OSError, ValueError) as exc:
        sys.exit(str(exc))
