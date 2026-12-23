# iOS IPA 自动构建说明

仓库里这个 `ios-ipa` 工作流负责把上游 [ersinkoc/phonebox](https://github.com/ersinkoc/phonebox) 的
实验性 iOS 客户端编成未签名的 `.ipa`，并发布成 GitHub Release。

## 它怎么工作

工作流**不再编译本仓库里那份 `ios/` 副本**，而是在 runner 上现拉上游代码：

1. `git clone` 上游 `main`（也可以指定分支、tag 或 commit）
2. 把 `MARKETING_VERSION` / `CFBundleShortVersionString` 改成要发的版本号，并把 `CFBundleDisplayName` 设为 `Phonebox for iOS`
3. `swift test` 跑 PhoneBoxKit 的配对与代理单测
4. `xcodegen` 生成工程 → `xcodebuild` 编 `iphoneos` Release（不签名）
5. 把 `Payload/PhoneBox.app` 打成 `Phonebox-for-iOS-<版本>-unsigned.ipa`，同时算 SHA-256
6. 用工作流自带的 `GITHUB_TOKEN` 建 Release（`v<版本>`）并附上 IPA

所以上游更新后只要跑一次工作流，不需要再把几百个文件同步进本仓库；本仓库里的 `ios/` 目录只是当初
第一次构建时的存档，工作流不再读它。

## 怎么发一个新版本

**方式一：网页手动跑**

Actions → `ios-ipa` → Run workflow：

- `version`：填新版本号，例如 `0.1.3`
- `upstream_ref`：留空用上游 `main`，也可以填某个 tag/commit 复现旧版
- `publish`：勾上才会发布 Release，取消勾选只出 artifact

**方式二：改这个工作流文件再提交**

`push` 到 `.github/workflows/ios-ipa.yml` 会自动触发一次构建（默认版本号是文件里 `inputs.version`
的 `default`，改成新的即可）。

## 产物在哪

- Release：`https://github.com/boyjeffrey95698-lgtm/Phonebox-for-iOS/releases` —— 附件永久保存
- Actions artifact：那次运行的页面底部，保留 30 天

## 装到 iPhone

未签名的 IPA 必须用自己的 Apple ID 重签：

1. Sideloadly 拖入 IPA → 填 Apple ID → Start
2. 手机：设置 → 通用 → VPN与设备管理 → 开发者 App → 信任
3. 免费 Apple ID 的证书 7 天过期，到期重签即可，App 数据不丢

## 在 Mac 上本地构建

```sh
brew install xcodegen
git clone https://github.com/ersinkoc/phonebox.git
cd phonebox/ios/PhoneBox
xcodegen generate
xcodebuild -project PhoneBox.xcodeproj -scheme PhoneBox \
  -configuration Release -sdk iphoneos -destination 'generic/platform=iOS' \
  -derivedDataPath build CODE_SIGNING_ALLOWED=NO build
mkdir -p Payload dist && cp -R build/Build/Products/Release-iphoneos/PhoneBox.app Payload/
zip -qry dist/Phonebox-for-iOS-unsigned.ipa Payload
```

需要直接装到自己的设备上时，用 Xcode 打开工程、选自己的 Team，Run 即可。

## 说明

- 上游是 MIT 协议，这份 IPA 是自编译副本，**不是官方发布**，也没有上架 App Store。
- iOS 客户端是上游标注 experimental 的伴生 App：配对、证书固定、本地网络、USB 反向连接都在，
  但安卓专属能力（来电式唤醒屏幕、音量键翻页、adb 自动更新）没有对应实现。
- 上游自带 App 图标（`Assets.xcassets`）和 `phonebox://` 配对深链，从上游同步过来的版本都包含。
