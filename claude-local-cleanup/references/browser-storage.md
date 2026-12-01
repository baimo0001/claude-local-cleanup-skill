# 浏览器站点数据

## 定位实际配置

在目标 Chrome 窗口查看 `chrome://version` 的 `Profile Path`。Windows 常位于 `%LOCALAPPDATA%\Google\Chrome\User Data` 下，macOS 常位于 `~/Library/Application Support/Google/Chrome` 下。脚本默认发现 Chrome、Edge、Chromium 和 Brave 的常规安装路径，Beta、其他发布渠道和 AdsPower 等自定义位置可用 `--chromium-root` 逐项传入已核实的目录。登记每个选中的配置，分别核验 `Default`、`Profile N` 或自定义配置。 [Chromium 用户数据目录](https://chromium.googlesource.com/chromium/src/+/HEAD/docs/user_data_dir.md)

## 用浏览器按站点清理

1. 保存页面工作并关闭目标 Claude/Anthropic 标签页。Chrome 本身可以继续开着使用设置清理。每个配置进入「设置 → 隐私和安全 → 第三方 Cookie → 查看所有网站数据和权限」，也可尝试内部设置页 `chrome://settings/content/all`。界面变化时按官方说明定位。 [Chrome Cookie 和站点数据](https://support.google.com/chrome/answer/95647)
2. 搜索 `claude` 与 `anthropic`，展开分组并核对显示的完整域名或来源地址。仅选择 `claude.ai`、`claude.com`、`anthropic.com` 或其真实子域中已授权的目标。`notclaude.ai`、`claude.ai.example.org` 不在这些域的边界内。操作会退出目标配置里的相关网页会话，也可能移除站点偏好或离线数据。
3. 使用该站点的删除按钮清理站点数据，覆盖浏览器按源管理的 Cookie、Local Storage、IndexedDB、Service Worker 和 Cache Storage 等存储。共享 LevelDB、Service Worker、Cache Storage、历史、登录数据以及 Cookies 数据库始终作为共享文件保留，按站点使用浏览器的内置功能清除相关数据。Chrome 开着时使用设置页核验，避免访问目标网站触发写入。
4. 需要离线核验或脚本定点清理时，正常退出目标浏览器及其后台进程，确认数据库属于选中的配置。Cookies 只按标准化域边界定点处理记录，使用事务并复查数量。脚本可另外处理已验证专属的 IndexedDB 路径，例如该配置下的 `IndexedDB/https_claude.ai_0.indexeddb.leveldb`。这个例外要求目录由单一目标源独占且用户选中。共享库的任何其他内容继续交由浏览器按站点处理。

若用户也选择处理 Claude in Chrome 扩展，在相关浏览器配置中先核对扩展 ID 和归属，再使用扩展自身的登出入口或查看其状态。Native Messaging 注册按各平台的具体主机条目核对。 [Windows](windows.md) [macOS](macos.md)

## 可选独立配置

脚本接受 `--chromium-root` 与 `--browser-process`。为自定义配置登记实际的写入进程名，并对运行状态做核对。没有确认进程归属时先盘点，再使用浏览器设置处理相关数据。

若用户想分开工作与个人会话，可通过 Chrome 头像菜单「添加 Chrome 个人资料」创建单独配置，按需选择是否登录 Chrome 或启用同步。需要自定义存储路径时，使用支持 `--user-data-dir` 的 Chromium 渠道，将其指向用户选定的独立目录，并在启动后的 `chrome://version` 复查实际路径。默认保留已有配置和站点历史。独立配置分开本机的 Cookie、站点存储和配置数据，同一系统用户仍能切换配置，且 Chrome 同步选择可影响书签、密码和设置在其他设备上的可见性。服务器端的账户状态和网络访问仍由各服务处理。 [Chrome 多配置文件](https://support.google.com/chrome/answer/2364824) [Chromium 自定义用户数据目录](https://chromium.googlesource.com/chromium/src/+/HEAD/docs/user_data_dir.md)

清理前后分别记录已覆盖配置、设置页中目标站点的结果，以及可读取 Cookies 数据库的匹配数量。Cookies 数量为零只适用于该库，目录名无命中也只能说明该路径未发现。被占用、其他配置、同步状态、备份、数据库日志和物理介质分别按实际核验范围报告。 [Windows](windows.md) [macOS](macos.md)
