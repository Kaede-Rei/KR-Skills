<div align="center">

# KR-Skills

个人工程与科研工作流 Skills 集合

> 目标是把反复出现的真实工程与科研学习流程沉淀为小而清晰的 Skills，让 Agent 更快理解任务边界，优先基于实际证据工作，并输出可直接使用的结果

</div>

当前仓库优先解决八个高频问题

- 不知道该怎么描述仓库分析需求时，先让 Agent 看仓库，再帮助把真正的问题想清楚
- 已经知道要做什么时，把任务压缩成尽可能少且可验证的实施步骤，再交给 Codex 或其他 Agent 执行
- 面对复杂英文技术论文时，先用更容易理解的英语保持原始技术含义，再用中文确认和深化理解
- 向导师汇报或请教时，把口语草稿整理成礼貌自然的消息，同时保留真实进度、不确定性和个人时间边界
- 派工前查清已有交付，开会时聚焦未决问题，会后按项目更新日志，下次从尚未解决的事项接着跟进
- 设计机器人桌面软件时，每次按 SerialArm-Core `main` 的最新提交核对工作区层级、控件和动效
- 写裸机或 RTOS 固件时，理清谁来装配设备、谁来调度任务、哪些代码可以跨产品复用
- 做技术视频时，让 GPT 白龙娘沿用同一声线和固定立绘，关键读数和推导交给特写，回到人物时再换姿势

---

## 当前 Skills

