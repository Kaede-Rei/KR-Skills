"""Discover skills by entry point and inspect flat installations."""

import os
from pathlib import Path
import re


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DEST = Path(os.getenv('CODEX_HOME') or Path.home() / '.codex') / 'skills'
IGNORE = {'.git', '__pycache__', 'node_modules', '.venv', '.pytest_cache'}


def discover(root=ROOT):
    skills = {}
    for base, dirs, files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d not in IGNORE and not d.startswith('.'))
        if 'SKILL.md' not in files:
            continue
        folder = Path(base)
        name = folder.name
        if not re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*', name) or len(name) > 64:
            raise ValueError(f'Invalid skill directory: {folder}')
        if name in skills:
            raise ValueError(f'Duplicate skill {name}: {skills[name]} and {folder}')
        if any(p in folder.parents for p in skills.values()):
            raise ValueError(f'Nested skill: {folder}')
        skills[name] = folder
    if not skills:
        raise ValueError(f'No skills under {root}')
    return skills


def files(root):
    for folder, dirs, names in os.walk(root):
        dirs[:] = [d for d in dirs if d not in IGNORE]
        for name in names:
            if not name.endswith('.pyc'):
                yield (Path(folder) / name).relative_to(root)


def comparable(root, name):
    data = (root / name).read_bytes()
    # Git may convert text outside the byte-exact Studio archive on Windows.
    if 'serialarm-studio' not in name.parts and name.suffix in {
        '.md', '.py', '.yaml', '.json', '.ts', '.tsx'
    }:
        return data.replace(b'\r\n', b'\n')
    return data


def status(source, target):
    if not os.path.lexists(target):
        return 'missing'
    if not target.is_dir():
        return 'broken or occupied'
    if source.samefile(target):
        return 'linked'
    if target.is_symlink() or target.is_junction():
        return 'different link'
    expected = set(files(source))
    actual = set(files(target))
    if expected != actual:
        return 'drift: ' + str(min(expected ^ actual))
    for name in sorted(expected):
        if comparable(source, name) != comparable(target, name):
            return 'drift: ' + str(name)
    return 'copy'
