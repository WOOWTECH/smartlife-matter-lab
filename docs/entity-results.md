**HA → Matter → Smart Life：26 類實測結果**

證據截止：2026-12-05 17:14:37 UTC。本版為 12-05 當時的採證快照：standalone、bridgechild7及單cover補測均已覆核，當時沒有待結果執行。12-06 另有風扇／門鎖接續（[resume](resume-diagnostics-2026-12-06.md)、[push-lock](push-lock-diagnostics-2026-12-06.md)），本表下方 fan／lock 列已補連結；app-matrix.json 保留 12-05 快照、不改寫。climate 於 12-06 再測三次，見 [climate 再測](climate-diagnostics-2026-12-06.md)。所有失敗／未測及清理缺口保留；完成採證不代表整套功能驗收通過。機器可讀版本為 [app-matrix.json](../evidence/2026-12-05-entity-types/app-matrix.json)。

**Native 26／26 類、155／155 個所選協議檢查通過。最新選定 standalone App 案例：26 類進入配對流程，17 類完成、8 類 3062、1 類無數字碼的一般失敗。** 選定案例均已驗證清理；暫時 fabric1 不能代替 App 完成配對。

互斥功能分類：有限範圍基本雙向已審閱 **4**（CT、onoff、switch、dimmable 的 on/off）；App 命令及反向數字有證據、但模式顯示矛盾 **2**（fan、humidifier）；解閂成功但上鎖逾時 **1**；感測器更新未證明 **5**；已配對但面板明示暫不支援 **5**；3062 **8**；一般配對失敗 **1**。合計 26，並非 26 類功能全部通過。

固定軟體：HA Core 2026.9.1、RiDDiX 2.1.0、Matter.js 0.18.0、Smart Life 7.2.3、Android API 35、guest。**選定 26 類的 App onboarding 都是 Canada。** 歷史 9b 九類為 United States of America；HA fixture country=TW 與 App 地區獨立。這裡記錄畫面所選國家，不推定後端機房地理位置。

