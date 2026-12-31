"""Install managed desktop and applications-menu entries. No service, login task or saved URL."""

import json
import os
from pathlib import Path
import subprocess
import re
import sys
import tempfile

NAME = 'gpt-chan Studio'
MARK = 'gpt-chan Studio / managed by KR-Skills'
WINDOWS = r"""
$ErrorActionPreference='Stop'
$cfg=ConvertFrom-Json -InputObject $env:GPT_CHAN_LINK_PARAMS
$ws=New-Object -ComObject WScript.Shell
$link=$ws.CreateShortcut($cfg.path)
$exists=Test-Path -LiteralPath $cfg.path -PathType Leaf
if($exists -and $link.Description -ne $cfg.marker){throw 'Unmanaged gpt-chan shortcut, preserved'}
if($cfg.action -eq 'uninstall'){
    if($exists){Remove-Item -LiteralPath $cfg.path}
    exit 0
}
if($exists -and $link.TargetPath -eq $cfg.python -and $link.Arguments -ceq $cfg.arguments -and $link.WorkingDirectory -eq $cfg.cwd -and ($link.IconLocation -replace ',\s*0$','') -eq $cfg.icon){exit 0}
if($cfg.action -eq 'check'){throw 'Studio shortcut missing or outdated'}
$link.TargetPath=$cfg.python
$link.Arguments=$cfg.arguments
$link.WorkingDirectory=$cfg.cwd
$link.Description=$cfg.marker
$link.IconLocation=$cfg.icon + ',0'
$link.Save()
"""


def windows_link(path, python, script, home, action):
    windowed = python.with_name('pythonw.exe')
    if windowed.is_file():
        python = windowed
    params = dict(path=str(path), marker=MARK, icon=str(script.parent / "memory/studio/dragon-girl.ico"), python=str(python), action=action, cwd=str(script.parent),
                  arguments=subprocess.list2cmdline(['-I', '-B', '-X', 'utf8', str(script),
                                                     '--codex-home', str(home)]))
    if action == 'install':
        path.parent.mkdir(parents=True, exist_ok=True)
    shell = Path(os.environ['SystemRoot']) / 'System32/WindowsPowerShell/v1.0/powershell.exe'
    result = subprocess.run([str(shell), '-NoLogo', '-NoProfile', '-NonInteractive', '-Command', WINDOWS],
                            env=dict(os.environ, GPT_CHAN_LINK_PARAMS=json.dumps(params)),
                            creationflags=subprocess.CREATE_NO_WINDOW, capture_output=True)
    if result.returncode:
        raise ValueError('Studio 快捷方式不可用或同名入口未由本程序管理，请核对 ' + str(path))


def desktop_arg(value):
    # Desktop Entry Exec quoting is not shell quoting. Escape field codes, then
    # reserved characters, then backslashes consumed by key-file parsing.
    val = str(value)
    if any(c in val for c in '\n\r\0'):
        raise ValueError('Invalid application path')
    val = val.replace('%', '%%')
    escaped = ''.join(('\\' if c in '\\"$' + chr(96) else '') + c for c in val)
    return '"' + escaped.replace('\\', '\\\\') + '"'


def desktop_entry(python, script, home):
    command = f'{desktop_arg(python)} -I -B -X utf8 {desktop_arg(script)} --codex-home {desktop_arg(home)}'
    icon = str(script.parent / 'memory/studio/dragon-girl.png').replace('\\', '\\\\')
    return ('[Desktop Entry]\nType=Application\nVersion=1.0\n'
            f'Name={NAME}\nComment=Manage gpt-chan memories\nComment[zh_CN]=管理本机记忆与多会话时间\n'
            f'Exec={command}\nTerminal=false\nIcon={icon}\nCategories=Utility;\n'
            f'X-GptChan-Managed={MARK}\n')


