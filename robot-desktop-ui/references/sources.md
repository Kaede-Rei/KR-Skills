# 基准与复现

当前取样来自 SerialArm-Core `main` 提交 `6b36ad7462cffc10ee899f110559ca683c4a486c`，核对时本地及远端 `main` 在同一提交。以该提交检索实现或重跑取样，目标版本更新时先核对功能和视觉差异。[固定提交](https://github.com/Kaede-Rei/SerialArm-Core/tree/6b36ad7462cffc10ee899f110559ca683c4a486c)

## 对照顺序

1. 打开同类任务的[实际截图](screens.md)，确认外壳、页头、工作区、主要动作与当前对象
2. 用已提交的模板和事件确认业务状态，再查同一 DOM 的样式层级、最终颜色和断点。例如使用 `git show <提交>:apps/launcher/renderer/<文件>` 隔离本地工作树变更
3. 对照实际项目交互、输入语义、spring 与状态源，按任务选择验证入口

| 想验证的行为 | 提交内的来源 |
| --- | --- |
| 主窗口加载和样式顺序 | [renderer/index.html](https://github.com/Kaede-Rei/SerialArm-Core/blob/6b36ad7462cffc10ee899f110559ca683c4a486c/apps/launcher/renderer/index.html) |
| 路由、首次正确绘制、返回、参数审阅 | `apps/launcher/renderer/app.js`、`studio-workspaces.js`、`studio-parameters.css` |
| 字体、分段样式、spring 和停靠 | `apps/launcher/renderer/styles.css`、`studio.css`、`studio-motion.js`、`studio-layout.js` |
| Profile、组合与模型实例 | `apps/launcher/renderer/studio-stations.js`、`station-workbench.js`、`model-view.js` |
| 接入、临时连接覆盖、强制完成和重力许可 | `apps/launcher/renderer/studio-commissioning-feedback.js`、`apps/launcher/backend/commissioning.py`、`profile_library.py` |
| 场景、同名 SRDF 和检查数据 | `apps/launcher/backend/workspace_scene.py`、`apps/launcher/scripts/verify_workspace_scene.py` |

## 核对随包参考

从技能根目录运行。默认入口验当前取样和对应来源，历史参数核对 v0.6.3 样式、字体、截图和加载顺序

```bash
python3 scripts/verify-reference.py /path/to/SerialArm-Core
python3 scripts/verify-reference.py /path/to/SerialArm-Core --historical
```

当前样式、字体和脚本可在固定提交中查阅。历史 v0.6.3 的静态快照收录在 `assets/studio-v0.6.3`，对应发布提交 `0658e38697faf4bc868e7379dd191a49ea4006a6`。[历史源码](https://github.com/Kaede-Rei/SerialArm-Core/tree/v0.6.3) [来源与许可](../THIRD_PARTY_NOTICES.md)

## 选择相关的验证入口

在固定提交的源码目录使用工程已安装的依赖。Electron 测试从 `apps/launcher` 按脚本头部的窗口和运行参数执行。需要三维的离线测试依赖本地 Core 安装与模型探针，实际截图来源由[资产说明](../assets/studio-main/README.md)记录

| 变更 | 验证入口 |
| --- | --- |
| spring、导航、首次目标视图与布局停靠 | `apps/launcher/scripts/verify-workspace-navigation.cjs`、`verify-layout-controls.cjs` |
| 选择性保存、进制、宽窄和布局 | `apps/launcher/scripts/verify-parameter-center.cjs`、`verify-profile-layout.cjs` |
| 模型预加载、缓存与生命周期 | `apps/launcher/scripts/verify-model-lifecycle.cjs` |
| 接入、强制完成、重力运行许可 | `apps/launcher/scripts/render-studio-ui.cjs --commissioning-only`，或 `--completion-only` 验证正常完成流程 |
| CSP 工具和响应角色 | `apps/launcher/scripts/render-studio-ui.cjs` 的默认功能检查，可取 `--scenes calibration-observation,calibration-response` 的实际画面 |
| 干涉、模型实例与设备隔离 | `python3 apps/launcher/scripts/verify_workspace_scene.py` |
| 会话、运行许可和只读检查 | `python3 apps/launcher/scripts/verify_native_session.py` |

截图按场景选择 `--sizes` 和 `--themes`。用支持该选项的测试加 `--collision-geometry` 检查实际碰撞 STL。用 `--rescue-model` 检查无 3D 时的界面。分别记录渲染方式与实际通过的范围，真机验收使用已授权的设备和运行证据

## 方法来源

oil-ui 0.34.9 的任务分流、设计规范冲突检查、视觉评审与轻量走查已融入此技能。Emil 的方法用于判断动作反馈、空间连续性和快速反向，颜色、字体、动效参数与控件取样以实际 Studio 为准。[oil-ui 轻路径](https://github.com/oil-oil/oil-ui/blob/v0.34.9/references/light-path.md) [Emil 动效参考](https://github.com/emilkowalski/skills/blob/cdc447ac47ade70daa931b5134a56f9ba0b26e95/skills/animate/SKILL.md)
