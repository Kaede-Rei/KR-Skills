# 回归检查

从技能根目录运行 `python -B tests/test_track.py -v`，只需 Python 标准库。测试文件用临时目录，不读外部项目或个人素材。

## 行为检查

| 输入 | 预期 |
|---|---|
| 「讲解视频自由发挥，先做一小段看能不能听懂选型」 | 样片能听见方案取舍、看见比较依据，不能仅靠片头判断讲解深度 |
| 「把『（尾尖一翘）你看出来了？』放进分镜」 | 说话部分只有「你看出来了？」。动作单列，画面没有尾巴时不虚构可见动作 |
| 「用 GPT 娘讲讲同一位置的两组逆解」 | 对照原文，先说清是否约束朝向。肘和末端箭头露出时把角色移出关键画面 |
| 「只分析一下，先别做视频」 | 交付判断与可核对的来源，保留工程与原片，不触发渲染 |
| 「只给 SRT，先测开场两句」 | 限定到所选两句，保持静音闭口。不从配乐猜测说话节奏 |
| 「沿用上次白龙娘讲机械臂的口型，换一段话」 | 打开[七格与十六帧](../references/presentation/mouth.md)，按新对白重新对齐。七格中的 06、09、11 是不同姿态的开口参照，保留其余四个闭口参照 |
| 「用这份角色包做有创作激励的投稿」 | 核对具体包的声明，区分平台资格、作者原图与社区衍生素材，不把未确认的商用权写成已取得 |

## Remotion 参数检查

使用 [时间轴示例](../references/presentation/timeline.md) 的字段。假设第 6 条从 24.200 s 开始，第 7 条从 27.700 s 开始、到 30.800 s 结束。单测这两条时去掉 `focus`，添加 `lookCue: 7`，使用 30 fps

- 预期出镜 `[726, 924)`，共 198 帧。单独试跑时使用 198 帧的短合成，将 `offset={726}` 传给组件，源镜头与声音从相同时间点裁入。原始绝对时间轴保留。
- 取 `samplePresenter(track, frame, 30)`。725 和 924 均返回 `null`，726 为局部帧 0。831 帧开始给出视线参数，左右站位符号相反。平面立绘保留原眼神，不跟着移动头部。没有人声时嘴部开合保持 0
- 按完整示例在第 8、9 条插入讲解特写。上一个人物段结束后逐帧检查，`samplePresenter` 应为 `null`。第 10 条首帧返回托颏立绘，`sampleContentFocus` 应为 `null`。直接换姿、换边或使用 `nodCue` 应报错
- 倒序与随机读取相同帧，参数应与顺序读取一致。误用 25 fps 应明确报错
- 实际出镜时检查表情、字幕和遮挡。只测参数时据实写「未渲染」，不把字幕总长度或遍历帧数当作已生成片长。

## 随附立绘

在没有试镜工程的新项目中，按[接入说明](../references/presentation/timeline.md#接入)放好五张 PNG 和署名文件。对照[预览](../assets/body-poses/poses-review.png)和[动作表](../references/presentation/direction.md#出镜时选一张)，每次只渲染一个姿势

- 省略 `pose` 时是托掌。预览第 03 格用 `02-think`，第 05 格用 `03-point`。五张单图都应能独立载入，尺寸均为 1086 × 1448
- 原图、静音和开口三种状态下检查唇缝。收手保持闭眼，转身侧看保留原眼神，托颏开口时不要盖住指尖
- 预览图和口型裁片不放进项目的 `public/` 也应能渲染。分享时核对[随图署名与使用范围](../assets/body-poses/NOTICE.md)

## 眼口图层与切镜

在已有 TypeScript、React、Remotion 的项目中建临时目录，按本技能的相对路径放入 `assets/` 与 `tests/test_presenter.ts`、`tests/test_portrait.ts`。不需要下载角色或录音。使用项目已有的 TypeScript 编译器

```sh
tsc --strict --skipLibCheck --module commonjs --target es2022 --jsx react-jsx --moduleResolution node --esModuleInterop --outDir build tests/test_presenter.ts tests/test_portrait.ts
node build/tests/test_presenter.js
```

[时间轴测试](test_presenter.ts) 在 24、30、60 fps 检查图层互斥、口型、眨眼、跳帧和定位稳定性。[像素测试](test_portrait.ts) 需要浏览器 Canvas 2D。在项目的浏览器测试入口导入并调用以下函数，失败会抛出异常

```ts
import {checkExpressionMasks} from './tests/test_portrait';
checkExpressionMasks();
```

逐张检查五种状态，透明图层中只有对应眼口区域可以出现像素。静音且不眨眼时整层透明。测试范围限于覆盖层，实际项目还要核对原稿尺寸、对位和最终构图

## 原试镜的口型复查

- 从 `DragonDialogue` 的 198 帧中按[十六帧表](../references/presentation/mouth.md)取样。首帧编号为 0。1920 × 1080 原构图下，每帧从 (174, 396) 裁 372 × 326，缩至 330 × 290，按四列四行核对。
- 第 94、152 帧闭眼时检查唇线是否随脸移动，避免用眨眼后消失的瞳孔定位。第 73、186 帧张口时检查圆唇和透视。第 195 帧检查收口。
- 更换投影实现时，在同一帧渲染角色后，用旧版和新版分别画到透明画布，核对鼻尖、下巴、唇缝中心和口部像素。独立编码的 MP4 允许出现压缩差异。
