# 手机与订阅选项

只有用户选择手机清理或订阅检查时才读取本页。先登记设备、应用和希望保留的数据，把这些选择加入总清单。

## iPhone 和 iPad

用户可分别选择仅退出应用、删除本机应用，或删除指定的 iCloud 备份。删除前检查需要导出的个人文件和本机记录。要移除应用时，长按图标，选择「移除 App」，再选择「删除 App」并确认。重新安装使用官方 App Store。该操作会影响本机应用数据。应用删除后，已有订阅仍需在其管理入口单独核对。 [Apple 删除应用说明](https://support.apple.com/en-us/101550)

知乎文章把移动端标识与退出登录的区别作为补查项。`identifierForVendor` 是 Apple 为同一开发者应用提供的标识。其生命周期与同一开发者其他应用的安装情况有关，删除单个应用后的实际状态应按设备和当前系统核实。报告写明执行了哪些本机步骤与可观察结果。 [Apple identifierForVendor](https://developer.apple.com/documentation/uikit/uidevice/identifierforvendor) · [文章来源](https://zhuanlan.zhihu.com/p/2088812293811455364)

## 订阅与支付资料

知乎文章讨论了网页支付与 App Store 内购。用户可选择核对当前订阅由哪个渠道管理、历史订单所在入口，以及是否有需要取消的订阅。StoreKit 交易记录包括商品与订阅验证信息，支付渠道的改变会涉及各自的账单、退款和订阅规则。先查看当前账户提供的官方管理入口，实际购买、取消和更换支付资料按用户的明确选择处理。 [Apple StoreKit 交易](https://developer.apple.com/documentation/storekit/transaction) · [Claude 订阅帮助](https://support.claude.com/)

文章对于支付隐私和账号关联的结论属于作者的经验判断。清理或重建本地应用标识后的验收，以本机文件、会话和存储状态为依据。平台的账户状态可通过当前账号通知和申诉流程核对。 [来源说明](sources.md) · [官方申诉入口说明](https://support.claude.com/en/articles/8241253-safeguards-warnings-and-appeals)
