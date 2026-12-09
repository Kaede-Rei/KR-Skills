# 当前 Studio 的主题、字体与状态

从入口的实际加载顺序找最终样式，再看目标元素的父级、状态属性和容器断点。下表是 `6b36ad7` 中的源位置，完整路径和版本见[版本与取样](sources.md)

| 目标 | `apps/launcher/renderer` 内的来源 |
| --- | --- |
| 表面、文本、主动作、警告和三维图层 | `styles.css`，主题由根节点的 `data-theme` 控制 |
| 字体、按钮、复选框、焦点与分段指示 | `studio.css`，配合 `studio-motion.js` 的真实节点和事件 |
| 标题栏、导航、外框、页宽与滚动 | `studio-shell.css`、`studio-layout.css` |
| 参数标题、工具栏、字段、审阅与检查器 | `studio-parameters.css`、`studio-inspector.css` |
| 接入、工作区和设备组合 | `studio-onboarding.css`、`studio-workspace.css`、`studio-stations.css` |
| 模型、运动、遥测和子窗口 | `studio-model-hardware.css`、`studio-runtime-workspaces.css`、独立的 `gain-live.css` |

## 视觉层级

浅色的页面、内容面和正文颜色为 `#faf9f5`、`#fffefa`、`#2f312d`，深色分别为 `#292826`、`#363430`、`#f5f3ed`。主动作以 `--brand-solid` 和 `--brand-ink` 表示，状态使用相应的文字与前景角色，危险动作沿用危险角色

Studio 使用仓库内的 Maple Mono CN 原生斜体，三份字体映射 100–449、450–549、550–900 字重。界面 CSS 通过 `SerialArm Maple Italic` 与 normal 样式避免再次合成斜体。动态读数用等宽数字。长对象名和双语控件用实际字体与宽度验证

标题栏 44 px，主导航默认 208 px，常规页标题为 24 px。常规按钮的最小高度与圆角为 36 px、8 px，公共面板圆角为 14 px，具体页面用现有局部样式选择内边距与容器断点。移植到原生界面时对照字宽、行高、光学对齐与系统输入语义

## 选中、悬停与审阅反馈

- 模式选择由透明底板上的活动描边和文字表达，ID 进制用下划线。侧栏、折叠和状态指示各沿用自己的实际选中角色。悬停、按下、键盘焦点和禁用在深浅主题下分别核对
- 悬停背景与所在表面要可辨。当前分段控件的 `--segment-hover`、`--segment-pressed` 从现有语义令牌混合，已选和未选控件都要在实际底色上测试。键盘焦点保持独立轮廓
- 机械臂列表的文件路径展开按钮与文件图标在已选卡片中仍能辨明悬停与按下，相关规则在 `studio-onboarding.css` 使用 `--nav-active-hover` 与 `--nav-active-pressed`
- 改动审阅的字段和数值保持统一表面，复选框、定位和撤销各自提供反馈。普通表格的通用悬停规则进入审阅体验时应在组件层隔离，行标题和内容单元格一起检查

看元素的实际背景合成色、相邻控件和可读性。核对方式见[画面对照](screens.md)与[控件与反馈](components-and-feedback.md)
