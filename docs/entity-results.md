**HA → Matter → Smart Life：26 類實測結果**

證據截止：2026-12-05 15:39:19 UTC。已納入 CT、9a、9b、7c 與第13批的完成證據；保留舊輪次，僅更新各類目前採用結果。機器可讀版本為 [app-matrix.json](../evidence/2026-12-05-entity-types/app-matrix.json)。

**native：26／26 類、155／155 個所選協議檢查通過。真正 App：26 類已實際進入配對流程，17 類完成配對、8 類出現3062、1類一般配對失敗（無數字碼）。** 暫時fabric1不等於App完成配對；目前選定26個案例均已驗證清理。

互斥功能分類：基本雙向可行性已審閱 **2**（CT與onoff，各有嚴格範圍）、App方向通過但反向未證明 **1**（fan）、僅App on部分通過 **1**（dimmable）、可見控制未實測 **3**、感測器反向未證明 **5**、已配對但面板明示暫不支援 **5**、3062拒絕 **8**、一般配對失敗 **1**；合計26。

固定環境：HA Core2026.9.1、RiDDiX home-assistant-matter-hub2.1.0、Matter.js0.18.0、Smart Life7.2.3、Android API35、guest、單實體standalone。App onboarding實際地區為 **United States of America**；HA fixture country=TW不代表App地區。

