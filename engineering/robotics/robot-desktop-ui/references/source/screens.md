# 按操作找实窗样本

先[核对最新 main](serialarm-core.md)，只有本次提交与清单的 `snapshot_commit` 相同时，才能直接把下列实窗图当作当前画面；版本不同时用图找对应场景，再看本次源码或重新取样

比较同一状态时对齐窗口大小、主题、滚动位置和面板开合，再看主操作落在哪一行；单张图只能说明这一帧的样子，切换过程查[动效与滚动](../interaction/motion-and-scroll.md)的实现

## 进入工作台

| 实窗 | 看哪里 |
| --- | --- |
| [设备列表](../../assets/serialarm-studio/screenshots/welcome.png) · [深色窄窗](../../assets/serialarm-studio/screenshots/welcome-dark.png) | 未选设备时直接给列表、入口和搜索，进入设备后才出现任务树 |
| [功能目录](../../assets/serialarm-studio/screenshots/directory.png) · [全局搜索](../../assets/serialarm-studio/screenshots/search.png) | 对照目录行与搜索结果的图标、归属、选中面和路径 |
| [应用设置](../../assets/serialarm-studio/screenshots/settings.png) · [深色窄窗](../../assets/serialarm-studio/screenshots/settings-dark.png) | 比较外观选项、渲染模式和当前选项的区别 |
| [接入总览](../../assets/serialarm-studio/screenshots/commissioning-overview.png) · [映射检查](../../assets/serialarm-studio/screenshots/commissioning.png) | 看阶段计数、当前任务、缺项和下一步如何共用一个工作区 |
| [驱动与总线](../../assets/serialarm-studio/screenshots/hardware.png) · [终端](../../assets/serialarm-studio/screenshots/terminal.png) | 区分配置字段、上下文与执行输出，检查长路径的操作位置 |

## 编辑与观测

| 实窗 | 看哪里 |
| --- | --- |
| [执行器映射](../../assets/serialarm-studio/screenshots/parameters-mapping-wide.png) · [紧凑映射](../../assets/serialarm-studio/screenshots/parameters-mapping-narrow.png) | 比较左目录收成选择器后的字段基线、进制和当前关节 |
| [单轴编辑](../../assets/serialarm-studio/screenshots/parameter-single.png) · [部分勾选](../../assets/serialarm-studio/screenshots/parameter-review.png) | 选中关节与勾选保存是两个状态，看底板、半选和页脚 |
| [运动边界](../../assets/serialarm-studio/screenshots/position-limits.png) · [增益](../../assets/serialarm-studio/screenshots/parameters-motion.png) · [运行许可](../../assets/serialarm-studio/screenshots/gravity-permission.png) | 核对单位、来源、限制说明和重新连接条件 |
| [模型查看](../../assets/serialarm-studio/screenshots/model-view.png) · [深色窄窗](../../assets/serialarm-studio/screenshots/model-dark.png) | 模型是主体，视角工具和结构面板不挡住关节与 TCP |
| [关节运动](../../assets/serialarm-studio/screenshots/joint-motion.png) · [窄窗侧停靠](../../assets/serialarm-studio/screenshots/joint-motion-dark.png) · [下方停靠](../../assets/serialarm-studio/screenshots/bottom-dock.png) | 对照同一任务的三种摆法，最后一张已滚到模型位置 |
| [几何标定](../../assets/serialarm-studio/screenshots/geometry.png) · [重力校正](../../assets/serialarm-studio/screenshots/gravity.png) · [CSP 响应](../../assets/serialarm-studio/screenshots/csp-response.png) | 看采集步骤、条件、候选和模型读数的相对位置 |
| [实时状态](../../assets/serialarm-studio/screenshots/monitor.png) · [只读增益子窗](../../assets/serialarm-studio/screenshots/gain-live.png) | 前者等待有效采样，后者已断开并保留最后快照 |

## 示教与回放

沿着[回放操作顺序](../patterns/teaching-and-replay.md)比较同一位置在规划、确认与运行时分别显示什么

| 实窗 | 看哪里 |
| --- | --- |
| [未保存](../../assets/serialarm-studio/screenshots/replay-unsaved.png) · [已载入](../../assets/serialarm-studio/screenshots/replay-saved.png) · [深色](../../assets/serialarm-studio/screenshots/replay-dark.png) | 对照来源、回放主按钮、倍率和模型预览的层次 |
| [倍率超限](../../assets/serialarm-studio/screenshots/replay-limit.png) · [姿态组合](../../assets/serialarm-studio/screenshots/replay-poses.png) | 前者把原因留在倍率旁，后者先呈现经过的姿态 |
| [回放确认](../../assets/serialarm-studio/screenshots/replay-confirm.png) · [正在回放](../../assets/serialarm-studio/screenshots/replay-playing.png) | 从七列检查表到停止入口，看哪些信息替换了时间轴 |
| [保存轨迹](../../assets/serialarm-studio/screenshots/replay-save.png) · [文件管理](../../assets/serialarm-studio/screenshots/replay-files.png) | 比较命名对话框与库内管理区的留白和操作范围 |

原图保留窗口内容像素，尺寸与校验值见[资产清单](../../assets/serialarm-studio/reference.json)，采样条件见[版本来源](serialarm-core.md)中的记录
