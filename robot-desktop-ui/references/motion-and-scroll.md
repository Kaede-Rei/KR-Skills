# 动效与滚动

在控制台上，操作者需要同时看清“我正在操作什么”和“机器人实际做了什么”，前者可以用按压、指示器和空间过渡解释，后者只由命令回执、状态或带时间戳的测量更新

在“保持”已满足准入条件时，点击即调用现有命令入口，收到执行反馈后才显示“已保持”，模型预览可以随滑块移动，实测姿态和曲线沿用各自的数据源

对照[发布版动效实现](../assets/studio-v0.6.3/studio-motion.js)中的实际元素选择器、排除项和中断条件，用目标产品的真实控件检查按压、连续切组、展开中反向折叠与减少动态

## Studio 的动作词汇

下表取自 SerialArm Studio 的渲染器，移植到 Qt 或其他桌面技术栈时，保留可见的幅度、节奏和中断方式

表中的 `response` 是弹簧响应尺度，单位为秒，收敛时刻还取决于剩余误差和速度

| 对象 | 呈现 | 输入与中断 |
| --- | --- | --- |
| 普通控件 | 字色、底色、边线变化用 120 ms，阴影用 180 ms，曲线为 `cubic-bezier(.2,0,.2,1)`，指针按下时缩至 .985，宽度超过 160 px 的行或按钮缩至 .993 | 松开、取消或窗口失焦后回到 1，键盘触发保留焦点环，危险按钮、机器人操作栏和窗口按钮保持原有命中位置 |
| 切换工作区、参数分组 | 只让新正文从下方 6 px、透明度 .88 进入，页头、导航、安全操作、三维画布及终端保持稳定 | 初次挂载和相同页面标识的数据刷新保持静态，快速点下一页时，上一段进度低于 .9 则沿用当前位置与速度；已接近落定则让新正文独立进入，旧正文同步卸下 |
| 导航选中项 | 每个导航组保留一个移动指示器，侧栏贴合整行，子页下划线只改变横向位置和宽度 | 立即更新选择、面板内容和读屏状态，面板变宽而选择没变时，同帧重算指示器，避开指示器追赶按钮的错位 |
| 下拉菜单 | 以触发控件的中心投影为水平原点，缩放 .97 → 1，位移 4 px，透明度 0 → 1，下方空间不足时向上展开，垂直原点随之移到底边 | 关闭开始即禁止命中，焦点若仍在菜单内就交回触发器，菜单内部滚动继续有效，外层滚动或改窗宽时收起选项菜单 |
| 短提示、对话框表面 | Studio 的表面进入从下方 4 px、透明度 .88 开始，迅速回到原位；串口扫描中的环以 720 ms 匀速旋转，旁边一直保留“扫描中”一类状态文字 | 提示的入场可和用户下一步操作并行，扫描收到了结果便更新文字和图形，不用等待转满一圈 |

按压、指示器、箭头和锚定浮层采用快速临界阻尼弹簧，`response = 2π / √(900 / 0.7) ≈ 0.175 s`

正文与折叠高度采用面板临界阻尼弹簧，`response = 2π / √560 ≈ 0.266 s`，同一属性重定向时继承当前值和速度

