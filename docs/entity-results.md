**HA → Matter → Smart Life：26 類實測結果**

證據截止：2026-12-05 16:42:06 UTC。本版納入已覆核 target retry 七類，保留原 13 批與前置阻擋歷史；bridgechild7 仍在執行，尚未計入結果。機器可讀版本為 [app-matrix.json](../evidence/2026-12-05-entity-types/app-matrix.json)。

**Native 26／26 類、155／155 個所選協議檢查通過。最新選定 standalone App 案例：26 類進入配對流程，17 類完成、8 類 3062、1 類無數字碼的一般失敗。** 選定案例均已驗證清理；暫時 fabric1 不能代替 App 完成配對。

互斥功能分類：有限範圍基本雙向已審閱 **4**（CT、onoff、switch、dimmable 的 on/off）；App 命令及反向數字有證據、但模式顯示矛盾 **2**（fan、humidifier）；解閂成功但上鎖逾時 **1**；感測器更新未證明 **5**；已配對但面板明示暫不支援 **5**；3062 **8**；一般配對失敗 **1**。合計 26，並非 26 類功能全部通過。

固定軟體：HA Core 2026.9.1、RiDDiX 2.1.0、Matter.js 0.18.0、Smart Life 7.2.3、Android API 35、guest。**選定 26 類的 App onboarding 都是 Canada。** 歷史 9b 九類為 United States of America；HA fixture country=TW 與 App 地區獨立。這裡記錄畫面所選國家，不推定後端機房地理位置。

