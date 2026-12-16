# 从中文素材到 Remotion

## 时间轴

所有轨道用同一条合成时钟。先取得目标工程的实际 fps。工具只处理单一解说轨、整数 fps、UTF-8 SRT，编号可以有间隔。若手头只有文案，先交逐镜稿或用实际录音对齐后再生成 SRT。暂估的时间标明暂估。

从 Skill 根目录运行。使用 Python 3.10+ 标准库。输出使用新文件名，保留已有轨道。

```sh
python -B scripts/track.py narration.srt beats.json track.json --fps 30
python -B scripts/track.py narration.srt beats.json with-voice.json --fps 30 --voice narration.wav
python -B scripts/track.py narration.srt beats.json aligned.json --fps 30 --events lips.json
```

选择其中一种。输入 `beats.json` 例子如下。

```json
[
  {"first":6,"last":7,"side":"left","mood":"curious","lookCue":7},
  {"first":162,"last":165,"side":"left","lookCue":163,"nodCue":165}
]
```

- `first` 和 `last` 是起止字幕编号，含最后一条。省掉 `last` 只取一条。出镜从首条起点到末条终点，中间无字幕时仍在场。未选段落角色退场。按时间排列，不能叠加。连续动作尽量合成一段，避免重复淡入。
- `side` 取观众看到的 `left` 或 `right`。`mood` 取 `neutral`、`curious`、`warm`。可选 `lookCue` 触发从镜头转看另一侧的演示，眼神先走，头随后跟上。`nodCue` 触发一次点头。
- 所有时间独立换算至最近帧，区间为 `[start, end)`。`lastCueEnd` 是最后一条字幕的结束帧，不决定片长。源工程有片尾时沿用原片长。超过轨道时长的非对白片段没有角色。

## 嘴型

Atlas 常规版先按[已确认的口型与透视](mouth.md)检查面部定位。`Presenter` 输出开合量与圆唇量，头部转动、脸部变形与镜头缩放由渲染器提供。使用自绘嘴部时关闭模型原有嘴部图层，保留下颌驱动。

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

把 `assets/Presenter.tsx` 和生成的 JSON 放进目标工程的源码目录。组件挂在三维画面之后、字幕和重点标注之前。下面的 `Rig` 表示本集实际采用的渲染器适配组件，由项目提供。

```tsx
import {Presenter} from './Presenter';
import track from './track.json';

<Presenter track={track}>
  {({params, localFrame}) => <Rig parameters={params} frame={localFrame} />}
</Presenter>
```

- 包装层只提供位置与姿态。根时间轴不传 `offset`，嵌在 Sequence 内则传该段的合成绝对起始帧。轨道跟随外部数据编辑，修改调度后重新编译。声音只在主时间轴播放一次，角色离场不裁断旁白。
- 渲染器按自身默认参数初始化，仅覆盖实际存在的同名通道。检查模型的视线方向和角度单位。`ParamMouthFunnel` 不可用时保留开合，缺少 `ParamMouthOpenY` 时明确说明无法驱动。不要将参数子集直接当成完整渲染器配置。
- 若已有包含口型的透明序列，按约定的局部帧或绝对帧取图，避免再叠第二张嘴。使用无嘴动画时，嘴角跟踪位置和口型动作共用相同源帧。没有角色模型时，可用带边框的透明占位框预览位置，明确标成调度样片。
- 动力学有历史状态的模型应先按固定步长预采样或从相同初值恢复。不要让摄像头、麦克风、当前时间、随机数或上一张浏览器画面决定导出结果。用相同帧正序和跳转复查。
- 默认角色框为画幅宽 26%、高 63%，顶边 16%。在不同横竖比例、实际安全区和动作极值下重新排版。检查角尖、尾部、字幕、公式、关节轴及轨迹是否冲突。若两侧都挤，优先保留技术演示。