Studio 的界面动画共用按需启动的帧循环，将单次时间步长限制在 40 ms，最后一项收敛后停止调度 [Studio 动效实现](https://github.com/Kaede-Rei/SerialArm-Core/blob/0658e38697faf4bc868e7379dd191a49ea4006a6/apps/launcher/renderer/studio-motion.js) · [正文与控件样式](https://github.com/Kaede-Rei/SerialArm-Core/blob/0658e38697faf4bc868e7379dd191a49ea4006a6/apps/launcher/renderer/studio.css#L328) · [扫描状态](https://github.com/Kaede-Rei/SerialArm-Core/blob/0658e38697faf4bc868e7379dd191a49ea4006a6/apps/launcher/renderer/studio-connection.css#L22)

## 密集参数页的折叠

在长参数页底端收起一组参数时，测量收起后的自然高度会暂时缩短父容器的可滚动范围，浏览器可能在动画的第一帧之前把用户弹回上方，按以下顺序处理

1. 记下当前呈现高度，以及各可滚动祖先当前的水平、垂直偏移
2. 同步改变展开状态，测量目标高度，收起时将内容中的焦点交给标题，避免焦点触发滚动；暂时隔离隐藏中的编辑器，保留输入值、选区和原有禁用状态
3. 以刚才的呈现高度启动面板弹簧，并在本次同步测量结束时还原祖先偏移，后续交给真实布局约束滚动范围，允许用户在动画中继续滚轮操作
4. 再次点击时由当前高度反向，嵌套组或动态行改变展开尺寸时更新目标，结束后清除临时高度，恢复自然布局

Web 原生 `details/summary` 能保留编辑器实例，缺少 `::details-content` 支持的环境直接使用原生展开

标题内的输入、链接和按钮仍执行各自动作，中文输入法组字时保留原键盘行为 [折叠与测量](https://github.com/Kaede-Rei/SerialArm-Core/blob/0658e38697faf4bc868e7379dd191a49ea4006a6/apps/launcher/renderer/studio-motion.js#L208)

## 三维视口与直接操作

拖动分隔条时让布局直接跟随指针，相机旋转、平移由视口控件接管，手势一开始就能打断预设视角转场，点击正视、侧视等视角时从当前相机姿态沿球面最短方位角过渡，避免镜头穿过模型

Studio 的滚轮缩放在对数距离上累积目标，使用独立的相机弹簧（刚度 480、阻尼 44、质量 1），可保持光标下的观察点，这个弹簧只改变观察视角

判定运动、到位和数据新鲜度时始终使用设备或仿真反馈 [视角切换](https://github.com/Kaede-Rei/SerialArm-Core/blob/0658e38697faf4bc868e7379dd191a49ea4006a6/apps/launcher/renderer/model-camera-transition.mjs) · [滚轮缩放](https://github.com/Kaede-Rei/SerialArm-Core/blob/0658e38697faf4bc868e7379dd191a49ea4006a6/apps/launcher/renderer/model-camera-zoom.mjs)

## 新控件怎样选，以及怎样验收

借用 Emil 的方法，先说清一次动作能帮操作者定位哪个对象、看懂哪次状态变化，再选实现，给高频快捷操作、反馈年龄、力矩列和故障码一个即时静态结果，菜单有明确触发点，可以借用 Studio 的锚定浮层

切换检查记录可以借用正文进入，只变化颜色时用已有 CSS 过渡；能快速反向的几何变化复用已有弹簧

普通进入效果优先合成透明度与位移，真实折叠才测量布局高度 [Emil 的动效设计方法](https://github.com/emilkowalski/skills/blob/cdc447ac47ade70daa931b5134a56f9ba0b26e95/skills/animate/SKILL.md) · [动效取舍](https://github.com/emilkowalski/skills/blob/cdc447ac47ade70daa931b5134a56f9ba0b26e95/skills/remove-animations/SKILL.md)

在改动涉及的界面上复现一次中断，可用的情境包括快速连换两个子页、折叠中反向再滚动、相机复位中拖动，或扫描中用键盘移至下一项

在动画中途开启系统“减少动态”，界面应立即抵达静态目标，保留焦点、选中项、结果文字和最后一次输入

Studio 的 DOM 动效还响应根节点 `data-reduce-motion="true"`；相机监听系统偏好

检验错位、丢失焦点或滚动跳变要看操作过程；双主题静态截图适合核对起点和终点 [Studio 离线折叠走查](https://github.com/Kaede-Rei/SerialArm-Core/blob/0658e38697faf4bc868e7379dd191a49ea4006a6/apps/launcher/scripts/verify-disclosure-scroll.cjs) · [Emil 的动效评审](https://github.com/emilkowalski/skills/blob/cdc447ac47ade70daa931b5134a56f9ba0b26e95/skills/review-animations/SKILL.md)
