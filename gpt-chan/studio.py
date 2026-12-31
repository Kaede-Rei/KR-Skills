"""Start the installed gpt-chan memory UI on Windows or Linux."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent


def launch():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--codex-home', type=Path,
                        default=Path(os.getenv('CODEX_HOME') or Path.home() / '.codex'))
    parser.add_argument('--offline', action='store_true', help='manage this local copy without syncing')
    parser.add_argument('--check', action='store_true', help='check paths only, without reading the library')
    args = parser.parse_args()
    home = args.codex_home.expanduser().resolve()
    config = home / 'gpt-chan/hooks-config.json'
    if not config.is_file():
        raise ValueError('请先用 gpt-chan/scripts/deploy.py 部署本机记忆服务')
    settings = json.loads(config.read_text(encoding='utf-8-sig'))
    if not isinstance(settings, dict) or not settings.get('memory_python'):
        raise ValueError('请先完成 gpt-chan 本机部署')
    if settings.get('pending_restore'):
        raise ValueError('记忆库等待恢复，请先完成本机恢复')
    exe = Path(settings['memory_python'])
    if not exe.is_absolute() or not exe.is_file():
        raise ValueError('找不到已配置的 Python，请重新检查本机部署')
    # On Linux keep the venv path even when its python is a symlink.
    current = Path(sys.executable).absolute()
    windowed = os.name == 'nt' and current == exe.with_name('pythonw.exe')
    if current != exe and not windowed:
        options = [flag for flag, enabled in (('--check', args.check), ('--offline', args.offline)) if enabled]
        return subprocess.call([str(exe), '-I', '-B', '-X', 'utf8', str(ROOT / 'studio.py'),
                                '--codex-home', str(home), *options])
    os.environ['CODEX_HOME'] = str(home)
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(ROOT / 'memory'))
    import memory
    import studio_server
    if args.check:
        studio_server.check_scope(os.getenv('CODEX_THREAD_ID'))
        if not all((studio_server.ROOT / f).is_file() for f in
                   ('index.html', 'studio.css', 'studio.js', 'dragon-girl.webp')):
            raise ValueError('Studio 前端资源不完整')
        if not memory.default_store().is_file():
            raise ValueError('没有找到已部署的记忆库，不会创建空白副本')
        print('gpt-chan Studio launcher OK')
        return 0
    memory.run(memory.parser().parse_args((['--offline'] if args.offline else []) + ['studio']))
    return 0


def display_error(message):
    if os.name == 'nt' and sys.stderr is None:
        import ctypes
        ctypes.windll.user32.MessageBoxW(None, message, 'gpt-chan Studio', 0x10)
    elif sys.stderr is not None and sys.stderr.isatty():
        print(message, file=sys.stderr)
    else:
        if sys.stderr is not None:
            print(message, file=sys.stderr)
        if os.getenv('DISPLAY') or os.getenv('WAYLAND_DISPLAY'):
            import shutil
            notify = shutil.which('notify-send')
            if notify:
                subprocess.run([notify, 'gpt-chan Studio', message], check=False)


if __name__ == '__main__':
    try:
        sys.exit(launch())
    except (ValueError, OSError, ImportError, RuntimeError) as error:
        display_error(str(error))
        sys.exit(1)
