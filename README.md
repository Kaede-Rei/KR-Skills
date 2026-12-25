# KR-Skills

个人工程、科研与协作技能库。按任务选择入口，目录用于分类，调用时沿用原来的 `$skill-name`

## 从任务出发

| 想做什么 | 入口 | 使用范围 |
| --- | --- | --- |
| 和白龙娘讨论、代拟消息、配音或制作视频 | [gpt-chan](gpt-chan/SKILL.md) | 一个角色入口，按场景读取资料 |
| 久未接触一个仓库，先判断现状和下一步 | [repo-analysis-intake](workflow/repo-analysis-intake/SKILL.md) | 先看代码与已有证据，再澄清仍影响判断的问题 |
| 把已确定的方案写成可验收的步骤 | [mini-step-plan](workflow/mini-step-plan/SKILL.md) | 复用分析结论，已完成工作不重复安排 |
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

将选中的技能目录完整链接或复制到 Agent 的技能目录，保留原目录名。每个含 `SKILL.md` 的目录是独立单元，分类目录无需安装。账号、机器路径、模型权重、项目录音和私有工作记录留在本机

维护时让入口说明触发条件和任务边界，具体做法按需放入 `references/`，可重复执行的操作放入 `scripts/`，模板和制作素材放入 `assets/`。调整行为时以实际任务和回归用例核对，保留来源和授权声明