| Profile／類型 | Native | App 配對 | 最新功能審閱 | 證據 |
| --- | --- | --- | --- | --- |
| `light_onoff` 開關燈 | 6 項通過 | 完成 | 本次單次 on/off 與反向已審閱 | [native](../evidence/2026-12-05-entity-types/native/results/light_onoff.json) · [App 13_main](../evidence/2026-12-05-entity-types/app-attempt-13-main.json) |
| `light_dimmable` 可調光燈 | 8 項通過 | 完成 | 基本 on/off 雙向通過；亮度未測 | [native](../evidence/2026-12-05-entity-types/native/results/light_dimmable.json) · [App target7_secondary](../evidence/2026-12-05-entity-types/app-target7-secondary.json) |
| `light_ct` 雙色溫燈 | 10 項通過 | 完成 | 本次 5 指令與反向已審閱 | [native](../evidence/2026-12-05-entity-types/native/results/light_ct.json) · [App ct](../evidence/2026-12-05-entity-types/reviewed-app-single-ct.json) |
| `light_rgb` RGB 全彩燈 | 10 項通過 | 3062，未完成 | App 3062，功能未執行 | [native](../evidence/2026-12-05-entity-types/native/results/light_rgb.json) · [App 9a](../evidence/2026-12-05-entity-types/app-attempt-9a.json) |
| `light_rgbw` RGBW 燈 | 10 項通過 | 3062，未完成 | App 3062，功能未執行 | [native](../evidence/2026-12-05-entity-types/native/results/light_rgbw.json) · [App 9a](../evidence/2026-12-05-entity-types/app-attempt-9a.json) |
| `light_rgbww` RGBWW 燈 | 10 項通過 | 3062，未完成 | App 3062，功能未執行 | [native](../evidence/2026-12-05-entity-types/native/results/light_rgbww.json) · [App 9a](../evidence/2026-12-05-entity-types/app-attempt-9a.json) |
| `cover` 窗簾 | 6 項通過 | 3062，未完成 | App 3062，功能未執行 | [native](../evidence/2026-12-05-entity-types/native/results/cover.json) · [App 9a](../evidence/2026-12-05-entity-types/app-attempt-9a.json) |
| `climate` 溫控器 | 7 項通過 | 3062，未完成 | App 3062，功能未執行 | [native](../evidence/2026-12-05-entity-types/native/results/climate.json) · [App 9a](../evidence/2026-12-05-entity-types/app-attempt-9a.json) |
| `fan` 風扇 | 8 項通過 | 完成 | App 三命令／反向數值通過；模式仍 Off | [native](../evidence/2026-12-05-entity-types/native/results/fan.json) · [App target7_secondary](../evidence/2026-12-05-entity-types/app-target7-secondary.json) |
| `switch` 開關／插座 | 6 項通過 | 完成 | 本次基本 on/off 雙向通過 | [native](../evidence/2026-12-05-entity-types/native/results/switch.json) · [App target7_main](../evidence/2026-12-05-entity-types/app-target7-main.json) |
| `temperature` 溫度 | 4 項通過 | 完成 | 兩值約 11／31 秒仍 21.50，更新未觀察到 | [native](../evidence/2026-12-05-entity-types/native/results/temperature.json) · [App target7_secondary](../evidence/2026-12-05-entity-types/app-target7-secondary.json) |
| `humidity` 濕度 | 4 項通過 | 3062，未完成 | App 3062，功能未執行 | [native](../evidence/2026-12-05-entity-types/native/results/humidity.json) · [App 13_additional](../evidence/2026-12-05-entity-types/app-attempt-13-additional.json) |
| `illuminance` 照度 | 4 項通過 | 一般失敗，無數字碼 | 一般配對失敗，無數字碼，功能未測 | [native](../evidence/2026-12-05-entity-types/native/results/illuminance.json) · [App target7_secondary](../evidence/2026-12-05-entity-types/app-target7-secondary.json) |
| `pressure` 氣壓 | 4 項通過 | 完成 | 面板明示暫不支援，未顯示量測值 | [native](../evidence/2026-12-05-entity-types/native/results/pressure.json) · [App 13_additional](../evidence/2026-12-05-entity-types/app-attempt-13-additional.json) |
| `co2` 二氧化碳 | 4 項通過 | 完成 | 面板明示暫不支援，未顯示量測值 | [native](../evidence/2026-12-05-entity-types/native/results/co2.json) · [App 13_additional](../evidence/2026-12-05-entity-types/app-attempt-13-additional.json) |
| `pm25` PM2.5 | 4 項通過 | 完成 | 面板明示暫不支援，未顯示量測值 | [native](../evidence/2026-12-05-entity-types/native/results/pm25.json) · [App 13_additional](../evidence/2026-12-05-entity-types/app-attempt-13-additional.json) |
| `air_quality` 空氣品質分類 | 4 項通過 | 完成 | 面板明示暫不支援 | [native](../evidence/2026-12-05-entity-types/native/results/air_quality.json) · [App 7c](../evidence/2026-12-05-entity-types/app-attempt-7c.json) |
| `contact` 門窗接觸 | 4 項通過 | 完成 | 兩值畫面未證明同步 | [native](../evidence/2026-12-05-entity-types/native/results/contact.json) · [App 7c](../evidence/2026-12-05-entity-types/app-attempt-7c.json) |
| `motion` 動作 | 4 項通過 | 完成 | 兩值畫面未證明同步 | [native](../evidence/2026-12-05-entity-types/native/results/motion.json) · [App 7c](../evidence/2026-12-05-entity-types/app-attempt-7c.json) |
| `presence` 存在 | 4 項通過 | 完成 | 兩值畫面未證明同步 | [native](../evidence/2026-12-05-entity-types/native/results/presence.json) · [App 7c](../evidence/2026-12-05-entity-types/app-attempt-7c.json) |
| `leak` 漏水 | 4 項通過 | 完成 | 兩值畫面未證明同步 | [native](../evidence/2026-12-05-entity-types/native/results/leak.json) · [App 7c](../evidence/2026-12-05-entity-types/app-attempt-7c.json) |
| `smoke` 煙霧 | 4 項通過 | 3062，未完成 | App 3062，功能未執行 | [native](../evidence/2026-12-05-entity-types/native/results/smoke.json) · [App 7c](../evidence/2026-12-05-entity-types/app-attempt-7c.json) |
| `carbon_monoxide` 一氧化碳 | 4 項通過 | 3062，未完成 | App 3062，功能未執行 | [native](../evidence/2026-12-05-entity-types/native/results/carbon_monoxide.json) · [App 7c](../evidence/2026-12-05-entity-types/app-attempt-7c.json) |
| `lock` 門鎖 | 8 項通過 | 完成 | Unlock 解閂成功；Lock 30 秒逾時 | [native](../evidence/2026-12-05-entity-types/native/results/lock.json) · [App target7_main](../evidence/2026-12-05-entity-types/app-target7-main.json) |
| `valve` 閥門 | 6 項通過 | 完成 | 面板明示暫不支援 | [native](../evidence/2026-12-05-entity-types/native/results/valve.json) · [App 13_additional](../evidence/2026-12-05-entity-types/app-attempt-13-additional.json) |
| `humidifier` 加濕器 | 8 項通過 | 完成 | App 電源／反向數值通過；模式矛盾、濕度 UI 未測 | [native](../evidence/2026-12-05-entity-types/native/results/humidifier.json) · [App target7_main](../evidence/2026-12-05-entity-types/app-target7-main.json) |

