---
name: robot-desktop-ui
description: 跟踪 SerialArm-Core main 分支的最新提交，以 SerialArm Studio 为模板设计、实现或评审机器人桌面工作台的布局、明暗主题、控件与动效，适用于设备接入、逐轴参数、三维对照、标定、遥测和示教回放；纯控制算法、驱动和无界面改动不使用
---

# 机器人桌面界面

视觉和动效以 SerialArm-Core `main` 分支最新提交中的 SerialArm Studio 为唯一标准；每次任务重新查询，包括同一会话里的下一次修改，不沿用上次记下的提交号

## 先取最新 main

在本技能目录运行以下命令，记下输出中 `SerialArm-Core main` 一行的完整 SHA；本次只从导出的 `launcher` 目录查页面、样式和行为

```sh
work=$(mktemp -d)
python3 scripts/verify-reference.py --export "$work/launcher"
```

脚本比较本地与远端 `main`，选取包含另一端历史的较新提交；不用当前工作区、其他分支或旧的远端跟踪引用代替；远端不可达时注明只核对了本地，分叉或无可用版本时按[版本选择](references/source/serialarm-core.md)处理

先读本次的 `renderer/index.html` 或 `renderer/gain-live.html`，沿实际加载顺序核对相关 CSS、页面模板和事件；各章节的数值、源码链接和[实窗图](references/source/screens.md)都是随包样本，提交不同时只用来找场景，按新源码复核差异，需要画面时用同一提交重新取样

## 确定任务范围

- 修改 SerialArm Studio 本身时，先对照最新 `main` 与正在编辑的工作区，保留已有修改，按用户指定的设计方向演进；只有进入 `main` 的版本才成为其他项目的默认依据
- 为云台等其他产品复刻时，沿用同类场景的布局密度、主题、组件状态、操作顺序和动效时序，替换设备对象、参数、权限和真实回执；没有对应组件时先组合现有控件，说明必要的差异
- 只维护历史样本时运行 `python3 scripts/verify-assets.py`，样本损坏或缺失不妨碍查询新版本

先看操作者正在处理哪个对象，下一步要做什么，做完后哪个读数或回执会变；把这三个答案放在同一工作区，常用设置跟着主操作，偶尔才看的明细按需展开

按[实施与复核](references/source/workflows.md)确定范围，只读与当前任务有关的章节、图片和源码；在目标项目先查看适用约定和现有界面，按实际容器与输入方式复现同类操作，不整包复制启动器

## 按当前任务查阅

| 要改什么 | 先看哪里 |
| --- | --- |
| 新工作台、设备列表、导航、宽窄窗与停靠 | [窗口与布局](references/design-system/layout.md) · [主题与字形](references/design-system/theme.md) |
| 按钮、下拉、弹窗、输入、等待与故障 | [控件与反馈](references/interaction/components-and-feedback.md) |
| 按压、快速改选、折叠、切页、分栏、滚动或相机 | [动效与滚动](references/interaction/motion-and-scroll.md) |
| 多设备、连接、接入、许可、执行与回执 | [设备与会话](references/patterns/robot-state-and-connection.md) |
| 参数目录、逐轴表、单轴输入、审阅与保存 | [参数中心](references/patterns/parameter-center.md) |
| 模型专页、任务对照、标定、曲线和只读监视 | [模型与观测](references/patterns/visualization-theme.md) |
| 示教、姿态组合、倍率超限、回放确认与停止 | [示教与回放](references/patterns/teaching-and-replay.md) · [九种实窗状态](references/source/screens.md#示教与回放) |
| 局部修改、整页实现、只读评审与回归 | [实施与复核](references/source/workflows.md) · [行为场景](tests/cases.md) |

## 把模板用到当前产品

- 从本次主窗口读取底色、字体、分隔线和主操作的最终样式，分别核对明暗主题；状态、曲线和空间坐标各用自己的颜色，选中、悬停与键盘焦点分别表达
- 同一任务区域只突出当下最重要的动作；启动前看对象、条件和预计结果，运行时原位显示进度和停止入口；不要把模型预览、配置保存或人工确认说成设备已执行
- 对照实际节点决定哪一层移动；输入、选择、禁用和反馈立即更新，指示器和面板从当前位置接续，遥测不补间，减弱动效时直接到达可操作的终态
- Web 和 Electron 查最终级联与事件，Qt 等原生界面对照字形、实际内容宽度、焦点、命中区和连续反向；保留目标产品的名称、设备能力和权限，缺少的业务功能不靠仿制按钮补齐
- 用户只要评审时不改文件，只点名一个控件时就地修改；用离线数据核对界面，真实连接、写入或运动需要单独授权；交付时分开说明看过哪些画面、走过哪些操作、还有哪些状态未验证
- 交付前再查一次 `main`；若提交已变，重新导出并复核影响本次任务的差异，说明最终采用的提交，不把旧版截图或测试结果算到新版本上
