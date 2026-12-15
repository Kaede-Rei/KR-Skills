# 基准与复现

唯一基准是 SerialArm-Core 本地 `main` 在 2026 年 12 月 15 日的提交 `f869357e3608697331429ebb245a7bc4bd4d1326`，包含示教与回放的运行态调整；取样时本地领先远端跟踪分支 12 笔，以 Git 对象为准，不用同名发行包或浮动分支替代

## 从画面追到实现

先在[实窗图](screens.md)中找相同任务和状态，按[主窗口导入表](../assets/renderer/main-window.css)或[只读子窗导入表](../assets/renderer/gain-window.css)追到实际覆盖层；在渲染器检查主题类、容器宽度、状态属性与计算样式，不能只取第一个同名变量

`assets/renderer` 收录该提交在渲染器目录跟踪的全部 65 份文件，另有三份许可与两份本地样式导入表；从[主窗 HTML](../assets/renderer/index.html)和[子窗 HTML](../assets/renderer/gain-live.html)看实际加载顺序，按函数名在 [app.js](../assets/renderer/app.js) 查页面模板，不必通读整份文件

这里只查界面如何绘制和响应，不在技能目录启动应用；Electron 预加载桥、后端、Three.js 和 xterm 等依赖仍由上游工程提供，主窗导入表不含外部 xterm 样式

| 要核对的行为 | `apps/launcher` 下对应的源文件 |
| --- | --- |
| 窗口尺寸、依赖与最终级联 | `desktop/main.cjs`、`renderer/index.html`、`renderer/gain-live.html`，从 `styles.css` 查到 `workbench*.css` |
| 历史、搜索、多级导航与过渡 | `renderer/workbench-navigation.js`、`studio-workspaces.js`、`studio-layout.js`、`studio-motion.js`，路由提交点在 `app.js` |
| 参数行、保存与权限 | `renderer/workbench-parameters.js`、`app.js` 的 `profileSetupPage`、`openProfileReview`、`recordGravityOperatorPermission`，另查 `backend/profile_library.py` |
| 设备、接入、标定与状态回执 | `renderer/studio-stations.js`、`station-workbench.js`、`studio-commissioning-feedback.js`、`studio-task-details.js`、`backend/commissioning.py` |
| 视口、叠影与检查路径 | `renderer/model-view.js`、`workbench-model.js`、`workbench-reference.js`、`model-camera-*.mjs`、`model-tcp-gimbal.mjs`、`backend/workspace_scene.py` |
| 示教、回放与轨迹库 | `renderer/app.js` 的 `refreshReplayActions`、`bindReplaySource`，配合 `studio-runtime-workspaces.css`、`teach-preview-clock.js` 和 `workbench-tracks.js` |
| 观测与独立窗口 | `renderer/studio-observation.js`、`gain-live.js`、`gain-live.css`，控制周期的快照来源查 `app.js` 的 `gainLiveSnapshot` |

在技能根目录运行第一条即可离线核对清单、图片尺寸、文件摘要、图库、文档链接、中文段末和两个窗口的样式顺序；有包含该提交的本地仓库时，第二条还会核对完整文件树并逐字节比对原件；第三条演示如何查找回放页的模板和确认逻辑

```sh
python3 scripts/verify-reference.py
python3 scripts/verify-reference.py "$SERIALARM_REPO"
rg -n 'function (teachReplayPanelHtml|refreshReplayActions|refreshTeachConfirmation)\(' assets/renderer/app.js
```

## 实窗取样

本次样本为简体中文，缩放为 1；使用提交导出的正式 Electron 渲染器、离线数据和软件渲染，三维数据来自只读模型探针，连接、轨迹与反馈均为模拟状态

- 通用场景由 `scripts/render-studio-ui.cjs` 和 `scripts/studio-ui-fixture.cjs` 生成，浅色 1440 × 900，深色 1000 × 720；图集保留未选设备、已选设备、接入、编辑、模型和观测等不同页面
- 补拍时在方向与偏置中选单轴 J3，在搜索框输入「运动」，审阅 4 项草稿并取消勾选其中 1 项；另向离线页传入已启用的许可状态，或将关节运动窗口调至 1100 × 820 后停靠到底部；850 × 520 的增益子窗加载已断开的六轴示例快照
- 9 张回放图来自同一提交的离线实窗复核，使用自定义轨迹夹具，覆盖命名、未保存、已载入、超限、姿态组合、确认、运行、管理与深色；通用脚本的 `workbench-replay` 默认场景不包含这一组状态

复查通用场景时，在基准版本的 `apps/launcher` 目录中使用已准备好的 Electron、前端依赖、Python 环境和本地只读模型探针，输出写到临时目录

```sh
out=$(mktemp -d)
node_modules/.bin/electron scripts/render-studio-ui.cjs --out "$out/frames" \
  --software --with-model --top-only --render-only --allow-findings \
  --sizes 1440x900,1000x720 --themes light,dark --scenes parameters-mapping,model,workbench
```

逐项读 `report.json` 的 `findings`，`--allow-findings` 只是让其他画面继续生成；本次通用取样在模型工具和紧凑读数中检出 10 至 11 px 的小字，复刻时只在对应位置对照，不把它当作普通正文的字号

更新基准时先看两个提交间的渲染器差异，再换整组原件与受影响的实窗图，核对描述和引用后更新[清单](../assets/reference.json)；保留 SHA、原图尺寸、SHA-256 与[许可声明](../THIRD_PARTY_NOTICES.md)的对应关系
