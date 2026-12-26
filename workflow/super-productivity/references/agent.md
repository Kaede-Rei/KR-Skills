# 桌面端补记与项目操作

命令均为 [scripts/sp.py](../scripts/sp.py) 后的参数。Windows 从 Skill 根目录执行 `python -B scripts/sp.py`，Linux 使用 `python3 -B scripts/sp.py`。日期仅为示例。使用参数数组传递从 SP 读取的标题和 ID

## 每台需要写入的电脑首次接入

1. 打开 SP 桌面版 20.4.0，启用本机 REST API，运行 `status`。等 SP 完成同步，升级插件前先停表，必要时使用「日历与回顾 → 同步与设置 → 备份记录」
2. 先执行 `bridge init`，在当前用户主目录下创建仅供本机使用的 `SP-Agent` 目录和标记文件。固定路径不可改成共享目录或放到同步盘。Linux 权限为 0700
3. 在「设置 → 插件 → 社区 → 从文件安装」选择 [日历与回顾 1.4.1 桌面专用版](../plugin/dist/SP-History-Calendar-1.4.1.zip)，同 ID 覆盖旧版并启用。文件通过官方 Node.js 接口读取，SP 会要求本机授权。这项权限本身允许执行任意本机程序，安装前须核对来源与代码，由用户本人决定是否同意。源码见 [plugin/src](../plugin/src)，可用 [build.py](../plugin/build.py) 重建
4. 「日历与回顾 → 同步与设置 → 本机 Agent」出现 READY 表示已通过目录读写检查。运行 `bridge status` 验证完整往返。SETUP 先执行 `bridge init`，然后点「重新连接」。NODE 检查插件授权。Linux 的沙盒版如有独立主目录，需确保桌面客户端和 Skill 解析到同一个本机目录
5. 手机 1.3.2 继续正常同步，无须安装桌面版。两版使用相同的 SP 数据键。此版本不能用于更新手机或网页版。停用本机桥接可点「断开」，要撤销 Node 授权则在 SP 中停用插件

[本机文件接口](../plugin/src/desktop.cjs) 仅使用固定目录和请求格式，不执行传入的命令，不监听额外端口。能写入专用目录的本机程序有权请求下述操作，包括删除。请求带一次性编号并会过期。超时后按 ID 或标题核对实际结果，禁止直接重试写入

## 手动补记

```text
history list --query "联调" --after 2026-05-01T00:00+08:00 --before 2026-06-01T00:00+08:00
history create --title "台架联调" --start 2026-05-08T14:00+08:00 --end 2026-05-08T15:30+08:00
history get --id=ENTRY_ID
history update --id=ENTRY_ID --expect-title "台架联调" --revision REV --title "机械臂联调" --end 2026-05-08T15:45+08:00
history delete --id=ENTRY_ID --expect-title "机械臂联调"
history delete --id=ENTRY_ID --expect-title "机械臂联调" --revision NEW_REV --confirm
```

- 先按标题和时段查重。查询返回与区间重叠的手动补记，开始包含、结束不包含，按开始时间倒序。可传 `--limit` 和 `--offset` 翻页
- 写入使用带时区的 ISO 8601 时间，回读的起止值为毫秒时间戳。支持跨午夜，单段最长 31 天，须已结束。只改手动补记，不影响任务、自动计时段或原生工时
- 修改用最近回读的 `revision`。删除默认预览，核对标题和时间后，用预览返回的最新 `entry.revision` 确认。版本变化时重新核对目标。插件使用原有同步删除标记，防止旧版记录重新出现

## 项目结构

```text
projects
project create --title "机械臂软件"
project get --id=PROJECT_ID
project rename --id=PROJECT_ID --expect-title "机械臂软件" --title "机械臂控制"
project move-task --id=TASK_ID --expect-title "联调" --from-project-id=SOURCE_ID --project-id=TARGET_ID
project delete --id=PROJECT_ID --expect-title "机械臂控制"
project delete --id=PROJECT_ID --expect-title "机械臂控制" --confirm
```

- 先用 `projects` 匹配项目，再按 ID 核对。项目详情列出任务、积压任务、笔记、重复配置及归档任务的 ID，按需再查 `list --project-id=PROJECT_ID --source all --include-done`。不操作菜单文件夹或伪造嵌套项目
- 用 `project move-task` 移动顶层任务，子任务随父任务移动。移动重复任务会影响整组实例，只有用户明确授权整个系列时才加 `--with-series`。移动后脚本核对活动父子任务的项目 ID
- 收件箱与已归档项目禁止改名或删除。删除项目不可撤销，默认只预览。优先把需保留的任务移出。非空项目仅在用户明确要求连内容一起删除时，核对最新预览范围并在 `--confirm` 外传入 `--with-contents REV`，其中 REV 为 `project.revision`。关联项变化则停止，不能将授权自动扩展到新内容
- 本机成功须检查 `ok` 与 `verified`。跨端是否可见需要分别核对 SP 同步与手机日历刷新状态
