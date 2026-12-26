# 在本机 Codex 部署 gpt-chan

> 帮我把 KR-Skills/gpt-chan 给部署到本机 Codex 上

这句话指完整的个人部署。若新机器不知道仓库位置，附上 [Kaede-Rei/KR-Skills 的部署分支](https://github.com/Kaede-Rei/KR-Skills/tree/chore/gpt-chan-memory/gpt-chan)。普通技能安装仍可单独进行。

## 给执行部署的 Codex

1. 先找现有的 `gpt-chan` 技能或 KR-Skills 检出，核对来源、分支、未提交改动、`CODEX_HOME` 和 Python 版本。不要覆盖已有不同副本或改动，不要把整个 `.codex` 放进同步盘。全新机器将仓库放在用户长期保留的本地目录，避免临时路径。只有 `gpt-chan` 文件夹时，可直接运行其中的 `scripts/deploy.py`。
2. 确认是个人设备。完整部署使用下方命令，先预演，再安装、检查。安装器把技能链接进本机 Codex，生成受标记约束的全局搭档规则，合并 `UserPromptSubmit` 与 `Stop`，在本地独立 Python 环境安装 Dropbox SDK 和系统密钥环适配器。支持 Windows 和 Linux，各执行一次。需要 Python 3.12+ 和可创建虚拟环境的 `venv`。默认首次准备依赖需要联网。
3. 报告实际安装路径和检查结果。首次安装或命令定义改变后，用户本人在 Codex 的 **Settings → Hooks** 或 CLI 的 `/hooks` 审阅两项 `gpt-chan memory`。不能自动写入信任或跳过审阅。新开会话使更新后的规则生效。文件检查不验证实际通道是否执行了 Hook。
4. 先用记忆解释器执行 `memory.py status`。需要恢复时按[记忆工具说明](memory/README.md)引导本人在本机终端完成独立授权，空库先用 `restore` 只下载。收到同步授权后再运行 `sync --enable-auto`。遇到本地已有数据、账号不符或冲突时核对差异。未经要求不导入旧库、不上传，也不从聊天记录推断丢失的记忆。
5. 已安装时，先在正确的干净分支上用 `git pull --ff-only` 更新，再按原范围重跑 `deploy.py` 和 `deploy.py --check`。不同分支、存在改动或链接指向其他版本时先保护现场。没有常驻更新进程。安装或更新任务结束时分别说明本机配置、Hook 实际生效情况、Dropbox 连接和恢复情况。

## 首次安装

全新机器没有本地检出时使用下面两行。已有正确版本就进入其仓库根目录。

```sh
git clone --branch chore/gpt-chan-memory --single-branch https://github.com/Kaede-Rei/KR-Skills.git
cd KR-Skills
```

Windows 使用 `python`，Linux 通常使用 `python3`。以下方案用于一人独享的本地 Codex，开启所有普通工作目录的自动记忆。缺失来源标签的转发文本可能被当成用户本人的话。多人或机器人共用环境请省去 `--local-chats`，改为逐会话开启或指定 `--private-root`。

```sh
python3 -B gpt-chan/scripts/deploy.py --local-chats --dry-run
python3 -B gpt-chan/scripts/deploy.py --local-chats
python3 -B gpt-chan/scripts/deploy.py --check
```

- `--local-only` 仅安装本地功能，跳过云依赖。已有独立环境可用 `--memory-python` 指定解释器。安装器不会往用户指定的解释器里擅自安装库。
- `--memory-store` 指定独立新库，默认使用系统用户数据目录。不要指定原有 v1 库。安装与核查本身不接触个人记录。
- 想恢复逐会话授权，运行 `deploy.py --clear-private-roots`。已单独开启或关闭的会话继续遵从本机设置。重跑时不传范围参数即可保留当前范围。
- 单独更新 Hooks 用 `scripts/install_hooks.py update`，检查用 `check`。只安装技能及 Hooks 可用仓库根目录的 `python3 -B tools/install.py --skill gpt-chan --with-memory`，不写全局搭档规则，也不安装云依赖。
- `deploy.py --uninstall` 移除托管的规则段与两项 Hook，保留其他配置、技能链接、解释器、记忆和凭据。全局文件有更改时，本地保存原文件备份。云端撤权和本地数据删除要另外处理。

## 恢复边界

Git 中是通用人设、对话和传达规则、程序、测试与素材。Dropbox 只承载用户授权的记忆库。本机另行管理授权、会话开关、技能信任、设备路径和其他平台接入。不会复制聊天全文、其他技能、飞书登录、私人语音素材或整台设备的配置。模型和客户端差异仍可能影响表现。
