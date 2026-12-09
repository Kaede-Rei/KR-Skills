# 动效、切换与滚动

用动效标明按了哪个控件、选中哪里、面板从何处开合。机械臂姿态、停止和到位取后端回执或带时间戳的有效反馈。新增页面和控件接入 Studio 已有的 spring、正文转场与滚动恢复流程

## Studio 的动作词汇

下表取自当前基准的实现。迁移到 Qt 等桌面技术栈时，对照同一动作的可见幅度、对应的首次状态和中断方式

| 对象 | 呈现与中断 |
| --- | --- |
| 普通控件 | 普通颜色和边线反馈 120 ms，阴影 180 ms，曲线为 `cubic-bezier(.2,0,.2,1)`。按压缩至 .985，宽度超过 160 px 时到 .993。释放、取消或失焦回到原位。键盘用原生焦点，危险按钮、共用运行操作栏和窗口按钮保持命中位置 |
| 页面与工作区 | 新正文从下方 6 px 和透明度 .88 进入，标题、导航、安全控件、终端与画布由各自的区域负责。首次挂载与同视图刷新保持静态。切换仍在进行且进度低于 .9 时，下一次切换沿用当前位置与速度 |
| 分段、子页和开关 | 移动同一个指示器，布局变化时核对新的几何位置。子页下划线只改变横向位置与宽度。选中和读屏状态以实际目标更新 |
| 浮层 | 缩放 .97 到 1、位移 4 px，水平原点对齐触发器，空间不足时向上翻转。关闭开始就停止命中，焦点还给触发器，内部滚动按原逻辑保留 |
| 提示与对话框 | 使用 `enterSurface`，从下方 4 px 和透明度 .88 进入。反馈按真实事件更新，扫描文字与结果独立于旋转时长 |

`studio-motion.js` 的 `window.serialArmStudio` 提供 `prepareContentChange`／`finishContentChange`、`resizeContent`、`springGeometry`、`enterSurface` 和 `anchorPopover`。快速临界阻尼响应约 0.175 s，面板响应约 0.266 s，这些是响应尺度，收敛随当前误差和速度。同一属性反向延续当前值与速度，共用帧循环限制单步 40 ms 并在收敛后停止 [Spring 引擎](https://github.com/Kaede-Rei/SerialArm-Core/blob/6b36ad7462cffc10ee899f110559ca683c4a486c/apps/launcher/renderer/studio-motion.js) [正文与控件样式](https://github.com/Kaede-Rei/SerialArm-Core/blob/6b36ad7462cffc10ee899f110559ca683c4a486c/apps/launcher/renderer/studio.css)

## 切页、折叠与分栏

1. 在首次可见绘制前准备完整目标，包括所属分组、字段和焦点。导航中的 `prepareView` 负责在常规路由绘制前设置目的地。同一加载中的目标合并读取，过期回包按对象和请求版本丢弃
2. 后台状态刷新与切页共用同一提交边界。目标数据还在读取时保留来源页，异步会话事件只重绘来源页。数据就绪后在同一轮发布目标路由、设置分组与焦点并绘制。回到当前页或快速选择另一目标会取消旧切页。复查时在 `inspect` 等待期间注入会话事件，检查进入参数页的第一帧与最终焦点 [并发切页验证](https://github.com/Kaede-Rei/SerialArm-Core/blob/6b36ad7462cffc10ee899f110559ca683c4a486c/apps/launcher/scripts/verify-workspace-navigation.cjs)
3. 折叠长参数组时记录当前呈现高度和滚动偏移，展开状态改变后测量目标高度，再由当前高度收敛。关闭时先移交焦点，隐藏中的内容退出命中，留住字段节点、编辑和选区。恢复时还原可达的滚动偏移并清理临时样式
4. 直接拖分隔条让布局随指针，取消或失焦回到原宽度与可见手柄。开合、停靠与放大复用同一模型预览，重新挂载后先测实际容器尺寸，再恢复绘制

系统 `prefers-reduced-motion` 或 Studio 的 `data-reduce-motion="true"` 让 DOM 动效直接抵达稳定状态。保留当前选中、焦点、滚动语义和最后一次输入。原生 `details/summary` 在缺少 `::details-content` 时保留基本可用性。输入法组字和标题中的链接、按钮继续使用各自的键盘行为

## 三维视口与实际验收

直接旋转和平移能打断预设视角过渡。正视、侧视等过渡从当前相机姿态出发。滚轮在对数距离上更新相机目标，使用项目相机弹簧，刚度 480、阻尼 44、质量 1，缩放可保留光标下观察点。观察点、视角和目标草稿的变化只影响预览 [相机切换](https://github.com/Kaede-Rei/SerialArm-Core/blob/6b36ad7462cffc10ee899f110559ca683c4a486c/apps/launcher/renderer/model-camera-transition.mjs) [滚轮缩放](https://github.com/Kaede-Rei/SerialArm-Core/blob/6b36ad7462cffc10ee899f110559ca683c4a486c/apps/launcher/renderer/model-camera-zoom.mjs)

几何连续变化走 spring，普通颜色变化走已有 CSS 过渡，高频数值与故障码直接更新。用实际按压、释放、快速连续切换、折叠中反向、滚动和减弱动效检查起点、中间帧和落点。截图记录布局，运行时断言或录屏记录动效过程。根据改动选 `verify-workspace-navigation.cjs`、`verify-disclosure-scroll.cjs`、`verify-layout-controls.cjs` 与 `verify-model-lifecycle.cjs`。应用 Emil 的方法判断反馈是否帮助操作者理解对象和状态 [动效方法来源](sources.md)
