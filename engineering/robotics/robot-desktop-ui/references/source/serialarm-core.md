# 跟踪 main 与复现

每次任务都重新读取 [SerialArm-Core 的 main 分支](https://github.com/Kaede-Rei/SerialArm-Core/tree/main)，本地 `main` 尚未推送的提交也算在内；[资产清单](../../assets/serialarm-studio/reference.json)中的 `ref` 记录取样分支，实时查询始终绑定上游 `refs/heads/main`，`snapshot_commit` 只记录随包样本来自哪次提交

## 版本选择

在技能根目录运行以下命令，脚本从同一个 Git 提交导出 `apps/launcher`；导出目录必须是新路径，不会覆盖原有文件、切换检出分支或改动技能包

```sh
work=$(mktemp -d)
python3 scripts/verify-reference.py --export "$work/launcher"
```

脚本依次查找命令行传入的仓库目录、环境变量 `SERIALARM_REPO` 和 `~/AgroTech/repos/SerialArm-Core/SerialArm-Core`；换机器时可把本地仓库根目录作为第一个参数，放在 `--export` 前面

| 读到的版本 | 本次采用的提交 |
| --- | --- |
| 本地与远端都有 `main` | 实时查询 `origin` 的 `refs/heads/main`，按祖先关系选较新的提交；本地提交后不必等推送，远端领先时也不用先拉取到工作区 |
| 没有本地仓库或没有本地 `main` | 前者临时读取 Kaede-Rei/SerialArm-Core，后者读取本地仓库的 `origin`；只取 `main`，不借用别的分支或标签 |
| 无远端或暂时无法联网 | 可用本地 `main` 时明确标为仅核对本地；要求不联网时加 `--local`，没有本地 `main` 就停止 |
| 分支分叉或历史不完整，无法比较 | 报出两端 SHA，先核对分叉原因，确实需要选择时向用户确认；不按提交时间猜测，不擅自合并或重置 |
| 无法取得任何 `main` | 说明缺少的仓库路径、分支或访问条件；可说明随包样本的历史行为，不声称已核对最新版 |

认准输出中的 `SerialArm-Core main` 和完整 SHA，别把 `Bundled sample` 当成当前版本；导出读取已提交的 Git 对象，不受当前 `HEAD`、暂存区、未跟踪文件或过期 `origin/main` 缓存影响

提交不同时先看 `Differences from snapshot manifest`，再从本次导出目录检查涉及的页面、依赖和状态；即使渲染器文件相同，也按需要检查窗口、后端与测试数据的变化；结束前再运行 `python3 scripts/verify-reference.py`，若 SHA 改变，另取新目录核对受影响的部分

## 从画面追到实现

从本次导出的 HTML 查样式和脚本的加载顺序，按任务检索函数和选择器；下例查两个窗口及回放逻辑，若文件改名就从入口重新定位，不退回旧文件

```sh
rg -n 'stylesheet|<script' "$work/launcher/renderer/"{index,gain-live}.html
rg -n 'function (teachReplayPanelHtml|refreshReplayActions|refreshTeachConfirmation)\(' "$work/launcher/renderer"
```

在实际渲染器检查主题类、容器宽度、状态属性和计算样式，不能只取第一个同名变量；临时目录用来查源码，不是可直接启动的完整工程

| 要核对的行为 | `apps/launcher` 下对应的源文件 |
| --- | --- |
| 窗口尺寸、依赖与最终级联 | `desktop/main.cjs`、`renderer/index.html`、`renderer/gain-live.html`，从 `styles.css` 查到 `workbench*.css` |
| 历史、搜索、多级导航与过渡 | `renderer/workbench-navigation.js`、`studio-workspaces.js`、`studio-layout.js`、`studio-motion.js`，路由提交点在 `app.js` |
| 参数行、保存与权限 | `renderer/workbench-parameters.js`、`app.js` 的 `profileSetupPage`、`openProfileReview`、`recordGravityOperatorPermission`，另查 `backend/profile_library.py` |
| 设备、接入、标定与状态回执 | `renderer/studio-stations.js`、`station-workbench.js`、`studio-commissioning-feedback.js`、`studio-task-details.js`、`backend/commissioning.py` |
| 视口、叠影与检查路径 | `renderer/model-view.js`、`workbench-model.js`、`workbench-reference.js`、`model-camera-*.mjs`、`model-tcp-gimbal.mjs`、`backend/workspace_scene.py` |
| 示教、回放与轨迹库 | `renderer/app.js` 的 `refreshReplayActions`、`bindReplaySource`，配合 `studio-runtime-workspaces.css`、`teach-preview-clock.js` 和 `workbench-tracks.js` |
| 观测与独立窗口 | `renderer/studio-observation.js`、`gain-live.js`、`gain-live.css`，控制周期的快照来源查 `app.js` 的 `gainLiveSnapshot` |

## 随包样本

实时导出只依赖上游源码，导出后可选地对照清单中的哈希值，历史文件损坏时继续使用本次导出，修复样本前不要引用其内容，清单缺失或不可读时跳过差异比较，单独执行离线检查定位原因

运行 `python3 scripts/verify-assets.py` 或兼容命令 `python3 scripts/verify-reference.py --snapshot-only` 可离线核对清单、图片尺寸、文件摘要、图库、文档链接、中文段末和两套样式导入表；这条命令不查询 `main`，只用于维护样本

随包的[主窗导入表](../../assets/serialarm-studio/renderer/main-window.css)与[子窗导入表](../../assets/serialarm-studio/renderer/gain-window.css)按取样时的 HTML 生成，不含外部 xterm 样式；章节内链接到 `assets/serialarm-studio/renderer` 的文件和[实窗图](screens.md)属于同一批样本，只有提交一致时才能直接用它们说明本次实现

## 实窗取样

随包样本为简体中文，缩放为 1；使用取样提交的正式 Electron 渲染器、离线数据和软件渲染，三维数据来自只读模型探针，连接、轨迹与反馈均为模拟状态

- 通用场景由 `scripts/render-studio-ui.cjs` 和 `scripts/studio-ui-fixture.cjs` 生成，浅色 1440 × 900，深色 1000 × 720；图集保留未选设备、已选设备、接入、编辑、模型和观测等不同页面
- 补拍时在方向与偏置中选单轴 J3，在搜索框输入「运动」，审阅 4 项草稿并取消勾选其中 1 项；另向离线页传入已启用的许可状态，或将关节运动窗口调至 1100 × 820 后停靠到底部；850 × 520 的增益子窗加载已断开的六轴示例快照
- 9 张回放图来自同一提交的离线实窗复核，使用自定义轨迹夹具，覆盖命名、未保存、已载入、超限、姿态组合、确认、运行、管理与深色；通用脚本的 `workbench-replay` 默认场景不包含这一组状态

需要最新画面时，在与本次 `main` SHA 一致、相关文件没有未提交改动的完整工程中复现；先确认脚本与选项仍然适用，再从 `apps/launcher` 使用已准备好的 Electron、前端依赖、Python 环境和本地只读模型探针，输出写到临时目录

```sh
out=$(mktemp -d)
node_modules/.bin/electron scripts/render-studio-ui.cjs --out "$out/frames" \
  --software --with-model --top-only --render-only --allow-findings \
  --sizes 1440x900,1000x720 --themes light,dark --scenes parameters-mapping,model,workbench
```

逐项读 `report.json` 的 `findings`，`--allow-findings` 只是让其他画面继续生成；随包样本的模型工具和紧凑读数里有 10 至 11 px 的小字，核对新版本时只看对应位置，不把它当作普通正文的字号

跟踪 `main` 不需要重写随包文件；只有维护样本时才从同一提交重新收录源码和实窗图，核对文字与链接后更新[清单](../../assets/serialarm-studio/reference.json)里的 `snapshot_commit`、原图尺寸、SHA-256 和[许可声明](../../THIRD_PARTY_NOTICES.md)，不要只改提交号
