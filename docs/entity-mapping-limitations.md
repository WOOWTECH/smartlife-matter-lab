# 26 類實體的 Matter 映射與解讀限制

本頁依 2026-12-05 的 [26 項 native 結果／155 checks](../evidence/2026-12-05-entity-types/native/summary.json) 與 pinned RiDDiX 2.1.0 原始 bundle 整理。環境為 HA Core 2026.9.1 官方 Demo 類實體、Matter.js 0.18.0、Node v22.23.5；每項是單實體 standalone 節點的真實 Matter 配對與選定指令／回報測試。致動器使用 HA native services；感測器使用限定 sensor／binary_sensor 的 fixture 注入。

這些結果不等於 Smart Life 已支援 26 類，也不代表實體設備、認證、完整功能或可靠度驗收。App 的配對、控制與畫面需要各自的實際證據；App 顯示名稱也不能取代 Descriptor。原始失敗與重測原因保留於 [retests.json](../evidence/2026-12-05-entity-types/native/retests.json)。

下表是功能端點實際讀回的 DeviceType，`r` 為 revision；另有共通 Root Node `0x0016 r5`。連結直接指向各項最終結果。

| Profile／原始結果 | 實際 Matter DeviceType | ID／revision | 解讀重點 |
|---|---|---|---|
| [light_onoff](../evidence/2026-12-05-entity-types/native/results/light_onoff.json) | On/Off Light | 0x0100 r4 | 電源 |
| [light_dimmable](../evidence/2026-12-05-entity-types/native/results/light_dimmable.json) | Dimmable Light | 0x0101 r4 | 電源、亮度 |
| [light_ct](../evidence/2026-12-05-entity-types/native/results/light_ct.json)、[light_rgb](../evidence/2026-12-05-entity-types/native/results/light_rgb.json)、[light_rgbw](../evidence/2026-12-05-entity-types/native/results/light_rgbw.json)、[light_rgbww](../evidence/2026-12-05-entity-types/native/results/light_rgbww.json) | Extended Color Light | 0x010D r5 | CT 也使用此型別；色彩及白色通道限制見下文 |
| [cover](../evidence/2026-12-05-entity-types/native/results/cover.json) | Window Covering | 0x0202 r7 | 升降位置／停止雙向；不代表傾斜等所有指令已測 |
| [climate](../evidence/2026-12-05-entity-types/native/results/climate.json) | Thermostat | 0x0301 r7 | 本 fixture 是溫控器；模式／設定溫度，不是 Room Air Conditioner。server clusters 3／513／516／6／1029／29：依原始碼推導，HA `supported_features=387` 的 turn on／off 會加入 OnOff（6），`current_humidity=40` 會加入 RelativeHumidityMeasurement（1029），沒有 FanControl；這些組合與 FeatureMap 未被原 7 項檢查完整讀回（[來源審查摘要](../evidence/2026-12-06-climate/source-review-summary.json)） |
| [fan](../evidence/2026-12-05-entity-types/native/results/fan.json) | Fan | 0x002B r5 | 電源、百分比速度；不代表所有風扇模式 |
| [humidifier](../evidence/2026-12-05-entity-types/native/results/humidifier.json) | Fan | 0x002B r5 | 百分比代表目標濕度，並非實際風速 |
| [switch](../evidence/2026-12-05-entity-types/native/results/switch.json) | On/Off Plug-in Unit | 0x010A r5 | 插座式開關映射 |
| [lock](../evidence/2026-12-05-entity-types/native/results/lock.json) | Door Lock | 0x000A r4 | 本實驗設定 lockWithoutPin；含解閂語意，見原始結果 |
| [valve](../evidence/2026-12-05-entity-types/native/results/valve.json) | Water Valve | 0x0042 r1 | 本 fixture 僅驗證開／關，沒有比例開度驗收 |
| [temperature](../evidence/2026-12-05-entity-types/native/results/temperature.json) | Temperature Sensor | 0x0302 r3 | TemperatureMeasurement |
| [humidity](../evidence/2026-12-05-entity-types/native/results/humidity.json) | Humidity Sensor | 0x0307 r3 | RelativeHumidityMeasurement；與 humidifier 不同 |
| [illuminance](../evidence/2026-12-05-entity-types/native/results/illuminance.json) | Light Sensor | 0x0106 r4 | 照度採對數編碼 |
| [pressure](../evidence/2026-12-05-entity-types/native/results/pressure.json) | Pressure Sensor | 0x0305 r3 | 本 fixture 單位 hPa |
| [co2](../evidence/2026-12-05-entity-types/native/results/co2.json)、[pm25](../evidence/2026-12-05-entity-types/native/results/pm25.json)、[air_quality](../evidence/2026-12-05-entity-types/native/results/air_quality.json) | Air Quality Sensor | 0x002C r1 | 濃度與 AQI 類別分屬不同 attribute／cluster |
| [contact](../evidence/2026-12-05-entity-types/native/results/contact.json)、[leak](../evidence/2026-12-05-entity-types/native/results/leak.json) | Contact Sensor | 0x0015 r2 | 相同型別但極性不同；leak 本次不是 Water Leak Detector |
| [motion](../evidence/2026-12-05-entity-types/native/results/motion.json)、[presence](../evidence/2026-12-05-entity-types/native/results/presence.json) | Occupancy Sensor | 0x0107 r4 | 兩者皆映射 occupancy.occupied |
| [smoke](../evidence/2026-12-05-entity-types/native/results/smoke.json)、[carbon_monoxide](../evidence/2026-12-05-entity-types/native/results/carbon_monoxide.json) | Smoke/CO Alarm ＋ Power Source | 0x0076 r2 ＋ 0x0011 r1 | 分別讀 smokeState／coState；附加電源型別也在 Descriptor 中 |

