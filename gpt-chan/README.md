# 在本机 Codex 部署 gpt-chan

> 帮我把 KR-Skills/gpt-chan 给部署到本机 Codex 上

这句话指完整的个人部署。若新机器不知道仓库位置，附上 [Kaede-Rei/KR-Skills 主分支的 gpt-chan](https://github.com/Kaede-Rei/KR-Skills/tree/main/gpt-chan)。普通技能安装仍可单独进行。

## 给执行部署的 Codex

1. 先找现有的 `gpt-chan` 技能或 KR-Skills 检出，核对来源、分支、未提交改动、`CODEX_HOME` 和 Python 版本。不要覆盖已有不同副本或改动，不要把整个 `.codex` 放进同步盘。全新机器将仓库放在用户长期保留的本地目录，避免临时路径。只有 `gpt-chan` 文件夹时，可直接运行其中的 `scripts/deploy.py`。
2. 确认是个人设备。完整部署使用下方命令，先预演，再安装、检查。安装器把技能链接进本机 Codex，生成受标记约束的全局搭档规则，合并 `UserPromptSubmit` 与 `Stop`，在本地独立 Python 环境安装 Dropbox SDK 和系统密钥环适配器。支持 Windows 和 Linux，各执行一次。需要 Python 3.12+、标准库 `sqlite3` 和可创建虚拟环境的 `venv`。默认首次准备依赖需要联网。
3. 新设备首次完整部署会先暂停自动记忆。按[记忆工具说明](memory/README.md)核对账号和应用，已获准从原有 Dropbox 恢复时用 `--restore-first`。本机没有凭据时在同一命令加 `--connect APP_KEY`。从已登录的 Dropbox 应用控制台取原应用的公开 App key，勿索要 App secret 或令牌。只有确认不需要下载时才选 `--start-empty`。本机已有内容时先检查差异，不覆盖或清空。
4. 查看安装器最后的中文提示，向用户说明下一步。下载成功并回读本地后才解除等待。默认只下载恢复。已明确同意后续自动同步时，在 `--restore-first` 同一命令加 `--enable-auto`。首次安装或命令定义改变时，通过 Codex 的 **Settings → Hooks** 或 CLI 的 `/hooks` 审阅两项 `gpt-chan memory`。不自动写入信任或跳过审阅。新开会话使更新后的规则生效。审阅记录只能作为线索，实际生效以当前客户端为准。
5. 已安装时，先在干净的 `main` 分支上用 `git pull --ff-only` 更新，再按原范围重跑 `deploy.py` 和 `deploy.py --check`。不同分支、存在改动或链接指向其他版本时先保护现场。没有常驻更新进程。

### 从旧部署分支更新

先核对仓库来源、未提交改动和本地提交。旧版单分支克隆若没有跟踪 `main`，可用 `git remote set-branches --add origin main` 加入跟踪，再执行 `git fetch origin`。确认工作区干净且当前分支已合入 `origin/main` 后，在原目录执行 `git switch main` 和 `git pull --ff-only`。有未合入的改动时先保留原分支并核对差异，避免覆盖本地工作或让技能链接指向其他目录。

### 部署后请用户审核

在最终答复里明确说明全局 `AGENTS.md` 是新建、更新还是未更改，转达安装器输出的本机 Markdown 审核链接。实际替换文件时也附上本次变更前的备份链接。整库部署会预演和复查，报告以正式写入结果为准。即使 Dropbox 授权或后续核验失败，也要交代已经写入的文件。不要把私人规则正文、凭据或本机备份发到远端。

安装器仅维护 `gpt-chan:profile` 标记内的搭档规则、按任务选用的技能入口和记忆命令。标记外的本机设置保持原样。旧版手写规则若有重复或冲突，先提醒用户，不自动删除。详细规则见[人设](references/identity/persona.md)、[对话](references/interaction/conversation.md)、[传达](references/interaction/dispatch.md)与[飞书语音](references/interaction/voice-reply.md)。语音身份、发送授权和程序路径由本机提供。

另行说明两项 Hook 的审阅状态、Dropbox 是否已绑定和联网验证、是否已恢复、自动同步是否开启。未完成时只列出当前需要的步骤。首次授权和换机恢复之后，只有用户允许上传才运行 `memory.py sync --enable-auto`。

## 打开记忆管理

Studio 左侧的正式记忆可展开已固定和待确认，六个类别在列表的分类下拉框。近期经历按事件查看最近 30 天的情境、变化与后续线索，展开可进入晨间整理。行名打开页面，箭头单独收放子目录。Alt 加左右方向键可以回到原来的目录和阅读位置

在 **形成诊断 → 选记与回看** 按匿名窗口查看写入和提醒。没有新增无需调用选记工具。上一轮有重要线索却未写入，或连续 6 轮未写入，会随同一窗口的新消息提示回看。也可在原窗口发「补查最近几轮」，只核实不足 6 小时的最近 6 轮，不翻历史。详见[选记与回看](memory/README.md#选记与回看)

打开 **近期经历 → 晨间整理 → 分轮观察**，可以按状态筛选，查看判断轨迹、独立依据数量、下次复查时间和仍在保留期的来源。每天本机 06:00 起，任一启用窗口的第一条合格本人新消息触发。当前模型按[提炼说明](memory/CONSOLIDATION.md)归纳、查证、复查。无人发言不启动后台模型，打开 Studio 只读状态。断开后，后续符合条件的对话可续办

Windows 与 Linux 共用部署和自检流程。安装、更新或 `--check` 时，选定的解释器用一次性虚构样例跑过第 1、3、7、14、30 天，每次都从临时 SQLite 回读结果。自检独立于真实记忆库、Hook 信任和 Dropbox 授权。安装回执另列本机近期经历与分轮观察计数。预演与卸载不运行自检

「存储与同步」显示本机 SQLite 大小、上次同步的 Dropbox 用量和待同步项。跨端使用前先更新所有设备并完成同步，避免旧程序读到不支持的观察或回执。旧程序拒绝新格式时不要覆盖或重建云端库

Studio 中的[我的手记](memory/README.md#我的手记)单独呈现助手选记的片刻、反思和印象，支持回看依据、收起和忘记。启用自动同步后，手记也会进入私人 Dropbox 应用文件夹，请先更新其他设备的程序再跨端使用

在默认 Codex 目录部署时，安装器会在当前用户的桌面和应用菜单放置 **gpt-chan Studio** 白龙娘快捷方式。Windows 使用真实桌面和开始菜单目录，Linux 遵循 XDG 用户目录与本地应用菜单，桌面被显式禁用时仅保留菜单。Linux 桌面环境可能需要首次手动允许启动，安装器不代为确认。它们都指向本目录下的 [studio.py](studio.py)。使用安装时选定的 Python，按需打开本机浏览器，无须启动常驻服务。菜单项只在正常部署时创建或更新，预演不写，卸载仅移除本安装器管理的入口。同名的其他入口保留。

也可在本目录执行 `python studio.py`（Windows）或 `python3 studio.py`（Linux）。`--check` 只核对启动条件，`--offline` 禁止本次管理过程中的 Dropbox 同步。自定义配置目录使用 `--codex-home 路径`，不接管默认菜单。必须先部署并有可用记忆库，等待恢复时先完成恢复。不要直接打开 `index.html`，不要把临时地址当作书签。关闭服务或空闲 30 分钟后重新启动即可。

## 观测与规则更新

新设备首次完整部署并选择 `--local-chats` 时附带[额度观测](memory/README.md#额度观测)，在 Windows 和 Linux 的 Studio 中选择「运行 → 形成诊断 → 额度观测」。额度按当前 Codex 账户读取，本机记忆提示单独估算，无额外模型请求。两端独立记录，不能相加。更新时保留开关，旧版升级可显式加 `--observe-quota`，停用加 `--no-observe-quota`。CLI 不在 PATH 时可用 `--quota-cli` 指定其绝对路径，缺失不阻塞记忆。等待恢复期间暂停，本地模式只计数

全局规则保留私聊边界、触发条件和入口，具体操作按需读[提炼说明](memory/CONSOLIDATION.md#从常驻规则进入)。更新前预演，更新后在新会话使用精简规则。若浏览器提示本机服务版本较早，退出 Studio 并从桌面快捷方式重新进入

## 首次安装

全新机器没有本地检出时使用下面两行。已有正确版本就进入其仓库根目录。

```sh
git clone --branch main https://github.com/Kaede-Rei/KR-Skills.git
cd KR-Skills
```

需要跨 Windows 和 Linux 同步本人新私聊的双方正文时，两端先更新。本人明确允许后在下列部署命令加 `--stage-dialogue`。例如在新机说「部署 gpt-chan，启用本人私聊双方暂存，从 Dropbox 恢复并开启增量同步」。首次仍要本人完成设备授权和 Hooks 信任。普通部署默认不开启正文暂存，后续更新保留本地选择，停止新采集用 `--no-stage-dialogue`

暂存为可读文本。当地 06:00 后首次合格私聊由当前模型分页提炼，成功后移除该页正文，未处理最长 7 天，明确约定与重要更正仍即时处理。详见[范围、额度与清理](memory/README.md#对话暂存)

Windows 使用 `python`，Linux 通常使用 `python3`。以下方案用于一人独享的本地 Codex，开启所有普通工作目录的自动记忆。缺失来源标签的转发文本可能被当成用户本人的话。多人或机器人共用环境请省去 `--local-chats`，改为逐会话开启或指定 `--private-root`。

```sh
python3 -B gpt-chan/scripts/deploy.py --local-chats --dry-run
python3 -B gpt-chan/scripts/deploy.py --local-chats --restore-first --connect APP_KEY
python3 -B gpt-chan/scripts/deploy.py --check
```

- 首次安装时创建本机独立环境，无需另装数据库服务。已有 JSON 用 `--upgrade-local` 逐项核对迁移，云端单文件升级另见[已有库升级](memory/README.md#已有库升级)
- 新机已获准恢复且允许后续上传时，用 `python3 -B gpt-chan/scripts/deploy.py --local-chats --connect APP_KEY --restore-first --enable-auto`。两端各自完成一次浏览器授权与 Hooks 信任。已有本机数据先比对，不强制覆盖
- `APP_KEY` 是原应用的公开标识。已配对时省去 `--connect APP_KEY`。未授权时可先安装，自动记忆将等待恢复。两端各自完成一次浏览器授权。初次使用且无云快照，将 `--restore-first` 改为 `--start-empty`。这不会清空已有数据
- `--check` 默认不联网，`--check --check-cloud` 用本机凭据只读验证指定快照，不恢复、不上传。无凭据、网络异常、绑定不一致或格式错误时给出提示。仅发现本机配置不等于凭据有效
- 仅要求本机授权时只用 `--connect APP_KEY`。安装器只在未配对时发起授权，再检查快照状态。失效后用记忆工具的 `connect --browser` 重新授权。正常升级直接重跑 `deploy.py`，保留原会话范围和恢复状态
- Windows 和 Linux 共用部署入口，更新时移除旧的自动续行偏好，不需要重置信任或云端配置。完整安装及 `--check` 用临时库验证不续行、按原窗口补记与集中回看，不调用真实模型
- `--local-only` 跳过云依赖，暂停 Hooks 和记忆命令的自动联网，保留凭据。切回完整部署后会沿用原有同步开关，若想保持关闭请先运行 `memory.py pause`。已有独立环境可用 `--memory-python` 指定解释器。安装器不会往用户指定的解释器里擅自安装库。
- `--memory-store` 指定独立新库，默认使用系统用户数据目录。不要指定原有 v1 库。正式部署会检查本机库状态，显示库位置与条数，不打印记忆正文。仅预演不读取记忆。隔离测试请同时指定独立的 `--codex-home` 和 `--memory-store`
- 想恢复逐会话授权，运行 `deploy.py --clear-private-roots`。已单独开启或关闭的会话继续遵从本机设置。重跑时不传范围参数即可保留当前范围。
- 单独更新 Hooks 用 `scripts/install_hooks.py update`，检查用 `check`。只安装技能及 Hooks 可用仓库根目录的 `python3 -B tools/install.py --skill gpt-chan --with-memory`，不写全局搭档规则，也不安装云依赖。
- `deploy.py --uninstall` 移除托管的规则段与两项 Hook，保留其他配置、技能链接、解释器、记忆和凭据。全局文件有更改时，本地保存原文件备份。云端撤权和本地数据删除要另外处理。

## 恢复边界

Git 中是通用人设、对话和传达规则、程序、测试与素材。Dropbox 只承载用户授权的记忆库。本机另行管理授权、会话开关、技能信任、设备路径和其他平台接入。不会复制聊天全文、其他技能、飞书登录、私人语音素材或整台设备的配置。模型和客户端差异仍可能影响表现。
