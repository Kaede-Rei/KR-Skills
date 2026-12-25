"""Validate the bundled Studio snapshot and its guides offline."""

import hashlib
import json
from pathlib import Path
import re
import struct
import sys
import unicodedata


ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / 'assets' / 'serialarm-studio'
RENDERER = ASSETS / 'renderer'
SCREENS = ASSETS / 'screenshots'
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
    documents = sorted(ROOT.glob('*.md')) + sorted((ROOT / 'references').rglob('*.md'))
    documents += sorted((ROOT / 'tests').rglob('*.md'))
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


def main():
    manifest = json.loads((ASSETS / 'reference.json').read_text(encoding='utf-8'))
    require(manifest['ref'] == 'refs/heads/main', 'Studio must track main')
    require(manifest['repository'] == 'https://github.com/Kaede-Rei/SerialArm-Core.git', 'Unexpected repository')
    snapshot = manifest['snapshot_commit']
    require(re.fullmatch('[a-f0-9]{40}', snapshot), 'Invalid sample provenance')
    check_assets(RENDERER, manifest['renderer'])
    check_windows(manifest['renderer'])
    check_assets(SCREENS, manifest['screens'])
    check_guides()
    index = (ROOT / 'references/source/screens.md').read_text(encoding='utf-8')
    linked = set(re.findall(r'\(\.\./\.\./assets/serialarm-studio/screenshots/([^()]+\.png)\)', index))
    require(linked == set(manifest['screens']), f'Screen index mismatch: {sorted(linked ^ set(manifest["screens"]))}')
    print(f'Bundled sample {snapshot}: {len(manifest["renderer"])} files, both CSS cascades and {len(linked)} screenshots verified')

    print('Offline samples only; main has not been checked')


if __name__ == '__main__':
    try:
        main()
    except (OSError, KeyError, ValueError, TypeError) as error:
        sys.exit(f'Invalid Studio snapshot: {error}')
