# Smart Life × Home Assistant Matter Lab

用 GitHub Actions 建立可重跑的 Android 測試環境，目標是實際驗證 **Smart Life → Matter → HA**，以及 HA 狀態回傳 App。

**目前是環境驗證階段。Workflow 綠燈只代表 Android 測試環境完成檢查，不代表 Smart Life 已配對成功。** 每份 JSON 都分開記錄安裝、登入、配對、控制及反向同步。

## 啟動環境

在 **Actions → Android Smart Life lab readiness → Run workflow** 手動啟動。沒有排程或 push 自動啟動；同時最多一輪，25 分鐘上限，產物保留 7 天。私有 repo 的 GitHub runner 會使用帳號的 Actions 額度。

預設使用 Ubuntu 24.04、KVM、Android API 35 x86_64、Google Play Store 系統映像。所有 action 固定到已查核的 commit。GitHub Token 只有讀取程式碼的權限，不交給 Android；提供給設定工作的個人 Token 未加入 repo 或 Secrets。

不填 APK 時會開啟 Smart Life 的 Play Store 頁面，保存畫面與登入需求。Tuya 官方國際版下載頁目前導向 Google Play。中國區入口的 `com.tuya.smartlifeiot` 與這裡要驗證的國際版 `com.tuya.smartlife` 不同，不混用結果。

已有合法取得的國際版 APK 時，可填入三個欄位：

- `apk_url`：HTTPS 下載 URL。
- `apk_sha256`：該檔案的 SHA-256。
- `apk_certificate_sha256`：從可信來源獨立核對的發行者憑證 SHA-256。

程式會檢查檔案雜湊、Android 簽章和 package name，才安裝及啟動。僅支援單一 APK；split APK / APK bundle 需另做安裝流程。不要把密碼填入 workflow input。沒有 APK 時，Google Play 登入需要帳號持有人操作；此流程不建立帳號或猜測登入資訊。

## 會真正量測什麼

`probe/` 是小型 Android App，使用 Android 的網路 API 執行：

1. 從 Android 連到 runner 的 HTTP 回應器 `10.0.2.2:18888`。
2. 使用 NsdManager 找尋 runner 宣告的 `_matterlab._tcp` mDNS 服務。
3. 實際連到 mDNS 解析出的主機位址，確認服務可達。
4. 對模擬器候選主機別名 `fec0::2` 執行 IPv6 UDP echo 探測；這個別名是否可用由結果判斷。
5. 記錄 Android IPv6 介面與各測項結果。

這是通訊前置條件探針，**不是 Matter 裝置、Smart Life 或認證模擬器**。即使探針成功，仍需驗證 Matter IPv6 UDP、裝置認證、真實 App 配對與操作；探針失敗則可定位 GitHub／emulator 網路邊界。

`artifacts/android-report.json` 含：

| 欄位 | 判讀 |
|---|---|
| `status` | Android 環境探測是否完成 |
| `transport_status` | Host TCP 與 mDNS 的實際觀察 |
| `smart_life_app` | 尚缺安裝、已安裝或 UI 已啟動 |
| `smart_life_login` | 尚未登入時明確為 `not_run` |
| `smart_life_matter_pairing` | 真正配對前維持 `not_run` |
| `ha_control` / `reverse_sync` | 沒有證據前維持 `not_run` |

另保存 `distribution.json`、主機探針紀錄、Play Store 或 Smart Life 截圖與 UI XML。全新 emulator 不使用使用者帳號；未來加入帳號測試時，需先檢視畫面／日誌是否含個人資料，再決定產物範圍。

## 端到端驗收標準

- SL-01：Smart Life 加入 Standalone 節點，App 結果及 Matter fabric 變更一致。
- SL-02：App 發送 10 次開／關，HA 狀態逐次對應。
- SL-03：HA 操作後 Smart Life 畫面狀態更新。
- SL-04：App 關閉重開、Hub 保留資料重啟後不用重新配對。
- SL-05：快速交錯 App 與 HA 操作，檢查舊實驗中的狀態不同步是否重現。
- SL-06：有支援的 Tuya hub 時，另外驗證行動網路遠端與自動化。

既有隔離測試使用 HA Core 2026.9.1、RiDDiX Hub 2.1.0、matter.js 0.18.0；雙向開關／亮度／色溫與重啟已通過，但快速交錯狀態不一致重現 3/3。那次接收端是軟體控制器，不能充當 Smart Life 的證據。

## 參考來源

- [Tuya 官方 Smart Life 下載](https://e.tuya.com/smartlife/)
- [Tuya Matter 互通與測試憑證提示](https://developer.tuya.com/en/docs/iot-device-dev/interoperability?id=Kd307fzbmfsij)
- [Android Emulator 網路](https://developer.android.com/studio/run/emulator-networking-address)
- [Android Emulator 36.5 多裝置網路變更](https://developer.android.com/blog/posts/test-multi-device-interactions-with-the-android-emulator)
- [Android Emulator Runner](https://github.com/ReactiveCircus/android-emulator-runner)
- [GitHub runner 規格](https://docs.github.com/en/actions/reference/runners/github-hosted-runners)
