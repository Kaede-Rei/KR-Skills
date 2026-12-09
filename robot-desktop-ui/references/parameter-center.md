# 参数中心

## 工作区和可写字段

SerialArm Studio 把当前 Profile、保存提示和相关操作留在同一工作区。参数配置的工作面继承统一页边距，保存摘要、检查区和表格共享内容线 [参数配置宽窗](../assets/studio-main/parameters-mapping-wide.png) [紧凑窗](../assets/studio-main/parameters-mapping-narrow.png)

| 层次 | Studio 实现与迁移依据 |
| --- | --- |
| 页头 | 标出当前 Profile，保留「审阅与保存」和「显示模型」，进入审阅后在原位置提供「返回编辑」 |
| 保存上下文 | 分列草稿、磁盘和当前会话，展示当前生效范围。接入任务打开编辑器时保留对应的返回入口 |
| 分组 | `.setup-editor` 宽窗给目录 `clamp(160px,18cqi,204px)`，正文吸收剩余宽度。检查、字段和只读来源各有位置 |
| 紧凑布局 | `setup-workspace` 容器不宽于 940 px 时把分组改为选择器。正文更窄时组标题和搜索分行，宽表横滚留在表格内部 |
| 字段说明 | 参数名、单位、读回值和草稿留在同一上下文。「限位预留量」在表格上方说明上下限各预留同一数值，填 0 沿用原上下限 [安全边界](../assets/studio-main/position-limits.png) |
| 模型对照 | 由页头单一入口开合，面板可侧边或下方停靠。收起释放内容空间，并把焦点还给可见的预览按钮 |

独立调参工具只带实际需要的分组和导航。动态参数与固定字段使用同一行基线，标签与说明随窄窗自然换行，边框优先用于输入和确实独立的表面。只读数据保留来源、时间和单位

## 审阅、定位与保存

- 审阅列为「保存」「字段与归属」「已保存值」「草稿值」「操作」。字段名称和技术路径在同一行，全选和单项更新保留焦点，部分勾选显示半选。空态显示「没有未保存的改动」。行内容保持统一底色，悬停只反馈复选框和按钮 [参数审阅](../assets/studio-main/parameter-review.png)
- 「保存所选字段」写入 Profile 并使用保存回包刷新磁盘值，未选择的改动及各字段错误仍在草稿中。已连接会话沿用加载的参数，区分「保存配置」与一个明确作用于运行会话的应用动作
- 审阅的「定位」和接入任务的配置入口应落到对应分组、字段与焦点。MIT「检查默认增益」定位到刚性 Kp／Kd，CSP 定位到位置跟踪上限，重力验证完成后可直达逐轴重力补偿比例。字段在折叠区时先展开祖先。返回时按页面和 Profile 恢复滚动、焦点及草稿
- 达妙执行器的 `motor_id`、`master_id` 支持十进制和十六进制。任一显示模式下可输入 `0x11`，无前缀数字按当前进制解析。切换前按原进制解析输入，保留不合法原文和字段错误，审阅显示当前进制，写入文件仍用整数

核对主窗口的 `profileSetupPage`、`profileReviewHtml`、`openSetupTarget`、`focusSetupTarget` 与 `switchActuatorIdRadix`，以及约束说明的 `parameter_contract.py`。离线检查按需要运行 `verify-parameter-center.cjs`、`verify-profile-layout.cjs` 和 `verify-workspace-navigation.cjs` [主窗口实现](https://github.com/Kaede-Rei/SerialArm-Core/blob/6b36ad7462cffc10ee899f110559ca683c4a486c/apps/launcher/renderer/app.js) [参数样式](https://github.com/Kaede-Rei/SerialArm-Core/blob/6b36ad7462cffc10ee899f110559ca683c4a486c/apps/launcher/renderer/studio-parameters.css)

## 只读子窗口

`gain-live.html` 的页头给出当前任务和反馈来源，随后是用途、阶段、距最近反馈时间、可独立滚动的数据表和底部说明。它沿用 `styles.css`、`studio.css`、`gain-live.css` 三层样式，适合持续观察数值 [实时增益子窗](https://github.com/Kaede-Rei/SerialArm-Core/blob/6b36ad7462cffc10ee899f110559ca683c4a486c/apps/launcher/renderer/gain-live.html)
