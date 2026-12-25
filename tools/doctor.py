"""Report missing skills, changed copies, stale links and duplicate entry points."""

import argparse
from pathlib import Path
import re
import sys

from catalog import DEFAULT_DEST, discover, status


def aliases(dest, skills):
    # Check flat and grouped entry points without scanning arbitrary asset trees.
    for pattern in ('*/SKILL.md', '*/*/SKILL.md', '*/*/*/SKILL.md'):
        for entry in dest.glob(pattern):
            if entry.parent.name in skills and entry.parent.parent == dest:
                continue
            header = entry.read_text(encoding='utf-8-sig', errors='replace').split('---', 2)
            if len(header) != 3:
                continue
            match = re.search(r"""(?m)^name:[ \t]*["']?([a-z0-9-]+)["']?[ \t]*$""", header[1])
            if match and match[1] in skills:
                yield entry


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dest', type=Path, default=DEFAULT_DEST)
    parser.add_argument('--require-all', action='store_true', help='fail on uninstalled skills too')
    args = parser.parse_args()
    dest = args.dest.expanduser().resolve()
    skills = discover()
    problems = 0
    for name, source in skills.items():
        state = status(source, dest / name)
        print(f'{name}: {state}')
        if state not in ('copy', 'linked') and (args.require_all or state != 'missing'):
            problems += 1
    for entry in sorted(aliases(dest, skills)):
        print(f'Unexpected additional entry: {entry}')
        problems += 1
    print(f'{dest}: {len(skills)} known skills, {problems} problems')
    return int(bool(problems))


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (OSError, ValueError) as error:
        sys.exit(str(error))
