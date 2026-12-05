# 2026-12-05 Android 環境實測證據

結果：Android 的主機 HTTP、mDNS 發現／解析、解析後 HTTP 連線及主機別名 IPv6 UDP echo 均成功。Smart Life 安裝、登入、Matter 配對及 HA 操作均未執行，不能判定產品互通成功。

- `android-report.json`、`host-probe.json`、`distribution.json` 是第二輪 GitHub artifact 中的原始檔案。
- `provenance.json` 記錄執行連結、受測 commit、artifact SHA-256，以及原始 JSON 的 SHA-256。
- 已目視檢查 `play-store.png`，畫面是 Google Play 登入提示；`play-store-ui.xml` 亦包含 Sign in。
- `network-probe.png` 只顯示探針 App 畫面，網路結果以 JSON 為準。
- 截圖保留於私人 Actions artifact；repo 的文字證據不隨 artifact 的七天到期而消失。

第一輪 [47462807289](https://github.com/WOOWTECH/smartlife-matter-lab/actions/runs/47462807289) 因探針啟動後的固定等待時間不足而失敗。第二輪改為在 90 秒上限內輪詢明確完成旗標，並加入解析後 HTTP 和 IPv6 UDP 測項；29.01 秒取得完整結果。這是測試程式修正，不是 Smart Life 相容性修正。

此證據的 IPv6 UDP 是一般 echo，mDNS 是 `_matterlab._tcp` 服務，皆未使用 Matter commissioning 或 Smart Life API。下一階段仍須量測實際 Matter 服務、裝置認證、App 配對、控制及狀態回報。
