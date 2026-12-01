# SerialArm Studio 的画面与控件

先打开[原版 Studio 截图索引](../assets/theme-previews/index.html)，模型查看的两张图使用同一对象与视角，适合判断主题差异，接入页则刻意留白，参数和标定页采用更紧凑的分区

为其他机器人系统绘制界面时，用它自己的设备、单位和数据填入相同的构图

## 从哪个表面开始

窗口标题栏和侧栏、页面底、内容表面依次形成三层，浅色是暖灰壳和近白纸面，深色是暖炭壳和略亮的内容表面，主工作区靠分隔线、对齐和留白成组，独立浮层或被托起的可点击卡片才需要更明显的投影

| 角色 | 浅色 | 深色 | 怎么用 |
| --- | --- | --- | --- |
| 窗口侧栏基色 / 页面底 / 内容表面 | `#f3f1eb` / `#faf9f5` / `#fffefa` | `#242320` / `#292826` / `#363430` | 标题栏用半透明 `--window-chrome`，输入框用独立的 `--input-bg` |
| 正文 / 分隔线 | `#2f312d` / 同墨色 7.8% | `#f5f3ed` / `rgba(238,238,231,.12)` | 数据、标签读得清，边界在视野里退后 |
| 主按钮 | `#07c160` 底，白字 | 同浅色 | 本区确有主操作才用，如「新建」「保存并应用」，悬停 `#06ad56`，按下 `#059b4d` |
| 导航选中底 / 前景 / 指示 | `#d5ebdd` / `#1f4939` / `#2e7658` | `#35483e` / `#a4e0c4` / `#8bd5b8` | 用持续选中底和靠起始边的 3px 标记定位当前页，与瞬时 hover 分开 |
| 成功 / 警告 / 故障 / 信息 / 参考的前景 | `#3b7c52` / `#a65318` / `#c7313b` / `#477096` / `#78609f` | `#9bdcb2` / `#ffb47e` / `#ff8c94` / `#aacdec` / `#c8b5e8` | 状态搭配文字或符号，小点用 `*-indicator`，承载面用 `*-surface`，长文字用 `*-foreground` |

[可复用 CSS](../assets/theme/studio.css) 按 Studio 变量名提供上述两套值和工程色，给窗口根设置 `data-theme="light"` 或 `"dark"`，子窗口使用同一偏好

画布、曲线、选中关节用 `--viz-*`，例如响应分析图的实测曲线为蓝色，三维受控关节轴为橙色，连杆质心为粉色，全臂总质心为青绿色，操作绿色只表示控件用途，允许驱动与否由实际状态决定

白字与默认主绿的对比度约为 2.38∶1，保留参考图时可如实呈现这一取舍，交付有明确无障碍对比度要求的应用时，调整该应用的按钮底或字色并复测；小字说明、成功状态与图表图例优先用上表的前景色

键盘焦点保留 2px 外轮廓及 2px 间距

## 字形是识别线索

Studio 的中文、英文、按钮、终端用真实 **Maple Mono CN Italic** 字形

实际的 Italic、Medium Italic、SemiBold Italic 分别映射到 `100 449`、`450 549`、`550 900`，排序后按适当字重强调；三份资源都以同一族名 `SerialArm Maple Italic` 和 `font-style:normal` 注册，关闭合成字形

固定宽度数值用 `tabular-nums`，单位留在列头或紧邻读数

随包主题会尝试匹配本机已安装的三个字形，落产品时，将 [Studio 字体目录](https://github.com/Kaede-Rei/SerialArm-Core/tree/0658e38697faf4bc868e7379dd191a49ea4006a6/apps/launcher/renderer/fonts) 的三份 WOFF2 与 OFL 一起纳入应用资源，将 CSS 中三个 `src` 分别改为资源的相对 URL，保持映射

例如 Regular 用 `src: url("fonts/maple-mono-cn-italic.woff2") format("woff2")`

Qt 可在应用中加载同源真实字重的 TTF，按字体样式选取，日志窗口同样继承字体偏好，源字体记录了支持的连字，可用设置里的 `!= => ->` 样例核对开关

对照字符也能辨别当前是 Maple 还是系统 fallback

## 从任务确定密度

| 部位 | Studio 基准 | 应用方式 |
| --- | --- | --- |
| 窗口壳 | 标题栏 44px；展开导航默认 208px，窄轨 60px | 设备对象和连接状态留在壳层，同级页面共用位置，模型树默认 224px，检查器默认 288px，留出可调整的中央视口 |
| 页面结构 | 标题 24px / 600，局部标题 16px，字段及正文 14px，辅助信息 12px | 标题、来源、对象与当前可操作项分层，板块之间通常留 24px，页边距随宽度在 16–32px 间变化 |
| 按钮与字段 | 一般按钮最小高 36px、圆角 8px，参数输入 36px 高、圆角 6px | 字段名、控件、依据纵向排列，采用 8px 间距，单位与输入一起读，更长的技术键可以换行 |
| 表面与列表 | 面板基准圆角 14px，导航项至少 38px，内边距允许文字换行 | 常规组用较淡线，活动对象用持续状态，禁用按钮采用中性底和文字，在相邻位置指出可用条件 |
| 紧凑工作区 | 短窄空间下标题可为 20px，操作栏按钮 30px / 12px | 先收导航、停靠侧板、重排状态和操作两行，再压缩间距，保留反馈新鲜度、单位及可用的停止入口 |

可从三个任务检查自己是否用对模板，选择设备时看列表密度和空白，设置关节参数时看标签与字段是否能顺读，核对某一连杆时，看树选中项、视口对象与检查器是否指向同一对象

更多画面细节直接对照[截图](../assets/theme-previews/index.html)，交互节奏可试用[动效标本](../assets/motion/index.html)

源码对应 [styles.css 的两套主题](https://github.com/Kaede-Rei/SerialArm-Core/blob/0658e38697faf4bc868e7379dd191a49ea4006a6/apps/launcher/renderer/styles.css)、[studio.css 的字体与控件](https://github.com/Kaede-Rei/SerialArm-Core/blob/0658e38697faf4bc868e7379dd191a49ea4006a6/apps/launcher/renderer/studio.css)、[布局级联](https://github.com/Kaede-Rei/SerialArm-Core/blob/0658e38697faf4bc868e7379dd191a49ea4006a6/apps/launcher/renderer/studio-layout.css)与[面板尺寸计算](https://github.com/Kaede-Rei/SerialArm-Core/blob/0658e38697faf4bc868e7379dd191a49ea4006a6/apps/launcher/renderer/studio-layout.js)
