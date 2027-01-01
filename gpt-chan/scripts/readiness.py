"""Read-only deployment checks, plus explicit browser pairing and first restore."""
import json
import os
from pathlib import Path
import subprocess

import install_hooks

MESSAGES = {
    'not_connected': '还没有进行 Dropbox 授权',
    'credential_error': '请先解锁本机密钥环，凭据失效时用 memory.py connect --app-key APP_KEY --browser 重新授权',
    'network_error': '暂时无法连接 Dropbox，请检查网络后重试',
    'invalid_snapshot': '云端文件格式不兼容，保留两端数据并核对快照版本',
    'account_mismatch': '账号或应用与现有绑定不一致，请使用原账号与原 App key',
    'invalid_config': '本地连接配置无效，请检查后重新授权',
    'invalid_store': '本地记忆库格式异常，请先核对路径和文件',
    'dependency_error': '请使用已安装 Dropbox SDK 和 keyring 的记忆解释器',
}


def memory_command(home, python, store, operation, *extra):
    """Do not inherit a different Codex home or print credential-bearing output."""
    cli = home / 'skills/gpt-chan/memory/memory.py'
    env = dict(os.environ, CODEX_HOME=str(home), PYTHONIOENCODING='utf-8')
    command = [str(python), '-E', '-B', '-X', 'utf8', str(cli)]
    if store:
        command += ['--store', str(store)]
    command.extend([operation, *extra])
    if operation == 'connect':
        # The interactive browser handles approval. Tokens stay inside the SDK.
        if subprocess.run(command, env=env).returncode:
            raise ValueError('Dropbox 授权未完成，未执行恢复或同步')
        return {}
    try:
        result = subprocess.run(command, env=env, capture_output=True, encoding='utf8', timeout=600 if operation in ("restore","cloud-status") else 55)
    except subprocess.TimeoutExpired:
        raise ValueError('记忆检查超时，请核对本机状态后重试') from None
    try:
        document = json.loads(result.stdout)
    except (ValueError, TypeError):
        document = {}
    if result.returncode or not isinstance(document, dict) or not document:
        reason = document.get('status') if isinstance(document, dict) else None
        raise ValueError(MESSAGES.get(reason, f'{operation} 未完成，请核对记忆库与网络后重试'))
    return document


def eligible(state):
    return (state.get('schema') in (None, 2)
            and not state.get('journal') and not state.get('short_term') and not state.get('staged')
            and not any(state[k] for k in ('count', 'candidates', 'tombstones', 'has_sync_state')))


def trust_note(home):
    """Presence of a saved receipt isn't proof that the runtime accepted this definition."""
    import tomllib
    try:
        config = tomllib.loads((home / 'config.toml').read_text(encoding='utf-8-sig'))
        saved = config.get('hooks', {}).get('state', {})
        prefix = str(home / 'hooks.json') + ':'
        keys = [prefix + event + ':0:0' for event in ('user_prompt_submit', 'stop')]
        # No trust hashes are derived or changed here. Other plugins may move the index.
        if all(saved.get(k, {}).get('trusted_hash') for k in keys):
            return '本机有两项审阅记录，当前是否生效请以 /hooks 的 Active 状态为准'
    except (OSError, ValueError, AttributeError):
        pass
    return '请在 Settings → Hooks 或 /hooks 核对并审阅 UserPromptSubmit 和 Stop 的 gpt-chan memory'


