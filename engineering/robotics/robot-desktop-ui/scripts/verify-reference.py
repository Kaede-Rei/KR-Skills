"""Read the latest SerialArm-Core main independently of the bundled snapshot."""

import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile


ROOT = Path(__file__).resolve().parents[1]
UPSTREAM = 'https://github.com/Kaede-Rei/SerialArm-Core.git'
MAIN = 'refs/heads/main'
MANIFEST = ROOT / 'assets/serialarm-studio/reference.json'
LAUNCHER = 'apps/launcher'
WINDOWS = {'main-window.css': 'index.html', 'gain-window.css': 'gain-live.html'}
LICENSES = {'LICENSE': 'LICENSE', 'licenses/kudu.txt': 'packaging/linux/licenses/kudu.txt',
            'licenses/lucide.txt': 'packaging/linux/licenses/lucide.txt'}


def require(condition, message):
    if not condition:
        raise SystemExit(message)


def git(repo, *args, timeout=90):
    result = subprocess.run(['git', '-C', repo, *args], capture_output=True, check=True,
                            env={**os.environ, 'GIT_TERMINAL_PROMPT': '0'}, timeout=timeout)
    return result.stdout


def find_repo(requested):
    location = requested or os.environ.get('SERIALARM_REPO')
    if location:
        repo = Path(location).expanduser().resolve()
        require(repo.is_dir(), f'SerialArm-Core checkout not found: {repo}')
        return repo
    default = Path.home() / 'AgroTech/repos/SerialArm-Core/SerialArm-Core'
    return default if (default / '.git').exists() else None


def resolve_main(repo, local_only, temporary):
    ref = MAIN
    remote_repo = temporary / 'upstream.git'

    def read_main(directory):
        return git(directory, 'rev-parse', '--verify', f'{ref}^{{commit}}').decode().strip()

    def clone_main(url, *, history=False):
        depth = [] if history else ['--depth=1']
        git(repo or temporary, 'clone', '--bare', '--single-branch', '--no-tags',
            '--branch', ref.removeprefix('refs/heads/'), *depth, '--', url, remote_repo)
        return read_main(remote_repo)

    if not repo:
        require(not local_only, 'No local SerialArm-Core checkout; set SERIALARM_REPO')
        return remote_repo, clone_main(UPSTREAM), 'upstream main'

    check_remote = not local_only and b'origin' in git(repo, 'remote').splitlines()
    try:
        local = read_main(repo)
    except subprocess.CalledProcessError:
        require(check_remote, 'Local refs/heads/main is missing; cannot substitute HEAD')
        url = git(repo, 'remote', 'get-url', 'origin').decode().strip()
        return remote_repo, clone_main(url), 'origin/main, no local main'
    if not check_remote:
        return repo, local, 'local main only, remote not checked'
    try:
        tip = git(repo, 'ls-remote', '--exit-code', '--refs', 'origin', ref, timeout=15)
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as error:
        if isinstance(error, subprocess.CalledProcessError) and error.returncode == 2:
            raise SystemExit('origin has no refs/heads/main; use --local to select local main')
        return repo, local, 'local main only, remote unavailable'
    remote = tip.split()[0].decode()
    if remote == local:
        return repo, local, 'local main = origin/main'
    try:
        git(repo, 'cat-file', '-e', f'{remote}^{{commit}}')
        history = repo
    except subprocess.CalledProcessError:
        url = git(repo, 'remote', 'get-url', 'origin').decode().strip()
        remote = clone_main(url, history=True)
        history = remote_repo
    try:
        base = git(history, 'merge-base', local, remote).decode().strip()
    except subprocess.CalledProcessError:
        base = None
    if base == remote:
        return repo, local, 'local main ahead of origin/main'
    if base == local:
        return history, remote, 'origin/main ahead of local main'
    raise SystemExit(f'Cannot order local main {local} and origin/main {remote}; '
                     'check for divergence or shallow history before choosing a source')


def check_main(repo, revision, output):
    archive = git(repo, 'archive', '--format=tar', f'{revision}:{LAUNCHER}')
    with tarfile.open(fileobj=io.BytesIO(archive)) as source:
        require(all(item.isfile() or item.isdir() for item in source), 'Unexpected link in launcher tree')
        output.mkdir(mode=0o700)
        source.extractall(output, filter='data')
    renderer = output / 'renderer'
    require(renderer.is_dir(), f'No renderer under {LAUNCHER} at {revision}')
    require((renderer / 'index.html').is_file(), 'Studio main window not found')
    files = {path.relative_to(renderer).as_posix(): path for path in renderer.rglob('*') if path.is_file()}
    print(f'Exported {len(files)} tracked renderer files')
    # Historical assets are optional. Never use them to select or reject main.
    try:
        compare_snapshot(repo, revision, files)
    except (OSError, KeyError, TypeError, ValueError, subprocess.SubprocessError) as error:
        print(f'Snapshot comparison unavailable ({type(error).__name__}). Use main.', file=sys.stderr)


def compare_snapshot(repo, revision, files):
    manifest = json.loads(MANIFEST.read_text(encoding='utf-8'))
    hashes = manifest['renderer']
    if not isinstance(hashes, dict) or not isinstance(manifest['snapshot_commit'], str):
        raise ValueError('Invalid snapshot manifest')
    names = set(hashes) - WINDOWS.keys() - LICENSES.keys()
    changes = files.keys() ^ names
    for name in files.keys() & names:
        if hashlib.sha256(files[name].read_bytes()).hexdigest() != hashes[name]:
            changes.add(name)
    if revision != manifest['snapshot_commit']:
        print('Different snapshot: use main for design and motion. Screenshots are historical only.')
    else:
        for name, source in LICENSES.items():
            if hashlib.sha256(git(repo, 'show', f'{revision}:{source}')).hexdigest() != hashes[name]:
                changes.add(name)
    print('Differences from snapshot manifest:', ', '.join(sorted(changes)) or 'none')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('repo', nargs='?', type=Path, help='SerialArm-Core checkout, defaults to SERIALARM_REPO or the local installation')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--snapshot-only', action='store_true', help='check bundled samples offline without resolving main')
    mode.add_argument('--local', action='store_true', help='use only the local refs/heads/main')
    parser.add_argument('--export', type=Path, help='read the selected commit into a new launcher directory')
    args = parser.parse_args()
    if args.snapshot_only and (args.repo or args.export):
        parser.error('--snapshot-only does not accept a checkout or export directory')
    if args.snapshot_only:
        script = Path(__file__).with_name('verify-assets.py')
        sys.exit(subprocess.call([sys.executable, '-B', str(script)]))
    with tempfile.TemporaryDirectory(prefix='studio-main-') as directory:
        temporary = Path(directory)
        repo, revision, source = resolve_main(find_repo(args.repo), args.local, temporary)
        print(f'SerialArm-Core main: {revision} ({source})')
        check_main(repo, revision, args.export or temporary / 'launcher')
        if args.export:
            print(f'Launcher from main: {args.export.resolve()}')


if __name__ == '__main__':
    try:
        main()
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as error:
        sys.exit(f'Cannot resolve Studio main: git {error.cmd[3]} failed; check repository, branch and network')
    except (OSError, tarfile.TarError) as error:
        sys.exit(str(error))
