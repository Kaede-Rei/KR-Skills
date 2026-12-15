# 来源与许可

## SerialArm Studio 渲染资源

`assets/renderer` 取自 Kaede-Rei 的 SerialArm-Core 提交 `f869357e3608697331429ebb245a7bc4bd4d1326`，保留[项目许可](assets/renderer/LICENSE)、[Kudu 声明](assets/renderer/licenses/kudu.txt)、[Lucide 与 Feather 声明](assets/renderer/licenses/lucide.txt)及[工作台图标声明](assets/renderer/fonts/workbench-notices.txt)的原文

`main-window.css` 和 `gain-window.css` 是按两个窗口各自的 HTML 入口整理的本地导入表，未打包终端依赖的 xterm 样式；项目图标、模型图片和名称只用于核对原界面

## SerialArm-Core main 画面对照

当前画面来自提交 `6b36ad7462cffc10ee899f110559ca683c4a486c` 的 Studio renderer，使用离线测试数据与模型。当前实现源码和取样方式见 [基准与复现](references/sources.md) 与 [资产说明](assets/studio-main/README.md)，源项目的 [GNU GPL v3 许可](assets/studio-v0.6.3/LICENSE) 和现有字体与图标声明同样适用于对应资源

## SerialArm-Core v0.6.3

Kaede-Rei 的 [v0.6.3 发布](https://github.com/Kaede-Rei/SerialArm-Core/tree/v0.6.3) 对应提交 `0658e38697faf4bc868e7379dd191a49ea4006a6`

`assets/studio-v0.6.3` 收录该提交的主窗口样式、增益子窗样式与动效源码，保持上游原文，`main-window.css` 是本包按主窗口入口顺序生成的导入表，省略仅供终端使用的外部 xterm 样式 [GNU GPL v3 原文](assets/studio-v0.6.3/LICENSE)

图库中的六张 `launcher-*.png` 为该提交的原始产品图片，两张 `parameters-mapping-*.png` 由同一发布的 renderer 使用上游离线夹具生成 [复现说明](references/sources.md)

Studio 随附的主题与图标声明见 [Kudu](assets/studio-v0.6.3/licenses/kudu.txt) 和 [Lucide / Feather](assets/studio-v0.6.3/licenses/lucide.txt)

## Maple Mono

Copyright 2022 The Maple Mono Project Authors

包内三份 WOFF2 是该发布完整的 Regular Italic、Medium Italic 和 SemiBold Italic，字形及内部名称保持原样 [原字体与转换说明](https://github.com/Kaede-Rei/SerialArm-Core/tree/0658e38697faf4bc868e7379dd191a49ea4006a6/apps/launcher/renderer/fonts) · [SIL Open Font License 1.1](assets/studio-v0.6.3/fonts/OFL.txt)

## oil-oil / oil-ui 与 Emil Kowalski / skills

设计任务分流、截图评审和流程走查借鉴 [oil-ui v0.34.9](https://github.com/oil-oil/oil-ui/tree/v0.34.9)，动效设计判断借鉴 [Emil Kowalski / skills](https://github.com/emilkowalski/skills/tree/cdc447ac47ade70daa931b5134a56f9ba0b26e95)，下方保留这两项方法来源的 MIT 声明

```text
MIT License

Copyright (c) 2026 oil-oil

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

```text
MIT License

Copyright (c) 2026 Emil Kowalski

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```
