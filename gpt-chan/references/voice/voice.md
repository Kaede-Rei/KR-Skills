# 04 · default-voice

白龙娘的普通话默认用试听 04。声音偏中低，语气平稳，像和身边的人一起看实验。问句有起伏，读小数和单位时咬字清楚，不用气声耳语。

- **已有 GPT-Sound**　直接用下方的日常配音步骤。模型齐全时可以离线工作。
- **换电脑**　优先迁移 `default-voice/reference.wav` 和 `reference.txt`。只有这两份文件时，按第 1、2 节准备引擎、Base 和 Codec，跳过第 3 节。
- **没有原始参考音**　按第 1 至 4 节从头生成候选音。相同的提示词和种子在不同构建、设备上仍可能产生不同结果，先试听再定稿。要求与 04 原声一致时，以原始参考音为准。

## 日常配音

以 Windows 上的 PowerShell 7.4+ 为例，在 **Remotion-Workspace 根目录** 运行。首次安装也先执行这个代码块，后续命令沿用同一窗口中的变量。其他工作区把第一行换成实际的外部声线目录，并把 `$takes` 指向视频工程的录音目录。所有模型、程序、参考音和项目录音都留在 KR-Skills 以外。

```powershell
$sound = Join-Path (Get-Location).Path 'GPT-Sound'
$voice = Join-Path $sound 'default-voice'
$exe = Join-Path $sound 'engine/qwen-tts.exe'
$takes = Join-Path (Get-Location).Path 'voice-takes'
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true
$OutputEncoding = [Text.UTF8Encoding]::new($false)
New-Item -ItemType Directory -Path $takes -Force | Out-Null
```

已有本地 `scripts/speak.py` 和 `config.json` 时，用 Python 3 标准库即可。每次给一条完整台词，输出选未使用的文件名。没有这个本地脚本时直接用第 4 节的命令。

```powershell
python -B "$sound/scripts/speak.py" "用一点九六二除以重力加速度，就得到质量一阶矩。" "$takes/002.wav"
```

`default-voice.wav` 是做过响度匹配的试听版。合成新台词时始终加载原始参考音 `reference.wav` 和与之逐字对应的 `reference.txt`。已确认的 04 原音为 7.28 秒、24 kHz、单声道、24 位 PCM，文件 SHA-256 为 `ec310fcf68b8448d291a45c63a0e9cc31af45d145ecb0d44ed6ede017d5d2446`。散列不同先核对来源与试听，保留已有文件。

## 1. 首次准备推理引擎

若已有能运行的 `engine/qwen-tts.exe`，执行 `& $exe --help` 确认支持 `--instruct`、`--ref-wav` 和 `--ref-text`，跳到第 2 节。