新 target retry run [47539317439](https://github.com/WOOWTECH/smartlife-matter-lab/actions/runs/47539317439)，head `74f8caf354f68b89c43a2400f82df1cfe7a32c65`，artifact 15941623021，ZIP SHA256 `5a89e5be665b139fb31ee20eb008f84de7ac3f5e17aaf1b7fdabe13cb94958a1`，23,188,566 bytes。404 個宣告 hash／7 cleanup 通過；[主線三類覆核](../evidence/2026-12-05-entity-types/app-target7-main.json)檢查 185 hash，[獨立四類覆核](../evidence/2026-12-05-entity-types/app-target7-secondary.json)檢查 219 hash。原始 CI failure／NOT_ACCEPTED 不改寫。

Switch：App 可見 Power 兩次造成 HA off→on→off；HA-only on/off 的 10／30 秒畫面均正確。Dimmable：同樣有基本 on/off 雙向證據，藍綠／灰色搖桿與 HA 對應；optional brightness 仍未識別、未點擊，不能稱調光通過。CT 僅原先 5 個 App 命令及反向，onoff 僅第 13 批單次基本雙向；四者都不是 10 次重複性、SL04 重啟或 SL05 交錯驗收。

Fan：App Low／Middle／Off 使 HA percentage 0→33→66→0；HA-only 75／0 在 10／30 秒的 Speed Setting 與 Current Speed 兩欄皆正確，但 HA on75 時 Fan Mode 仍高亮 Off。Humidifier：App Low／Off 可改 HA on／off，HA-only 33→60→off 的數字為 33／60／0，Fan Mode 卻一直 Off；濕度控件未識別，未送濕度 App 指令。兩類都只記錄部分功能，不能稱完整雙向成功；加濕器實際為 FanControl 映射。

Lock：可見 Unlock 造成 HA locked→open，屬 unlatch，不是 unlocked；下一次可見 Lock 點擊後 30 秒仍 open，實際 FAIL_TIMEOUT_30S。之後未執行 HA 反向，沒有重試或用 HA 補寫成功。這是本輪命令失敗，不能只保留先前已配對的較好摘要，也不能概括所有門鎖不支援。

Temperature：HA fixture 23.5／18.5 各自穩定，App 約 11／31 秒的兩組畫面仍顯示初始 21.50；App 內容像素相同，差異只在狀態列時間。Illuminance：10.png／XML 為無數字碼的 Failed to add the device，觀測 0/false→1/false→1/true→0/false，最後 fabric0、commissioned=false；沒有 functional 檔與兩值採樣。短暫 commissioned=true 不等於成功 App 配對，也不能改稱 3062。

第 13 批歷史仍完整保留：fan 短窗反向的兩欄都停在 0，dimmable 只完成 App on 後被未識別亮度中止；switch、lock、humidifier 當時只辨識控制、沒有操作。新結果取代這七類的所選值，舊成功、未測及失敗均留在 JSON `attempt_history`，不是靜默挑最好結果。[13 主線四類](../evidence/2026-12-05-entity-types/app-attempt-13-main.json)／[13 獨立九類](../evidence/2026-12-05-entity-types/app-attempt-13-additional.json)。

未被新 retry 取代的結果維持：valve、pressure、co2、pm25 面板明示 The device type is not supported temporarily；AQI 亦如此。HA 值改變不等於 App 顯示證據。Humidity 的第 13 批 XML 明示 3062，錯誤 PNG 未保存；曾 commissioned=true 後 fabric 歸零。所有 3062／面板不支援都只描述本固定實作與 App 場景，不泛化為同類 HA 或實體產品都不支援。

7c 的 contact／motion／presence 在兩值後維持同一畫面；leak 基準 HA off 已顯示 On，兩值後仍 On，PNG 差異僅狀態列。這四類 standalone 基準仍選 7c，當時末幀約在 HA 寫入後 7 秒。新 temperature 長窗仍未觀察到更新，也不能從零／非零 UDP 標頭推斷無訂閱；encrypted payload 未解碼，source 的 min2／max60 不是 App 實際協商值。見[映射與回報限制](entity-mapping-limitations.md)。

地區更正依 [onboarding-region-audit.json](../evidence/2026-12-05-entity-types/onboarding-region-audit.json) 的 53 組 XML／PNG 雜湊與七批代表圖：CT 單輪 1、9a 9、7c 7、第 13 批 13、bridge7 7、target retry 7 都是 Canada（44 個歷史案例）；9b 九類為 United States of America。先前全域 USA 說法已更正。9b 網路阻擋與第 13 批成功進面板之間，同時改了地區與 validation／preflight，不能歸因單一因素。未進 App 的原 target7 不假設地區；未審舊 legacy run 不在本次更正範圍。

其餘環境失敗也保留：[校準01](../evidence/2026-12-05-entity-types/app-calibration-01.json)的 relay 未公告造成 3007；[校準02](../evidence/2026-12-05-entity-types/app-calibration-02.json)的來源 HTTP 路由在 App 前 gate 停止；[9b](../evidence/2026-12-05-entity-types/app-attempt-9b.json)九類停歡迎頁網路門檻。這些不是類型不支援證據。Native 原始失敗／重測仍見 [retests.json](../evidence/2026-12-05-entity-types/native/retests.json)，本版沒有修改 native 結果。

原 [target7／47536864807](https://github.com/WOOWTECH/smartlife-matter-lab/actions/runs/47536864807) 為 BLOCKED_COMMON_LAB_PRECONDITION：只啟動 switch，在 wifi_before_app_failure 停止且清理成功，其餘六類未建 case，七類新功能均未測。[前置阻擋報告](../evidence/2026-12-05-entity-types/app-target7-precondition.json)保留 20,505-byte ZIP 與 14 個 hash。25 個 Wi-Fi 樣本皆未 validated；Node HTTPS 診斷在 GNU glibc lookup 回 EAI_AGAIN，沒有 HTTP 回應，不能稱 Android Bionic/netd 或 Smart Life DNS 故障。

Bridge 是獨立診斷，絕不混入 standalone 的 17／8／1 統計。已完成 [bridge7／47533095696](https://github.com/WOOWTECH/smartlife-matter-lab/actions/runs/47533095696)：7／7 配對 Matter Gateway Fallback，但 7／7 子功能 NOT_TESTED、10／30 秒反向 0 次；collector 未點入唯一可見子卡片。主線核對 550 hash／7 cleanup，binary 獨立核對 314。[三類 actuator](../evidence/2026-12-05-entity-types/app-bridge-actuators.json)／[四類 binary](../evidence/2026-12-05-entity-types/app-bridge-binary.json)。

Bridge7、9a、7c onboarding 都是 Canada。RGB／cover／climate 確有 standalone 3062 與 bridge 配對成功的觀察差異，但尚無子功能成功或根因證明。Gateway 的 Online device: 0 item 與子卡片 caption 不能替代 Descriptor 或證明 reachable=false；[另一次 fresh bridge 實讀](../evidence/2026-12-05-entity-types/bridge-reachability-native.json)的 cover／contact reachable=true，也不能解釋先前 App 標籤根因。

截至本快照，主線回報 [bridgechild7／47539369597](https://github.com/WOOWTECH/smartlife-matter-lab/actions/runs/47539369597) **仍 active**，head `74f8caf354f68b89c43a2400f82df1cfe7a32c65`。它加入單次可見 child-card 導覽與較長觀察，尚無本表採用的結果；本次審閱未查詢或派送 CI。**本版是中間快照，不宣告整輪工作完成。**

以上皆為官方 HA Demo 類實體的軟體實驗室結果，不包含實體手機／設備、個人供應商帳號、HAOS、遠端／雲端控制驗收主張。
