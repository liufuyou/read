# 阅读（Legado）书源索引

> 个人整理，只做链接汇总。`sources/` 下是两份筛过的小说书源。

<!-- STATS:BEGIN -->
**数据生成 2027-01-01** ｜ 2 份书源 ｜ 小说书源 233 + 388 条 ｜ 按地址去重后 531 条（其中 HTTPS 275 条）｜ 合计 4.4 MB
<!-- STATS:END -->

<p align="center"><a href="https://github.com/liufuyou/read">⭐️star 支持，感谢！</a></p>

**目录**：[关于阅读（Legado）App 本身](#关于阅读legadoapp-本身) · [第三方版本](#第三方版本) · [怎么导入](#怎么导入) · [小说书源](#小说书源) · [书源来源](#书源来源) · [TTS 语音](#tts-语音) · [安全提示](#安全提示) · [常见问题](#常见问题) · [免责声明与许可](#免责声明与许可)

## 关于阅读（Legado）App 本身

原仓库 `gedoor/legado` 已在 2026 年清空：代码、发行版、标签全删，只留一份公告。作者称项目涉及侵权、已承担相应法律责任，并劝停止传播。

本页不提供安装包，各分支的发布页和版本对照都在 [Legado 版本清单](https://github.com/liufuyou/Legado)。这些包都是重新签名的，装之前先看那边的「装之前要知道的三件事」。

## 第三方版本

官方停更后由社区分支接手，常用的三个：

| 版本 | 平台 | 适合谁 |
|---|---|---|
| [legado-with-MD3](https://github.com/HapeLee/legado-with-MD3/releases) | Android | 想试新界面、又不想动原版数据 |
| [LegadoTeam](https://github.com/LegadoTeam/legado/releases) | Android | 只想继续用原来那个样子 |
| [legado-Harmony](https://github.com/mgz0227/legado-Harmony/releases) | 鸿蒙 | 鸿蒙设备，没有第二个选择 |

其余分支（legadoT、huajideshutiao、legado-E、Legado-Tauri）的最新版本、是否还在发版、各包怎么选，都在 [Legado 版本清单](https://github.com/liufuyou/Legado)。

**这些包由各自作者负责**，本页只列地址，不为安全性、可用性背书。

装之前先看[换版本前要知道的事](https://github.com/liufuyou/Legado#装之前要知道的三件事)：同包名换版本要先卸载，先备份。

如果你已经在用某个版本，下面的书源照样能导，导入方式和数据格式都没变。

## 怎么导入

打开 <https://liufuyou.github.io/read/import/>，先选顶部「全部 / 仅 HTTPS」，再点「一键导入」；微信、QQ 里打不开就点右上角「在浏览器打开」。默认是「全部」；选「仅 HTTPS」时，只导入书源地址以 `https://` 开头的书源，其余跳过。

也可以手动导：App 右下角「我的」→「书源管理」→ 右上角「⋮」→「网络导入」→ 粘贴下面的书源地址 →「确定」。

重复导入不要紧，App 会自动合并去重。两份各自独立，要哪份导哪份；两份都导时同一书源地址只会留一条，去重后的总数见页首统计。

## 小说书源

只有小说，不含漫画、听书、影视。

### YCK 书单（墨辰整理系列 7.1）· 233 条

```text
https://raw.githubusercontent.com/liufuyou/read/main/sources/yck-novel.json
```

打不开就换这个，内容一样：

```text
https://cdn.jsdelivr.net/gh/liufuyou/read@main/sources/yck-novel.json
```

只要 HTTPS 的（159 条）：<https://raw.githubusercontent.com/liufuyou/read/main/sources/yck-novel-https.json> · 镜像：<https://cdn.jsdelivr.net/gh/liufuyou/read@main/sources/yck-novel-https.json>

### Yiove 星辰整理书源合集 · 388 条

```text
https://raw.githubusercontent.com/liufuyou/read/main/sources/yiove-novel.json
```

打不开就换这个，内容一样：

```text
https://cdn.jsdelivr.net/gh/liufuyou/read@main/sources/yiove-novel.json
```

只要 HTTPS 的（167 条）：<https://raw.githubusercontent.com/liufuyou/read/main/sources/yiove-novel-https.json> · 镜像：<https://cdn.jsdelivr.net/gh/liufuyou/read@main/sources/yiove-novel-https.json>

## 书源来源

| 来源 | 内容 | 规模 | 说明 |
|---|---|---|---|
| [XIU2/Yuedu](#xiu2-书源) | 书源 | 22 条 / 163 KB | 条数最少，导入最快 |
| [Yiove](#yiove-书源仓库) | 书源仓库 | 合集 970 条 | 站点形式，自己挑；也有现成合集 |
| [YckCeo](#yckceo源仓库) | 书源站 | 站方称 5000+ | 域名常换，另有一个发布页 |
| [大灰狼](#大灰狼原仓库已屏蔽风险自担) | 净化规则 | 26 条 | 原仓库已被 GitHub 屏蔽，风险自担 |

### XIU2 书源

分享页（二维码、本地下载都在这）：<https://yuedu.xiu2.xyz>

网络导入地址，任选一个能打开的，内容完全一致：

```text
https://bitbucket.org/xiu2/yuedu/raw/master/shuyuan
https://jsd.onmicrosoft.cn/gh/XIU2/Yuedu/shuyuan
https://cdn.jsdmirror.com/gh/XIU2/Yuedu/shuyuan
https://ghfast.top/https://raw.githubusercontent.com/XIU2/Yuedu/master/shuyuan
https://gh.catmak.name/https://raw.githubusercontent.com/XIU2/Yuedu/master/shuyuan
https://cdn.gh-proxy.org/https://raw.githubusercontent.com/XIU2/Yuedu/master/shuyuan
```

作者 [XIU2/Yuedu](https://github.com/XIU2/Yuedu)（GPL-3.0）。6 个地址实测全通、大小一致。

- 后 3 条是第三方加速代理，代理方能看到你请求了什么.
- 22 条里有 3 条是 `http://`，能正常用，只是传输不加密
- 有几条作者自己标了「搜索暂不可用」「人机验证」，不是你网络的问题

### Yiove 书源仓库

<https://shuyuan.yiove.com/>

站里的[星辰整理书源合集](https://shuyuan.yiove.com/book-source-collection/f3f55c6e-723b-4055-b254-124c9d88c5cb)收得比较全，970 条，里面八成是小说。上面已经筛好一份。

### YckCeo「源仓库」

内容站：<https://www.yck2026.fun/>

书源、漫画源、TVbox 接口都在这，站方自己写的是 5000+ 书源。

发布页：<https://yckceo.vip/> —— 换域名时从这里找回入口。**收藏发布页，别收藏具体地址**，地址会变，发布页不会。

### 大灰狼（原仓库已屏蔽，风险自担）

原仓库 `shidahuilang/shuyuan` 已被 GitHub 以违反服务条款为由屏蔽，现由[备份仓](https://github.com/shidahuilang/shuyuan-bak)接手更新（GPL-3.0）。本页只收它的一份净化规则：

```text
https://raw.githubusercontent.com/shidahuilang/shuyuan-bak/main/jinghua.json
```

说明文档：<https://github.com/shidahuilang/shuyuan-bak/blob/main/doc.md>

## TTS 语音

<https://tts.228088.xyz>

第三方的微软「朗读」转发服务（基于 `yy4382/ms-ra-forwarder`），跟书源没关系，只是经常一起用。

## 安全提示

- 书源能调用 JS 和 Java，不是纯文本，只导信得过的
- 不要在书源中填写账号密码、支付信息、身份证件号等敏感个人资料，以免泄露隐私或造成财产损失
- 部分书源地址是 `http://`，在「阅读」里能正常用，只是传输不加密；想只用 HTTPS，可在导入页选「仅 HTTPS」，或用带 `-https` 的链接
- 优先用本页实测过的 HTTPS 地址，来路不明的短链和网盘包不要导

## 常见问题

**导入后搜不到书 / 一直弹人机验证？**
多半是那条书源本身的问题：对方站点加了验证，或者上游还没跟上改版。换一条书源，或者等上游更新。XIU2 那 22 条里作者自己就标了几条「搜索暂不可用」。

**网络导入失败？**
换上面另一个镜像地址；确认地址以 `https://` 开头；部分网络环境需要自备代理。二维码导入失败时，改用分享页下载文件再本地导入。

**导入很慢 / 卡住？**
大包在手机上确实要等，几百条那份也要几秒到十几秒；XIU2 那份只有 163 KB，几乎瞬间完成。

**重复导入会不会越来越多？**
不会，App 会合并去重。

**地址会变吗？**
会。书源文件放在上游仓库，作者改了分支或换了域名，这里就得跟着改。所以请收藏本页，别只收藏某个具体链接。

## 免责声明与许可

- 本仓库只整理公开链接，`sources/` 下两份是上游书单里的小说书源。
- 书源的版权归各作者：XIU2/Yuedu（GPL-3.0）、shidahuilang/shuyuan-bak（GPL-3.0）；墨辰整理系列、星辰整理合集的版权归各自的整理者。
- 本仓库的文字内容与 `scripts/` 下的代码按 CC BY-SA 4.0 发布，见 [LICENSE](LICENSE)。
- 请遵守所在地法律法规，仅供个人学习使用。

---

发现链接失效或书源用不了，欢迎开 Issue。

<a href="https://star-history.com/#liufuyou/read&Date"><img src="https://api.star-history.com/svg?repos=liufuyou/read&type=Date&legend=top-left" alt="star history" width="620"></a>
