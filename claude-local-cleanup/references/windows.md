# Windows 本地清理

先按当前 Windows 用户确认 Claude Desktop 的安装来源、Claude Code 的配置目录和实际使用的浏览器配置。用户逐项选择要处理的文件、字段或站点。项目、文档、源码、图片、视频、剪辑草稿、自建技能和备份默认保留。候选命中只用于确定范围。

## 定位实际数据

| 项目 | 常见位置与判断 |
| --- | --- |
| Claude Code 本地配置和账户缓存 | `%USERPROFILE%\.claude.json`。另外检查实际 `CLAUDE_CONFIG_DIR` 下的配置。同名备份、带时间戳备份和备份目录分别登记。 |
| 本机登录和会话 | `%USERPROFILE%\.claude\.credentials.json`、自定义配置的同名文件，以及 `.claude` 中实际存在的 `projects`、`sessions`、`history.jsonl`。把会话和自建 `skills`、`hooks`、项目设置分开核对。 |
| Claude Desktop 用户数据 | `%APPDATA%\Claude`、`%LOCALAPPDATA%\Claude`、`%LOCALAPPDATA%\Claude-Data`、`%LOCALAPPDATA%\Claude-3p`，及包对应的 `%LOCALAPPDATA%\Packages\Claude_*`。按实际包、进程路径或有效配置确认归属。 |
| Claude 日志和缓存 | 从确认的应用目录定位 `logs`、`Cache`、`Code Cache`、`GPUCache` 或崩溃报告。另可核对 `%LOCALAPPDATA%\claude-cli-nodejs` 和 `%ProgramData%\Claude` 中的专属日志。整目录仅在其全部内容属于所选范围时处理。 |
| 程序和集成 | 检查原生安装、WinGet、npm、VS Code 扩展或 WSL 等实际入口。WSL 使用自己的用户目录。WindowsApps 和共用编辑器状态属于各自应用的管理范围。 [Claude Code 安装与卸载](https://code.claude.com/docs/en/setup) |

如果用户还选了项目中的凭据，核对具体 `.env` 或项目 `.claude` 配置及字段归属，再精准处理已确认的 Claude 凭据键。静态 SDK、`CLAUDE.md`、权限规则或名称里含 Claude 的依赖可随原项目保留。留存的备份若含登录或会话信息，记录有保留副本。

## 按用户选择处理

1. **本地登出与凭据。** 保存工作，正常退出会写入相关文件的 Claude Desktop、CLI 或编辑器扩展。账户配置包含其他设置时，只改已确认的账户字段。独立 `.credentials.json` 只有在文件内全部内容都属所选范围时才整份删除。在 Windows 凭据管理器中，按目标名和应用归属核对所选条目，再移除单项。核对 `ANTHROPIC_API_KEY` 等变量的实际来源，按所选作用域清理。报告只记录目标名和变量名。 [Claude Code 认证](https://code.claude.com/docs/en/authentication) [Windows 凭据管理器](https://support.microsoft.com/en-gb/windows/security/credential-manager-in-windows)
2. **可选应用标识重置。** 单独选择已核实的活动 `%USERPROFILE%\.claude.json`。脚本为 `machineID` 和 `userID` 写入独立随机值，字段原先不存在时也会写入。`remoteControlMachineId` 仅在原先存在时重置。Desktop 可单独选择实际存在且归属已核实的 `ant-device-registry.json`、`ant-did`、`ccd-ids.json` 或 `remote-control-state.json`。这些目标属于应用自己的状态，系统 `MachineGuid`、TPM、网卡 MAC 和硬件序列号均在范围外。重新启动可能生成新值，远程控制或设备配对可能需要重新配置。 [来源与证据范围](sources.md)
3. **旧会话与备份。** 如需接续旧工作，先离线使用本地查看器阅读所选 `.jsonl`，将必要的任务背景和未完成事项手工整理成摘要，省去凭据、账号与组织标识。原会话可能含 `accountUuid` 或 `organizationUuid`。删除旧记录、清理原备份和仅本地登出分别按用户选择处理。 [来源与证据范围](sources.md)
4. **计划任务、启动项和 Native Messaging。** 在任务计划程序查看任务路径、状态、触发器及动作的实际程序归属。只在用户选择且确认专属时禁用或删除具体任务。按需检查登录启动项、服务和 URL 注册。Chrome 的主机注册位于 `HKCU\Software\Google\Chrome\NativeMessagingHosts` 或 `HKLM\Software\Google\Chrome\NativeMessagingHosts` 的具体子键，也要考虑 32 位和 64 位视图。核对默认值指向的 manifest、`path`、`allowed_origins` 与浏览器实际扩展的对应关系，然后才处理用户选中的专属子键或文件。注册痕迹本身只表明曾有相关配置。 [Windows 计划任务](https://learn.microsoft.com/en-us/powershell/module/scheduledtasks/get-scheduledtask?view=windowsserver2025-ps) [Chrome Native Messaging](https://developer.chrome.com/docs/extensions/develop/concepts/native-messaging)

手工清理已选日志文件时，以 `%APPDATA%\Claude\logs\main.log` 这类完整路径为一项，先检查它在本机确实存在并属于目标应用。执行前在同一 PowerShell 会话重新解析目标，核对绝对路径、文件类型、用户范围和路径各层的重解析点。按字面路径处理单个文件，使用 `Remove-Item -LiteralPath`。应用专属缓存确需递归清理时，先核实解析后的目录仍在用户选定范围内，且目录树中没有保留文件或链接。对系统位置和浏览器操作遵循宿主权限，记录拒绝或占用的具体目标及原因。

## 清理后复查

用清理前相同的用户、配置和选项重查。核对选中路径、凭据条目、任务或主机注册的实际状态。字段报告只列名称和原字段是否已清除或重置。单独记录因权限、占用或其他用户而无法验证的目标。日志和缓存启动后可能重建。需要清 Chrome 时按浏览器的站点和配置核验。 [浏览器站点数据](browser-storage.md)
