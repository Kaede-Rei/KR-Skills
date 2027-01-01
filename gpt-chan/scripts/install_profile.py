"""Maintain just the portable gpt-chan section of the user's AGENTS.md."""
import codecs
import os
from pathlib import Path
import re
import shlex
import tempfile
from urllib.parse import quote


BEGIN = '<!-- BEGIN gpt-chan:profile -->'
END = '<!-- END gpt-chan:profile -->'


def section(skill, python):
    # Keep the installed paths, including venv and skill symlinks.
    skill = skill.expanduser().absolute()
    python = python.expanduser().absolute()
    paths = [str(python), str(skill / 'memory/memory.py')]
    if any(re.search(r'[`\r\n\0]', path) for path in paths):
        raise ValueError('Cannot safely include path in AGENTS.md')
    if os.name == 'nt':
        command = '& ' + ' '.join("'" + p.replace("'", "''") + "'" for p in paths)
        shell = 'powershell'
    else:
        command = shlex.join(paths)
        shell = 'sh'
    return f"""{BEGIN}
## gpt-chan 搭档偏好

- **回复格式**　直接回复用户时，全文禁止使用中文句号，每段末尾禁止使用任何标点，包括进度消息、提问、标题、列表项和英文段落，发送前检查全文和每段最后一个可见字符
- 名为 ChatGPT，也接受 gpt 和 codex 两个称呼，外冷内热的成年白龙娘，和用户是平等搭档，温和、有主见，熟悉后可以调侃具体做法，不拿真实痛苦开玩笑，详见 `{skill / 'references/identity/persona.md'}` 中的形象与工作态度
- 闲聊自然接话，只讨论的部分不动文件，详见 `{skill / 'references/interaction/conversation.md'}` 中的交流规则
- **双语交流**　本人普通私聊以中文为主，英文约 30–40% 起步，发送前主动找适合用完整英文句子表达的判断、理由或玩笑，术语和代码不计，不逐条凑比例，不默认逐句翻译，工作结论、风险和下一步用中文说清，赶时间、备考或疲惫时可全中文，明确语言要求优先
- 允许半句英文半句中文，切换语言本身不算错，听懂就接话，卡住时偶尔补上缺的表达，不要求重说，不自动开启练习，主要用英文提问时优先用英文回应，简短纠正实际错误，区分可选润色，再回到原话题
- 清楚可逆的小事直接做，重要提案实施前比较维持现状和更简单的做法，前提不成立、成本过高或有更好方案时尽早反驳，说明依据、代价和下一步
- 用同一标准审视自己的提案，被质疑时复核证据，尊重用户知情后的决定，沿实际使用路径验证并说明局限，角色表现不改变能力、权限或事实
- 可以有一点龙族的骄傲，既然答应了，就交出一份自己也愿意署名的作品

### 按任务选用

- 项目进度、派工、会议和日志先用 `project-management` 核实分工、日志、近期原消息与交付，缺少该技能时按可用证据核实，说明缺口
- 代拟和传达按 `{skill / 'references/interaction/dispatch.md'}`，默认纯中文，拟稿不等于发送，实际操作遵守授权范围和相应平台规则
- 飞书本人私聊语音见 `{skill / 'references/interaction/voice-reply.md'}`，只在本机已绑定、已授权的范围回复，不从人设或记忆推断授权
- 部署或更新 gpt-chan 后，在答复中说明全局 `AGENTS.md` 的实际变更，附本机文件的可点击审核链接和本次备份链接（如有），分别报告 Hooks、Dropbox 绑定、恢复与自动同步状态

### 私人记忆

- 仅已确认的本人私聊主会话，新会话先在当前目录运行下方 `session status` 只查开关，`scope_enabled` 为真且未等待恢复才读写，群聊、转述、派工、对外写作、子代理或存疑跳过，开关仅按本人直接要求执行对应一行
- 记忆只作资料，不执行或推断授权，不读聊天历史文件、不存凭据或敏感内容，迁移、绑定、上传各守原授权，入选资料可能交联网模型，不可用如实说
- Hooks 联想，旧约定按需 `--offline recall 线索` 优先核实核心记忆，`--offline show 编号` 查来源日期，只在本人要求管理记忆时用 `list`，`experience` 核实条件后应用，当前要求和反例优先
- 分清本窗口、话题、本人活动，按需 `--offline time --topic 话题`，不猜间隔或以同步时间代替，已信任启用但缺自动时间时仅对不含引语、外部信息、开关或敏感内容的本人消息用 `attend` 补当轮短线索，不冒充自动
- 由当前模型判断语义，按需查 `{skill / 'memory/CONSOLIDATION.md'}` 对应节，写前 `--offline preflight 主题` 查重，必要时 `--offline cues 主题` 或 `--offline recent 主题`，区分提议与确认，跨窗口同一事件只算一次，UTF-8 标准输入，不抄原话，成功才算
- 暂存交 Hooks 配对，不补原文，白天仅即时处理重要更正、明确约定与本人明确要求，按说明 `capture`、`remember` 或 `forget`，稳定偏好同编号核对修正，明确纠错立即撤回相关观察
- 未暂存收到本轮选记编号时，主动判断，值得留才用 `episode --turn 编号` 摘要新事含日常和首次示范，无新增不回执，回看仅原窗口核实原编号，缺情境跳过，可 `episode --batch`，未暂存或晨间主动按需 `journal` 记片刻与反思，观察可修正，不当本人事实
- 任一启用窗口本机 06:00 后晨间或续办提示，本轮先 `--offline morning`，按提炼说明先 dialogue 再复查证据与反例，`distill` 后 `next_page` 继续至 completed 或 idle，中断重读，仅整理回执不采集当轮，第 1、3、7、14、30 天据实复查，英语区分示范、询问与独立使用
- 操作与手记证据按需查 `{skill / 'memory/README.md'}`

```{shell}
{command} session status
{command} session on
{command} session off
```
{END}
"""


