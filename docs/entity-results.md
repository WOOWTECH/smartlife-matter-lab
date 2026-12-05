**HA → Matter → Smart Life：26 類實測結果**

證據截止：2026-12-05 14:55:31 UTC。本表只納入 CT 單類、9a、9b、7c 的已完成 App 證據，以及獨立 native 協議結果；不是實體裝置或整套端到端驗收。機器可讀版本為 [app-matrix.json](../evidence/2026-12-05-entity-types/app-matrix.json)。

**native：26／26 類、155／155 個所選協議檢查通過。真正 App：26 類曾啟動介面，其中 10 類完成配對、7 類出現 3062、9 類在配對前被網路提示阻擋。**「曾啟動介面」包含那 9 類歡迎頁阻擋，不等於都完成配對或控制。暫時 fabric 後報 3062 的案例不計入配對完成。

功能分類互斥：CT 本次基本功能已審閱 **1**、UI 採集未完成 **4**、二態反向同步未證明 **4**、AQI 面板明示暫不支援 **1**、3062 拒絕 **7**、配對前網路阻擋 **9**。合計 26；選定的 26 個 App 案例均已驗證清理。

固定環境：HA Core 2026.9.1、RiDDiX home-assistant-matter-hub 2.1.0、Matter.js 0.18.0、Smart Life 7.2.3、Android API 35、guest、單實體 standalone。App onboarding 實際地區為 **United States of America**；HA fixture 的 country=TW 是另一項設定，不能據此說 App 使用台灣地區。

