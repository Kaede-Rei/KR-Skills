# 白龙娘的中文配音与净音

先听一段现有成片。用户要延续音色时，保留同一份获准的人声参考、逐字稿和合成配置。画面已确认时锁住视频和对白时间，只换声音。新片先定干声，再排口型和字幕。保留原始分句、净音版和混音版，复听时匹配响度。

## 本地试音

本次使用 [sherpa-onnx ZipVoice](https://k2-fsa.github.io/sherpa/onnx/tts/zipvoice.html) 的 `sherpa-onnx-zipvoice-distill-int8-zh-en-emilia` 与 `vocos_24khz.onnx`。验证环境为 Python 3.12，sherpa-onnx 2.0.4、numpy 2.2.6、scipy 1.15.3、soundfile 0.14.0。单做净音时不用装语音引擎。

把模型、获准的参考音频和工作录音放在制作目录。模型目录内有 `encoder.int8.onnx`、`decoder.int8.onnx`、`tokens.txt`、`lexicon.txt` 和 `espeak-ng-data`。参考用 24 kHz 单声道，选几秒有完整语气的清晰对白。若伴有配乐，先分离人声再听齿音、尾音和伴奏残留。参考稿逐字匹配。音色不能仅靠一组参数复现。

从技能目录运行，文本用 UTF-8。`spoken.txt` 一行一条，写出数字、单位与多音字的实际读法，字幕另保留技术符号。
```sh
python -B scripts/voice.py synth --model MODEL_DIR --vocoder vocos_24khz.onnx --ref ref.wav --transcript ref.txt --lines spoken.txt --out takes --steps 8 --speed 0.91 --threads 4
```

先试问句和陈述句各一句。逐条核对漏字、重字、数字、小数点和结尾。遇到错误先调整断句或读法重合成，保存选中的 WAV。试镜参考[角色对白约 02:04](https://www.bilibili.com/video/BV1Hwxm6qExs/?t=124)，音轨为本地合成。公开使用前另核对声音来源和授权。仓库不包含声音样本、权重和录音。

## 判断哪里需要修

1. 分别试听调速前、调速后和解码后的成片。停顿也有噪声时查底噪与固定频率。只在发音时出现，先听调速带来的金属感和声母的毛刺。试镜的停顿为静音，未对整条音轨做工频陷波或硬门限。
2. 保留清晰的原声。剪掉多余首尾空白，留足声母、句末轻音和气口。按波形相关性对齐局部周期交叠，轻微延长时用 `0.8 ≤ rate ≤ 1`。需要大改语速时重新配音。每段只在边缘淡入淡出。
3. [处理函数](../scripts/voice_fx.py)用 81 Hz 高通、分带动态去齿音、柔和高频衰减和短时峰值控制。先试默认值。听不清「直」「查」「基」时减轻衰减。单个齿音仍突出，再按实测时间指定局部处理。音乐和机械声在这之后单独混入。

## 剪辑计划

```sh
python -B scripts/voice.py master --sources takes --plan edit.json --out clean.wav --lips speech.wav
```

例如截取首条录音从 0.10 秒到 1.70 秒，放在片中第 0.15 秒开始，按原速度的 95% 播放。

```json
{"seconds":2.1,"clips":[{"file":"001.wav","in":0.1,"out":1.7,"at":0.15,"rate":0.95}],"fx":{"amount":1.02,"gain_db":0.78}}
```

- `seconds` 是包含停顿的总时长。`in/out` 是原始录音的起止秒，省略时使用全段。`at` 是成片中的起点。各段依次排列，禁止重叠。可选 `norm` 为调速后匹配原片片段的采样向量 L2 范数，仅用于复现同一条录音。
- `amount` 调整频段处理强度。`spots` 每行依次为开始、达到全量、开始释放、结束的秒数和中心频率 Hz、带宽参数 Hz、衰减 dB。`rides` 用同四个时间点和有符号增益 dB 修整句尾。所有时间相对当前剪辑计划的零点。
- [原试镜的四段剪辑与十个局部处理区间](voice-trial.json)仅用于复核 6.6 秒原片。它引用本地三份已选录音，不能套在新对白上。长片按句或按场景分段处理，避免一次展开整片的频谱。
- 输出为 48 kHz、24 位单声道 WAV 和可选的 24 kHz、16 位单声道口型轨。用后者驱动[表演轨道](timeline.md)，有对齐事件时按音素修正闭唇与圆唇。切勿从混合音轨取口型。

## 交付前听一遍

保留原片时用 `-map 0:v:0 -map 1:a:0 -c:v copy` 映射新音轨，核对音画时长和视频流散列。在开头、转场、最后一句测发声与嘴部动作，解码成片试听整段。原试镜净音版为 −16.51 LUFS、−2.46 dBTP，两次测量均按单声道计算。新片包含配乐时单独检查完整混音的响度和真峰值，不沿用干声读数。
