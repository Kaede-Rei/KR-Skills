# 标本来源

标本是为本 Skill 编写的离线示例，表单、样本数组和静态动作说明仅在当前页面内使用，演示页、配套样式与脚本按 GPL-3.0-only 分发，完整条款见 [LICENSE](LICENSE)

- `studio-motion.js` 原样来自 SerialArm-Core 提交 `0658e38697faf4bc868e7379dd191a49ea4006a6`

  页面直接调用其中的正文切换，并使用同一文件的按压、选中指示器、折叠和减少动态实现 [Studio 原文件](https://github.com/Kaede-Rei/SerialArm-Core/blob/0658e38697faf4bc868e7379dd191a49ea4006a6/apps/launcher/renderer/studio-motion.js)
- `specimen.css` 对接同版本 Studio 的正文位移与透明度、指示器和折叠高度规则；颜色、圆角、排版角色来自随本 Skill 提供的[主题变量](../theme/studio.css) [Studio 样式](https://github.com/Kaede-Rei/SerialArm-Core/blob/0658e38697faf4bc868e7379dd191a49ea4006a6/apps/launcher/renderer/studio.css)
- `fonts/` 收录 Studio 自带 Maple Mono CN v7.9 三个真斜体字重的演示字符子集

  子集由 fontTools 生成，字形来自原作，另用内部字体族名 Studio Specimen Subset；采用 SIL Open Font License 1.1 [字体原始文件](https://github.com/Kaede-Rei/SerialArm-Core/tree/0658e38697faf4bc868e7379dd191a49ea4006a6/apps/launcher/renderer/fonts) · [字体许可](fonts/OFL.txt)

这两张图来自本页在 Edge 146 的实际渲染，可在不能打开 HTML 的宿主查看 [浅色目标草稿，960 × 610](preview-light.png) · [深色采样记录，390 × 650](preview-dark-narrow.png)