| Profile／類型 | Native | App配對 | 功能審閱 | 證據 |
| --- | --- | --- | --- | --- |
| `light_onoff` 開關燈 | 6項通過 | 完成 | 本次單次 on/off 與反向已審閱 | [native](../evidence/2026-12-05-entity-types/native/results/light_onoff.json) · [App 13_main](../evidence/2026-12-05-entity-types/app-attempt-13-main.json) |
| `light_dimmable` 可調光燈 | 8項通過 | 完成 | App on 通過；亮度未辨識，off／反向未測 | [native](../evidence/2026-12-05-entity-types/native/results/light_dimmable.json) · [App 13_main](../evidence/2026-12-05-entity-types/app-attempt-13-main.json) |
| `light_ct` 雙色溫燈 | 10項通過 | 完成 | 本次 5 指令與反向已審閱 | [native](../evidence/2026-12-05-entity-types/native/results/light_ct.json) · [App ct](../evidence/2026-12-05-entity-types/reviewed-app-single-ct.json) |
| `light_rgb` RGB 全彩燈 | 10項通過 | 3062，未完成 | App 3062，功能未執行 | [native](../evidence/2026-12-05-entity-types/native/results/light_rgb.json) · [App 9a](../evidence/2026-12-05-entity-types/app-attempt-9a.json) |
| `light_rgbw` RGBW 燈 | 10項通過 | 3062，未完成 | App 3062，功能未執行 | [native](../evidence/2026-12-05-entity-types/native/results/light_rgbw.json) · [App 9a](../evidence/2026-12-05-entity-types/app-attempt-9a.json) |
| `light_rgbww` RGBWW 燈 | 10項通過 | 3062，未完成 | App 3062，功能未執行 | [native](../evidence/2026-12-05-entity-types/native/results/light_rgbww.json) · [App 9a](../evidence/2026-12-05-entity-types/app-attempt-9a.json) |
| `cover` 窗簾 | 6項通過 | 3062，未完成 | App 3062，功能未執行 | [native](../evidence/2026-12-05-entity-types/native/results/cover.json) · [App 9a](../evidence/2026-12-05-entity-types/app-attempt-9a.json) |
| `climate` 溫控器 | 7項通過 | 3062，未完成 | App 3062，功能未執行 | [native](../evidence/2026-12-05-entity-types/native/results/climate.json) · [App 9a](../evidence/2026-12-05-entity-types/app-attempt-9a.json) |
| `fan` 風扇 | 8項通過 | 完成 | App Low/Middle/Off 通過；反向未觀察到 | [native](../evidence/2026-12-05-entity-types/native/results/fan.json) · [App 13_main](../evidence/2026-12-05-entity-types/app-attempt-13-main.json) |
| `switch` 開關／插座 | 6項通過 | 完成 | 已辨識 Power 候選，實際控制未測 | [native](../evidence/2026-12-05-entity-types/native/results/switch.json) · [App 13_additional](../evidence/2026-12-05-entity-types/app-attempt-13-additional.json) |
| `temperature` 溫度 | 4項通過 | 完成 | HA 兩值後仍顯示 21.50，反向未證明 | [native](../evidence/2026-12-05-entity-types/native/results/temperature.json) · [App 13_main](../evidence/2026-12-05-entity-types/app-attempt-13-main.json) |
| `humidity` 濕度 | 4項通過 | 3062，未完成 | App 3062，功能未執行 | [native](../evidence/2026-12-05-entity-types/native/results/humidity.json) · [App 13_additional](../evidence/2026-12-05-entity-types/app-attempt-13-additional.json) |
| `illuminance` 照度 | 4項通過 | 一般失敗，無數字碼 | 一般配對失敗，無數字碼，功能未測 | [native](../evidence/2026-12-05-entity-types/native/results/illuminance.json) · [App 13_additional](../evidence/2026-12-05-entity-types/app-attempt-13-additional.json) |
| `pressure` 氣壓 | 4項通過 | 完成 | 面板明示暫不支援，未顯示量測值 | [native](../evidence/2026-12-05-entity-types/native/results/pressure.json) · [App 13_additional](../evidence/2026-12-05-entity-types/app-attempt-13-additional.json) |
| `co2` 二氧化碳 | 4項通過 | 完成 | 面板明示暫不支援，未顯示量測值 | [native](../evidence/2026-12-05-entity-types/native/results/co2.json) · [App 13_additional](../evidence/2026-12-05-entity-types/app-attempt-13-additional.json) |
| `pm25` PM2.5 | 4項通過 | 完成 | 面板明示暫不支援，未顯示量測值 | [native](../evidence/2026-12-05-entity-types/native/results/pm25.json) · [App 13_additional](../evidence/2026-12-05-entity-types/app-attempt-13-additional.json) |
| `air_quality` 空氣品質分類 | 4項通過 | 完成 | 面板明示暫不支援 | [native](../evidence/2026-12-05-entity-types/native/results/air_quality.json) · [App 7c](../evidence/2026-12-05-entity-types/app-attempt-7c.json) |
| `contact` 門窗接觸 | 4項通過 | 完成 | 兩值畫面未證明同步 | [native](../evidence/2026-12-05-entity-types/native/results/contact.json) · [App 7c](../evidence/2026-12-05-entity-types/app-attempt-7c.json) |
| `motion` 動作 | 4項通過 | 完成 | 兩值畫面未證明同步 | [native](../evidence/2026-12-05-entity-types/native/results/motion.json) · [App 7c](../evidence/2026-12-05-entity-types/app-attempt-7c.json) |
| `presence` 存在 | 4項通過 | 完成 | 兩值畫面未證明同步 | [native](../evidence/2026-12-05-entity-types/native/results/presence.json) · [App 7c](../evidence/2026-12-05-entity-types/app-attempt-7c.json) |
| `leak` 漏水 | 4項通過 | 完成 | 兩值畫面未證明同步 | [native](../evidence/2026-12-05-entity-types/native/results/leak.json) · [App 7c](../evidence/2026-12-05-entity-types/app-attempt-7c.json) |
| `smoke` 煙霧 | 4項通過 | 3062，未完成 | App 3062，功能未執行 | [native](../evidence/2026-12-05-entity-types/native/results/smoke.json) · [App 7c](../evidence/2026-12-05-entity-types/app-attempt-7c.json) |
| `carbon_monoxide` 一氧化碳 | 4項通過 | 3062，未完成 | App 3062，功能未執行 | [native](../evidence/2026-12-05-entity-types/native/results/carbon_monoxide.json) · [App 7c](../evidence/2026-12-05-entity-types/app-attempt-7c.json) |
| `lock` 門鎖 | 8項通過 | 完成 | 已辨識 Lock/Unlock 候選，控制未測 | [native](../evidence/2026-12-05-entity-types/native/results/lock.json) · [App 13_additional](../evidence/2026-12-05-entity-types/app-attempt-13-additional.json) |
| `valve` 閥門 | 6項通過 | 完成 | 面板明示暫不支援 | [native](../evidence/2026-12-05-entity-types/native/results/valve.json) · [App 13_additional](../evidence/2026-12-05-entity-types/app-attempt-13-additional.json) |
| `humidifier` 加濕器 | 8項通過 | 完成 | Fan Mode 面板可見，控制未測 | [native](../evidence/2026-12-05-entity-types/native/results/humidifier.json) · [App 13_additional](../evidence/2026-12-05-entity-types/app-attempt-13-additional.json) |

