# 真正 Smart Life 訪客流程

實測版本：國際版 `com.tuya.smartlife` 7.2.3 / versionCode 798。APK 由 Aptoide 鏡像下載，檔案 SHA-256 與簽章驗證證據見上一層日期目錄；沒有把 APK 放入 repo。

第六輪使用 Android 15 Google Play 系統映像，實際操作 App 的可見按鈕。已證實可進入訪客首頁，並經「＋ → Scan → Enter Setup Code」到達 Matter 配對碼輸入頁。這輪未啟動 HA 或 Matter 節點，也未提交配對碼。

`guest-matter-entry.json` 記錄真實點擊順序、受測 commit、run 及 artifact 雜湊。兩張 PNG 是該 run 的原始截圖，已檢查沒有帳號資訊或配對碼；沒有合成或修改 App 畫面。

限制：這是較舊版本，且 App 顯示過 HMS Core 缺少提示。能進入配對碼輸入頁不代表能完成裝置認證、雲端綁定或 HA 控制。後續需以真實節點的 fabric 與 HA 狀態對照 App 結果。