| Skill | 解决的问题 | 典型输入 | 主要输出 | 详细介绍 |
|---|---|---|---|---|
| `repo-analysis-intake` | 仓库分析需求还很模糊 | `帮我看看这个仓库` `我很久没看了，现在什么情况` | 基于本仓库和相关 GitHub 上游证据给出分析与建议 | [repo-analysis-intake](#repo-analysis-intake) |
| `mini-step-plan` | 目标已经明确，需要工程实施计划 | `按这个方案给我步骤.md` `给 Codex 一个执行计划` | 先确认能复用什么，再给出含验证方式的最少实施步骤 | [mini-step-plan](#mini-step-plan) |
| `paper-deep-read` | 英文技术论文难读，需要真正理解而不是只做翻译 | `精读这篇论文` `这段 Method 看不懂` `这个术语是什么意思` | Paper English → Plain English → 中文深解，并区分论文结论与迁移推断 | [paper-deep-read](#paper-deep-read) |
| `advisor-message` | 给导师发消息时，希望礼貌清楚地表达原意 | `这段发老师怎么说` `给导师汇报进度` `帮我礼貌地问一下` | 可直接发送的消息或邮件，保留事实、研究不确定性和个人边界 | [advisor-message](#advisor-message) |
| `project-management` | 派工、会议与会后项目跟进 | `谁还在等我` `会后更新项目日志` | 已核实的进展、待决问题、主持提纲、项目日志与首页总览 | [project-management](#project-management) |
| `robot-desktop-ui` | 设计、实现或评审机器人桌面系统 | `按 Studio 设计设备工作区` `检查遥测页的层级与动效` | 跟踪 SerialArm-Core 最新 `main`，按 Studio 的实际布局和动效处理编辑、观测与回放 | [robot-desktop-ui](#robot-desktop-ui) |
| `mcu-c-architecture` | 划分 MCU 固件的产品逻辑、设备接口与平台适配 | `评审这套电机驱动的分层` `给同一设备族接入第二种驱动` | 模块职责、装配关系、接口设计与 C 文件模板 | [mcu-c-architecture](#mcu-c-architecture) |
| `gpt-chan` | 白龙娘技术解说与 AI 娘配音彩漫 | `用 04 试读两句` `按《帮我占的？》的画风排镜` | [五张解说立绘](#白龙娘解说动作组)、Remotion 眼口时间轴、[画风与分镜](#配音彩漫) | [gpt-chan](#gpt-chan) |

## 推荐工作流

```text
模糊的仓库需求
        ↓
repo-analysis-intake
        ↓
明确真正要解决的问题
        │
        ├── 故障与异常
        │      ↓
        │ systematic-debugging  如果可用
        │
        ├── 多种架构仍然合理
        │      ↓
        │ brainstorming  如果确有必要
        │
        └── 已经确定要实现什么
               ↓
        mini-step-plan
               ↓
          Codex / Agent 执行
               ↓
 verification-before-completion  如果可用
```

工程类 Skill 不要求每次串联

目标已经明确时可以直接使用 `mini-step-plan`

只是想恢复项目状态或检查现有实现时，可以只使用 `repo-analysis-intake`

论文学习走另一条独立链路

```text
已确定要读的英文论文
        ↓
paper-deep-read
        ↓
Paper idea / Paper English
        ↓
Plain English
        ↓
中文深解 + Technical Vocabulary
        ↓
形成明确的研究或复现想法
        ↓
mini-step-plan  如果进入工程实施
```

`paper-deep-read` 不负责把论文搜索、日报筛选、影响因子核验和深度阅读全部混成一个大 Skill

向导师沟通可以独立使用 `advisor-message`：提供草稿或要点，即可得到适合发送的文字；不需要先运行论文阅读或工程规划 Skill

---

## repo-analysis-intake

> Inspect first, ask only what cannot reasonably be inferred

用于用户知道自己想分析仓库，但暂时不知道应该具体问什么的场景

例如

```text
帮我分析一下这个仓库
```

```text
前两个星期忙其他事情去了
现在回来不知道这个项目做到哪里了
```

```text
这两个仓库需要融合
但我暂时不知道应该先看什么
```

### 工作方式

Agent 先读取必要的仓库证据，而不是先把一份长问卷丢回给用户

通常关注

- README 和入口文档
- 顶层目录
- docs 和计划文件
- 最近 commit
- 相关 branch PR Issue
- 构建与依赖配置
- 测试和 CI
- 与当前问题直接相关的源码

然后根据真实仓库状态给出最多三个值得继续追的方向

例如

```text
A 恢复项目状态
B 检查实现正确性
C 决定下一步
D 我也不确定，你继续替我筛
```

默认规则

- 每轮最多问一个问题
- 默认最多三轮澄清
- 能从上下文推断的信息不重复询问
- 必须允许用户选择 `我也不知道` 或让 Agent 继续判断
- 一旦真实任务足够明确就停止提问并开始分析
- 用户仍然说不清时，不无限追问，直接给出当前最有价值的证据化分析

常见收敛方向

- Context recovery
- Correctness review
- Failure diagnosis
- Architecture or integration decision
- Repository quality review
- Next-step decision

涉及新增能力、调整技术方案或集成时，先从本仓库定位缺口，再到 GitHub 找类似实现，优先查官方仓库、框架或标准维护方以及原作者的项目，核对具体实现、版本和接入成本后给建议

单纯恢复项目进度可以直接用本仓库证据

分析先回答问题，把关键证据链接放在相应发现旁边

需要实施规划时，把现有基线和已核验的 GitHub 来源交给 `mini-step-plan`

目录

```text
repo-analysis-intake/
├── SKILL.md
├── TEST_CASES.md
└── agents/
    └── openai.yaml
```

---

## mini-step-plan

> Use the shortest path that can implement and verify the requested capability

用于目标已经明确，需要把工作拆成尽可能少、可以真实验收的工程步骤时

只要计划时按要求返回正文或写入指定的计划文件，遇到异常或多种可行架构时，只借用相关技能的只读排查与方案比较方法，不额外写设计稿、修改代码、连接硬件或提交变更，明确要求实施时再按授权范围执行

先看本仓库能复用的实现和依赖，再对每个关键技术决策分别查 GitHub 上游，同一决策和兼容版本的证据可以从仓库分析直接接过来

用户已指定确切改动且未要求调研，本地能定位入口并区分新旧行为，也没有接口、版本、兼容或失败处理等待决问题时，可以只列本地依据

是否调研取决于技术决策，即使同为 XS，改一个已知默认值和增加一个涉及参数解析的新开关也可能需要不同的依据

方案依据逐项列出已核对的仓库、用途、版本、可复用部分与本地缺口，优先链接到固定提交，交付前用对应版本的源文件核对链接落点，行号无法确认时给出文件链接和准确的函数名、测试名或章节名

### 阅读顺序

两种模板都从任务名、推荐做法和关键依据开始，依据中的每项技术决策要对应落地步骤；每步写清实际入口、处理方式、必要的接口交接，以及具体输入和可观察的验证结果；Compact 用短清单，Full 保留执行所需的子项；最少步骤不等于省略实现细节；交付前对照最终草稿检查依据和步骤两边是否齐全，需要交给 Codex 的共享执行约定只在文末出现一次

### 任务规模

采用敏捷相对估算中的 T-shirt sizing，根据改动范围、接口与集成复杂度、关键未知项和验证成本，在方案开头写明规模及理由，例如 **规模** XS（Extra Small） · 改动集中在一个已有入口，可直接验证 [Atlassian 估算指南](https://www.atlassian.com/agile/project-management/estimation#how-story-point-scales-work)

XS（Extra Small）和 S（Small）默认使用 `COMPACT_TEMPLATE.md`

M（Medium）和 L（Large）默认使用 `STEP_TEMPLATE.md`

XL（Extra Large）先划成可以独立验收的阶段，只详细规划当前阶段

### Step deletion test

每一个主步骤都必须问

```text
If this step is removed, can the current goal still be implemented and verified correctly
```

如果答案是可以，则删除这个步骤或放入 Later Optional

代码阅读、架构理解、定位修改点、build、格式化、文档更新、commit 和汇报不会因为流程习惯自动成为独立主步骤

### Investigation Step Gate

只有真正存在阻塞实现的技术未知项时，才允许建立独立 Investigation Step

必须同时满足

- 存在具体未知问题
- 普通实施前检查不足以解决
- 调查有明确问题
- 调查有明确退出条件
- 调查结果会直接决定下一步实现

因此 `分析项目` `理解代码` `设计方案` `研究架构` 这类模糊步骤默认不成立

### Minimum Evidence Ladder

验证优先使用最低成本且足以证明当前完成条件的证据

```text
1 static inspection / configuration validation
2 existing unit or component tests
3 build / lint / compile
4 simulation / replay / CSV / rosbag
5 bench or subsystem hardware test
6 full real-machine test
```

低成本证据已经足够时，不继续升级验证成本

真机实验默认每个 capability 为零次或一次，只有完成条件确实依赖硬件行为时才增加

### Plan change budget

执行中发现新问题时，不直接推翻整个计划

先判断

```text
Does this block the current goal or invalidate the current plan
```

不阻塞则进入 Later Optional

确实阻塞则保留已经完成和仍然有效的步骤，只对受影响部分做最小增量修改

### Agent Prompt

执行某一步时，只需把该步和文末的共享执行约定一起交给 Codex

交付前遮住其他章节，确认执行者仍能找到必要的前置接口、改动边界和验证方法，跨步骤的组合输入与预期结果放在首次能执行该检查的步骤中

主要约束包括

- 修改前先读直接相关代码
- 保持项目当前代码风格和接口模式
- 优先复用已有实现、标准库或现有依赖，只做满足目标所需的最小改动
- 不顺手重构
- 不主动新建分支或 commit push
- 只修改当前步骤真正需要的文件
- 不提前扩散 README CHANGELOG 设计文档和其他计划文档修改
- 复用现有检查或一次性命令验证，交付不新增测试文件、测试夹具或 `tests/`，清理本次临时验证产物
- 必须报告真实执行过的验证命令和真实结果
- 没有新鲜证据不能写 PASS

共享约定要求自然语言全文不使用中文句号，段落末尾不加标点，代码和命令按原语法书写

目录

```text
mini-step-plan/
├── SKILL.md
├── COMPACT_TEMPLATE.md
├── STEP_TEMPLATE.md
├── TEST_CASES.md
└── agents/
    └── openai.yaml
```

---

## paper-deep-read

> Understand the paper through simpler English first, then use Chinese to verify and deepen the technical idea

用于已经确定论文或具体阅读目标，希望真正读懂英文技术内容而不是只得到中文摘要的场景

例如

```text
这篇论文帮我完整精读
英文多一点，用更通俗的英语解释，再用中文帮我理解
```

```text
Method 这一节我看不懂
按 Paper English -> Plain English -> 中文深解 来讲
```

```text
contact-consistent equilibrium 到底是什么意思
```

### 阅读模式

| Mode | 使用场景 | 默认重点 |
|---|---|---|
| `QUICK` | 快速判断论文核心内容 | Problem / Core idea / Method map / Main evidence |
| `SECTION` | 精读 Abstract Method Experiment 等单个章节 | 只深入目标章节和必要上下文 |
| `DEEP` | 完整精读 | Abstract → Method → Equations → Experiments → Limitations |
| `TARGETED` | 单个术语 句子 方程 图或 claim | 直接解决当前卡点，不重讲整篇 |

### 核心阅读链

重要技术内容优先使用

```text
Paper idea
    ↓
Plain English
    ↓
中文深解
```

默认约 55% 到 65% 英文，35% 到 45% 中文，但不是机械计算字数

英文主要负责准确解释论文 claim、method、technical vocabulary 和 sentence logic

中文主要负责技术直觉、数学和控制含义、易错点以及与已有知识的连接

### Claim boundary

必须区分

```text
Paper claim
论文明确提出或实验直接支持

Interpretation
为了帮助理解进行的解释

Inference
根据论文进一步得到的合理推断

Project connection
迁移到其他项目后的新想法
```

不能把对农业机器人、机械臂或其他项目的迁移设想写成作者已经验证的结果

### Technical Vocabulary

不生成大而泛的中英单词表

优先解释在当前论文里真正有技术含义的表达，例如

- structured action representation
- contact-consistent equilibrium
- direction-dependent stiffness
- demonstration manifold
- motion field

每个重要术语关注

```text
Meaning in this paper
      ↓
Plain-English definition
      ↓
中文概念
      ↓
Why the wording matters
      ↓
Common misunderstanding
```

### Sentence Clinic

只对真正阻碍理解的复杂句子使用

关注

- Main subject
- Main verb
- Main complement
- Important modifier
- Logical connector
- Plain English rewrite

不是把整篇论文变成英语语法课

### Equation and experiment

公式不只解释符号，还需要连接数学含义、物理直觉、边界情况和论文方法

实验则至少区分

```text
What hypothesis is being tested
What baseline is used
What metric is measured
What conclusion is actually supported
```

避免看到某个指标更高就直接推导成方法在所有维度都更好

### Research connection

默认最多给三个真正有依据的连接，并标记为

- `Directly reusable`
- `Adaptable`
- `Research inspiration`

当阅读最终形成明确的复现或集成任务时，再交给 `mini-step-plan`

目录

```text
paper-deep-read/
├── SKILL.md
├── READING_TEMPLATE.md
├── TEST_CASES.md
└── agents/
    └── openai.yaml
```

---

## advisor-message

> Keep the student's meaning, facts, uncertainty, and boundaries intact

用于学生把口语草稿或零散要点整理成适合发给导师、任课教师的消息

常见场景

- 汇报科研进度和暂未确定的实验结果
- 请教具体问题、请求论文或材料反馈
- 约时间、说明延期、表达不同意见或时间限制

默认只给一版可以直接发送的正文，渠道不明时按简短中文聊天消息处理

明确要求邮件时，再按需要给主题、称呼、正文和署名

### 表达边界

- 礼貌、自然、清楚，不套用体制内汇报风或过度谦卑的敬辞
- 保留真实进度，不把未开始写成正在推进，不把未完成写成基本完成
- 保留“可能”“初步”“尚未验证”等研究不确定性
- 不新增实验结果、理由、交付期限、行动承诺或可用时间
- 尊重学生的异议和时间边界，不自动改成无条件服从
- 已有信息足够时直接改写，不先询问专业、年级或导师性格

目录

```text
advisor-message/
├── SKILL.md
├── TEST_CASES.md
└── agents/
    └── openai.yaml
```

---

## 使用示例

### 只知道要分析仓库

```text
使用 repo-analysis-intake

https://github.com/example/project

我有一阵子没看这个项目了
现在不知道做到什么程度了
```

Agent 应先读取仓库，再帮助恢复上下文，而不是要求用户先写完整需求

### 分析两个仓库如何融合

```text
使用 repo-analysis-intake

仓库 A
https://github.com/example/a

仓库 B
https://github.com/example/b

我需要把 A 里的某个能力融合进 B
先帮我判断两个仓库当前情况和正确性
```

Agent 应先做足以暴露关键差异的比较，再决定继续 correctness review architecture decision 或 implementation planning

### 已经知道要做什么

```text
使用 mini-step-plan

当前项目已经完成 Step1 和 Step2
现在只需要完成 Runtime 接入和最小验证
给我新的步骤.md
```

已经完成的能力必须进入 baseline，不能重新计算为实施步骤

### 精读英文技术论文

```text
使用 paper-deep-read

请精读这篇论文的 Method
英语多一点，先用简单英语解释，再用中文深化
特别解释 action representation 和 impedance 部分
```

Agent 应优先回到论文原文，区分 Paper claim、Interpretation 和 Project connection，并只对真正困难的术语、句子和公式做深入拆解

### 给导师汇报并请教下一步

```text
使用 $advisor-message

帮我改成发给导师的微信，礼貌自然就行

老师，baseline 跑通了，新方法只测了两个随机种子
结果有点波动，还不确定提升稳不稳定
您看先补种子还是先查方差
```

Agent 应保留实验条件和不确定性，明确请教下一步，不写成已证明有效，也不擅自承诺补实验的期限

---

## robot-desktop-ui

每次使用都以 SerialArm-Core `main` 分支的最新提交为准；先比较本地与远端的提交关系，本地领先时保留尚未推送的优化，远端领先时读取远端版本；不跟随其他检出分支，也不读取未提交的工作区改动

在技能目录运行 `python3 scripts/verify-reference.py` 查看本次采用的提交与渲染器差异；仓库不在默认位置时用 `SERIALARM_REPO` 指定路径；随包源码和实窗图只记录取样时的状态，更新 Studio 不必先改技能里的版本号

[Skill 入口](robot-desktop-ui/SKILL.md) · [跟踪 main 与复现](robot-desktop-ui/references/sources.md) · [实窗样本](robot-desktop-ui/references/screens.md) · [示教与回放](robot-desktop-ui/references/teaching-and-replay.md) · [第三方声明](robot-desktop-ui/THIRD_PARTY_NOTICES.md)

## mcu-c-architecture

同一块板子要接两家厂商的电机，哪些代码需要跟着变？用 `$mcu-c-architecture` 检查从任务调度到设备通信的调用路径，区分产品选择、设备能力和板级适配

- `product/app` 安排调用时机与跨服务的数据流，`product/assemble` 选择驱动、绑定依赖，`product/service` 实现具体任务
- `components/device` 定义设备族的公共接口和所需端口，`platform` 提供与 MCU、SDK、板卡相关的实现
- 新增模块时，按现有工程选择文件结构，使用随附的 C 代码片段生成文件骨架

[Skill 入口](mcu-c-architecture/SKILL.md) · [C 代码片段](mcu-c-architecture/assets/c.json)

## gpt-chan

### 配音彩漫

《帮我占的？》的[独立画风手册](gpt-chan/references/art-direction.md)收录 `good` 的 16 份参考图和另 32 份正片原画与分层素材。先看 G40 的双人光色，再把抱书、轻笑和反打放在一起看。图题可点开看同尺寸预览

- **人物怎么画**　[梗鲸角色百科](https://aigengtu.com/characters)可按角色查立绘与三视图。[本地版本核对表](gpt-chan/references/character-views.md)分清画师原图、站内二创与本片定稿，附 GPT 和 Claude 的侧背面例图
- **镜头怎么接**　参考[飞书《AI日式2D动画完全指北 - 技》](https://bcn9abp8iec7.feishu.cn/wiki/Pbn5wqFDxiWdSJkgYb7cd5xdnyb)的制作方法。[本地分镜与剪辑说明](gpt-chan/references/comic-direction.md)保留方法摘要、机位示例和第五版实剪时间，画风单独沿用本片原画

### 技术讲解

从一段技术笔记开始，先挑出观众能在画面里验证的现象。比如两根针尖已经碰到一起，换个姿态再碰一次，模型为什么算出了另一个位置？白龙娘在开头提出问题，等针尖和误差曲线出现，就把画面留给实验

### 白龙娘解说动作组

![白龙娘五张全身立绘，依次为托掌、收手、托颏、转身侧看、指向](gpt-chan/assets/body-poses/poses-review.png)

[托掌](gpt-chan/assets/body-poses/01-present.png) · [收手](gpt-chan/assets/body-poses/01b-gather.png) · [托颏](gpt-chan/assets/body-poses/02-think.png) · [转身侧看](gpt-chan/assets/body-poses/02b-glance.png) · [指向](gpt-chan/assets/body-poses/03-point.png)

角色设计与原画来自 [ZipZipPipe《AI娘化》](https://www.pixiv.net/artworks/148186519)。本项目用 AI 逐张重绘解说姿势。**使用时请标注原作者，仅限非商业使用**。详见[原作链接、使用范围与视频署名示例](gpt-chan/assets/body-poses/NOTICE.md)

按[动作对照表](gpt-chan/references/direction.md#出镜时选一张)选图，将用到的 1086 × 1448 单图和署名文件放入 Remotion 工程的 `public/body-poses/`。[固定立绘组件](gpt-chan/assets/StillPortrait.tsx)已为五张图分别校准眼口位置。预览第 03 格是托颏，在时间轴里填 `"pose": "02-think"`

### 先试两句

```text
用 $gpt-chan 和 default-voice 试读下面两句，先给我听干声

针尖的位置算准了，重力补偿就一定准吗？
连杆水平静止时，重力矩是一点九六二牛米
```

这两句分别用来听问句的停顿和小数的读法。默认声线 `default-voice` 来自试听 04。按手头的文件选择下表中的步骤，具体命令见 [04 声线生成与复用](gpt-chan/references/voice.md)

| 手头有什么 | 从哪里开始 |
|---|---|
| 已经能运行 `GPT-Sound` | 按「日常配音」直接试读。没有本地辅助脚本时，用第 4 节的命令行示例 |
| 换了电脑，保留了原始参考音 | 一起迁移 `default-voice/` 下的 `reference.wav` 和 `reference.txt`，完成第 1、2 节后跳到第 4 节，用 Base 配音 |
| 没有原始参考音 | 按第 1 至 4 节用 VoiceDesign 生成候选音，试听确认后再录整段。同样的提示词和种子也可能生成有差异的音色 |

### 从配音到画面

按实际录音的停顿排字幕，用字幕编号选择出镜区间。已有干声时用 `track.py --voice` 估算开合，有逐音素时间和唇形时用 `--events`。两种输入选一种，最后再混入音乐和音效

同一段出镜用一张立绘，人物只动眼睛和嘴巴。比如开头用托掌引出问题，人物消失后推近针尖，让观众看清两次测量差在哪里。镜头恢复原构图时再换托颏立绘，接着问误差从哪儿来

核对口型时，用[七格](gpt-chan/references/mouth/approved-07.png)看嘴唇与鼻尖的相对位置，用[十六帧](gpt-chan/references/mouth/approved-16.png)检查眨眼、元音和收口。这两张[试镜裁片](gpt-chan/references/mouth.md)仅供个人非商业对照，使用时请保留 ZipZipPipe 和 LangCore 的署名

仓库保留五张解说定稿和动作组预览，原作者的源图、其他试镜姿势、推理引擎、权重、参考音和项目录音仍由制作工程单独管理

[Skill 入口](gpt-chan/SKILL.md) · [口型与透视](gpt-chan/references/mouth.md) · [角色出处](gpt-chan/references/sources.md) · [分镜示例](gpt-chan/references/direction.md) · [Remotion 接入](gpt-chan/references/timeline.md) · [测试](gpt-chan/TEST_CASES.md)

## project-management

从项目分工、日志、近期聊天和实际交付中核实当前情况，跟进个人承诺与待决策事项。组会按上次安排逐项追问，大会分别准备主持人提纲与公开内容。获准会后更新项目日志时，先更新子页的当前情况与倒序历史，再同步首页总览，分别回读。仅预览或限定页面时遵守指定范围

可以直接问「上次组会安排的事，今天哪些还值得问」「把这次会议整理成项目日志草稿，先别写入」。真实项目入口和账号配置留在各自的工作区

[技能入口](project-management/SKILL.md) · [会议辅助](project-management/references/meeting.md) · [日志维护](project-management/references/project-log.md) · [试用场景](project-management/TEST_CASES.md)

## 安装与使用

每个 Skill 目录都是独立单元

将需要的 Skill 目录复制或链接到当前 Agent 能读取的 Skills 目录中即可

建议完整保留以下文件

- `SKILL.md` 定义行为
- `agents/openai.yaml` 提供 Skill 元数据
- 按目录保留随附的 `references/`、`assets/`、`scripts/` 和模板，确保文档链接和脚本能找到所需文件
- 有 `TEST_CASES.md` 时，按其中的用例检查重要行为是否回归

## 仓库约定

新增或修改 Skill 时优先遵循

- 一个 Skill 只解决一个清晰问题
- 能通过已有上下文推断的信息不要再次询问
- 不因为某个工具或子 Skill 存在就强制调用
- 优先真实项目证据而不是猜测
- 优先最小可验证路径
- 已完成工作不重复进入进度统计
- 非当前目标内容进入 Optional 而不是主线
- 重要行为变化同步增加 `TEST_CASES.md`
- `agents/openai.yaml` 应直接说明 Skill 的触发场景

## 仓库结构

```text
KR-Skills/
├── README.md
├── mini-step-plan/
│   ├── SKILL.md
│   ├── COMPACT_TEMPLATE.md
│   ├── STEP_TEMPLATE.md
│   ├── TEST_CASES.md
│   └── agents/
│       └── openai.yaml
├── repo-analysis-intake/
│   ├── SKILL.md
│   ├── TEST_CASES.md
│   └── agents/
│       └── openai.yaml
├── paper-deep-read/
│   ├── SKILL.md
│   ├── READING_TEMPLATE.md
│   ├── TEST_CASES.md
│   └── agents/
│       └── openai.yaml
├── advisor-message/
│   ├── SKILL.md
│   ├── TEST_CASES.md
│   └── agents/
│       └── openai.yaml
├── project-management/
│   ├── SKILL.md
│   ├── TEST_CASES.md
│   ├── agents/openai.yaml
│   └── references/
│       ├── context.md
│       ├── dispatch-check.md
│       ├── meeting.md
│       ├── project-log.md
│       └── personal-followup.md
├── mcu-c-architecture/
│   ├── SKILL.md
│   ├── agents/openai.yaml
│   └── assets/c.json
├── gpt-chan/
│   ├── SKILL.md
│   ├── TEST_CASES.md
│   ├── agents/openai.yaml
│   ├── assets/
│   │   ├── body-poses/
│   │   │   ├── 01-present.png
│   │   │   ├── 01b-gather.png
│   │   │   ├── 02-think.png
│   │   │   ├── 02b-glance.png
│   │   │   ├── 03-point.png
│   │   │   ├── poses-review.png
│   │   │   └── NOTICE.md
│   │   ├── Presenter.tsx
│   │   ├── ProfileMouth.ts
│   │   └── StillPortrait.tsx
│   ├── scripts/
│   │   ├── track.py
│   │   ├── test_track.py
│   │   ├── test_presenter.ts
│   │   └── test_portrait.ts
│   └── references/
│       ├── art-direction.md
│       ├── art-direction/
│       │   ├── good/
│       │   └── film/
│       ├── character-views.md
│       ├── comic-direction.md
│       ├── sources.md
│       ├── direction.md
│       ├── mouth.md
│       ├── voice.md
│       ├── mouth/
│       │   ├── approved-07.png
│       │   └── approved-16.png
│       └── timeline.md
└── robot-desktop-ui/
    ├── SKILL.md
    ├── TEST_CASES.md
    ├── THIRD_PARTY_NOTICES.md
    ├── agents/openai.yaml
    ├── assets/
    │   ├── reference.json
    │   ├── renderer/
    │   └── studio-main/
    ├── scripts/verify-reference.py
    └── references/
        ├── design-system.md
        ├── screens.md
        ├── parameter-center.md
        ├── layout-recipes.md
        ├── components-and-feedback.md
        ├── robot-state-and-connection.md
        ├── teaching-and-replay.md
        ├── visualization-theme.md
        ├── motion-and-scroll.md
        ├── workflows.md
        └── sources.md
```

## 当前方向

这个仓库优先服务真实工程、科研阅读与协作工作流，而不是建设一个大而全的 Skill 集合

后续新增 Skill 时优先从反复出现的真实工作流问题中抽取，而不是为了补齐分类而增加 Skill
