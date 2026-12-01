# macOS 本地清理

macOS 路径和脚本行为目前只用测试样本验证，钥匙串和系统操作待真实 Mac 验证。先确认当前登录用户、实际 bundle ID、安装来源、`CLAUDE_CONFIG_DIR` 和浏览器配置。项目、文档、代码、媒体、技能、Time Machine 与其他备份默认保留。通过宿主允许的文件和系统界面操作。

## 文件和应用状态

| 项目 | 候选位置 |
| --- | --- |
| Claude Code | `~/.claude.json`、同名备份、`~/.claude/.credentials.json` 和实际 `CLAUDE_CONFIG_DIR`。核对独立配置的凭据与偏好。 |
| Desktop | `~/Library/Application Support/Claude`，以及安装包 Info.plist 中 bundle ID 对应的偏好和保存状态。 |
| 日志和缓存 | `~/Library/Logs/Claude`、`~/Library/Caches/Claude`、`~/Library/Caches/claude-cli-nodejs`。诊断报告、应用缓存和崩溃记录按实际归属逐项选择。 |
| 偏好和最近项目 | 文章观察到 `~/Library/Preferences/ByHost` 中按 bundle ID 命名的偏好，以及 `~/Library/Application Support/com.apple.sharedfilelist` 下 `.sfl3` 最近项目记录。用实际 bundle ID 和文件验证，并向用户说明清理会丢失对应最近项目列表。 [来源与证据范围](sources.md) |
| 旧会话 | Claude Code 配置下的 `projects`、`sessions` 或已有历史记录。清理旧会话、备份、项目工具配置各自独立选择。 |
| 程序入口 | `/Applications/Claude.app`、`~/Applications/Claude.app`，或实际原生、Homebrew、npm 安装。`~/.local/bin/claude` 可能是启动器链接，另可核对 `~/.local/share/claude`。 [Claude Code 安装与卸载](https://code.claude.com/docs/en/setup) |

保存工作后用 **Command-Q** 退出应用，再关闭相关 CLI 会话。按选中的绝对路径逐项操作，例如在 Finder 中用「前往文件夹」定位 `~/Library/Logs/Claude`，确认后只移除所选日志。递归处理前核对实际目录和内部内容，确认保留路径及链接未落入范围。若用户另选了旧会话整理，离线用本地查看器阅读指定 `.jsonl` 并另存必要的任务摘要，省去凭据、`accountUuid`、`organizationUuid` 等账号字段。

用户也可独立选择重置已核实的 `~/.claude.json`。脚本为 `machineID` 和 `userID` 写入独立随机值，字段原先不存在时也会写入。已有的 `remoteControlMachineId` 也会重置。Desktop 数据目录中已核实的 `ant-device-registry.json`、`ant-did`、`ccd-ids.json`、`remote-control-state.json` 可另选。macOS 硬件 UUID、设备序列号、网卡 MAC 属于系统或硬件范围。应用可能重建缓存，远程控制配对可能需重新设置。 [来源与证据范围](sources.md)

## 钥匙串与环境变量

Claude Code 通常把登录凭据写入 macOS 钥匙串。钥匙串拒绝写入时，部分登录方式会回退到相应配置目录的 `.credentials.json`。每个配置目录都要分别核验。 [Claude Code 认证与凭据管理](https://code.claude.com/docs/en/authentication)

1. 打开「钥匙串访问」，搜索候选服务名，如 `Claude Code-credentials` 或 `Claude Safe Storage`。记录名称、类型和可确认的归属即可。服务名和后缀随版本、安装与配置而变，登录账户信息和密码值留在系统界面内。 [Apple 钥匙串访问指南](https://support.apple.com/guide/keychain-access/welcome/mac) [来源与证据范围](sources.md)
2. 删除用户选中且确认归属的单个条目。删除 Desktop 的 Safe Storage 条目可能让旧加密会话无法解密。系统钥匙串、登录钥匙串数据库、证书、Chrome Safe Storage 和其他应用的条目均保留。锁定、归属不清或权限不足时记录状态。
3. 如果使用命令行做只读核验，只按已知准确服务名查存在性或退出码，抑制 stdout 和 stderr。钥匙串检查的输出无需导出内容或读取密码值。清理后在同一个钥匙串内复查相同条目，并另外检查磁盘凭据。
4. 按需核对 `.zshrc`、`.zprofile`、`.bash_profile`、`.bashrc` 或用户指定的环境配置。只记录已确认属 Claude 的变量名，以实际来源为准改动所选键，保留文件中的其他配置。

## 后台任务与浏览器集成

- 核对「系统设置 → 通用 → 登录项与扩展」、`~/Library/LaunchAgents`、`/Library/LaunchAgents`、`/Library/LaunchDaemons` 和当前用户的 crontab。检查标签、实际程序路径及触发方式。用户另选且归属明确时才停用对应条目，并核验任务和现有后台进程的状态。
- Chrome 用户侧 manifest 常在 `~/Library/Application Support/Google/Chrome/NativeMessagingHosts`，系统侧常在 `/Library/Google/Chrome/NativeMessagingHosts`。Chromium 等渠道有自己的路径。`com.anthropic.*.json` 只用于定位候选，逐个检查 manifest 路径、主机可执行文件和允许的扩展 ID，再处理所选专属注册文件。 [Chrome Native Messaging](https://developer.chrome.com/docs/extensions/develop/concepts/native-messaging)
- 保持 SIP、TCC 和系统目录权限的正常配置。操作受限时记录目标和系统提示。先核验选中的文件、钥匙串和登录项。字段报告只列名称和原字段是否已清除或重置。浏览器按选中的配置核验。 [浏览器站点数据](browser-storage.md)
