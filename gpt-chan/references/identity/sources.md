# 白龙娘版本与出处

社区目录取样于 2026-12-17，解说立绘的使用范围于 2026-12-23 复核。若作品或用途变动，回到作者声明逐项确认

2026-12-25 补核[梗鲸角色百科](https://aigengtu.com/characters)。[角色三视图与版本核对](../comic/character-views.md)记录各角色入口、图源标注与离线辨认方法。站内 GPT 和 Claude 的主三视图均标为 AI 生成二创参考，和下文列出的画师原帖分开使用。[配音彩漫画风手册](../comic/art-direction.md)里的图是本集美术参考及镜头原画，和解说动作组分别登记。

## 随附的解说动作组

[五张全身立绘和预览图](../../assets/body-poses/NOTICE.md)以 ZipZipPipe 的 GPT 白龙娘为参考，逐张用 AI 重绘。托颏先定站位，托掌和指向沿用这个画幅，收手与转身侧看分别参考相邻两张定稿。预览图按同一比例排列了五张图

按[作者的分享与二创说明](https://www.bilibili.com/video/BV1bARXBYEZz/)和 [Pixiv 作品说明](https://www.pixiv.net/artworks/148186519)，分享时标注 ZipZipPipe，仅限非商业使用。发布时可直接采用[随图署名示例](../../assets/body-poses/NOTICE.md#分享与使用)。涉及广告、付费素材或平台激励时，另核对用途与授权

角色原图和 LangCore 拆件没有随动作组分发。[两张口型对照图](../presentation/mouth.md)是另一组试镜裁片，使用时另保留 LangCore 署名

## 截图中的常规立绘

[ZipZipPipe 的 B 站原帖，第七张](https://www.bilibili.com/opus/1233069202138464289) 与 [Pixiv《AI娘化》](https://www.pixiv.net/artworks/148186519) 中的 GPT 常规版对应。Pixiv 位置据两个目录的记录为第 4 张，文件下标 `p03`。核验点是摊手上方的小蓝色伙伴、头侧结饰、腰间双结和垂链。手势与伙伴只属于这张构图。

| 环节 | 查到的证据 | 选择依据 |
|---|---|---|
| [shuaizenge/ai-girls](https://github.com/shuaizenge/ai-girls/blob/71defe761164407514c1db9bac582d74eab4cdac/catalog.json) | 查 `characters/gpt/adult/zipzippipe-pixiv-148186519-p03.jpg` | 署名 ZipZipPipe，3072 × 5504 |
| [HABAI182/ai-girls-atlas](https://github.com/HABAI182/ai-girls-atlas/blob/d966e13f8415a366289b4d0391c2c0e2b0b4a406/data/assets.json) | `zipzippipe-pixiv-148186519-p03` 的 supplier 指向上一行，原图 9,828,690 字节 | [首页](https://github.com/HABAI182/ai-girls-atlas)点进 [GPT 页](https://github.com/HABAI182/ai-girls-atlas/blob/d966e13f8415a366289b4d0391c2c0e2b0b4a406/characters/gpt/README.md)，缩略图另有文件 |
| [逐件声明](https://github.com/HABAI182/ai-girls-atlas/blob/d966e13f8415a366289b4d0391c2c0e2b0b4a406/THIRD_PARTY_NOTICES.md) | 两份目录记录的原图 SHA-256 均为 `c47948cd25efcf7ad4a5179288c8452445d57d6dfc379fb27ab6e809a6970157` | 此处比对清单字段。要认定本地文件相同，另算该文件的散列，截图、压缩预览不会匹配 |

Atlas 为 GPT 条目标注 `author_sharing_statement`。作者在同一组图中另行说明的 CC BY-NC-SA 4.0 针对 DeepSeek 鲸鱼娘，不能套用到 GPT 白龙娘

## StarPortX 的实际来源

1. 画师另发过 [GPT 娘 4K 壁纸](https://www.bilibili.com/opus/1238293905347182642) 和 [龙娘三视图](https://www.bilibili.com/opus/1238613841710940181)。三视图中选第一张 GPT，后两张为 Image 2 和 Codex。
2. [lmy414 制作清单](https://github.com/lmy414/ai-chan-sheets/blob/358064327a10c3a2f04e7bacb7145069eb82cf5a/设定图/02_GPT娘_白龙娘/制作清单.json) 与 [当时的参考目录](https://github.com/lmy414/ai-chan-sheets/tree/358064327a10c3a2f04e7bacb7145069eb82cf5a/参考原图/02_GPT娘_白龙娘) 记录了三视图和壁纸。制作时分别裁出正、侧、背和头肩，重绘成 22 张素材。罩衣背面、袖套接臂环处、腰链背部属于推定。按 [版权与授权](https://github.com/lmy414/ai-chan-sheets/blob/358064327a10c3a2f04e7bacb7145069eb82cf5a/版权与授权.md) 区分原图与补全。
3. [StarPortX 清单](https://github.com/xiaojiecode/starportx-ai-chan/blob/130ca102a462fde6ffb7831b9a4b1b07c4e0a0ae/sheets/manifest.json) 的 `characterId=gpt` 有 8 条。常规和 Q 版各有三视图、表情、服装与饰品，全部指向上面提交的 02 号目录，由 gpt-image 再绘。没有证据表明它直接加工了 Atlas 的 JPG。[项目说明](https://github.com/xiaojiecode/starportx-ai-chan)标注 [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/deed.zh-hans)。把这些图用作版本差异索引，保留原画优先级。

## 视频制作采用哪些方法

| 来源 | 借鉴 | 边界 |
|---|---|---|
| [AI Chan](https://github.com/CNyaotian-Lunar/ai-chan-skill) | 分开管理常规、Q 版、表情和道具 | 偏金色的饰品和卷发量不覆盖原版。仓库的 MIT 声明排除图片 |
| [人设讨论](https://www.bilibili.com/video/BV1CvWg6aEEp/?t=59) | 00:59–01:16 的外表与性格反差 | 属于 UP 主的表演解读。无须给技术稿加入角色家族剧情 |
| [LangCore 的 GPT 包](https://github.com/Misakago/langcore-live2d-studio/blob/eb433788158fd100ab014bb8f872af3085455424/public/characters/ai-gpt/LICENSE.md) | 从相同的 p3 立绘拆出 41 个部件。[rig.json](https://github.com/Misakago/langcore-live2d-studio/blob/eb433788158fd100ab014bb8f872af3085455424/public/characters/ai-gpt/rig.json) 有闭眼、闭口、口腔、牙和舌。可核对参数与遮罩 | WebGL2 自有格式，不能当作 Cubism 的 moc3 加载。隐藏区域和部分表情有补绘。包注明仅限署名的个人非商业用途，商用要求事先书面许可 |
| [星见丘](https://github.com/guxixi278/sextet-live2d-cubism) | 对照 Cubism 参数 | 作者标注非商业、禁止演绎，未纳入素材 |
| [MotionPNGTuber](https://github.com/tegnike/remotion-motionpngtuber) | 动作、声音按相同时间采样 | 口部跟踪框描述位置，音量只近似开合。这里自行实现参数驱动，不带默认角色、日语合成器或他人代码 |

## 本集记录

在制作工程里逐项记下 `用途 / 实际文件与散列 / 作者与原帖 / 中间版本 / 改动 / 授权依据 / 分发范围 / 待确认项`。角色、配音、歌曲、音效、机械模型分别记。画面没有用到的包不列作成片素材。

例如只做时间轴验证时，写明「仅使用原片字幕安排出镜，没有载入角色图、模型或人声」。准备投稿或开创作激励时，分别判断实际素材的用途与许可是否相容。不能把技术试跑、署名、平台激励资格中的任何一项当成第三方许可。