CT只涵蓋本次5個App指令（on、亮度、暖色、冷色、off）與HA反向亮度／色溫on、再off。第13批onoff新增單次雙向基本可行性：App on/off造成HA相反轉態，HA-only on/off各兩張新圖呈現對應搖桿外觀。兩者均不代表10次重複性、SL04重啟或SL05交錯驗收。原始CI failure／NOT_ACCEPTED保留。

第13批fan的Low/Middle/Off確實使HA percentage 0→33→66→0，無HA補寫；HA-only 75→0的四張圖卻一直Off、Speed Setting0/Current Speed0，因此僅App→HA通過。temperature的HA23.5/18.5已改變，四張App圖仍21.50。dimmable只完成App on→HA on/brightness180，原collector找不到亮度後便在off／反向前停止；不能據此宣稱App沒有亮度功能。來源：[主線四類覆核](../evidence/2026-12-05-entity-types/app-attempt-13-main.json)。

第13批switch、lock、humidifier完成配對，但collector未送出控制輸入。已有據可辨識底部Power、Lock/Unlock、Fan Mode Low/Off；這只是後續可實測selector。humidifier實際映射為Fan，不能稱已提供原生濕度設定UI。valve、pressure、co2、pm25實際面板明示「The device type is not supported temporarily」。pressure1020/990、co2800/500、pm2535/10的HA轉態不是App數值顯示證據。來源：[獨立九類覆核](../evidence/2026-12-05-entity-types/app-attempt-13-additional.json)。

humidity在14.xml明示3062，錯誤PNG未保存；曾commissioned=true後fabric歸零。illuminance在10–22.xml與22.png顯示一般「Failed to add the device」，沒有數字錯誤碼；曾fabric1、71個Matter UDP標頭但未觀察到commissioned=true，最終fabric0。兩者都未進功能collector，不能把缺少functional檔誤當感測器採集器漏測。

7c的contact、motion、presence在HA兩值之間維持相同畫面；leak基準HA off已顯示On，兩值後也仍On，PNG差異僅狀態列。7c與第13批反向末幀約在HA寫入開始後7秒，尚非新10／30秒窗。零目標UDP與靜止畫面不能單獨證明無訂閱或判定根因；source中的min2/max60預設不代表App實際協商值。詳見[映射與回報限制](entity-mapping-limitations.md)。

8類3062與5類面板暫不支援都只描述固定App、guest地區與本輪mapping，不能概括全部同類HA或實體裝置。AQI、leak、humidifier等須按實際Matter映射解讀，不可只按HA名稱推論。

歷史仍保留：[校準01](../evidence/2026-12-05-entity-types/app-calibration-01.json)的relay未公告造成3007；[校準02](../evidence/2026-12-05-entity-types/app-calibration-02.json)因來源HTTP路由在App前gate停止；[9b](../evidence/2026-12-05-entity-types/app-attempt-9b.json)九類歡迎頁網路阻擋。這些不是類型不支援證據，第13批更新也不抹去它們。JSON各列`attempt_history`保留舊outcome、先前選定結果與source SHA；native原始失敗／重測見[retests.json](../evidence/2026-12-05-entity-types/native/retests.json)。

第13批run [47530710193](https://github.com/WOOWTECH/smartlife-matter-lab/actions/runs/47530710193)，head `f72e4b9201fceb475d7d9b49aff68e0f461746e3`，artifact15939376491，ZIP SHA256 `ad6e1cfefc8e942e7371157a330796dda960723e6a810e0097f8f73e6db8e0e4`，36,574,709bytes。全691個宣告hash及13類cleanup已核對；兩份覆核與原始資料引用雜湊收錄於矩陣。

截至本快照，主線回報[bridge7／47533095696](https://github.com/WOOWTECH/smartlife-matter-lab/actions/runs/47533095696)（head `59fb741213cc42565ea07f03452f82f20f94fcfb`）active；[target7／47536864807](https://github.com/WOOWTECH/smartlife-matter-lab/actions/runs/47536864807)（head前綴`236778a`）pending。兩輪均未計入結果。bridge7同時改bridge topology與10／30秒反向窗，不能視為單一根因隔離；target7包含switch、lock、humidifier、dimmable、fan、temperature、illuminance，以可見selector、optional覆蓋缺口及長窗採證。排程狀態來自主線回報，未另查CI。

以上為官方HA Demo實體的軟體實驗室結果，沒有實體手機、實體裝置、個人供應商帳號、HAOS或遠端／雲端控制驗收主張。
