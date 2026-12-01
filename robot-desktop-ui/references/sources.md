# 来源与更新入口

## Studio 决定最终表现

基准为 SerialArm-Core 的 [0658e386](https://github.com/Kaede-Rei/SerialArm-Core/tree/0658e38697faf4bc868e7379dd191a49ea4006a6)，图库保存该版本仓库实际随附的六张产品截图，图片记录当时展示的视图与示例数据，行为和断点还需查运行代码

跟随本包工作可以离线读取这些规格，更新基准时按受影响的入口核对

| 想确认什么 | 到哪里查 |
| --- | --- |
| 实际加载了哪套样式 | [renderer/index.html](https://github.com/Kaede-Rei/SerialArm-Core/blob/0658e38697faf4bc868e7379dd191a49ea4006a6/apps/launcher/renderer/index.html) 按加载顺序列出基础和分区样式；子窗口有自己的入口 |
| 两套色值、图表角色、字体映射 | [styles.css](https://github.com/Kaede-Rei/SerialArm-Core/blob/0658e38697faf4bc868e7379dd191a49ea4006a6/apps/launcher/renderer/styles.css)、[studio.css](https://github.com/Kaede-Rei/SerialArm-Core/blob/0658e38697faf4bc868e7379dd191a49ea4006a6/apps/launcher/renderer/studio.css)、[fonts](https://github.com/Kaede-Rei/SerialArm-Core/tree/0658e38697faf4bc868e7379dd191a49ea4006a6/apps/launcher/renderer/fonts)，优先查具体元素的 computed style 或平台等效属性 |
| 窗口、停靠、动效和数据呈现 | [studio-layout.js](https://github.com/Kaede-Rei/SerialArm-Core/blob/0658e38697faf4bc868e7379dd191a49ea4006a6/apps/launcher/renderer/studio-layout.js)、[studio-motion.js](https://github.com/Kaede-Rei/SerialArm-Core/blob/0658e38697faf4bc868e7379dd191a49ea4006a6/apps/launcher/renderer/studio-motion.js)、[studio-observation.js](https://github.com/Kaede-Rei/SerialArm-Core/blob/0658e38697faf4bc868e7379dd191a49ea4006a6/apps/launcher/renderer/studio-observation.js)、[gain-live.js](https://github.com/Kaede-Rei/SerialArm-Core/blob/0658e38697faf4bc868e7379dd191a49ea4006a6/apps/launcher/renderer/gain-live.js) |
| 模型与业务动作 | [model-view.js](https://github.com/Kaede-Rei/SerialArm-Core/blob/0658e38697faf4bc868e7379dd191a49ea4006a6/apps/launcher/renderer/model-view.js)、[app.js](https://github.com/Kaede-Rei/SerialArm-Core/blob/0658e38697faf4bc868e7379dd191a49ea4006a6/apps/launcher/renderer/app.js)，按参考页给出的函数名查宿主、数据流和触发条件 |
| 产品实际构图 | [docs/images](https://github.com/Kaede-Rei/SerialArm-Core/tree/0658e38697faf4bc868e7379dd191a49ea4006a6/docs/images) 的 launcher-start、new-arm、profile、light、dark、dynamics 系列，对应[离线图库](../assets/theme-previews/index.html) |

一个已核对的差异是目标叠影的颜色，仓库 README 有青绿色的描述，当前[运动工作区图例](https://github.com/Kaede-Rei/SerialArm-Core/blob/0658e38697faf4bc868e7379dd191a49ea4006a6/apps/launcher/renderer/app.js#L7043)与[叠影材质](https://github.com/Kaede-Rei/SerialArm-Core/blob/0658e38697faf4bc868e7379dd191a49ea4006a6/apps/launcher/renderer/model-view.js#L412)实际采用紫色参考色，本 Skill 跟随实际呈现

## 融入的方法

- **oil-ui 0.34.9**，采用用户提供版本的任务分流、设计文档冲突检查、真实画面对照、视觉评审与任务走查，这里的视觉方向已经确定；只有明确要求比较时才提供多个同源布局

  例如总览、检查器和分步任务之间可以换构图，主操作、参考线和错误状态的语义保持一致 [版本](https://github.com/oil-oil/oil-ui/tree/v0.34.9) · [轻路径](https://github.com/oil-oil/oil-ui/blob/v0.34.9/references/light-path.md)
- **Emil Kowalski / skills**，采用“先确定这次变化帮用户看懂什么”、浮层锚定触发源、允许中途反向、去掉高频噪声及直接检查操作手感的方法

  具体按压尺度、进入距离和两档响应沿用 Studio；报警显示、遥测数字和物理命令的提交只由真实事件驱动 [固定版本](https://github.com/emilkowalski/skills/tree/cdc447ac47ade70daa931b5134a56f9ba0b26e95) · [animate](https://github.com/emilkowalski/skills/blob/cdc447ac47ade70daa931b5134a56f9ba0b26e95/skills/animate/SKILL.md) · [review-animations](https://github.com/emilkowalski/skills/blob/cdc447ac47ade70daa931b5134a56f9ba0b26e95/skills/review-animations/SKILL.md)

来源许可与随包文件见[第三方声明](../THIRD_PARTY_NOTICES.md)
