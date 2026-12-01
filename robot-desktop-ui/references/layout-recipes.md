# 从 Studio 的任务选布局

先问操作者此刻要选哪台机器人、改哪个值、看哪条反馈，或提交哪项动作，让相应的列表、编辑器、曲线或模型占据首屏的主体

Studio 的设备入口、任务目录和运行工作区各有自己的构图，工具页不需要重新做一遍设备选择

## 窗口与导航

进入 Profile 前，机械臂列表和新建向导使用独立内容区，进入后，标题栏保留窗口操作，左栏顶部显示当前机械臂，可切换 Profile

其下分两组，先放接入流程和参数配置，再放模型与标定、观测与诊断、硬件与执行、运动与控制、上层集成，正文页头用路径、当前页标题、相关操作交代位置

嵌套工具可返回上一级，标定任务中途是否可离开取决于任务状态

移植时按实际设备能力取舍工作区，例如移动底盘的地图/位姿接替机械臂模型，路径编辑接替关节目标，保持“当前设备 → 工作区 → 当前任务”三层关系即可 [Studio 路由与导航](https://github.com/Kaede-Rei/SerialArm-Core/blob/0658e38697faf4bc868e7379dd191a49ea4006a6/apps/launcher/renderer/studio-workspaces.js#L3-L99)

## 页面如何摆

| 任务 | 首屏与操作顺序 |
| --- | --- |
| 选择或创建机器人 | 列表以可打开的一行代表一台机械臂，名称、配置来源与状态同排，次要操作收进该行菜单，搜索和过滤属于列表，新建和打开已有 Profile 属于添加入口<br>新建向导显示当前步骤，当前屏只处理该步的来源、模型/控制链或生成结果 [列表原图](https://github.com/Kaede-Rei/SerialArm-Core/blob/0658e38697faf4bc868e7379dd191a49ea4006a6/docs/images/launcher-start.png) · [新建原图](https://github.com/Kaede-Rei/SerialArm-Core/blob/0658e38697faf4bc868e7379dd191a49ea4006a6/docs/images/launcher-new-arm.png) |
| 参数配置 | 页头收拢保存与审阅，正文先给配置检查，再给分组导航和当前字段，字段名与单位挨着输入值，逐轴数值按行对齐，修改前后差异放到审阅区<br>切换分组时回到新标题，同组校验和遥测刷新保留编辑位置 [配置原图](https://github.com/Kaede-Rei/SerialArm-Core/blob/0658e38697faf4bc868e7379dd191a49ea4006a6/docs/images/launcher-profile.png) · [配置交互](https://github.com/Kaede-Rei/SerialArm-Core/blob/0658e38697faf4bc868e7379dd191a49ea4006a6/docs/guide.md#L105-L126) |
| 接入与通信 | 接入页先给当前缺项、操作入口与已保存的检查结果，能连接的工作页将本次设备选择、刷新与连接放在页头，工作区内单列机器人状态和运行操作<br>只改总线、映射时用“对象目录＋当前对象字段”，通信诊断再给反馈与错误明细 [接入流程](https://github.com/Kaede-Rei/SerialArm-Core/blob/0658e38697faf4bc868e7379dd191a49ea4006a6/docs/guide.md#L33-L44) · [硬件编辑器](https://github.com/Kaede-Rei/SerialArm-Core/blob/0658e38697faf4bc868e7379dd191a49ea4006a6/apps/launcher/renderer/studio-hardware.js#L37-L72) |
| 查看模型 | 专页让模型成为主对象，工具条管理显示层与相机，左树选对象，中央显示几何和坐标系，右检视器显示选中对象属性，先保住中央视口，再安排侧栏<br>关节运动页面里同一模型的角色是编辑时的对照 [浅色原图](https://github.com/Kaede-Rei/SerialArm-Core/blob/0658e38697faf4bc868e7379dd191a49ea4006a6/docs/images/launcher-light.png) · [深色原图](https://github.com/Kaede-Rei/SerialArm-Core/blob/0658e38697faf4bc868e7379dd191a49ea4006a6/docs/images/launcher-dark.png) |
| 编辑并执行运动 | 页头下共用操作栏，主体左侧是任务，右侧是可收起的模型对照，逐轴表对照实际、目标、差值、单位，选中一轴后在表旁或表下微调，执行区集中整次运动速度、状态和「移动到目标」，避免每行各自发命令<br>任务容器达到 800 px 时，执行区可与编辑区并排 [工作区布局配置](https://github.com/Kaede-Rei/SerialArm-Core/blob/0658e38697faf4bc868e7379dd191a49ea4006a6/apps/launcher/renderer/app.js#L7048-L7075) · [运行区样式](https://github.com/Kaede-Rei/SerialArm-Core/blob/0658e38697faf4bc868e7379dd191a49ea4006a6/apps/launcher/renderer/studio-runtime-workspaces.css#L77-L91) |
| 标定、示教与观测 | 将当前实验阶段与对应面板放在同一任务里，采集时突出条件、当前样本和停止入口，拟合后给候选差异与独立验证，再提供应用或保存，记录详情以选中的那一轮为上下文<br>连续观测时优先时间窗、信号、单位和主曲线，旁置当前机器人状态，逐轴明细随后，事件诊断改用时间列表及选中事件详情 [动力学标定原图](https://github.com/Kaede-Rei/SerialArm-Core/blob/0658e38697faf4bc868e7379dd191a49ea4006a6/docs/images/launcher-dynamics.png) · [任务阶段与滚动位置](https://github.com/Kaede-Rei/SerialArm-Core/blob/0658e38697faf4bc868e7379dd191a49ea4006a6/apps/launcher/renderer/studio-task-details.js#L42-L95) |

## 以容器宽度决定让位顺序

Studio 主窗口初始 1300 × 900，支持下限 1000 × 720

以下是现版 renderer 的实际行为，可用来复刻 Studio，移植到 Qt 或其他桌面软件时，按实际内容宽度换算相同的状态转换 [窗口尺寸](https://github.com/Kaede-Rei/SerialArm-Core/blob/0658e38697faf4bc868e7379dd191a49ea4006a6/apps/launcher/desktop/main.cjs#L223-L229)

- **主导航**默认 208 px，可拖动分隔条，外壳宽度小于 1120 px 时收为 60 px 图标轨，从标题栏打开抽屉，抽屉展开时背景正文退出交互，收起后恢复，Web 项目可复用[原版布局与导航实现](../assets/studio-v0.6.3/studio-layout.js)

  模型专页按自身容器判断，小于 960 px 时保留视口，由工具条切换覆盖其上的树或检视器，一次显示一侧 [外壳与模型](https://github.com/Kaede-Rei/SerialArm-Core/blob/0658e38697faf4bc868e7379dd191a49ea4006a6/apps/launcher/renderer/studio-layout.js#L139-L209)
- **任务模型**默认在右，首次进入关节运动时展开，其他采用该布局的任务默认收起，用户可切换停靠位置、调整尺寸或放大

  工作区可用宽度低于 `max(900, 任务最小宽度 + 260 + 20)` px 时改为下方停靠，普通任务最小宽度 590 px，编辑器 750 px

  调整布局复用已有视口和操作草稿 [停靠判定](https://github.com/Kaede-Rei/SerialArm-Core/blob/0658e38697faf4bc868e7379dd191a49ea4006a6/apps/launcher/renderer/studio-layout.js#L210-L244)
- **配置与监视**各自重排，配置容器宽度 ≤ 940 px 时将侧边分组导航换成选择器，实时状态任务容器宽度 ≥ 900 px 时曲线和摘要并排，较窄时上下堆叠

  保留字段单位、按钮、曲线图例与选中状态，表格需要横向滚动时在表内处理 [参数配置](https://github.com/Kaede-Rei/SerialArm-Core/blob/0658e38697faf4bc868e7379dd191a49ea4006a6/apps/launcher/renderer/studio-parameters.css#L266-L275) · [实时状态](https://github.com/Kaede-Rei/SerialArm-Core/blob/0658e38697faf4bc868e7379dd191a49ea4006a6/apps/launcher/renderer/studio-runtime-workspaces.css#L124-L143)
