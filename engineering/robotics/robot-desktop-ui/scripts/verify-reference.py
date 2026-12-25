"""Resolve SerialArm-Core main and check the provenance of the bundled Studio samples."""

import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import re
import struct
import subprocess
import sys
import tarfile
import tempfile
import unicodedata


ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / 'assets'
RENDERER = ASSETS / 'renderer'
SCREENS = ASSETS / 'studio-main'
LAUNCHER = 'apps/launcher'
WINDOWS = {'main-window.css': 'index.html', 'gain-window.css': 'gain-live.html'}
LICENSES = {'LICENSE': 'LICENSE', 'licenses/kudu.txt': 'packaging/linux/licenses/kudu.txt',
            'licenses/lucide.txt': 'packaging/linux/licenses/lucide.txt'}


def require(condition, message):
    if not condition:
        raise SystemExit(message)


def check_assets(directory, inventory):
    files = {path.relative_to(directory).as_posix() for path in directory.rglob('*') if path.is_file()}
    difference = files.symmetric_difference(inventory)
    require(not difference, f'{directory.name}: unexpected or missing files: {sorted(difference)}')
    for name, expected in inventory.items():
        data = (directory / name).read_bytes()
        actual = hashlib.sha256(data).hexdigest()
        if directory == SCREENS:
            require(len(data) >= 24 and data[:16] == b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR', f'Invalid PNG: {name}')
            width, height = struct.unpack('>II', data[16:24])
            actual = f'{width}x{height} {actual}'
        require(actual == expected, f'Asset mismatch: {name}')


def check_windows(files):
    for name, entry in WINDOWS.items():
        html = (RENDERER / entry).read_text(encoding='utf-8')
        css = re.findall(r'<link rel="stylesheet" href="([^/"]+\.css)">', html)
        require(css and all(sheet in files for sheet in css), f'Missing stylesheets: {name}')
        expected = ''.join(f'@import url("{sheet}");\n' for sheet in css).encode()
        require((RENDERER / name).read_bytes() == expected, f'Stylesheet order mismatch: {entry}')


def check_guides():
    documents = sorted(ROOT.glob('*.md')) + sorted((ROOT / 'references').glob('*.md'))
    link = re.compile(r'\[([^\]]+)\]\(([^)]+)\)')
    for path in documents:
        code = False
        for number, line in enumerate(path.read_text(encoding='utf-8').splitlines(), 1):
            if line.lstrip().startswith('```'):
                code = not code
                continue
            if code or re.fullmatch(r'[ |:\-]*', line):
                continue
            location = f'{path.relative_to(ROOT)}:{number}'
            for _, url in link.findall(line):
                if '://' in url:
                    continue
                name, _, section = url.partition('#')
                target = (path.parent / name).resolve() if name else path
                require(ROOT in target.parents and target.is_file(), f'{location}: missing local file {url}')
                if section:
                    headings = re.findall(r'^#+ (.+)$', target.read_text(encoding='utf-8'), re.M)
                    require(section in headings, f'{location}: missing section {url}')
            text = link.sub(r'\1', line).rstrip(' |`*')
            require('\u3002' not in text, f'{location}: Chinese full stop in guide')
            require(not text or not unicodedata.category(text[-1]).startswith('P'),
                    f'{location}: trailing punctuation in guide')
        require(not code, f'{path.name}: unclosed code block')
    print(f'{len(documents)} guides checked for local links and punctuation')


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


def resolve_main(manifest, repo, local_only, temporary):
    ref = manifest['ref']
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
        return remote_repo, clone_main(manifest['repository']), 'upstream main'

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


def check_main(manifest, repo, revision, output):
    archive = git(repo, 'archive', '--format=tar', f'{revision}:{LAUNCHER}')
    with tarfile.open(fileobj=io.BytesIO(archive)) as source:
        require(all(item.isfile() or item.isdir() for item in source), 'Unexpected link in launcher tree')
        output.mkdir(mode=0o700)
        source.extractall(output, filter='data')
    renderer = output / 'renderer'
    require(renderer.is_dir(), f'No renderer under {LAUNCHER} at {revision}')
    files = {path.relative_to(renderer).as_posix(): path for path in renderer.rglob('*') if path.is_file()}
    bundled = set(manifest['renderer']) - WINDOWS.keys() - LICENSES.keys()
    changes = files.keys() ^ bundled
    for name in files.keys() & bundled:
        if files[name].read_bytes() != (RENDERER / name).read_bytes():
            changes.add(name)
    if revision != manifest['snapshot_commit']:
        print('Different snapshot: use main for design and motion; bundled screenshots are historical only')
        print('Renderer differences:', ', '.join(sorted(changes)) or 'none')
        return
    require(not changes, f'Studio source mismatch: {sorted(changes)}')
    for name, source in LICENSES.items():
        require((RENDERER / name).read_bytes() == git(repo, 'show', f'{revision}:{source}'),
                f'Studio license mismatch: {name}')
    print(f'{len(files)} tracked renderer files and additional licenses match main')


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
    manifest = json.loads((ASSETS / 'reference.json').read_text(encoding='utf-8'))
    require(manifest['ref'] == 'refs/heads/main', 'Studio must track main')
    snapshot = manifest['snapshot_commit']
    require(re.fullmatch('[a-f0-9]{40}', snapshot), 'Invalid sample provenance')
    check_assets(RENDERER, manifest['renderer'])
    check_windows(manifest['renderer'])
    check_assets(SCREENS, manifest['screens'])
    check_guides()
    index = (ROOT / 'references/screens.md').read_text(encoding='utf-8')
    linked = set(re.findall(r'\(\.\./assets/studio-main/([^()]+\.png)\)', index))
    require(linked == set(manifest['screens']), f'Screen index mismatch: {sorted(linked ^ set(manifest["screens"]))}')
    print(f'Bundled sample {snapshot}: {len(manifest["renderer"])} files, both CSS cascades and {len(linked)} screenshots verified')
    if args.snapshot_only:
        print('Offline samples only; main has not been checked')
        return
    with tempfile.TemporaryDirectory(prefix='studio-main-') as directory:
        temporary = Path(directory)
        repo, revision, source = resolve_main(manifest, find_repo(args.repo), args.local, temporary)
        print(f'SerialArm-Core main: {revision} ({source})')
        check_main(manifest, repo, revision, args.export or temporary / 'launcher')
        if args.export:
            print(f'Launcher from main: {args.export.resolve()}')


if __name__ == '__main__':
    try:
        main()
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as error:
        sys.exit(f'Cannot resolve Studio main: git {error.cmd[3]} failed; check repository, branch and network')
    except (OSError, tarfile.TarError) as error:
        sys.exit(str(error))
