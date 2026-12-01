# Claude 本机清理 Skill

面向 Codex 等支持 `SKILL.md` 的助手，在 Windows 与 macOS 上检查 Claude Desktop、Claude Code 的本地登录信息、站点数据、应用标识及缓存。助手先展示清单与影响，再执行用户选择的项目。

## 安装

将仓库中的 `claude-local-cleanup` 文件夹复制到你的技能目录，例如 `~/.codex/skills/claude-local-cleanup`。如果已有 Codex 的 skill-installer，也可以向助手发送下面的请求。

```text
安装 https://github.com/baimo0001/claude-local-cleanup-skill/tree/main/claude-local-cleanup
```

安装后发送请求。

```text
使用 $claude-local-cleanup 检查本机 Claude，列出完整清单、建议和影响，让我选完再执行。项目、文档、素材和备份先保留。
```

## 清单与选择

| 用户看到的内容 | 初始建议 | 可选择的动作 |
| --- | --- | --- |
| 登录凭据与账户缓存 | 建议清理，等待选择 | 清除本机 Claude 登录字段 |
| Cookie、分区 Cookie、IndexedDB | 建议清理，等待选择 | 按实际域和配置定点处理 |
| 日志、崩溃报告、遥测重试、应用缓存 | 建议清理，等待选择 | 删除已核实的 Claude 专用文件 |
| 应用标识 | 可选 | 生成新的应用随机标识或清除标识缓存 |
| 独立浏览器配置、扩展与原生连接 | 可选 | 创建单独配置、退出扩展或检查组件 |
| 系统凭据、环境变量、后台任务 | 逐项核对 | 选择已确认的条目 |
| 历史会话 | 默认保留 | 离线阅读、整理交接文档或删除 |
| 个人项目、文档、素材、备份 | 默认保留 | 分类别指定路径后选择删除、脱敏或保留 |
| 应用、CLI 和 IDE 扩展 | 默认保留 | 单独选择卸载 |

每次执行都以用户选择为准。用户也可以只检查，或直接给出明确路径和类别。只要用户已经明确选择相应操作，助手会按该范围继续处理。

## 自动工具

工具使用 Python 3.10+ 标准库，无需第三方运行依赖。在技能文件夹内执行以下命令。

```sh
python -X utf8 -B scripts/cleanup.py audit
python -X utf8 -B scripts/cleanup.py plan --select ITEM_ID
python -X utf8 -B scripts/cleanup.py apply --select ITEM_ID --confirm PREVIEW_CODE
```

`audit` 只读盘点。`plan` 给出所选目标和确认码。`apply` 重新检查目标状态再执行，文件变化或应用仍运行时报告阻塞。确认码可由助手直接使用。

`--config-dir` 和可重复的 `--chromium-root` 放在子命令前，用于当前用户目录内的自定义配置。自定义浏览器需要用 `--browser-process` 指定实际进程名，可重复传入多个名称。个人文件、备份、系统钥匙串、共享浏览器存储及卸载操作由助手按照平台指南和用户选择处理。

应用标识重置单独列为可选项。选择后，工具使用 `secrets.token_hex(32)` 分别写入 `machineID` 与 `userID`，已有的远程控制应用标识也可重置。该操作的报告只包含字段名。

## 验证与适用范围

```sh
python -X utf8 -B -m unittest discover -s tests -v
```

测试使用临时模拟数据，覆盖选择范围、备份保护、域名边界、分区 Cookie、旧版数据库、运行中的浏览器、文件变化、原子配置更新、应用标识重置及链接保护。Windows 与 macOS 的路径布局均有模拟测试，macOS 真实钥匙串操作需在实际机器复查。

当前辅助脚本覆盖选中的 JSON 字段、专用日志和缓存、Cookie 与专属 IndexedDB。更完整的平台工作流见技能内的参考文档，报告应明确每项已完成与未核实的结果。保留的备份和同步副本可能继续含旧数据，服务端记录由平台管理。

## 来源与许可

此版本采用原创实现，整理了本机清理实践、SinKry 的原技能与 VibeFriends 的文章所涉及的检查范围。完整归因和官方依据见 [来源说明](claude-local-cleanup/references/sources.md)。

本仓库原创代码与文档按 MIT 许可发布。引用来源的原文和代码保持其各自的权利归属。
