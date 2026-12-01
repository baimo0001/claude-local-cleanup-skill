# 来源与证据范围

## 第三方参考

- 原有技能提供 Windows/macOS 的目录候选、项目和备份保护、按浏览器来源清理、钥匙串独立核验以及清理前后对比。本技能重新编写了操作说明。 [SinKry 的原有清理技能](https://github.com/SinKry/claude-device-cleanup-after-ban)
- 知乎教程观察到部分 Claude Code 版本在 `~/.claude.json` 中保存随机 `machineID` 和 `userID`，普通登出后仍可能留存。作者的示例另清理了 `oauthAccount`、`account`、`user`、`primaryOrgId`、`lastCost` 和 `lastTokenUsage`，并为两个 ID 各生成由 64 个十六进制字符组成的随机值。旧 `.jsonl` 中的账户标识、钥匙串、Native Messaging manifest、macOS 最近项目记录和后台任务也来自该文的版本相关观察。用清理前的实际文件和产品版本逐项核实。 [知乎教程原文](https://zhuanlan.zhihu.com/p/2088812293811455364)

自动脚本只处理当前用户主目录内经过验证且已选中的 JSON 字段、应用标识文件、日志、专属缓存、目标域 Cookie 记录和专属 IndexedDB 路径。钥匙串、系统凭据、注册表、计划任务、旧会话和共享浏览器存储按对应参考的手动步骤处理。

字段名和本地变化只能证明已找到或修改所述应用数据，无法据此判断服务端如何关联设备、账户或支付信息。应用标识重置以用户选中的本地数据为范围。服务端历史由服务侧保管，已签发的令牌按服务侧生命周期到期或撤销。移动端重装和支付资料属于各自的产品流程。遇到账户受限，按官方通知排查登录和组织状态，并使用适用的申诉入口。注册账号、对外发送信息、远端撤销及安装卸载需要独立请求。 [Claude 账户警告与申诉](https://support.claude.com/en/articles/8241253-safeguards-warnings-and-appeals)

## 官方资料

- 用于确认 Claude Code 的登录方式、凭据位置和独立配置目录。 [Claude Code 认证](https://code.claude.com/docs/en/authentication)
- 用于核对自定义配置目录中的 `.claude.json`、会话与其他应用数据。 [Claude Code 配置目录](https://code.claude.com/docs/en/claude-directory)
- 用于辨认 Claude Code 的安装渠道、程序路径与官方卸载方法。 [Claude Code 安装与卸载](https://code.claude.com/docs/en/setup)
- 用于核对 Chrome 主机注册路径、manifest 字段和允许的扩展来源。 [Chrome Native Messaging](https://developer.chrome.com/docs/extensions/develop/concepts/native-messaging)
- 用于核对 Chrome 个人资料、同步选项和按站点删除入口。 [Chrome 多个人资料](https://support.google.com/chrome/answer/2364824) [Chrome Cookie 和站点数据](https://support.google.com/chrome/answer/95647)
- 用于定位运行中的 Chrome 配置、各平台默认根目录和 `--user-data-dir`。 [Chromium 用户数据目录](https://chromium.googlesource.com/chromium/src/+/HEAD/docs/user_data_dir.md)
- 用于核对钥匙串的管理界面及条目范围。 [Apple 钥匙串访问指南](https://support.apple.com/guide/keychain-access/welcome/mac) [按 macOS 版本查看指南](https://support.apple.com/guide/keychain-access/welcome/11.0/mac/27)
