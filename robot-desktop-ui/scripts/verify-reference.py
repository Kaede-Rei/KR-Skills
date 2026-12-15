"""Check the bundled Studio reference, optionally against a local Git object database."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import struct
import subprocess
import unicodedata


ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / 'assets'
RENDERER = ASSETS / 'renderer'
SCREENS = ASSETS / 'studio-main'
UPSTREAM = 'apps/launcher/renderer/'
WINDOWS = {'main-window.css': 'index.html', 'gain-window.css': 'gain-live.html'}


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


def compare_git(repo, revision, files):
    def git(*args):
        return subprocess.check_output(['git', '-C', repo, *args])

    tree = git('ls-tree', '-r', '--name-only', f'{revision}:{UPSTREAM.rstrip("/")}').decode().splitlines()
    missing = set(tree).difference(files)
    require(not missing, f'Missing Studio sources: {sorted(missing)}')

    for name in files:
        if name in WINDOWS:
            continue
        source = UPSTREAM + name
        if name == 'LICENSE':
            source = name
        elif name.startswith('licenses/'):
            source = 'packaging/linux/' + name
        expected = git('show', f'{revision}:{source}')
        require((RENDERER / name).read_bytes() == expected, f'Studio source mismatch: {name}')
    print(f'{len(tree)} tracked renderer files and additional licenses match Git')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('repo', nargs='?', type=Path, help='SerialArm-Core checkout containing the pinned commit')
    args = parser.parse_args()
    manifest = json.loads((ASSETS / 'reference.json').read_text(encoding='utf-8'))
    revision = manifest['commit']
    require(re.fullmatch('[a-f0-9]{40}', revision), 'Invalid Git revision')
    require(revision in (ROOT / 'references/sources.md').read_text(encoding='utf-8'), 'Source revision mismatch')
    require(revision[:7] in (ROOT / 'SKILL.md').read_text(encoding='utf-8'), 'Skill revision mismatch')
    check_assets(RENDERER, manifest['renderer'])
    check_windows(manifest['renderer'])
    check_assets(SCREENS, manifest['screens'])
    check_guides()
    index = (ROOT / 'references/screens.md').read_text(encoding='utf-8')
    linked = set(re.findall(r'\(\.\./assets/studio-main/([^()]+\.png)\)', index))
    require(linked == set(manifest['screens']), f'Screen index mismatch: {sorted(linked ^ set(manifest["screens"]))}')
    print(f'{revision}: {len(manifest["renderer"])} reference files, both CSS cascades and {len(linked)} indexed screenshots verified')
    if args.repo:
        compare_git(args.repo, revision, manifest['renderer'])


if __name__ == '__main__':
    main()
