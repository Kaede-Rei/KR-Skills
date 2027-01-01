# KR-Skills

个人工程、科研与协作技能库。按任务选择入口，目录用于分类，调用时沿用原来的 `$skill-name`

## 一句话部署整库

> 帮我把 Kaede-Rei/KR-Skills 完整部署到本机 Codex，个人普通会话启用记忆，换机先恢复 Dropbox，列出还需要我确认的步骤

完整部署请用 [tools/deploy.py](tools/deploy.py)。Windows 和 Linux 各执行一次。Codex 先找完整的本地检出，核对来源、分支、本地改动和 `CODEX_HOME`。新机没有仓库时，在长期保留的目录里执行下方第一条命令。已有干净的 `main` 检出时用 `git pull --ff-only` 更新。仍在旧部署分支时，先按[换回主分支的说明](gpt-chan/README.md#从旧部署分支更新)核对。需要 Python 3.12+ 和 venv，Windows 可将 `python3` 换为 `python`

```sh
git clone --branch main https://github.com/Kaede-Rei/KR-Skills.git
cd KR-Skills
python3 -B tools/deploy.py --dry-run --local-chats --restore-first
python3 -B tools/deploy.py --local-chats --restore-first
python3 -B tools/deploy.py --check
```

- **额度观测**　首次个人完整部署选 `--local-chats` 时附带 [Studio 观测页](gpt-chan/memory/README.md#额度观测)，两端只记本机数字。更新保留原选择，显式开启用 `--observe-quota`，关闭用 `--no-observe-quota`，需要指定 Codex 程序时加 `--quota-cli 绝对路径`
- **可选对话暂存**　经本人授权后在两端部署时追加 `--stage-dialogue`，仅合格新私聊的双方正文随已有授权增量同步，停止新采集用 `--no-stage-dialogue`，详见[范围与清理](gpt-chan/memory/README.md#对话暂存)
- **首次部署**　脚本按九项清单核对检出和同名技能，预演全部链接与个人配置后再安装，最后检查全库和 gpt-chan。出现本地副本差异、重复入口或冲突先核对，不自动替换。个人设备可选 `--local-chats`。多人共用时省去该项，按会话启用，或重复传入 `--private-root 绝对路径` 指定范围
- **换机恢复**　`--restore-first` 在恢复前暂停自动记忆。新设备未授权时，可在本人终端正式部署时加 `--connect APP_KEY` 配合浏览器完成授权。只在本人明确同意后访问云端，空库先只下载，本人明确允许自动同步时可同传 `--enable-auto`，恢复校验通过后打开本机开关。已授权后需要核对远端时使用 `--check --check-cloud`。确认无需恢复才选 `--start-empty`，不导入旧库
- **记忆存储**　两端各有独立的本机 SQLite 离线库，Dropbox 应用文件夹按记录同步。既有 JSON 用 `--upgrade-local` 在本机迁移，经授权的云端升级与跨端恢复见[记忆库说明](gpt-chan/memory/README.md#本机-sqlite-与-dropbox-增量同步)
- **本地使用与更新**　仅本地模式用 `python3 -B tools/deploy.py --local-only`，检查时也加 `--local-only`。日常更新重跑原模式，省去范围与首次恢复参数。使用其他 Codex 目录时始终增加 `--codex-home 路径`。单独使用 `--uninstall` 仅移除 gpt-chan 托管的规则和 Hooks，保留技能、依赖和本机数据
- **全局规则审核**　按[部署后审核说明](gpt-chan/README.md#部署后请用户审核)，在答复中明确说明全局 `AGENTS.md` 是新建、更新还是未更改。附上安装器输出的本机审核链接与本次备份链接（如有）。以正式部署结果为准，勿遗漏后续核查前已写入的改动
- **部署结束**　分别报告入口检查、Hooks 审阅、Dropbox 绑定、恢复与自动同步、可选功能的实际验证情况。首次或定义有变时，本人在 Codex 的 Settings → Hooks 或 CLI 的 `/hooks` 审阅两项 gpt-chan memory，之后新开对话。SP 桌面 API、[补记插件](workflow/super-productivity/references/agent.md)、飞书账号、04 参考音与机器人界面的最新上游按需另验。全库检查不读 SP 任务、不发桥接请求、不自动安装这些软件或复制凭据

**把 KR-Skills/gpt-chan 部署到本机 Codex**　按 [新机部署与更新](gpt-chan/README.md) 安装角色、交流规则、记忆 Hooks 和 Dropbox 同步依赖。Windows 和 Linux 各装一次，个人数据留在仓库外

## 从任务出发

| 想做什么 | 入口 | 使用范围 |
| --- | --- | --- |
| 和白龙娘讨论、代拟消息、配音或制作视频 | [gpt-chan](gpt-chan/SKILL.md) | 一个角色入口，按场景读取资料 |
| 久未接触一个仓库，先判断现状和下一步 | [repo-analysis-intake](workflow/repo-analysis-intake/SKILL.md) | 先看代码与已有证据，再澄清仍影响判断的问题 |
| 把已确定的方案写成可验收的步骤 | [mini-step-plan](workflow/mini-step-plan/SKILL.md) | 复用分析结论，已完成工作不重复安排 |
| 管理 Super Productivity 的个人待办 | [super-productivity](workflow/super-productivity/SKILL.md) | Windows 和 Linux 的任务、项目结构、[历史补记与插件接入](workflow/super-productivity/references/agent.md) |
| 设计或评审 MCU 固件 | [mcu-c-architecture](engineering/embedded/mcu-c-architecture/SKILL.md) | 产品、设备、平台职责和 [C 文件模板](engineering/embedded/mcu-c-architecture/assets/c.json) |
| 沿用 SerialArm Studio 的界面与交互 | [robot-desktop-ui](engineering/robotics/robot-desktop-ui/SKILL.md) | 跟踪 SerialArm-Core 最新 main，保留目标产品的业务与硬件语义 |
| 看懂英文论文、公式与实验 | [paper-deep-read](research/paper-deep-read/SKILL.md) | 原文、浅显英语、中文深解，分清论文证据与迁移推断 |
| 向导师汇报、请教或约时间 | [advisor-message](collaboration/advisor-message/SKILL.md) | 保留实际进展、不确定性和个人时间边界 |
| 协调项目、准备会议、核实派工或更新日志 | [project-management](collaboration/project-management/SKILL.md) | 查清已有交付和待决事项，依授权处理写入与回读 |

## 几种搭配

- **仓库分析与实施**　目标模糊时从 `repo-analysis-intake` 开始。已明确要写计划时直接使用 `mini-step-plan`，复用适用于当前版本的上游证据。只做分析或规划时保持原工程不变
- **项目协作**　`project-management` 核对日志、分工、群聊和交付。代用户传达时按 `gpt-chan` 的[传达口径](gpt-chan/references/interaction/dispatch.md)拟稿，由对应平台工具在授权范围内发送
- **机器人桌面软件**　按[版本选择](engineering/robotics/robot-desktop-ui/references/source/serialarm-core.md)获取设计标准。修改 Studio 本身时按新需求演进，其他工作台优先复用 Studio 的布局、控件和动效

## 白龙娘出镜与彩漫

![托掌、收手、托颏、转身侧看、指向](gpt-chan/assets/body-poses/poses-review.png)

五张立绘基于 ZipZipPipe《AI 娘化》原画重绘，使用时标注原作者，仅供非商业使用。见[素材声明与署名示例](gpt-chan/assets/body-poses/NOTICE.md)

- **技术讲解**　[04 声线](gpt-chan/references/voice/voice.md) · [出镜调度](gpt-chan/references/presentation/direction.md) · [眼口与时间轴](gpt-chan/references/presentation/timeline.md) · [回归检查](gpt-chan/TEST_CASES.md)
- **剧情彩漫**　[角色版本](gpt-chan/references/comic/character-views.md) · [《帮我占的？》画风手册](gpt-chan/references/comic/art-direction.md) · [分镜与剪辑](gpt-chan/references/comic/comic-direction.md)

## 使用与维护

仓库按领域分层，安装目录保持扁平。每个包含 `SKILL.md` 的目录是独立单元。以下命令在仓库根目录运行，使用 Python 3.12 或更高版本。安装和诊断只用标准库

```sh
python -B tools/install.py --group engineering --dry-run
python -B tools/install.py --skill gpt-chan
python -B tools/install.py --group workflow --skill paper-deep-read
python -B tools/doctor.py
```

- [安装](tools/install.py)默认写入 `$CODEX_HOME/skills`，未设置时使用 `~/.codex/skills`。用 `--dest` 指定其他目录。Windows 创建目录联接，其他平台创建符号链接，独立副本用 `--copy`
- 可多次指定 `--skill` 或 `--group`，整库安装用 `--all`。已有相同链接或副本会保留，发现冲突时整批停止，先核对本地改动。移动仓库后检查并重建失效的链接
- [诊断](tools/doctor.py)对比本仓库与安装位置，报告重复入口、链接错误和副本差异。按需安装时允许缺项，整库检查加 `--require-all`

## 重构后的引用

旧版根目录下的七个独立技能按上表定位。仓库外的配置和脚本应引用表中实际所在目录，按技能名调用时不加分类前缀

- `gpt-chan` 仍在根目录。[人设](gpt-chan/references/identity/persona.md)与[对话](gpt-chan/references/interaction/conversation.md)分开维护。制作工程的 `GPT_CHAN` 仍指向技能根目录，时间轴从 [scripts/animation](gpt-chan/scripts/animation/track.py) 导入，三个出镜组件位于 [assets/remotion](gpt-chan/assets/remotion/)，立绘路径不变
- [Studio 上游](engineering/robotics/robot-desktop-ui/references/source/serialarm-core.md)与[历史样本](engineering/robotics/robot-desktop-ui/assets/serialarm-studio/reference.json)独立检查。实时查询用 `scripts/verify-reference.py`，离线维护用 `scripts/verify-assets.py`，均从技能目录执行
- 计划和精读模板放在各自技能的 `assets/`，回归场景放在 `tests/`。外部副本需要完整同步，不能只更新入口

## 提交前验证

[离线校验](tools/validate.py)需要 PyYAML，运行 Git 分支测试还需本地 Git。第一条检查名称、元数据、相对路径、锚点和 Studio 样本，第二条加跑时间轴、版本选择与安装回归，不联网、不连接设备

```sh
python -B tools/validate.py
python -B tools/validate.py --test
```

需要检查制作效果时，在有 React 和 Remotion 依赖的环境按[出镜测试](gpt-chan/tests/presentation.md#眼口图层与切镜)编译组件、运行浏览器像素检查。按技能的 `tests/` 复核实际对话与业务场景，脚本无法判断措辞和视觉效果是否符合预期

账号、机器路径、模型权重、项目录音和私有工作记录留在本机

维护时让入口说明触发条件和任务边界，具体做法按需放入 `references/`，可重复执行的操作放入 `scripts/`，模板和制作素材放入 `assets/`。调整行为时以实际任务和回归用例核对，保留来源和授权声明
