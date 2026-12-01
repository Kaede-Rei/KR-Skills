# 版本内的主题与控件

主窗口将基础变量、公共组件和页面覆盖顺序加载，优先检查目标元素在实际页面的 computed style，连同祖先容器类名、选中属性和断点一起迁移 [本地 CSS 入口](../assets/studio-v0.6.3/main-window.css) · [上游入口](https://github.com/Kaede-Rei/SerialArm-Core/blob/0658e38697faf4bc868e7379dd191a49ea4006a6/apps/launcher/renderer/index.html)

| 查什么 | 从哪里取 |
| --- | --- |
| 浅色与深色背景、正文、分隔线、状态及工程图层 | [原始变量和角色别名](../assets/studio-v0.6.3/styles.css)，根节点按 Studio 设置 `data-theme="light"` 或 `"dark"` |
| 字体、字重、输入、按钮和焦点 | [公共组件](../assets/studio-v0.6.3/studio.css)，三种 Maple Mono CN 原生斜体由相对路径加载，映射到 100–449、450–549、550–900 字重，使用 `SerialArm Maple Italic` 族和 normal 样式避免二次合成斜体 |
| 壳层、位置与操作层级 | [壳层](../assets/studio-v0.6.3/studio-shell.css)与[布局](../assets/studio-v0.6.3/studio-layout.css)，定位当前设备、标题、当前页与当前主操作的归属 |
| 具体页面的最终覆盖 | 参数页查[参数中心](../assets/studio-v0.6.3/studio-parameters.css)，硬件对象查[硬件工作区](../assets/studio-v0.6.3/studio-model-hardware.css)，运动、观测等查[运行工作区](../assets/studio-v0.6.3/studio-runtime-workspaces.css) |

浅色页面底 `#faf9f5`、内容面 `#fffefa`、正文 `#2f312d`，深色相应是 `#292826`、`#363430`、`#f5f3ed`，主操作使用 `--brand-solid` 与 `--brand-ink` 即绿色底配白字，持续选中使用 `--nav-active-bg`、`--nav-active-fg` 和独立指示，状态使用对应前景角色及实际状态文本

窗口标题栏 44px，导航默认 208px，页标题 24px，一般按钮最小高度 36px、圆角 8px，面板可用 14px 外角，参数中心内层组标题是 18px，行内输入、子标签和保存上下文各有局部规则，具体几何见[真实编辑面](parameter-center.md)

移植到原生工具时，使用同源字体字形，对照原图核实实际的字宽、行高、字重、列对齐、字段宽度、下拉开合与焦点，只有整体轮廓和各层职责对上，颜色取值才有可比性