| Profile／類型 | Native | App 配對 | 功能審閱 | 證據 |
| --- | --- | --- | --- | --- |
| `light_onoff` 開關燈 | 6 項通過 | 完成 | UI 採集未完成，功能未驗證 | [native](../evidence/2026-12-05-entity-types/native/results/light_onoff.json) · [App 9a](../evidence/2026-12-05-entity-types/app-attempt-9a.json) |
| `light_dimmable` 可調光燈 | 8 項通過 | 完成 | UI 採集未完成，功能未驗證 | [native](../evidence/2026-12-05-entity-types/native/results/light_dimmable.json) · [App 9a](../evidence/2026-12-05-entity-types/app-attempt-9a.json) |
| `light_ct` 雙色溫燈 | 10 項通過 | 完成 | 本次 5 指令與反向已審閱 | [native](../evidence/2026-12-05-entity-types/native/results/light_ct.json) · [App ct](../evidence/2026-12-05-entity-types/reviewed-app-single-ct.json) |
| `light_rgb` RGB 全彩燈 | 10 項通過 | 3062，未完成 | App 3062，功能未執行 | [native](../evidence/2026-12-05-entity-types/native/results/light_rgb.json) · [App 9a](../evidence/2026-12-05-entity-types/app-attempt-9a.json) |
| `light_rgbw` RGBW 燈 | 10 項通過 | 3062，未完成 | App 3062，功能未執行 | [native](../evidence/2026-12-05-entity-types/native/results/light_rgbw.json) · [App 9a](../evidence/2026-12-05-entity-types/app-attempt-9a.json) |
| `light_rgbww` RGBWW 燈 | 10 項通過 | 3062，未完成 | App 3062，功能未執行 | [native](../evidence/2026-12-05-entity-types/native/results/light_rgbww.json) · [App 9a](../evidence/2026-12-05-entity-types/app-attempt-9a.json) |
| `cover` 窗簾 | 6 項通過 | 3062，未完成 | App 3062，功能未執行 | [native](../evidence/2026-12-05-entity-types/native/results/cover.json) · [App 9a](../evidence/2026-12-05-entity-types/app-attempt-9a.json) |
| `climate` 溫控器 | 7 項通過 | 3062，未完成 | App 3062，功能未執行 | [native](../evidence/2026-12-05-entity-types/native/results/climate.json) · [App 9a](../evidence/2026-12-05-entity-types/app-attempt-9a.json) |
| `fan` 風扇 | 8 項通過 | 完成 | UI 採集未完成，功能未驗證 | [native](../evidence/2026-12-05-entity-types/native/results/fan.json) · [App 9a](../evidence/2026-12-05-entity-types/app-attempt-9a.json) |
| `switch` 開關／插座 | 6 項通過 | 未進入（網路阻擋） | App 網路阻擋，未配對 | [native](../evidence/2026-12-05-entity-types/native/results/switch.json) · [App 9b](../evidence/2026-12-05-entity-types/app-attempt-9b.json) |
| `temperature` 溫度 | 4 項通過 | 完成 | UI 採集未完成，功能未驗證 | [native](../evidence/2026-12-05-entity-types/native/results/temperature.json) · [App 9a](../evidence/2026-12-05-entity-types/app-attempt-9a.json) |
| `humidity` 濕度 | 4 項通過 | 未進入（網路阻擋） | App 網路阻擋，未配對 | [native](../evidence/2026-12-05-entity-types/native/results/humidity.json) · [App 9b](../evidence/2026-12-05-entity-types/app-attempt-9b.json) |
| `illuminance` 照度 | 4 項通過 | 未進入（網路阻擋） | App 網路阻擋，未配對 | [native](../evidence/2026-12-05-entity-types/native/results/illuminance.json) · [App 9b](../evidence/2026-12-05-entity-types/app-attempt-9b.json) |
| `pressure` 氣壓 | 4 項通過 | 未進入（網路阻擋） | App 網路阻擋，未配對 | [native](../evidence/2026-12-05-entity-types/native/results/pressure.json) · [App 9b](../evidence/2026-12-05-entity-types/app-attempt-9b.json) |
| `co2` 二氧化碳 | 4 項通過 | 未進入（網路阻擋） | App 網路阻擋，未配對 | [native](../evidence/2026-12-05-entity-types/native/results/co2.json) · [App 9b](../evidence/2026-12-05-entity-types/app-attempt-9b.json) |
| `pm25` PM2.5 | 4 項通過 | 未進入（網路阻擋） | App 網路阻擋，未配對 | [native](../evidence/2026-12-05-entity-types/native/results/pm25.json) · [App 9b](../evidence/2026-12-05-entity-types/app-attempt-9b.json) |
| `air_quality` 空氣品質分類 | 4 項通過 | 完成 | 面板明示暫不支援 | [native](../evidence/2026-12-05-entity-types/native/results/air_quality.json) · [App 7c](../evidence/2026-12-05-entity-types/app-attempt-7c.json) |
| `contact` 門窗接觸 | 4 項通過 | 完成 | 兩值畫面未證明同步 | [native](../evidence/2026-12-05-entity-types/native/results/contact.json) · [App 7c](../evidence/2026-12-05-entity-types/app-attempt-7c.json) |
| `motion` 動作 | 4 項通過 | 完成 | 兩值畫面未證明同步 | [native](../evidence/2026-12-05-entity-types/native/results/motion.json) · [App 7c](../evidence/2026-12-05-entity-types/app-attempt-7c.json) |
| `presence` 存在 | 4 項通過 | 完成 | 兩值畫面未證明同步 | [native](../evidence/2026-12-05-entity-types/native/results/presence.json) · [App 7c](../evidence/2026-12-05-entity-types/app-attempt-7c.json) |
| `leak` 漏水 | 4 項通過 | 完成 | 兩值畫面未證明同步 | [native](../evidence/2026-12-05-entity-types/native/results/leak.json) · [App 7c](../evidence/2026-12-05-entity-types/app-attempt-7c.json) |
| `smoke` 煙霧 | 4 項通過 | 3062，未完成 | App 3062，功能未執行 | [native](../evidence/2026-12-05-entity-types/native/results/smoke.json) · [App 7c](../evidence/2026-12-05-entity-types/app-attempt-7c.json) |
| `carbon_monoxide` 一氧化碳 | 4 項通過 | 3062，未完成 | App 3062，功能未執行 | [native](../evidence/2026-12-05-entity-types/native/results/carbon_monoxide.json) · [App 7c](../evidence/2026-12-05-entity-types/app-attempt-7c.json) |
| `lock` 門鎖 | 8 項通過 | 未進入（網路阻擋） | App 網路阻擋，未配對 | [native](../evidence/2026-12-05-entity-types/native/results/lock.json) · [App 9b](../evidence/2026-12-05-entity-types/app-attempt-9b.json) |
| `valve` 閥門 | 6 項通過 | 未進入（網路阻擋） | App 網路阻擋，未配對 | [native](../evidence/2026-12-05-entity-types/native/results/valve.json) · [App 9b](../evidence/2026-12-05-entity-types/app-attempt-9b.json) |
| `humidifier` 加濕器 | 8 項通過 | 未進入（網路阻擋） | App 網路阻擋，未配對 | [native](../evidence/2026-12-05-entity-types/native/results/humidifier.json) · [App 9b](../evidence/2026-12-05-entity-types/app-attempt-9b.json) |

