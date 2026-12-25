# 从中文素材到 Remotion

## 时间轴

所有轨道用同一条合成时钟。先取得目标工程的实际 fps。工具只处理单一解说轨、整数 fps、UTF-8 SRT，编号可以有间隔。若手头只有文案，先交逐镜稿或用实际录音对齐后再生成 SRT。暂估的时间标明暂估。

从 Skill 根目录运行。使用 Python 3.10+ 标准库。输出使用新文件名，保留已有轨道。

```sh
python -B scripts/animation/track.py narration.srt beats.json track.json --fps 30
python -B scripts/animation/track.py narration.srt beats.json with-voice.json --fps 30 --voice narration.wav
python -B scripts/animation/track.py narration.srt beats.json aligned.json --fps 30 --events lips.json
```

选择其中一种。输入 `beats.json` 例子如下。

```json
[
  {"first":6,"last":7,"side":"left","pose":"01-present","focus":[0.68,0.46,1.5]},
  {"first":10,"last":11,"side":"left","pose":"02-think","mood":"curious"}
]
```

第 6、7 条用托掌立绘。第 7 条结束，人物切出，第 8、9 条只看演示，放大到 1.5 倍。第 10 条开始，恢复原构图，换托颏立绘。字幕与声音贯穿整个段落

- `first` 和 `last` 填首尾字幕编号，包含末条。省略 `last` 只选一条。区间内即使短暂停顿也一直显示同一张立绘。未选区间不显示人物
- `side` 是观众看到的 `left` 或 `right`。`pose` 是[立绘编号](direction.md)，默认 `01-present`，填文件名去掉目录和扩展名。换图或换边前必须有一段无人物的讲解画面。选择能讲完一个观察结果的时长，避免只空一两帧
- `focus` 指定本段**结束后**的演示特写，按横坐标比例、纵坐标比例、放大倍数排列。坐标从画面左上角算起，均在 0 到 1 之间，倍数大于 1。末段使用时，字幕还要有后续内容
- `sampleContentFocus` 只给演示层使用。换图或换边未填 `focus` 时，默认向人物对面放大 1.25 倍。同姿势同侧且无 `focus` 时保持原景。长特写用约 0.22 秒推近，停留后拉回。时长不足三段缓动时间时直接切到细节。靠边的目标会限制平移以免露底
- `mood` 可用 `neutral`、`curious`、`warm`。只有 `warm` 会略调开口时的嘴角。可选 `lookCue` 在指定字幕开始后给出轻微横向视线参数。五张平面原稿没有独立瞳孔层，直接保留原眼神
- 迁移旧配置时删除 `nodCue`，再编译 `beats.json`。新组件不读取旧轨道的点头值。关掉旧工程自动播放的呼吸、转脸、下颌和衣发动作
- 所有时间独立换算至最近帧，区间为 `[start, end)`。`lastCueEnd` 是最后一条字幕的结束帧，不决定片长。源工程有片尾时沿用原片长。超过轨道时长的非对白片段没有角色。

## 嘴型

按[口型与透视](mouth.md)核对每张原稿的闭口位置。只在眼睛和唇部叠加表情，人物整体、脸型和下巴固定。静音时清空口型覆盖层

没有配音时为 `silent`。保持自然闭口，检查视线和调度即可。`--voice` 输入从时间零点开始的 16 位单声道或立体声 PCM WAV，开头空白也要保留。按帧取均方根振幅，低于门限或音频结束时闭口。只近似张嘴程度，不能单靠振幅区分元音。不要用混有钢琴和伺服音的总线。

有逐音素或视素时间时，先映射到实际模型的开合和圆唇参数，再选择 `--events`。例如 [普通话语音支持](https://learn.microsoft.com/zh-cn/azure/ai-services/speech-service/language-support) 中的视素 ID 可配合 [音频偏移量](https://learn.microsoft.com/zh-cn/azure/ai-services/speech-service/how-to-speech-synthesis-viseme) 给定相邻姿态的时间。不要直接把服务商的 ID 当作开口幅度。用闭口音、开口音和圆唇音做短句校准。

```json
[
  {"startMs":24200,"endMs":24320,"open":0.35},
  {"startMs":24320,"endMs":24480,"open":0.7,"round":0.8}
]
```

以上只演示格式。毫秒为合成绝对时间，事件按时间排且不重叠，空隙与闭口事件归零。每帧 `lips` 存 [开合, 圆唇] 两个 0 到 1 的值。帧率以下的短事件可能落在同一帧，先在上游合并或平滑。脚本不负责合成声音，也不会向工程自动添加音轨。

## 接入

1. 把 [Presenter.tsx](../../assets/remotion/Presenter.tsx)、[StillPortrait.tsx](../../assets/remotion/StillPortrait.tsx)、[ProfileMouth.ts](../../assets/remotion/ProfileMouth.ts) 和生成的 `track.json` 放在同一源码目录
2. 从 [assets/body-poses/](../../assets/body-poses/) 复制本片用到的单张 PNG 和 [NOTICE.md](../../assets/body-poses/NOTICE.md) 到 Remotion 工程的 `public/body-poses/`。自定义了公共资源目录时，在该目录下建 `body-poses/`。保留文件名、1086 × 1448 画幅和原有背景，避免眼口错位
3. 按[动作对照表](direction.md#出镜时选一张)检查每个 `pose`。例如 `02-think` 对应 `staticFile('body-poses/02-think.png')`。未填 `pose` 时要备好 `01-present.png`。组件只读取本地文件，`poses-review.png` 不参与渲染

```tsx
import type {ReactNode} from 'react';
import {AbsoluteFill, useCurrentFrame, useVideoConfig} from 'remotion';
import {Presenter, sampleContentFocus} from './Presenter';
import {StillPortrait} from './StillPortrait';
import track from './track.json';

export function Scene({demo, captions, offset = 0}: {
  demo: ReactNode;
  captions: ReactNode;
  offset?: number;
}) {
  const frame = useCurrentFrame() + offset;
  const {fps} = useVideoConfig();
  const focus = sampleContentFocus(track, frame, fps);
  return (
    <AbsoluteFill style={{overflow: 'hidden'}}>
      <AbsoluteFill style={focus ? {
        transform: `scale(${focus.scale})`,
        transformOrigin: `${focus.originX * 100}% ${focus.originY * 100}%`,
      } : {}}>
        {demo}
      </AbsoluteFill>
      <Presenter track={track} offset={offset}>
        {({poseId, params}) => <StillPortrait poseId={poseId} params={params}/>}
      </Presenter>
      {captions}
    </AbsoluteFill>
  );
}
```

- 传入 `demo` 的是讲解内容和需要随物体一起放大的标记。字幕、固定读数和人物在缩放容器外。若三维相机已经做了相同推近，直接把焦点交给相机，去掉示例中的二次缩放
- 根合成的 `offset` 默认 0。在 `Sequence` 里传该段的合成绝对起始帧，人物和特写共用。声音在主时间轴播放一次，人物离场不裁断旁白
- `Presenter` 固定人物框，默认宽 26%、高 63%、顶边 16%。人物出镜整段不移动、不叠化。裁成胸像时对立绘和表情应用同一固定取景。检查角尖、袖口、手指、字幕和目标位置有无遮挡
- 内置组件只接受五张已定点的原稿。新姿势有了独立定位才能使用。更换绘图组件时只接已校准的眼口通道，避免第二层嘴或全脸联动