def inspect_deployment(args, home, python):
    config = home / 'gpt-chan/hooks-config.json'
    raw, settings = install_hooks.load(config)
    def call(operation, *extra):
        return memory_command(home, python, settings.get('store'), operation, *extra)

    state = call('status')
    held = settings.get('pending_restore') is True
    scope = ('本机普通对话' if settings.get('local_chats') else
             '指定工作目录' if settings.get('private_roots') else '仅逐会话开启')
    print('记忆范围 ·', scope)
    print('本机记忆 · 正式 {} 条，候选 {} 条，手记 {} 则，删除标记 {} 条'.format(
        state['count'], state['candidates'], state.get('journal',0), state['tombstones']))
    if state.get('schema') == 1:
        raise ValueError('检测到历史库，未迁移或上传。请改用独立的新库路径')
    fresh=(state.get('engine')=='sqlite' and not state.get('store_exists') and not held
           and (args.local_only or getattr(args,'start_empty',False)))
    if (getattr(args,'upgrade_local',False) or fresh) and not args.check:
        receipt=call('upgrade-local')
        state=call('status')
        if state['engine']!='sqlite' or not receipt.get('verified'):
            raise ValueError('本机 SQLite 回读失败')
        print('本机 SQLite 已逐项核对')
    if state.get('engine')=='sqlite':
        print('离线记忆 · SQLite', state['store'])
    elif state.get('store_exists'):
        print('本机仍使用 JSON，授权迁移时加 --upgrade-local')
    if args.connect:
        if state['connected']:
            store = Path(state['store'])
            if store.suffix.lower()=='.sqlite3':
                store=store.with_suffix('.json')
            profile = store.with_suffix(store.suffix + '.dropbox.json')
            binding = json.loads(profile.read_text(encoding='utf8'))
            if not isinstance(binding, dict) or binding.get('app_key') != args.connect:
                raise ValueError('给定 App key 与本机已绑定应用不符，未访问云端或恢复数据')
            print('已绑定同一应用，跳过重新授权')
        else:
            call('connect', '--app-key', args.connect, '--browser')
            state = call('status')
    restore = args.restore_first and not args.check
    remote = None
    enable=getattr(args,'enable_auto',False) and not args.check
    if restore and state['connected'] and eligible(state):
        # Read all objects once. An invalid or absent index never creates an empty remote.
        receipt=call('restore','--if-present')
        if receipt.get('status')=='missing':
            remote={'status':'missing'}
        else:
            state=call('status')
            if (receipt.get('status')!='restored' or not state['has_sync_state']
                    or receipt['remote_rev']!=state['last_rev']):
                raise ValueError('恢复结果待核对，未启用自动记忆')
            remote=dict(state,status='valid',remote_rev=state['last_rev'],protocol=state.get('sync_protocol'))
            print('已只下载并回读本机记忆，没有上传文件')
            if state.get('engine')=='sqlite':
                print('恢复位置 · SQLite',state['store'])
    elif args.check_cloud or args.connect or (enable and state['connected']):
        remote = call('cloud-status')
    if remote:
        if remote['status'] == 'valid':
            if remote.get('protocol')==3:
                print('Dropbox · 增量索引已校验，记录文件', remote.get('files',state.get('remote_files')))
            print('Dropbox · 只读访问成功，快照有效，正式 {} 条，候选 {} 条，手记 {} 则'.format(
                remote['count'], remote['candidates'], remote.get('journal',0)))
        elif remote['status'] == 'missing':
            print('Dropbox · 只读访问成功，云端尚无记忆快照')
        else:
            raise ValueError('未确认云端状态，保留原数据')
    elif state['connected']:
        print('Dropbox · 已有本机配置，未联网验证。加 --check-cloud 可只读核验')
    elif args.local_only:
        print('Dropbox · 仅本机模式，未请求云端访问')
    else:
        print('Dropbox · 尚未连接。使用同一应用的公开 App key 加 --connect APP_KEY 进行本机授权')
    if state['has_sync_state'] and remote and remote['status'] == 'missing':
        raise ValueError('原云端快照已不存在，请先核对账号和云端文件，勿直接新建')
    if held and state['has_sync_state'] and not args.check:
        install_hooks.save(config, dict(settings, pending_restore=False), raw)
        held = False
    if enable:
        if held or not remote or remote.get('status')!='valid' or remote['remote_rev']!=state['last_rev']:
            raise ValueError('未确认与云端相同的恢复版本，未开启自动同步')
        call('arm-sync','--rev',state['last_rev'])
        state=call('status')
        if not state.get('auto'):
            raise ValueError('未能核实自动同步开关')
    if held:
        print('自动记忆已暂停，恢复前不会产生候选。')
    if state['has_sync_state']:
        if held:
            print('本机已有同步基线，重新运行部署命令即可解除恢复等待')
        if remote and remote.get('remote_rev') != state['last_rev']:
            print('云端版本已变化，需要核对后再双向同步')
    elif not eligible(state):
        print('本机已有数据，不能只下载覆盖。请核对两端后决定是否允许双向合并')
    elif remote and remote['status'] == 'missing':
        print('无需恢复。确认首次使用时，加 --start-empty 开始本机记忆' if held else
              '首次使用，可直接在本机形成新记忆')
    elif held or (state['connected'] and not args.local_only):
        print('有旧快照时，用 --restore-first 从空库只下载恢复。' +
              ('首次使用可加 --start-empty，绝不清空旧库' if held else '本机已允许新记忆写入'))
    if state['connected']:
        if settings.get('deployment_mode') == 'local' or held:
            print('自动同步 · 已暂停。恢复完整部署后将沿用原开关' if state['auto'] else '自动同步 · 关闭')
        else:
            print('自动同步 · 已配置开启' if state['auto'] else
                  '自动同步 · 关闭。允许上传后，另行执行 memory.py sync --enable-auto')
    elif not args.local_only:
        print('自动同步 · 未开启。绑定并确认恢复后，经本人允许上传才执行 memory.py sync --enable-auto')
    if settings.get('observe_quota') is True:
        cli = Path(settings.get('quota_cli') or '')
        if held:
            label = '等待恢复'
        elif settings.get('deployment_mode') == 'local':
            label = '仅本机计数 · 本地模式不访问账户'
        elif not (cli.is_absolute() and cli.is_file() and os.access(cli, os.X_OK)):
            label = '仅本机计数 · 请用 --quota-cli 指定 Codex 程序绝对路径'
        else:
            label = '本机计数与周额度只读采样已配置 · 合格私聊每 30 分钟至多一次，不调用模型'
        print('额度观测 ·', label)
        print('Studio → 运行 → 形成诊断 → 额度观测 · 不随 Dropbox 同步 · 关闭用 --no-observe-quota')
    else:
        print('额度观测 · 未启用 · 可加 --observe-quota')
    staging=settings.get('stage_dialogue') is True
    if staging:
        message='等待恢复' if held else '需先升级 SQLite' if state.get('engine')!='sqlite' else '已开启'
        print('对话暂存 ·', message, '· 有效对话',state.get('staged',0),'轮 · 停止采集用 --no-stage-dialogue')
        print('仅合格新私聊的本人输入与最终回复，未整理最多 7 天，Dropbox 随同步授权传输可读正文')
        print('查看与删除 · Studio → 近期经历 → 晨间整理 → 对话暂存')
    else:
        print('对话暂存 · 未开启 · 本人允许新对话暂存及按现有授权同步后加 --stage-dialogue')
    if state.get('engine')=='sqlite' and state.get('consolidation'):
        review=state['consolidation']
        print('近期经历 · {} 条，分轮观察 {} 条，长期生效 {} 条'.format(
            state.get('short_term',0),review['observations'],review['long_term']))
        if not held:
            print('晨间整理 · 每天本地 06:00 分界，任一已启用窗口的本人新消息触发，由当前模型提交判断')
            if staging:
                print('普通轮次无需逐轮提炼，重要更正与明确约定当场处理，Stop 不自动续行')
            else:
                print('按需选记 · Studio → 形成诊断 → 选记与回看 · 无新增无需回执，Stop 不自动续行')
                print('补查 · 在原窗口发「补查最近几轮」，仅限 6 小时内最近 6 轮，不读取聊天历史')
                print('自动回看 · 重要线索未写入时在原窗口下一轮提醒，连续 6 轮无写入时集中回看')
            print('查看回执 · Studio → 近期经历 → 晨间整理 → 分轮观察')
            if review['pending']:
                print('有未提交的回看，下一次符合条件的个人对话会继续提醒')
    print('Hooks ·', trust_note(home))
    if not held and scope == '仅逐会话开启':
        print('在私人对话中说「开启本会话记忆」即可为该会话启用')
    if not args.check:
        print('首次安装或更新规则后，请新开一次 Codex 对话')
    if state.get('sync_protocol')==2:
        print('Dropbox 仍为旧快照，授权升级时执行 memory.py sync --upgrade-cloud')
    print('本次部署没有上传记忆')
