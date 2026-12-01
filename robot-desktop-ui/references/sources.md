# 固定版本与复现

SerialArm-Core [v0.6.3](https://github.com/Kaede-Rei/SerialArm-Core/tree/v0.6.3) 的 Git 提交是 `0658e38697faf4bc868e7379dd191a49ea4006a6`，主窗口、局部页、真实字体与场景图均使用此版本

## 查源顺序

从[所属页面截图](screens.md)确认结构，然后查 renderer 的模板、加载顺序和具体元素的最终样式

| 目标 | 版本内的来源 |
| --- | --- |
| 主窗口 | [index.html](https://github.com/Kaede-Rei/SerialArm-Core/blob/0658e38697faf4bc868e7379dd191a49ea4006a6/apps/launcher/renderer/index.html) 顺序加载 15 份 Studio CSS，[本地入口](../assets/studio-v0.6.3/main-window.css) 保留该顺序，xterm 终端自身的外部样式随 xterm 加载 |
| 实际组件层次 | [app.js](https://github.com/Kaede-Rei/SerialArm-Core/blob/0658e38697faf4bc868e7379dd191a49ea4006a6/apps/launcher/renderer/app.js)、[studio-layout.js](https://github.com/Kaede-Rei/SerialArm-Core/blob/0658e38697faf4bc868e7379dd191a49ea4006a6/apps/launcher/renderer/studio-layout.js) 及对应的页面 CSS |
| 字体、状态和动效 | [字体注册与公共控件](../assets/studio-v0.6.3/studio.css)、[真实字体](../assets/studio-v0.6.3/fonts)、[studio-motion.js](../assets/studio-v0.6.3/studio-motion.js)，检查匹配的 DOM、事件、减少动态条件与移植后的实测表现 |
| 模型图层与遥测 | [模型材质实现](https://github.com/Kaede-Rei/SerialArm-Core/blob/0658e38697faf4bc868e7379dd191a49ea4006a6/apps/launcher/renderer/model-view.js)、[观测视图](https://github.com/Kaede-Rei/SerialArm-Core/blob/0658e38697faf4bc868e7379dd191a49ea4006a6/apps/launcher/renderer/studio-observation.js) |

在 Skill 根目录执行以下命令可逐字节核对随包源码、许可、字体、六张发布截图和主窗口加载次序

```bash
python3 scripts/verify-reference.py /path/to/SerialArm-Core
```

## 取得真实运行画面

六张 `launcher-*.png` 直接来自发布树的 [docs/images](https://github.com/Kaede-Rei/SerialArm-Core/tree/0658e38697faf4bc868e7379dd191a49ea4006a6/docs/images)，另两张硬件映射图由同版 Electron renderer、只读 fixture 和离线模型生成，方便对照产品原图没有展示的参数列与紧凑布局

在该版本源码已经安装项目依赖并构建离线模型工具的环境中，从 `apps/launcher` 运行上游自带的脚本，新图与报告位于临时目录的 `captures` 下

```bash
out=$(mktemp -d)
node_modules/.bin/electron scripts/render-studio-ui.cjs --render-only --with-model --software \
  --sizes 1400x900,1000x720 --languages zh-CN --scenes parameters-mapping \
  --themes light,dark --out "$out/captures"
```

用参数中心验证程序检查实际交互，用折叠验证程序检查中断和滚动位置，两者均通过实际 renderer 操作对应控件 [参数中心用例](https://github.com/Kaede-Rei/SerialArm-Core/blob/0658e38697faf4bc868e7379dd191a49ea4006a6/apps/launcher/scripts/verify-parameter-center.cjs) · [折叠交互用例](https://github.com/Kaede-Rei/SerialArm-Core/blob/0658e38697faf4bc868e7379dd191a49ea4006a6/apps/launcher/scripts/verify-disclosure-scroll.cjs)

## 融入的方法

- **oil-ui 0.34.9**，采用用户提供版本的任务分流、设计文档冲突检查、真实画面对照、视觉评审与任务走查，这里的视觉方向已经确定；只有明确要求比较时才提供多个同源布局

  例如总览、检查器和分步任务之间可以换构图，主操作、参考线和错误状态的语义保持一致 [版本](https://github.com/oil-oil/oil-ui/tree/v0.34.9) · [轻路径](https://github.com/oil-oil/oil-ui/blob/v0.34.9/references/light-path.md)
- **Emil Kowalski / skills**，采用“先确定这次变化帮用户看懂什么”、浮层锚定触发源、允许中途反向、去掉高频噪声及直接检查操作手感的方法

  具体按压尺度、进入距离和两档响应沿用 Studio；报警显示、遥测数字和物理命令的提交只由真实事件驱动 [固定版本](https://github.com/emilkowalski/skills/tree/cdc447ac47ade70daa931b5134a56f9ba0b26e95) · [animate](https://github.com/emilkowalski/skills/blob/cdc447ac47ade70daa931b5134a56f9ba0b26e95/skills/animate/SKILL.md) · [review-animations](https://github.com/emilkowalski/skills/blob/cdc447ac47ade70daa931b5134a56f9ba0b26e95/skills/review-animations/SKILL.md)

来源许可与随包文件见[第三方声明](../THIRD_PARTY_NOTICES.md)