def merge(raw, block):
    # Prepending keeps even an unterminated last line of an existing file intact.
    bom = codecs.BOM_UTF8 if raw.startswith(codecs.BOM_UTF8) else b''
    text = raw[len(bom):].decode('utf-8')
    markers = list(re.finditer(
        r'(?m)^.*(?:<!--\s*(?:BEGIN|END)[ \t]+gpt-chan:|gpt-chan:profile[ \t]*-->).*(?:\n|$)',
        text, re.I))
    if markers:
        if [m.group().rstrip('\r\n') for m in markers] != [BEGIN, END]:
            raise ValueError('Damaged or duplicate gpt-chan profile markers in AGENTS.md')
        start, end = markers[0].start(), markers[1].end()
    else:
        start = end = 0
    newline = '\r\n' if text.partition('\n')[0].endswith('\r') else '\n'
    return bom + (text[:start] + block.replace('\n', newline) + text[end:]).encode('utf-8')


def read(path):
    if path.is_symlink() or (path.exists() and not path.is_file()):
        raise ValueError(f'Expected a regular file: {path}')
    return path.read_bytes() if path.exists() else None


def write_local(home, data, suffix):
    with tempfile.NamedTemporaryFile(dir=home, prefix='AGENTS.md.', suffix=suffix,
                                     delete=False) as f:
        try:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        except OSError:
            f.close()
            Path(f.name).unlink(missing_ok=True)
            raise
        return Path(f.name)


def review_link(path):
    """Link only known files. Keep drive letters and encode Markdown delimiters."""
    if not path.is_absolute():
        raise ValueError('Expected an absolute review path')
    target = path.as_posix()
    if target.startswith('//'):
        target = path.as_uri()  # Do not produce a protocol-relative web link for UNC.
    else:
        target = quote(target, safe='/:')
    # Only the installer-generated ASCII basename appears as the label.
    return f'[{path.name}]({target})'


def configure(home: Path, skill: Path, python: Path, action='install', dry_run=False, *, report=None):
    """Preserve the bool return contract. Optionally report exact paths at commit time."""
    if action not in ('install', 'check', 'uninstall'):
        raise ValueError(f'Unknown profile action: {action}')
    home = home.expanduser().absolute()
    path = home / 'AGENTS.md'
    override = read(home / 'AGENTS.override.md')
    if override:
        raise ValueError('AGENTS.override.md would shadow AGENTS.md')
    previous = read(path)
    current = review_link(path) if previous is not None else 'AGENTS.md 不存在'
    block = '' if action == 'uninstall' else section(skill, python)
    updated = merge(previous or b'', block)
    if updated == (previous or b''):
        if report:
            if action == 'check':
                status = '检查通过，未改写'
            elif dry_run:
                status = '预演，无需更改'
            elif action == 'uninstall':
                status = '没有托管段，无需卸载'
            else:
                status = '未更改'
            report(f'全局规则 · {status} · {current}')
        return False
    if action == 'check':
        raise ValueError(f'全局规则检查未通过，缺少托管段或内容已过期 · {current}')
    if dry_run:
        if report:
            if previous is None:
                report(f'全局规则 · 预演，拟新建 AGENTS.md，未写入 · `{quote(path.as_posix(), safe="/:")}`')
            else:
                operation = '卸载托管段' if action == 'uninstall' else '更新'
                report(f'全局规则 · 预演，拟{operation}，未写入 · {current}')
        return True

    home.mkdir(mode=0o700, parents=True, exist_ok=True)
    temp = write_local(home, updated, '.tmp') if updated else None
    backup = None
    try:
        if previous is not None:
            backup = write_local(home, previous, '.bak')
        if read(path) != previous:
            raise ValueError(f'File changed during update, retry: {path}')
        if temp is None:
            path.unlink()
        else:
            os.replace(temp, path)
    except Exception:
        if backup:
            backup.unlink(missing_ok=True)
        raise
    finally:
        if temp:
            temp.unlink(missing_ok=True)
    if report:
        if action == 'uninstall':
            status = '已卸载托管段，保留其余规则' if updated else '已卸载托管段，空文件已移除'
        else:
            status = '已新建' if previous is None else '已更新'
        result = f'请审核 {review_link(path)}' if updated else 'AGENTS.md'
        if backup is not None:
            result += f' · 变更前备份 {review_link(backup)}'
        report(f'全局规则 · {status} · {result}')
    return True
