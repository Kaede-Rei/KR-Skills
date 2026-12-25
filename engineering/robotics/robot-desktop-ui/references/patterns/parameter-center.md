# 参数配置、逐轴编辑与保存

按[本次 main](../source/serialarm-core.md)的 `renderer/workbench-parameters.js`、`workbench-parameters.css` 和 `app.js` 核对切换条件与写入范围，尤其要看窄窗是否仍能保留同一份草稿

打开[宽窗参数页](../../assets/serialarm-studio/screenshots/parameters-mapping-wide.png)，沿着「找分组 → 选关节 → 改字段 → 审阅改动」走一遍；再打开[窄窗](../../assets/serialarm-studio/screenshots/parameters-mapping-narrow.png)，确认同一项改动仍能找到，同一个输入框还保留刚才的值

## 从工具栏到字段

- 当前设备留在标题栏，模型对照入口留在路径栏；页名下左边是搜索和导出，右边是返回任务、还原与「审阅改动」及改动数；搜索支持名称、关节和字段，最大宽 265 px，最小高 37 px
- 工具栏不吸顶，底部分隔线与正文对齐；参数区沿用页面底色，左侧分组宽 `clamp(160px,18cqi,204px)`，列间距 `clamp(20px,2.5cqi,34px)`，编辑区占余下空间，来源和检查结果放在字段之后
- 先放整组共用的值，再逐轴列出差异；[运动参数](../../assets/serialarm-studio/screenshots/parameters-motion.png)把增益范围收进可展开说明，[位置限位](../../assets/serialarm-studio/screenshots/position-limits.png)在表格上方交代两端各预留多少，填 0 沿用原上下限
- 导出取 `profileSavedValues()`，文件包含 Profile、控制链、Core、硬件和配置入口的已保存快照；还原从磁盘重读，不能把未保存输入悄悄混入导出文件

## 先算可用宽度，再换视图

| 测量对象 | 切换条件 | 实际变化 |
| --- | --- | --- |
| `setup-workspace` | ≤ 940 px | 目录换成分组选择器，最大宽 300 px，重复标题只做无障碍保留 |
| `setup-workspace` | ≤ 440 px | 搜索和分组选择器分别占满一行 |
| `.setup-main` | 实测宽度大于 0 且小于 620 px | 支持逐轴模式的宽表强制单轴，禁用「全部」；回宽后恢复原先主动选择的模式 |
| `.dv-sheet` | 表宽不超容器，滚动区高度大于表头高度加 165 px | 表头吸顶，字段上方留表头高度加 12 px 的滚动余量；否则让表格自己横滚 |

先确认表体行数与非空关节列表一致，再看表头是否至少五列；只有这样的宽表才切为逐轴卡片；若一张都没有，隐藏模式切换，别把两列只读表改成单轴表

## 全部与单轴

| 位置 | 复刻细节 |
| --- | --- |
| 全部关节 | 首列占 17%，至少 92 px；表头 13 px，单位或技术名另起一行用 12 px；数据格内边距 10 × 6 px，下方一条细线，输入区最小宽 72 px，输入高 34 px、圆角 6 px |
| 当前行 | 一块通栏底板用 22% `--brand-solid` 混入实底，左侧 4 px 色条，上下各 1 px 边线；轴号最小 32 × 24 px，旁边保留真实关节名 |
| 非当前行 | 未修改、合法且未聚焦的普通输入在指针离开时隐去边框与底色；悬停、编辑、错误和禁用各保留相应外观，不能把整表画成同样重的输入框阵列 |
| [单轴 J3](../../assets/serialarm-studio/screenshots/parameter-single.png) | 顶部保留可滚动轴条，按钮至少 42 × 34 px，改动或错误用右上 5 px 圆点提示；下方只显示所选行，按最小 195 px 自适应分列，行列间距 20 / 24 px，原列名移到值上方 |

沿用 `workbench-parameters.js` 和 `workbench-parameters.css` 的办法，每个字段只挂一个真实输入；切换时由 `resizeContent` 重测表格与轴条总高，焦点、草稿和错误留在原字段；表格、轴条与模型对照共用关节名，换轴时只把选中项滚到可见范围

## 审阅、定位与部分保存

对照[四项改动选三项](../../assets/serialarm-studio/screenshots/parameter-review.png)；进入审阅后原工具栏留「返回编辑」，摘要分开写草稿、磁盘和当前会话，下方才是差异表

1. 依次显示保存勾选、字段与归属、已保存值、草稿值和行内操作；字段名带关节和技术路径，选中数紧贴表格，全选框区分全选、半选与未选；一项都没选时，「保存所选字段」按钮不可用
2. 定位先打开对应分组和折叠祖先，再选关节并聚焦字段；MIT 默认增益落到刚性 Kp / Kd，CSP 落到位置跟踪上限，重力校验可回到逐轴补偿比例；返回保留原任务、滚动位置和未保存内容
3. 保存只提交勾选项，按回包刷新磁盘快照；其余草稿和字段错误留下，全部处理完再显示「没有未保存的改动」；正在运行的会话若沿用已加载参数，就在会话一栏写明
4. 达妙执行器的 `motor_id` 与 `master_id` 允许十进制和十六进制；`0x11` 始终按十六进制读，无前缀按当前进制读；换进制前先按原模式解析，错误原文不能丢，审阅按显示进制，保存仍用整数

核对 `app.js` 的 `profileSetupPage`、`profileReviewHtml`、`saveProfileSelected`、`focusSetupTarget` 和 `switchActuatorIdRadix`；[模型运行许可](robot-state-and-connection.md)另写接入记录，不并入普通参数差异