**二態值不能一律當作「開＝true」。** `contact` 的 HA door `on`／開門 → `BooleanState.stateValue=false`，關門 → `true`；RiDDiX 明確使用反相。`leak` 的 HA moisture `on`／有水 → `true`，乾燥 → `false`，沒有反相。雖然兩項都叫 Contact Sensor，App 若套用門磁文字，仍須對照實際濕／乾狀態判讀。程式另有 Water Leak Detector override，但原 26 項沒有啟用或驗證它。`motion`／`presence` 是 `occupied=true/false`；`smoke`／`carbon_monoxide` 分別實測警報欄位 `1/0`，不代表實體告警功能已驗證。

**加濕器的目標值走 FanControl。** `humidifier` 的 `FanControl.percentSetting` 對應 HA `humidity`：Matter 寫 60 → HA 目標濕度 60%；HA 設 30 → Matter 百分比 30。這個端點另有 RelativeHumidityMeasurement `0x0405`，來源為 `current_humidity`，是目前濕度測量，不是目標設定；本映射沒有獨立濕度設定點 cluster。App 若顯示風扇速度控件，不能據此宣稱它已有原生加濕器面板。

**RGBW／RGBWW 沒有獨立白色通道控件。** 本映射將色彩轉為共用 ColorControl，Matter 色彩命令送 HA `hs_color`，不提供獨立 W／CW／WW 控制。原測試驗證 HS 命令，以及 HA `[0,0,255,0]`／`[0,0,255,0,0]` 回傳的藍色色相；白色分量皆為 0，未驗證非零白色混色或白色通道還原。`light_ct` 雖也宣告 Extended Color Light，features 為 XY＋CT；RGB／RGBW／RGBWW 再加 HS。即使改成 HA XY 模式，pinned 程式仍會加入 HS，不能當作已驗證的「XY 無 HS」變體。

數值感測器的實測轉換如下；App 應按單位／枚舉解碼，不能直接比較畫面數字與原始 attribute：

| Profile | HA 兩次輸入 | Matter 實際讀值與語意 |
|---|---|---|
| temperature | 23.5、18.5 °C | `measuredValue` 2350、1850；0.01 °C |
| humidity | 55、35 %RH | `measuredValue` 5500、3500；0.01 %RH |
| illuminance | 500、50 lx | `measuredValue` 26991、16991；`round(10000 × log10(lx) + 1)`，不是 26991／16991 lx |
| pressure | 1020、990 hPa | `measuredValue` 1020、990；hPa 等同 0.1 kPa，不能標作 1020／990 Pa |
| co2 | 800、500 ppm | CO₂ concentration `measuredValue` 800、500 |
| pm25 | 35、10 µg/m³ | PM2.5 concentration `measuredValue` 35、10 |
| air_quality | AQI 125、40 | `AirQuality.airQuality` 3＝Moderate、1＝Good；不是保留原始 AQI 125／40 |

