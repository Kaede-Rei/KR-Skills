# Studio 主分支界面取样

源代码固定到 SerialArm-Core `main` 提交 `6b36ad7462cffc10ee899f110559ca683c4a486c`。同一提交的 [主窗口 HTML 与样式加载顺序](https://github.com/Kaede-Rei/SerialArm-Core/blob/6b36ad7462cffc10ee899f110559ca683c4a486c/apps/launcher/renderer/index.html)、[renderer 源码](https://github.com/Kaede-Rei/SerialArm-Core/tree/6b36ad7462cffc10ee899f110559ca683c4a486c/apps/launcher/renderer) 和 [变更记录](https://github.com/Kaede-Rei/SerialArm-Core/commit/6b36ad7462cffc10ee899f110559ca683c4a486c) 可核对实际构件与行为。旧版资产见 [v0.6.3 归档](../studio-v0.6.3/)

样本由 Git 提交导出的代码加载实际 Electron renderer，语言为简体中文，显示缩放为 1，使用上游隔离测试数据与临时 Profile。模型查看以 DM-Arm URDF 的真实碰撞 STL 作为 Visual 图层，由 SwiftShader 绘制。许可示例只写入临时接入记录，Core 实测验证字段仍为 false

| 截图 | 视口和主题 | 可以核对的内容 |
| --- | --- | --- |
| [parameters-mapping-wide.png](parameters-mapping-wide.png) | 1400×900 浅色 | 参数中心、两级导航、达妙 ID 进制入口、宽窗表格 |
| [parameters-mapping-narrow.png](parameters-mapping-narrow.png) | 1000×720 深色 | 窄窗导航收叠、表单内边距、控件与底色 |
| [commissioning.png](commissioning.png) | 1400×900 浅色 | 接入任务步骤、配置条件、MIT 默认增益入口 |
| [model-view.png](model-view.png) | 1400×900 浅色 | 模型画布、对象树和检查器、图层工具栏 |
| [parameter-review.png](parameter-review.png) | 1340×820 浅色 | 两项草稿、全选半选、复选框局部悬停、保存动作 |
| [position-limits.png](position-limits.png) | 1400×900 浅色 | 限位预留量说明放在表格上方，运动与故障边界分组 |
| [csp-response.png](csp-response.png) | 1400×900 浅色 | CSP 响应验收入口与条件、离线 MDK 参数 |
| [gravity-permission.png](gravity-permission.png) | 1400×900 浅色 | 操作员确认来源、ON／OFF 开关、重新连接生效 |

## 重新截取

在已安装 Electron 和原生模型探针的对应提交中，从 `apps/launcher` 运行上游截图脚本 [渲染夹具](https://github.com/Kaede-Rei/SerialArm-Core/blob/6b36ad7462cffc10ee899f110559ca683c4a486c/apps/launcher/scripts/render-studio-ui.cjs)

```bash
out=$(mktemp -d)
node_modules/.bin/electron scripts/render-studio-ui.cjs --render-only --software \
  --with-model --collision-geometry --sizes 1400x900 --languages zh-CN \
  --scenes parameters-mapping,lifecycle-mapping,model,parameters-safety,calibration-response \
  --themes light --top-only --out "$out/wide"
node_modules/.bin/electron scripts/render-studio-ui.cjs --render-only --software \
  --with-model --collision-geometry --sizes 1000x720 --languages zh-CN \
  --scenes parameters-mapping --themes dark --top-only --out "$out/narrow"
```

审阅图在同一夹具中修改两条最大加速度草稿，打开审阅并取消选中第一项。许可图在临时 Profile 中强制完成重力补偿验证，从步骤入口打开模型参数，再定位到重力模型运行许可