本地方案使用 [Qwen3-TTS](https://github.com/QwenLM/Qwen3-TTS) 和 [qwentts.cpp 固定版本](https://github.com/ServeurpersoCom/qwentts.cpp/tree/f7e9ad57e01b2fb6a3f55785d683e09a19cc0153)。安装 Git、CMake、Visual Studio 2022 的桌面 C++ 工作负载与 Windows SDK。下面编译 x64 CPU 版，在该版本的命令行入口补上 Windows UTF-8 参数初始化，以便直接传中文提示词或路径。

```powershell
New-Item -ItemType Directory -Path "$sound/engine" -Force | Out-Null
Set-Location -LiteralPath $sound
$rev = 'f7e9ad57e01b2fb6a3f55785d683e09a19cc0153'
git clone --no-checkout https://github.com/ServeurpersoCom/qwentts.cpp.git qwentts
git -C qwentts checkout --detach $rev
git -C qwentts submodule update --init --recursive --depth 1
if ($LASTEXITCODE -ne 0 -or (git -C qwentts rev-parse HEAD) -ne $rev) { throw '检查源码和 ggml 子模块' }
$file = (Resolve-Path 'qwentts/tools/qwen-tts.cpp').Path
$src = [IO.File]::ReadAllText($file)
$entry = 'int main(int argc, char ** argv) {'
if (-not $src.Contains($entry)) { throw '请核对源码版本' }
[IO.File]::WriteAllText($file, $src.Replace($entry, $entry + "`n    utf8_init(&argc, &argv);"), [Text.UTF8Encoding]::new($false))
cmake -S qwentts -B build -G "Visual Studio 17 2022" -A x64 -DBUILD_SHARED_LIBS=OFF -DGGML_CUDA=OFF
if ($LASTEXITCODE -ne 0) { throw 'CMake 配置失败' }
cmake --build build --config Release --target qwen-tts --parallel 4
if ($LASTEXITCODE -ne 0) { throw '编译失败' }
Copy-Item -LiteralPath 'build/Release/qwen-tts.exe' -Destination 'engine/qwen-tts.exe'
Copy-Item -LiteralPath 'qwentts/LICENSE' -Destination 'engine/LICENSE'
Copy-Item -LiteralPath 'qwentts/ggml/LICENSE' -Destination 'engine/LICENSE.ggml'
```

## 2. 只取需要的 GGUF 文件

[锁定的量化版本](https://huggingface.co/Serveurperso/Qwen3-TTS-GGUF/tree/b7ee2e8c7459c3bea99da23e3d178125a7d1713c) 中，Base 负责说新台词，Codec 负责编解码。两者合计约 2.21 GiB。只有重建参考音才需要额外约 1.90 GiB 的 VoiceDesign。以下命令按需下载并校验，遇到同名但内容不同的文件就停下。

```powershell
$repo = 'https://huggingface.co/Serveurperso/Qwen3-TTS-GGUF/resolve/b7ee2e8c7459c3bea99da23e3d178125a7d1713c'
New-Item -ItemType Directory -Path "$sound/models" -Force | Out-Null
function Get-VoiceModel([string]$remote, [string]$local, [string]$sha) {
    $path = Join-Path $sound "models/$local"
    if (!(Test-Path -LiteralPath $path)) {
        curl.exe -fL --retry 3 -C - -o "$path.part" "$repo/$remote"
        if ((Get-FileHash -LiteralPath "$path.part" -Algorithm SHA256).Hash -ne $sha) {
            throw "下载校验失败 $remote"
        }
        Rename-Item -LiteralPath "$path.part" -NewName $local
    } elseif ((Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash -ne $sha) {
        throw "请核对本地文件 $path"
    }
}
Get-VoiceModel 'qwen-talker-1.7b-base-Q8_0.gguf' 'base.gguf' '4b9a33a236908dd9435a42f7a396e38038329d053b704342a6413c08544c4fda'
Get-VoiceModel 'qwen-tokenizer-12hz-Q8_0.gguf' 'codec.gguf' '1883beeed99348fc35e23dd225e9082f93f6f8c109330a33d935baa8acdbfd94'
```

## 3. 仅在缺少原音时设计声线

下面是 04 使用的英文描述、中文台词和采样设置。先在独立目录生成候选，整句听完，检查第二句的音色、停顿和尾音。参考音只含人声，保留原速，避免加混响、配乐或强降噪。

```powershell
Get-VoiceModel 'qwen-talker-1.7b-voicedesign-Q8_0.gguf' 'design.gguf' '575610ab1ddcca4dca6bd9a64bcd859d93bbad8764f9cab24e1dbc0c51f62276'
$candidate = Join-Path $takes 'candidate-04'
New-Item -ItemType Directory -Path $candidate | Out-Null
$prompt = 'A mature young woman with a low, warm, buttery and resonant voice. She talks in fluent Mandarin, calm, friendly, personal, conversational, moderately fast and expressive, not whispering.'
$text = '要算准位置，先做几何标定。要算准力矩，还得知道质量、质心和惯量。'
Set-Content -LiteralPath "$candidate/reference.txt" -Value $text -Encoding utf8NoBOM -NoNewline
$text | & $exe --model "$sound/models/design.gguf" --codec "$sound/models/codec.gguf" `
  --lang Chinese --seed 66 --max-new 162 --temp 0.79 --sub-temp 0.80 --top-p 0.94 `
  --format wav24 --instruct $prompt -o "$candidate/reference.wav"
if ($LASTEXITCODE -ne 0) { throw '参考音生成失败' }
```

试听通过且逐字稿与实际发音相符后才在空位置启用。已有同名声线时保留原件，先查清缺失的文件。

```powershell
if (Test-Path -LiteralPath $voice) { throw '已有 default-voice，停止写入' }
New-Item -ItemType Directory -Path $voice | Out-Null
Copy-Item -LiteralPath "$candidate/reference.wav", "$candidate/reference.txt" -Destination $voice
```

## 4. 用 Base 读新台词

下面的路径变量来自「日常配音」。Base 读取参考音和文本，目标台词从标准输入传入。不要向 Base 传 `--instruct`。此命令独立于本地 Python 脚本。

```powershell
$line = '针尖的位置算准了，重力补偿就一定准吗？'
$wav = Join-Path $takes '001.wav'
if (Test-Path -LiteralPath $wav) { throw '换一个新文件名' }
$line | & $exe --model "$sound/models/base.gguf" --codec "$sound/models/codec.gguf" `
  --ref-wav "$voice/reference.wav" --ref-text "$voice/reference.txt" `
  --lang Chinese --seed 66 --max-new 152 --temp 0.75 --sub-temp 0.80 --top-p 0.95 `
  --format wav16 -o $wav
if ($LASTEXITCODE -ne 0) { throw '合成失败，请检查模型与参考音' }
```

先试一条问句和一条带小数的陈述句。检查有没有复述参考台词、错读单位或吞掉句尾。新录音应为 24 kHz、单声道、16 位 PCM。`--max-new` 限制音频帧数，长句截尾时优先按语义拆开重录。整集保持同一参考音，避免将上一句输出当作下一句的参考。若要复现某个批次，保留句序、分批方式和随机种子。原工程每批 9 句，批次从种子 66 开始。

批量配音时，本地 `scripts/speak.py` 的 `generate` 会把多句送到 `--stream-by-line -o -`，每行返回一个带独立 WAV 头的音频块。逐句保存后核对条数。只有命令行程序时，逐句运行上面的命令，换用不同文件名即可。

复用验证通过后，日常配音只需引擎、Base、Codec、原始参考音和逐字稿。需要节省空间时再清理本次临时源码、编译目录、候选副本和专供这次设计使用的权重，保留引擎许可与本地辅助脚本。

## 5. 断句、口型与混音

1. 画面保留 `1.962 N·m`，口播写「一点九六二牛米」。先听原始分句，再听处理后的干声。优先重录读错、断错的句子。若只有调速后出现电流感，退回原速，按录音时长调整镜头。
2. 沿用《几何标定与参数辨识》的处理时，用 5 ms 窗找低能量区，结合字词时间戳定位停顿。保留吸气、声母和句尾，在低能量区调整停顿。该片使用二阶 60 Hz 高通、逐句响度匹配和峰值控制。原音清晰时不用强行加降噪。
3. 按实际起止时间重排字幕、动作和镜头，口型轨从合成第零帧开始，保留开头及句间静音。30 fps 下每帧对应 800 个 24 kHz 采样点，按绝对帧号放置。按 [Remotion 接入](../presentation/timeline.md) 将对齐后的 PCM16 干声交给 `track.py --voice`，或用 `--events` 传入带时间的口型。两者选一，复查闭唇、圆唇和说完后的收口。
4. 最后加入音乐和音效，旁白开始前压低配乐，空隙平滑恢复。导出后解码试听开头、数字密集段、转场和结尾，核对字幕与嘴型、音画时长和峰值。仅混音有杂音时分听音乐、音效和编码结果，先定位再处理。
