# 主题、字形与视觉层级

先按[最新 main](../source/serialarm-core.md)核对 `renderer/index.html` 与 `renderer/gain-live.html`，分别追到主窗和增益子窗最后生效的样式；下表是随包样本的取值，主题或覆盖顺序有变时从本次源码重新取色

把[浅色设置](../../assets/serialarm-studio/screenshots/settings.png)和[深色设置](../../assets/serialarm-studio/screenshots/settings-dark.png)放在一起看，先认出贯穿整个窗口的底色，再分辨面板边界、可点击区域和选中项；如果去掉标题后只剩几排同样重的卡片，先减掉多余的底色与边框

## 查清最后生效的值

主窗按 `index.html` 中的顺序加载样式；`styles.css` 给出基础角色，`studio.css` 和各页样式定义组件，最后依次叠加 `workbench`、`tasks`、`parameters`、`reference`、`model` 和 `tracks` 六份工作台样式；增益子窗 `gain-live.html` 有独立入口

根节点的 `light` 或 `dark` 类要与 `data-theme` 同步；切换时连同已打开的菜单、对话框、图表和模型一起检查，保留输入、选择与相机位置

| 角色 | 浅色 | 深色 |
| --- | --- | --- |
| 页面 `--page-bg` / 渐变中段 `--canvas` | `#fff9f3` / `#fff9f7` | `#24191f` / `#2a1d23` |
| 玫瑰光晕 `--rose` / 杏色光晕 `--amber` | `#e8a9c251` / `#ff927326` | `#77405d59` / `#e36c5722` |
| 实底 `--surface` / 浅底 `--soft` | `#fffdf9` / `#fff4f0` | `#312127` / `#33242a` |
| 纸面 `--paper` / 浮层 `--float` | 实底占 57%，余下透明 / `#fffdf9f5` | `#40283299` / `#312127fa` |
| 描边 `--line` / 分隔 `--divide` / 外缘 `--edge` | `#90554438` / `#944e3724` / `#974e3828` | `#edb2944a` / `#f6c1a127` / `#efb48e38` |
| 正文 `--ink` / 次级 `--second` / 注释 `--muted` | `#38232f` / `#654437` / `#76523e` | `#fff4ec` / `#f4d5c0` / `#ecc4a4` |
| 主按钮 `--brand-solid` / 字色 `--solid-foreground` | `#965a70` / `#fff` | `#e6abbf` / `#371625` |
| 主按钮悬停 `--brand-hover` / 按下 `--brand-active` | `#81455e` / `#71364e` | `#e6b8c8` / `#f5cdda` |
| 选中文字 `--brand-foreground` / 底 `--brand-surface` / 边 `--brand-border` | `#874660` / `#f2e5ea` / `#d6adbd` | `#f1bed0` / `#503041` / `#895f73` |
| 键盘焦点 `--focus-ring` / 普通悬停 `--peach-hover` | `#bd7891` / `#ffdbce` | `#e0aabf` / `#6b3938` |
| 成功 `--success` / 故障 `--danger` | `#236e4a` / `#b33930` | `#8adbb5` / `#ff9383` |
| 提醒 `--warning-foreground` / 信息 `--info-foreground` | `#a65318` / `#477096` | `#ffb47e` / `#aacdec` |

## 从底到面

1. 窗口底图固定在 `body::before`，不随内容滚动；140° 线性渐变从页面色过渡到 52% 处的中段色，再回到页面色
2. 左上玫瑰椭圆中心在 18% / 18%，半径 65% / 74%；右下杏色椭圆中心在 88% / 77%，半径 72% / 86%；沿用 `workbench.css` 的多段衰减，避免每块面板都重新画一次光晕
3. 外壳和页面让底图透出来，标题栏混入 17% 实底；任务区用留白和细线分段，确实需要围合的对象才用纸面和 `--card-shadow` 的内高光与浅外缘
4. 普通输入底混入 45% 实底，弹窗内的卡片和输入改用实底；浮动菜单、提示用 `--float` 和 `--pop-shadow` 与下层分开，模态对话框用 `--surface`

玫瑰实色指向当前操作，淡玫瑰标记当前位置；成功绿只表示已经取得的结果，红色留给故障或危险动作；曲线与坐标沿用[观测配色](../patterns/visualization-theme.md)，不跟主按钮一起换色

## 字形与数字

从 `studio.css` 的 `@font-face` 取 `SerialArm Maple Italic`；三份 Maple Mono CN 原生斜体分别覆盖字重 100–449、450–549、550–900，声明 `font-style: normal` 并关闭字体合成，不再额外倾斜；连字按显示设置切换

| 位置 | 基准与用途 |
| --- | --- |
| 正文与读数 | 14 px，行高 1.5，常规字重；数字等宽，正负号、小数点、单位和缺测符号各留位置 |
| 注释与次级操作 | 提示多为 12 px，行高 1.6；子导航、紧凑操作与表头常用 13 px，长说明允许折行 |
| 品牌、段落与页名 | 窗口品牌 16 px，重点分区可用 18 px；页名 24 px，行高 1.4，字重 600；卡内标题按各页规则收小 |
| 启动页 | 品牌名 `clamp(32px,3.4vw,46px)`，行高 1.25；设备列表标题 22 px，矮窗另有压缩规则 |

用含中文、拉丁字母、负值和单位的真实行检查字面，例如 `J3  −0.018 rad/s`；先等字体就绪再量宽度，检查长名称截断后还能否辨认对象，数值刷新时相邻列是否移动

图标沿用 `workbench-icons.js` 的 Lucide 轮廓与 `currentColor`；标题栏和路径栏常用 17 px、线宽 1.7，树箭头 14 px，回放按钮另用 16 px 实心三角；移植时保留目标产品的名称和标识，图标按钮给出可读操作名
