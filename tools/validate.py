"""Check the repository offline, including links, skill metadata and bundled samples."""

import argparse
import json
import re
import subprocess
import sys
from urllib.parse import unquote, urlsplit

try:
    import yaml
except ImportError:
    sys.exit('Validation requires PyYAML. Install it with python -m pip install PyYAML.')

from catalog import ROOT, discover, files


def read(path):
    return path.read_text(encoding='utf-8-sig')


def require(test, message):
    if not test:
        raise ValueError(message)


def check_entry(name, folder):
    header = read(folder / 'SKILL.md').split('---', 2)
    require(len(header) == 3 and not header[0] and header[2].strip(), f'{name}: invalid SKILL.md')
    data = yaml.safe_load(header[1])
    require(isinstance(data, dict) and data.get('name') == name, f'{name}: wrong name')
    description = data.get('description')
    require(isinstance(description, str) and 0 < len(description.strip()) <= 1024,
            f'{name}: invalid description')
    ui = yaml.safe_load(read(folder / 'agents/openai.yaml'))
    require(isinstance(ui, dict) and isinstance(ui.get('interface'), dict), f'{name}: missing interface')
    interface = ui['interface']
    require(interface.get('display_name') and 25 <= len(interface.get('short_description', '')) <= 64,
            f'{name}: invalid display_name or short_description')
    if 'default_prompt' in interface:
        require('$' + name in interface['default_prompt'], f'{name}: missing skill in default_prompt')
    require(any((folder / 'tests').glob('*.*')), f'{name}: missing regression cases')


def check_links(doc, boundary):
    links = 0
    text = re.sub(r'^\x60{3}.*?^\x60{3}', '', read(doc), flags=re.M | re.S)
    for url in re.findall(r'\]\(([^\s)]+)\)', text):
        item = urlsplit(url)
        if item.scheme or item.netloc:
            continue
        target = (doc.parent / unquote(item.path)).resolve() if item.path else doc
        require(target.is_relative_to(boundary) and target.exists(), f'{doc}: broken link {url}')
        if item.fragment and target.suffix == '.md':
            source = read(target)
            anchors = set(re.findall(r'<a (?:name|id)="([^"]+)"', source))
            for title in re.findall(r'^#{1,6} (.+)$', source, flags=re.M):
                anchors.add(re.sub(r'[^\w -]', '', title.lower()).replace(' ', '-'))
            require(unquote(item.fragment) in anchors, f'{doc}: unknown anchor {url}')
        links += 1
    return links


def run(path):
    subprocess.run([sys.executable, '-B', str(path)], cwd=path.parent.parent, check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--test', action='store_true', help='also run offline Python regression tests')
    args = parser.parse_args()
    skills = discover()
    index = ROOT / 'README.md'
    links = check_links(index, ROOT)
    for name, folder in skills.items():
        check_entry(name, folder)
        entry = (folder / 'SKILL.md').relative_to(ROOT).as_posix()
        require(f']({entry})' in read(index), f'{name}: missing from README')
        for relative in files(folder):
            path = folder / relative
            if path.suffix == '.md' and 'renderer' not in relative.parts:
                links += check_links(path, folder)
            elif path.suffix == '.py':
                compile(read(path), str(path), 'exec')
            elif path.suffix == '.json':
                json.loads(read(path))
        print(f'OK {entry}')
    print(f'{len(skills)} skills, {links} local links', flush=True)
    snippets = json.loads(read(skills['mcu-c-architecture'] / 'assets/c.json'))
    for key in ('Header', 'Source'):
        snippet = snippets.get(key, {})
        require(snippet.get('prefix') == key.lower() and
                any('${TM_FILENAME_BASE}' in line for line in snippet.get('body', [])),
                f'Invalid MCU template: {key}')
    run(skills['robot-desktop-ui'] / 'scripts/verify-assets.py')
    if args.test:
        for folder in [*skills.values(), ROOT / 'tools']:
            for test in sorted((folder / 'tests').glob('test_*.py')):
                run(test)


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, TypeError, SyntaxError, yaml.YAMLError, subprocess.CalledProcessError) as error:
        sys.exit(str(error))