def linux_link(path, python, script, home, action, desktop=False):
    expected = desktop_entry(python, script, home)
    current = path.read_text(encoding='utf-8') if path.is_file() else ''
    if path.is_symlink() or (path.exists() and f'X-GptChan-Managed={MARK}' not in current.splitlines()):
        raise ValueError('保留同名的其他应用入口，请核对 ' + str(path))
    if action == 'uninstall':
        path.unlink(missing_ok=True)
    elif current != expected:
        if action == 'check':
            raise ValueError('Studio 入口缺失或需要更新 ' + str(path))
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', newline='\n',
                                         dir=path.parent, delete=False) as out:
            out.write(expected)
        try:
            if desktop:
                os.chmod(out.name, 0o755)
            os.replace(out.name, path)
        finally:
            Path(out.name).unlink(missing_ok=True)
    if desktop and action != 'uninstall' and os.name == 'posix' and not os.access(path, os.X_OK):
        if action == 'check':
            raise ValueError('Studio 桌面入口缺少执行权限')
        path.chmod(0o755)


def linux_desktop(user, config):
    """Resolve XDG user dirs as data. Never source a shell configuration."""
    dirs = config / 'user-dirs.dirs'
    if dirs.is_file():
        for line in dirs.read_text('utf8').splitlines():
            m = re.fullmatch(r'\s*XDG_DESKTOP_DIR\s*=\s*"([^"]*)"\s*(?:#.*)?', line)
            if not m:
                continue
            value = m[1].replace(r'\ ', ' ')
            if value in ('', '$HOME', '$HOME/'):
                return None
            dest = user / value[6:] if value.startswith('$HOME/') else Path(value)
            if not dest.is_absolute() or dest == user or dest == Path(dest.anchor) or '..' in dest.parts:
                return None
            return dest
    return user / 'Desktop'


def xdg(name, fallback):
    folder = Path(os.environ.get(name) or fallback)
    return folder if folder.is_absolute() else fallback


def entry_paths():
    if os.name == 'nt':
        import ctypes
        for csidl in (2, 16):  # CSIDL_PROGRAMS, CSIDL_DESKTOPDIRECTORY (including redirected folders)
            buf = ctypes.create_unicode_buffer(32768)
            if ctypes.windll.shell32.SHGetFolderPathW(None, csidl, None, 0, buf):
                raise OSError('找不到当前用户的开始菜单或桌面')
            yield Path(buf.value) / (NAME + '.lnk'), csidl == 16
    elif sys.platform.startswith('linux'):
        user = Path.home()
        data = xdg('XDG_DATA_HOME', user/'.local/share')
        yield data/'applications/gpt-chan-studio.desktop', False
        desk = linux_desktop(user, xdg('XDG_CONFIG_HOME', user/'.config'))
        if desk:
            yield desk/'gpt-chan-studio.desktop', True
        else:
            print('Studio · 系统已禁用 XDG 桌面或路径无效，仅保留应用菜单')


def configure(home, skill, python, action, dry_run=False):
    # Sandboxes and secondary profiles never take over the default user's menu.
    if home != (Path.home() / '.codex').resolve():
        print('Studio · 自定义 Codex 目录，使用 studio.py --codex-home', home)
        return
    script = skill / 'studio.py'
    entries = list(entry_paths())
    if not entries:
        print('Studio · 使用', script)
        return
    if not dry_run and action != 'uninstall':
        suffix = 'ico' if os.name == 'nt' else 'png'
        for file in (script, skill / f'memory/studio/dragon-girl.{suffix}'):
            if not file.is_file():
                raise ValueError('缺少 Studio 入口或图标 ' + str(file))
    for path, desktop in entries:
        if not dry_run:
            if path.is_symlink():
                raise ValueError('保留同名符号链接 ' + str(path))
            if os.name == 'nt':
                windows_link(path, python, script, home, action)
            else:
                linux_link(path, python, script, home, action, desktop)
        print('Studio ·', '桌面' if desktop else '应用菜单', '预演' if dry_run else action, path)
