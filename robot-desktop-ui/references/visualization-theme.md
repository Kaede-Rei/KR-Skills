# 遥测、模型与工程图形

让画面回答当前任务的问题。运动预览比较目标草稿和当前姿态，响应分析显示参考在哪一层发生变化，设备诊断交代最近的有效数据来自哪个会话。图例、数据表、模型与操作对象共用设备和链标识

## 响应曲线怎么读

关节响应分析在同一时间轴上叠加四条信号。用颜色、线型和末端标记辨别靠得很近的轨迹

| 来源 | 主题变量 | 线型与末端标记 |
| --- | --- | --- |
| 名义参考 `nominal` | `--viz-reference` | 短虚线、菱形 |
| 虚拟参考 `virtual` | `--viz-estimated` | 长短相间、三角 |
| 受约束后接纳的目标 `accepted` | `--viz-target` | 长虚线、方形 |
| 实测位置 `pos` | `--viz-measured` | 实线、圆点 |

实时观测用主绿画当前选中信号、轴文字色画位置参考，游标读取同一时刻的值。图旁标明轴名、单位与时间窗。按实际单调时间排点，只有样本序号时标「样本」。缺测和无效处断线，无有效样本时给等待提示，离线快照标采样时间与连接状态。切 Profile、会话或关节时核对来源，切主题时同步更新画布、网格、文字和曲线，按设备像素比绘制 [响应分析实现](https://github.com/Kaede-Rei/SerialArm-Core/blob/6b36ad7462cffc10ee899f110559ca683c4a486c/apps/launcher/renderer/app.js) [实时观测实现](https://github.com/Kaede-Rei/SerialArm-Core/blob/6b36ad7462cffc10ee899f110559ca683c4a486c/apps/launcher/renderer/studio-observation.js) [CSP 响应界面](../assets/studio-main/csp-response.png)

## 模型、参考叠影与干涉

- 保留模型材质。Visual、碰撞线框、Link 坐标架、关节轴、质心和惯性椭球分层。受控轴用橙色，局部坐标 X／Y／Z 用红绿蓝。质心图中原值用粉色，总质心用青绿色，并结合标识或图例 [三维视口参考](../assets/studio-main/model-view.png)
- 当前模型与有效参考姿态共享坐标空间。参考叠影用 `--viz-reference`，由视觉网格生成 .16 不透明填面和 .9 不透明的虚线轮廓，轮廓跳过拾取。候选重力和质心对照带专属图例。相机、图层与目标草稿的变化只影响预览
- 「模型查看」的「组合树」或单设备的「控制链树」仅过滤当前视口，按设备聚合控制链，隐藏某链时保留仍被可见链使用的共用链接。其他页面的「模型对照」使用组合中全部设备，各设备的多条链在同一模型实例上更新
- 干涉结果分别标「当前场景」「目标姿态」，链接对显示设备名和 Link 名。画面标明离线姿态、未确认安装位姿、缺少碰撞几何或未检查配对。只有覆盖完整、待检查配对已检查且无接触时显示「未检测到干涉」
- 确认有意接触时使用与 URDF 同名的 `.srdf`，校验机器人名和 Link 对。没有同名文件时可采用能唯一匹配的 MoveIt SRDF。`disable_collisions` 只作用于同一模型实例中的合法配对，跨设备配对仍进入干涉检查。无效同名 SRDF 直接报模型配置错误 [场景检查实现](https://github.com/Kaede-Rei/SerialArm-Core/blob/6b36ad7462cffc10ee899f110559ca683c4a486c/apps/launcher/backend/workspace_scene.py) [模型显示过滤和干涉结果](https://github.com/Kaede-Rei/SerialArm-Core/blob/6b36ad7462cffc10ee899f110559ca683c4a486c/apps/launcher/renderer/station-workbench.js)

## 预加载与视口寿命

进入可用 Profile 时就预备模型与三维资源，首屏需要等待时显示真实进度或当前加载阶段。同一模型来源的模型页、对照面板和停靠位置共用资源，分别保留视口状态和姿态样本。离开时暂停绘制并把画布交回保留容器，重新挂载后按实际容器尺寸恢复

相同身份的加载请求可合并。异步完成时核对 Profile、链、模型资源和宿主，过期结果丢弃。资源身份变化、显存上下文丢失和模型资源错误分别处理。失效视口给对象、原因与恢复入口，保留可用的模型树和文字数据

先检查是否反复解码建树、隐藏时仍绘制、旧回包进入新视口，再处理性能。按情况用 `verify-model-lifecycle.cjs`、`verify-model-ghost.cjs` 和 `verify_workspace_scene.py` 复查预加载、切页复用、全场景显示及同实例配对规则 [视口实现](https://github.com/Kaede-Rei/SerialArm-Core/blob/6b36ad7462cffc10ee899f110559ca683c4a486c/apps/launcher/renderer/model-view.js)
