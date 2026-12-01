# 参数中心

## 可写字段

参数中心的上游模板由 `app.js` 构造，页内样式随后由 `studio-parameters.css` 覆盖，下面两张图均使用同一发布版本的真实 renderer 与只读设备夹具，内容为离线 DM-Arm 配置 [宽窗](../assets/theme-previews/parameters-mapping-1400x900-light-zh-CN.png) · [紧凑窗](../assets/theme-previews/parameters-mapping-1000x720-dark-zh-CN.png) · [原模板](https://github.com/Kaede-Rei/SerialArm-Core/blob/0658e38697faf4bc868e7379dd191a49ea4006a6/apps/launcher/renderer/app.js#L2268-L2323)

| 层次 | 标签中的落点 | 迁移到独立调参工具 |
| --- | --- | --- |
| 身份与位置 | 主窗口顶部品牌和当前设备，随后是位置与状态带，页面标题在独立页头，主动作靠右 | 用一处设备与连接上下文交代当前目标，在页头提供真实可用的动作，独立工具只放实际存在的导航层级 |
| 参数工作面 | `.profile-settings.profile-center` 在同一面内排列保存摘要、就近动作、检查摘要和编辑器，以分隔线区分职责 | 串口选择、连接动作与状态归到接入区，保存范围与回执靠近操作，只出现目标产品提供的检查或统计 |
| 分组 | `.setup-editor` 宽窗使用 `clamp(160px,18cqi,204px)` 导航加剩余正文，选中项有连续的浅色面及起始边 3px 指示 | 按斜坡、位置环、速度环等真实组组织字段，用户切轴后跟随同一分组显示新轴数据 |
| 参数正文 | `.setup-main` 自身没有卡片边框或浮起阴影，组标题靠前，存在搜索时在标题同排，子页用细下划线，字段或逐轴表格在当前组内 | 一项参数的名称、寄存器键、单位、读回值、可编辑值在同一上下文能看到，主操作、单项写入和持久化按各自真实影响安排 |
| 表格与输入 | 映射页以一道细线分隔行，列名直接对齐内容，36px 输入框在当前行，表头和静态标签不加与输入等重的边框 | 对多个参数比较时优先直接在对应行编辑，保留清晰的读回值和待写值，提交后显示实际结果 |
| 紧凑布局 | `@container setup-workspace (max-width:940px)` 把分组改为上方选择器，字段仍在同一编辑面；正文很窄时标题与搜索分行 | 按编辑面实际宽度切换，真实系统控件要匹配应用的字号、输入高度、边界、展开指示及焦点 |

[参数页最终样式](../assets/studio-v0.6.3/studio-parameters.css) · [选择器与控件](../assets/studio-v0.6.3/studio-controls.css) · [全局工作区壳](../assets/studio-v0.6.3/studio-shell.css)

在实窗中同时检查一个写入成功和一个读回失败的状态，切轴后确认上一个对象的数值不会继续充当当前读回，页内分组切换时观察正文、选中项和编辑草稿

## 只读子窗口

`gain-live.html` 使用原生窗口框架，顶部是标题、来源和反馈状态，随后是三项上下文、独立滚动的数据表和底部任务标识，适用于持续观察数值，它的样式入口只有 `styles.css`、`studio.css`、`gain-live.css` 三层，适用的行为与主窗口参数编辑器不同 [子窗 DOM](https://github.com/Kaede-Rei/SerialArm-Core/blob/0658e38697faf4bc868e7379dd191a49ea4006a6/apps/launcher/renderer/gain-live.html) · [子窗样式](../assets/studio-v0.6.3/gain-live.css)