AQI 的 pinned 分類門檻為 ≤50／≤100／≤150／≤200／≤300／其餘，對應 Good／Fair／Moderate／Poor／VeryPoor／ExtremelyPoor；本次只實測 125 與 40。氣壓程式會將已識別單位換成 hPa，但本次只測 hPa；不宣稱所有單位或邊界通過。照度程式對低於 1 lx 回 0，並限制有效編碼上限；這些邊界也未由兩點測試涵蓋。

鎖的 `unlockDoor` 在本 fixture 映射為 HA `open`（解閂），與 `unlocked` 原始狀態有別；不能只用字串不相等判定命令失效。窗簾採 HA 開啟百分比與 Matter 關閉百分比互補：HA 80% ↔ Matter 2000（20.00% 關閉），HA 40% ↔ 6000。

來源追溯：已核對 26 份結果與 [SHA256SUMS](../evidence/2026-12-05-entity-types/native/SHA256SUMS)。以下行號均指實際使用的 `home-assistant-matter-hub/dist/backend/cli.js`，不是可能變動的上游 HEAD：

| pinned bundle 行號 | 內容 |
|---|---|
| 186553–186567、186912–186940 | door 反相與 moisture 的非反相 Contact Sensor 映射 |
| 188287–188426 | 加濕器 FanControl 目標濕度與目前濕度測量 |
| 189921–189958、190044–190131 | 色彩轉換、強制 XY＋CT、色彩模式加入 HS |
| 191024–191078 | AQI → AirQuality 枚舉 |
| 176200–176227、192791–192808 | 氣壓轉 hPa |
| 192247–192269 | 照度對數編碼與邊界 |

Bundle SHA256：`ac9599b1e45272181184a46e5a3a2dc72d8896601d34ceedc2253e8faaacfa82`。

後續 [三類單實體 bridge 原生對照](../evidence/2026-12-05-entity-types/bridge-topology-native.json) 是另一組拓撲證據，保留原 26 項 standalone 結果；它同樣不是 Smart Life 成功證據。

**訂閱回報間隔與 native 證據範圍（2026-12-05 唯讀來源核對）。** RiDDiX 的共用 `matterSubscriptionOptions()` 設定為 `minInterval=2s`、`maxInterval=60s`、`randomizationWindow=0`（pinned bundle 第 180654–180659 行，使用處 180757、180855）。這是伺服器設定，不是已觀察到的 Smart Life 協商值；沒有找到這四種二態感測器專用的「至少等待 60 秒」限制。

Matter.js 收到屬性變更就安排 dirty report；實際最早時間為 `lastUpdateTime + SubscribeRequest.minIntervalFloor`，並考慮 deferral，再合併等待約 50ms。來源為 `@matter/node/src/node/server/ServerSubscription.ts` 第 241–246、359–382、450–477 行。因此 `maxInterval=60s` 不代表變更一律等 60 秒；Smart Life 實際請求的 floor、訂閱路徑與是否建立訂閱仍未知，**30 秒不能當成已保證足夠的觀察上界**。僅憑 7c 短窗零 UDP，不能斷言沒有訂閱或確定延遲根因。

[native harness](../scripts/entity_protocol_matrix.mjs) 第 81 行使用 `endpoint.stateOf()` 本地快取，第 335–339 行在 HA 寫入後每約 150ms 檢查快取；不是每次發送 fresh ReadRequest。第 99 行的 `getStateOf()` 用於 Descriptor。Matter.js `CommissioningClient.ts` 第 342–345 行預設啟用 `autoSubscribe`，`NetworkClient.ts` 第 169–211 行建立 sustained subscription；但初始化 read／訂閱初始報告也能更新快取，既有結果未逐筆記錄更新來源。這支持獨立 controller 路徑可觀察 HA 變更，**不代表 Smart Life push 已通過，也不代表全部 155 項都是 push 測試**。

本段來源指紋：

| 固定來源 | SHA256 |
|---|---|
| RiDDiX 2.1.0 `home-assistant-matter-hub/dist/backend/cli.js` | `ac9599b1e45272181184a46e5a3a2dc72d8896601d34ceedc2253e8faaacfa82` |
| Matter.js 0.18.0 `@matter/node/src/node/server/ServerSubscription.ts` | `aa717c968018150e2a80662fa3c9a05a24800ee6ece2ab66df86c59aa225470b` |