CT 的審閱範圍是本次 5 個 App 指令（on、亮度、暖色、冷色、off）對 HA 的實際轉態，以及 HA 反向 on 同時設定亮度／色溫、再 off 的兩組畫面。沒有宣稱 legacy 10 次重複性、SL04 重啟或 SL05 交錯驗收成功。原始 CI failure／NOT_ACCEPTED 保留。

9a 的 onoff、dimmable、fan 已有原生面板，temperature 在 Done 後仍為空標籤／未知面板；原採集器沒有完成這四類的功能驗證，因此不能把它們列為 App 不支援，也不能列為功能通過。

7c 的 contact、motion、presence 在 HA 兩值之間維持相同畫面。leak 基準 HA off 就已顯示 On，兩值後也仍為 On；不同 PNG 雜湊僅來自狀態列 44 像素，App 面板完全相同。最後一張相關 snapshot 距 HA write started_at 為 7.15–7.45 秒，尚非 30 秒觀察。八個短窗均無目標 UDP 標頭、kernel drop 為 0，但這不能單獨證明沒有訂閱或判定根因。

AQI 的實際畫面明示「The device type is not supported temporarily」；七類 3062 只代表此固定版本／mapping 的實測結果。9b 的九類是在歡迎頁顯示「Unable to use the current network」，尚未配對，不能據此判定裝置類型不支援。映射、極性與單位差異見 [entity-mapping-limitations.md](entity-mapping-limitations.md)。

歷史證據保留：早期 [校準 01](../evidence/2026-12-05-entity-types/app-calibration-01.json) 的三類因 relay 未送出公告而報 3007；[校準 02](../evidence/2026-12-05-entity-types/app-calibration-02.json) 的十類因來源 HTTP 路由失敗在 App 前 gate 停止。它們不是類型不支援證據，也未被本表覆寫。各列的 JSON `attempt_history` 同時保留舊輪次與目前採用輪次；native 原始失敗／重測另見 [retests.json](../evidence/2026-12-05-entity-types/native/retests.json)。

截止上述時間，主線回報 [13 / 47530710193](https://github.com/WOOWTECH/smartlife-matter-lab/actions/runs/47530710193)（head 前綴 `f72`）執行中；[bridge7 / 47533095696](https://github.com/WOOWTECH/smartlife-matter-lab/actions/runs/47533095696)（head `59fb741213cc42565ea07f03452f82f20f94fcfb`）等待中。兩輪尚未計入矩陣。bridge7 同時改成 bridge topology 並延長反向觀察至 10／30 秒，是兩項變更，不能當成單一根因隔離實驗。待結果與畫面審閱完成後再更新分類，保留歷史引用。

以上均為官方 HA Demo 實體的軟體實驗室結果，沒有實體手機、實體裝置、供應商帳號或遠端／雲端控制的驗收主張。
