# 绝区零（ZZZ）主题说明

本仓库在 iOS IPA 中内置了来自 **[zaughterCoding/zzz-phonebox-style](https://github.com/zaughterCoding/zzz-phonebox-style)**（MIT License）的绝区零风格四页主题，并加入「原版 / 绝区零版」切换。

## 怎么切换

- **进入绝区零版**：在 PhoneBox 原版页面打开「所有页面」（长按页面或点页码入口），顶部会出现 **「主题 → 绝区零版」**，点一下即可切换。
- **切回原版**：绝区零主页顶部右侧有一个小的 **「原版」** 按钮，点它回到原版页面；也可以再次进入「所有页面」点主题按钮。
- 切换只在手机本地保存（`localStorage` 的 `uiTheme`），不会改动你在电脑上排好的页面布局；切回原版后原来的页面、组件仍保留。
- 如果桌面端 Agent 也是用本仓库源码构建的，还可以在电脑设置页 **显示 → 主题 → 绝区零 · 新艾利都** 里选择（本次 Release 只打包 IPA，没有附带桌面 Agent）。

## 集成了什么

- 4 个全屏页面：**ZZZ Home**（时钟/天气/额度用量/影画）、**ZZZ Quotas**（AI 额度）、**ZZZ Music**（音像店）、**ZZZ Work**（委托）。
- 额度、AI 会话、天气、推送、电脑状态等数据仍由 PhoneBox 原有 Agent/面板通道提供，因此不需要另装组件。
- 主题使用的脚本、字体子集和占位画全部内嵌在构建时生成的 `zzz-pages.js` 中，不需要电脑上运行原主题的 Python 桥接服务（`127.0.0.1:37280`）。

## 已知限制

- 原主题的**音像店**通过电脑桥接控制网易云音乐；没有桥接时自动进入离线模拟预览（界面可点，但**没有声音**）。
- 原主题的私人素材（`local-assets/`，如自定义影画、Bangboo 等）**未包含**在本仓库中，使用主题自带的原创占位素材。
- 原主题通过 ADB 读取安卓手机电量；iOS 下没有这个桥接，主页 **Lv.** 电量等级会显示 `--`（额度、天气等不受影响）。
- 主题按横屏全屏设计，建议 **横屏** 使用。
- 本主题不是 miHoYo / HoYoverse 官方素材；许可证见 [zzz-phonebox-style-LICENSE.md](zzz-phonebox-style-LICENSE.md)。

## 它是怎么进到 IPA 里的

仓库里的大多数源码是较早的上游快照，**构建时不会直接编译这份快照**。`.github/workflows/ios-ipa.yml` 会：

1. 克隆上游 `ersinkoc/phonebox` 的最新 `main`；
2. 克隆固定提交 `adaa856d` 的 `zaughterCoding/zzz-phonebox-style`，用 [`tools/build-zzz-pages.py`](tools/build-zzz-pages.py) 在 runner 上生成内嵌资源的 `zzz-pages.js`（含「原版」按钮、无桥接时音像店立刻离线预览、字体子集与压缩后的占位画）；
3. 运行 [`tools/apply-zzz-theme.py`](tools/apply-zzz-theme.py) 给上游的网页面板打补丁：
   - `main.js`：增加 `zzz` 主题分支、`setUiTheme()` 本地切换与「所有页面」主题按钮；
   - `widgets/pc.js`：让沙箱 iframe 可以通过 `phonebox.theme('base')` 切回原版；
   - `style.css`：绝区零模式下全屏铺满并隐藏原版页码栏；
   - `settings.html`、`Config.cs`、`i18n.js`：补上桌面端设置里 `zzz` 的选项与中英文案（只影响使用本仓库源码构建的桌面 Agent，不影响 IPA 本地切换）；
4. 用 Xcode 编译 iOS 客户端并打包成未签名 IPA。

补丁脚本是幂等的；如果上游改动导致补丁锚点失效，构建会明确报错，而不会安静地产出没有主题的 IPA。