| Profile／類型 | Native | Standalone App 配對 | Standalone 最新功能審閱 | 證據 |
| --- | --- | --- | --- | --- |
| `light_onoff` 開關燈 | 6 項通過 | 完成 | 本次單次 on/off 與反向已審閱 | [native](../evidence/2026-12-05-entity-types/native/results/light_onoff.json) · [App 13_main](../evidence/2026-12-05-entity-types/app-attempt-13-main.json) |
| `light_dimmable` 可調光燈 | 8 項通過 | 完成 | 基本 on/off 雙向通過；亮度未測 | [native](../evidence/2026-12-05-entity-types/native/results/light_dimmable.json) · [App target7_secondary](../evidence/2026-12-05-entity-types/app-target7-secondary.json) |
| `light_ct` 雙色溫燈 | 10 項通過 | 完成 | 本次 5 指令與反向已審閱 | [native](../evidence/2026-12-05-entity-types/native/results/light_ct.json) · [App ct](../evidence/2026-12-05-entity-types/reviewed-app-single-ct.json) |
| `light_rgb` RGB 全彩燈 | 10 項通過 | 3062，未完成 | App 3062，功能未執行 | [native](../evidence/2026-12-05-entity-types/native/results/light_rgb.json) · [App 9a](../evidence/2026-12-05-entity-types/app-attempt-9a.json) |
| `light_rgbw` RGBW 燈 | 10 項通過 | 3062，未完成 | App 3062，功能未執行 | [native](../evidence/2026-12-05-entity-types/native/results/light_rgbw.json) · [App 9a](../evidence/2026-12-05-entity-types/app-attempt-9a.json) |
| `light_rgbww` RGBWW 燈 | 10 項通過 | 3062，未完成 | App 3062，功能未執行 | [native](../evidence/2026-12-05-entity-types/native/results/light_rgbww.json) · [App 9a](../evidence/2026-12-05-entity-types/app-attempt-9a.json) |
| `cover` 窗簾 | 6 項通過 | 3062，未完成 | App 3062，功能未執行 | [native](../evidence/2026-12-05-entity-types/native/results/cover.json) · [App 9a](../evidence/2026-12-05-entity-types/app-attempt-9a.json) |
| `climate` 溫控器 | 7 項通過 | 3062，未完成（3062 前曾暫時 fabric1／commissioned=true，最終 0）；12-06 [#19](https://github.com/WOOWTECH/smartlife-matter-lab/actions/runs/47620185293) 再現 3062 | App 3062，功能未執行；App 控制未驗收（[12-06 再測](climate-diagnostics-2026-12-06.md)） | [native](../evidence/2026-12-05-entity-types/native/results/climate.json) · [App 9a](../evidence/2026-12-05-entity-types/app-attempt-9a.json) |
| `fan` 風扇 | 8 項通過 | 完成 | App 三命令→HA 跨輪皆成立；HA→App 反向數字四輪中兩輪正確（12-05 第 13 批停在 0、target7 正確；12-06 [47598540473](https://github.com/WOOWTECH/smartlife-matter-lab/actions/runs/47598540473) 的 Speed 為 0／0、[47617203060](https://github.com/WOOWTECH/smartlife-matter-lab/actions/runs/47617203060) 的 Speed 為 75／75 正確）；Fan Mode 全程 Off，原因未證 | [native](../evidence/2026-12-05-entity-types/native/results/fan.json) · [App target7_secondary](../evidence/2026-12-05-entity-types/app-target7-secondary.json) |
| `switch` 開關／插座 | 6 項通過 | 完成 | 本次基本 on/off 雙向通過（JSON 的 `full_profile_pass:true` 僅指此基本範圍，非 10 次／重啟／交錯驗收） | [native](../evidence/2026-12-05-entity-types/native/results/switch.json) · [App target7_main](../evidence/2026-12-05-entity-types/app-target7-main.json) |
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
| `lock` 門鎖 | 8 項通過 | 完成 | openable fixture：Unlock 解閂成功、Lock 30 秒逾時；12-06 二態 fixture [47617918941](https://github.com/WOOWTECH/smartlife-matter-lab/actions/runs/47617918941)：Unlock→unlocked、Lock 仍約 32.7 秒逾時 | [native](../evidence/2026-12-05-entity-types/native/results/lock.json) · [App target7_main](../evidence/2026-12-05-entity-types/app-target7-main.json) |
| `valve` 閥門 | 6 項通過 | 完成 | 面板明示暫不支援 | [native](../evidence/2026-12-05-entity-types/native/results/valve.json) · [App 13_additional](../evidence/2026-12-05-entity-types/app-attempt-13-additional.json) |
| `humidifier` 加濕器 | 8 項通過 | 完成 | App 電源／反向數值通過；模式矛盾、濕度 UI 未測 | [native](../evidence/2026-12-05-entity-types/native/results/humidifier.json) · [App target7_main](../evidence/2026-12-05-entity-types/app-target7-main.json) |

新 target retry run [47539317439](https://github.com/WOOWTECH/smartlife-matter-lab/actions/runs/47539317439)，head `74f8caf354f68b89c43a2400f82df1cfe7a32c65`，artifact 15941623021，ZIP SHA256 `5a89e5be665b139fb31ee20eb008f84de7ac3f5e17aaf1b7fdabe13cb94958a1`，23,188,566 bytes。404 個宣告 hash／7 cleanup 通過；[主線三類覆核](../evidence/2026-12-05-entity-types/app-target7-main.json)檢查 185 hash，[獨立四類覆核](../evidence/2026-12-05-entity-types/app-target7-secondary.json)檢查 219 hash。原始 CI failure／NOT_ACCEPTED 不改寫。

Switch：App 可見 Power 兩次造成 HA off→on→off；HA-only on/off 的 10／30 秒畫面均正確。Dimmable：同樣有基本 on/off 雙向證據，藍綠／灰色搖桿與 HA 對應；optional brightness 仍未識別、未點擊，不能稱調光通過。CT 僅原先 5 個 App 命令及反向，onoff 僅第 13 批單次基本雙向；四者都不是 10 次重複性、SL04 重啟或 SL05 交錯驗收。

Fan：App Low／Middle／Off 使 HA percentage 0→33→66→0；HA-only 75／0 在 10／30 秒的 Speed Setting 與 Current Speed 兩欄皆正確，但 HA on75 時 Fan Mode 仍高亮 Off。Humidifier：App Low／Off 可改 HA on／off，HA-only 33→60→off 的數字為 33／60／0，Fan Mode 卻一直 Off；濕度控件未識別，未送濕度 App 指令。兩類都只記錄部分功能，不能稱完整雙向成功；加濕器實際為 FanControl 映射。風扇反向數字在本輪正確，但第 13 批停在 0、12-06 run 47598540473 為 Off／0／0、run 47617203060 為 Off／75／75，四輪中兩輪數字正確，跨輪不穩定、原因未證。

Lock：可見 Unlock 造成 HA locked→open，屬 unlatch，不是 unlocked；下一次可見 Lock 點擊後 30 秒仍 open，實際 FAIL_TIMEOUT_30S。之後未執行 HA 反向，沒有重試或用 HA 補寫成功。這是本輪命令失敗，不能只保留先前已配對的較好摘要，也不能概括所有門鎖不支援。

Temperature：HA fixture 23.5／18.5 各自穩定，App 約 11／31 秒的兩組畫面仍顯示初始 21.50；App 內容像素相同，差異只在狀態列時間。Illuminance：10.png／XML 為無數字碼的 Failed to add the device，觀測 0/false→1/false→1/true→0/false，最後 fabric0、commissioned=false；沒有 functional 檔與兩值採樣。短暫 commissioned=true 不等於成功 App 配對，也不能改稱 3062。

第 13 批歷史仍完整保留：fan 短窗反向的兩欄都停在 0，dimmable 只完成 App on 後被未識別亮度中止；switch、lock、humidifier 當時只辨識控制、沒有操作。新結果取代這七類的所選值，舊成功、未測及失敗均留在 JSON `attempt_history`，不是靜默挑最好結果。[13 主線四類](../evidence/2026-12-05-entity-types/app-attempt-13-main.json)／[13 獨立九類](../evidence/2026-12-05-entity-types/app-attempt-13-additional.json)。

未被新 retry 取代的結果維持：valve、pressure、co2、pm25 面板明示 The device type is not supported temporarily；AQI 亦如此。HA 值改變不等於 App 顯示證據。Humidity 的第 13 批 XML 明示 3062，錯誤 PNG 未保存；曾 commissioned=true 後 fabric 歸零。所有 3062／面板不支援都只描述本固定實作與 App 場景，不泛化為同類 HA 或實體產品都不支援。

7c 的 contact／motion／presence 在兩值後維持同一畫面；leak 基準 HA off 已顯示 On，兩值後仍 On，PNG 差異僅狀態列。這四類 standalone 基準仍選 7c，當時末幀約在 HA 寫入後 7 秒。新 temperature 長窗仍未觀察到更新，也不能從零／非零 UDP 標頭推斷無訂閱；encrypted payload 未解碼，source 的 min2／max60 不是 App 實際協商值。見[映射與回報限制](entity-mapping-limitations.md)。

地區更正依 [onboarding-region-audit.json](../evidence/2026-12-05-entity-types/onboarding-region-audit.json) 的 61 組 XML／PNG 雜湊：CT 單輪 1、9a 9、7c 7、第 13 批 13、bridge7 7、target retry 7、bridgechild7 7、最後 cover 1 都是 Canada（52 個歷史案例）；9b 九類為 United States of America。先前全域 USA 說法已更正。9b 網路阻擋與第 13 批成功進面板之間，同時改了地區與 validation／preflight，不能歸因單一因素。未進 App 的原 target7 不假設地區；未審舊 legacy run 不在本次更正範圍。

其餘環境失敗也保留：[校準01](../evidence/2026-12-05-entity-types/app-calibration-01.json)的 relay 未公告造成 3007；[校準02](../evidence/2026-12-05-entity-types/app-calibration-02.json)的來源 HTTP 路由在 App 前 gate 停止；[9b](../evidence/2026-12-05-entity-types/app-attempt-9b.json)九類停歡迎頁網路門檻。這些不是類型不支援證據。Native 原始失敗／重測仍見 [retests.json](../evidence/2026-12-05-entity-types/native/retests.json)，本版沒有修改 native 結果。

原 [target7／47536864807](https://github.com/WOOWTECH/smartlife-matter-lab/actions/runs/47536864807) 為 BLOCKED_COMMON_LAB_PRECONDITION：只啟動 switch，在 wifi_before_app_failure 停止且清理成功，其餘六類未建 case，七類新功能均未測。[前置阻擋報告](../evidence/2026-12-05-entity-types/app-target7-precondition.json)保留 20,505-byte ZIP 與 14 個 hash。25 個 Wi-Fi 樣本皆未 validated；Node HTTPS 診斷在 GNU glibc lookup 回 EAI_AGAIN，沒有 HTTP 回應，不能稱 Android Bionic/netd 或 Smart Life DNS 故障。

Bridge 診斷另外統計，不混入 standalone 的 17／8／1。原 [bridge7／47533095696](https://github.com/WOOWTECH/smartlife-matter-lab/actions/runs/47533095696) 七類都加入 Gateway，但 collector 未點子卡：7／7 子功能 NOT_TESTED、10／30 秒反向零次，550 hash／7 cleanup 通過。[原 actuator](../evidence/2026-12-05-entity-types/app-bridge-actuators.json)／[原 binary](../evidence/2026-12-05-entity-types/app-bridge-binary.json)與全部歷史保留。

後續 [bridgechild7／47539369597](https://github.com/WOOWTECH/smartlife-matter-lab/actions/runs/47539369597) 已完成，head `74f8caf354f68b89c43a2400f82df1cfe7a32c65`，artifact 15943125040，ZIP SHA256 `176e9ec2e87bf1458725e5578d5a163979e0b38d653945e784e1e0d1f72e90ce`。341 宣告 hash 通過：actuator 覆核151、binary覆核190。**7／7 配對，完整功能通過0；清理已驗證6，未驗證1（leak）。** 本輪加入單次可見子卡導航及較長觀察，不取代 standalone 基準。[三類 actuator 報告](../evidence/2026-12-05-entity-types/app-bridgechild-actuators.json)／[四類 binary 報告](../evidence/2026-12-05-entity-types/app-bridgechild-binary.json)。

| Bridgechild profile | 實際子功能證據 | 未證明／停止點 | 清理 |
| --- | --- | --- | --- |
| `light_rgb` | 進 RGB 面板並點一次可見 Power | 30 個 HA 樣本仍 off，FAIL_TIMEOUT_30S；指令窗目標 UDP 標頭0，原因未定；顏色／亮度／反向未跑 | 已驗證 |
| `cover` | 已進面板，實圖有上下箭頭、暫停、位置 Slider | 舊 collector 未識別，零功能 tap／HA 反向；屬採集器缺口 | 已驗證 |
| `climate` | 導航後 14.xml 明示 Loading failed.(99999)、Retry | 無14.png；錯誤為 XML 證據，舊頂層 privacy 圖不是終態；未 Retry／未跑功能。12-06 #21 重測同樣 99999，且有 PNG（見下） | 已驗證 |
| `contact` | HA on/off 後各10／30秒分別 On／Off，兩態更新可見 | 磁鐵靠近／分離與 door 開閉極性有語意疑點，不是完整感測器正確性通過 | 已驗證 |
| `motion` | 導航後13.xml為 Offline Device | router password 說明被誤判登入表單；無13.png，功能未跑 | 已驗證 |
| `presence` | 最後 HA off 後 Close→Open，10／30秒一致 | 初始 HA off 與 HA on 三張完整PNG hash相同；on方向未證明，Close/Open語意未定 | 已驗證 |
| `leak` | 已加入 Gateway，最後保存 Done 成功頁 | dumpsys window15秒逾時；無子導航／functional，guest relay清理未驗證 | **未驗證** |

Contact 初始 HA off 的13圖先顯示 On，14圖才穩定 Off；之後兩次 HA fixture 寫入才分別產生 On／Off，初始延遲不可省略。Pinned door mapping 為 HA on/open→Matter BooleanState false、HA off/closed→true；面板磁鐵近／遠方向不能直接當成正確實體開／閉。Presence 基準 off 已顯示 Close，on 後不變，最後 off 才顯示 Open；不能只取最後兩組值宣稱雙向完整通過。兩類反向期間 App inputs 都為0；UDP非零不揭示加密attribute／subscription內容。

[清理覆核](../evidence/2026-12-05-entity-types/bridgechild-cleanup-review.json)保留原始 `BLOCKED_PREVIOUS_PROFILE_CLEANUP` 與 leak `cleanup=false`。Leak HA／Hub 的 case host stop 已exit0；guest report缺relay結束及ADB reverse移除驗證。Workflow最後fallback自身failure，relay stop非零先raise，未走到其後host stop；這不取消較早host已停的證據。Emulator kill遭TCP5554 Connection refused、job記錄終止adb PID，都不能證明guest relay PID已消失。**不得宣稱七類都清理成功。**

Bridge7、bridgechild7、9a、7c onboarding 都是Canada。RGB／cover／climate有standalone3062與bridge配對成功的觀察差異，但不能宣稱完整子功能成功或根因已定。Gateway的Online device:0 item不證明reachable=false；[另一次fresh bridge實讀](../evidence/2026-12-05-entity-types/bridge-reachability-native.json)的cover／contact reachable=true，也不能解釋App標籤根因。

Climate 12-06 增補（[詳細](climate-diagnostics-2026-12-06.md)、[摘要 JSON](../evidence/2026-12-06-climate/climate-runs-2026-12-06.json)）：standalone [#19／47620185293](https://github.com/WOOWTECH/smartlife-matter-lab/actions/runs/47620185293) 第二次 3062，49 hash、終態 15.png、fabric 1→0、HA 服務／狀態事件 0、清理已驗證；兩次一致不等於根因。bridge [#20／47620744482](https://github.com/WOOWTECH/smartlife-matter-lab/actions/runs/47620744482) 因 LabDefaultWifiTransportNotObservedBeforeApp 在 App 啟動前停止（BLOCKED_COMMON_LAB_PRECONDITION、18 hash、清理通過），屬環境前置失敗，不算 App 結果、不併入 bridge 統計。bridge 重測 [#21／47626403410](https://github.com/WOOWTECH/smartlife-matter-lab/actions/runs/47626403410) 前置通過、配對成功（fabric 1、commissioned=true），Gateway 子卡 mts150 點開後 15／16.png 皆為 Loading failed.(99999)，未點 Retry，功能 0 項、HA 事件 0、54 hash、清理已驗證。99999 兩次重現不等於根因；climate 的 App 控制仍未驗收。#21 的 14.png 同樣顯示 Online device:0 item；12-05 同一 bridge run 中面板可載入的 RGB、窗簾子卡也是 0 item，所以這個標籤本身不能解釋 99999。

最後單cover bridge [47545652795](https://github.com/WOOWTECH/smartlife-matter-lab/actions/runs/47545652795) 已完成，head `0e59ee046dbc227a52944411737e28bee5eda1f6`，artifact15943084271，ZIP SHA256 `467bdd69a4ffe5ba3e1249c181ef24ecaf57a89aeff5b964a98489147d701642`，3,354,245 bytes。46宣告hash及本case清理驗證通過；實際03PNG/XML為Canada。此處為最新cover橋接診斷 **OFFLINE_DEVICE_NOT_RUN**，原standalone3062與bridgechild collector gap都保留歷史。[最後cover覆核](../evidence/2026-12-05-entity-types/app-cover-followup.json)。

12圖為Added successfully／Done，13圖為Gateway，單次可見子卡導航後，**14PNG及XML明確顯示Offline Device對話覆蓋窗簾面板**。Router password為說明文字，沒有credential field；新frame guard已在真App停止並保留該畫面。Open／close／stop／position／HA反向全部未跑，功能commands與HA service writes皆0；**新cover selector未進入，不能稱已完成App操作驗證**。Fixture回播通過與實際功能成功分開記錄，不繞過離線對話，也不據此泛化所有窗簾不支援。

本case的host stop、guest process exit及ADB reverse移除均有驗證；這不能補證先前bridgechild leak relay清理成功。12-05 當時的矩陣 `pending_not_evaluated=[]`，當時所有既定執行已有結果；12-06 的後續執行（含 climate）另見各診斷頁；此審閱未查詢或派送CI。**採證已整理完成，功能未測、命令失敗與語意疑點仍依原始證據保留。**

以上皆為官方 HA Demo 類實體的軟體實驗室結果，不包含實體手機／設備、個人供應商帳號、HAOS、遠端／雲端控制驗收主張。
