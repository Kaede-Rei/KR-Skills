---
name: robot-desktop-ui
description: 以 SerialArm-Core v0.6.3 的 Studio 实际页面、控件和动效为唯一设计标准，设计、实现或评审机器人桌面工作区、设备接入、调参与标定界面
---

# Robot Desktop UI

设计标准固定为 **SerialArm-Core v0.6.3**，发布提交 `0658e38697faf4bc868e7379dd191a49ea4006a6`，本包内的主要设计依据是该版本的实际画面、相同页面的 DOM、最终生效的 CSS 与相应事件处理

## 先选实际页面

| 产品任务 | 打开参考 |
| --- | --- |
| 可写参数、轴配置、寄存器调节 | [参数中心宽窗](assets/theme-previews/parameters-mapping-1400x900-light-zh-CN.png)、[紧凑窗](assets/theme-previews/parameters-mapping-1000x720-dark-zh-CN.png)、[编辑器结构和控件](references/parameter-center.md) |
| 只读的逐轴实时数值 | [实时增益子窗的结构与排版](references/parameter-center.md#只读子窗口) |
| 设备入口、分步接入、模型与标定 | [对应页面的原图](references/screens.md)、[工作区构图和容器断点](references/layout-recipes.md) |

1. 依据要做的事选择上表中的页面，同时打开对应截图和实现，找出外壳、页头、主动作、工作面、分组和字段分别属于哪一层，再替换成目标设备的数据和操作
2. Web 使用[原版样式加载顺序](assets/studio-v0.6.3/main-window.css)，按组件的实际类名、父级和状态取样，Qt 等原生实现应对齐同一画面中的几何、字形、对齐、控件状态和窄窗行为，平台负责窗口管理、输入法与键盘焦点 [字体与主题](references/design-system.md)
3. 按[原版动效实现](assets/studio-v0.6.3/studio-motion.js)中对应控件的触发条件实现按压、切组、定位、折叠与减少动态，区分草稿、发送、回执和测量，使用目标产品拥有的业务能力 [动效](references/motion-and-scroll.md) · [设备状态](references/robot-state-and-connection.md)
4. 在目标运行时用相同主题和接近的窗口尺寸打开结果，与所选页面核对构图和对应控件，再切换一次分组或模式，确认输入和反馈的连续性 [实现与评审](references/workflows.md) · [行为场景](TEST_CASES.md)

调参工具只用得上单一工作区时可省去产品级导航，串口、波特率和连接动作放在设备接入区域，参数分组保持导航职责，字段在所属分组内编辑，模型、遥测或标定任务再按需加入相应视图 [控件与反馈](references/components-and-feedback.md) · [遥测与图层](references/visualization-theme.md)

oil-ui 用于梳理操作者任务和截图走查，Emil 的方法用于检验连续输入手感，视觉取值和动效参数均取自此发布版本，遇到早期样式或系统原生控件与实图不一致，以同页的最终呈现为准 [版本与来源](references/sources.md)
