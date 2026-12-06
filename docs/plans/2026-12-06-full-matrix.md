# 2026-12-06 全面實測補強：新增輸入、預設行為差異與驗證範圍

這份文件說明 12-06 為「26 類全面實測」補上的測試工具與實驗開關。它不是驗收結果；所有 CI 結果仍保留原始 failure／NOT_ACCEPTED 規則，失敗與未測不覆寫。

## 目的

12-06 的盤點（[26 類結果表](../entity-results.md)）發現最大的缺口是測試範圍：「10 次重複、重啟、交錯」三項測試從未接到 26 類流程（26 類 × 3 項全部未測），橋接路徑只測了 7 類，另有感測器反向的觀察窗太短、部分面板控件辨識不到、清理驗證有缺口。這個分支補上工具與實驗開關，讓每一類、每條路徑都能產出「通過／失敗／阻擋」的證據。

## 新增與放寬的 workflow 輸入

所有新輸入的預設值都維持原行為；`workflow_dispatch` 輸入共 12 個（GitHub 上限 25）。

| 輸入 | 預設 | 作用 | 限制 |
| --- | --- | --- | --- |
| `climate_variant` | `baseline` | 溫控器 fixture 變體：`minimal`、`no_onoff`、`no_humidity`、`no_auto`、`rac_fan`、`initial_heat` | 需 `profiles=climate`；變體結果獨立列出，不取代原結果 |
| `light_variant` | `baseline` | 彩色燈 ColorControl 組成：`ct_only`、`hs_only`、`xy_only`、`hs_ct`（用來查 RGB 類 3062 是否與特性組成有關） | 只能單一 `light_rgb`／`light_rgbw`／`light_rgbww` |
| `extended_suite` | `false` | 基本開關通過後，再做 10 次重複、App 重啟、hub 重啟、6 次交錯 | 只限 standalone；每次最多 2 類（`light_onoff`、`light_ct`、`switch`、`light_dimmable`）；每個案例的探測上限延長 1200 秒 |
| `reverse_window` | `10,30` | HA→App 反向觀察的取樣秒數 | 可選 `10,30,60` 或 `10,30,60,90` |
| `matter_subscribe_trace`（放寬） | `false` | 觀察 SubscribeRequest 路徑 | 單一 `fan` 或 `lock`、standalone、且 `ha_service_audit=true` |
| `bridge_child_discovery` | `false` | bridge 拓撲下，子卡標籤不在已審查清單時，仍只點一次閘道頁上唯一的子卡，並在 case 結果留下 `bridge_child_discovery`（`label`、`label_reviewed:false`、`method`、`source_capture`）；之後對該面板不做任何 App 輸入（控件一律 `NOT_TESTED_CONTROL_NOT_IDENTIFIED`，再開啟／Done／視覺定位改成 `unreviewed_discovery_panel_input_refused`）；控制類只做 HA→App 反向觀察（HA 寫入＋截圖、App 輸入 0），功能狀態為 `UNREVIEWED_DISCOVERY_REVERSE_OBSERVATION_ONLY_REQUIRES_VISUAL_REVIEW`；終態對話仍先停；感測器類不變 | 只限 bridge（否則啟動前以 `BridgeChildDiscoveryRequiresBridge` 失敗）；單一或多 profile 皆可；7 個已審查 profile 仍要求標籤相符；標籤不得空白；含動作字詞（add、scan、log in、sign up、retry、cancel、confirm、done、next、skip、delete、remove、share、edit 等，整詞、不分大小寫）即拒絕；泛用導覽字（ok、home、gateway、smart、me、close、back、more、settings）只在整串相同時拒絕，所以 `Smart Plug`、`Home Sensor` 可接受 |
| `mapping_experiment` | `none` | hub 映射「降階繞道」實驗：配對前以 hub `PUT /api/entity-mappings/<bridge>/<entity>` 寫入 `matterDeviceType`（snake_case），再 `POST .../actions/refresh`，並由 `GET /api/matter/bridges/<id>/devices` 讀回實際裝置類型（寫入 `mapping-experiment-readback.json` 與 `matter-stack.json`），不符即 `MappingExperimentNotApplied`、不進 App。`workarounds_v1`：`valve`→`on_off_plugin_unit`（266，流程 `valve_as_plug`：先由 HA 開閥（`valve.open_valve`，零 App 輸入），再沿用 switch 的 App 開關定位先關後開，HA 預期 `closed`／`open`，最後 HA 關閥 `valve.close_valve` 觀察 App 顯示）；`light_rgb`／`light_rgbw`／`light_rgbww`→`color_temperature_light`（268，流程 `light_dimmable`，不做色溫／顏色步驟）；`smoke`／`carbon_monoxide`→`contact_sensor`（21，既有感測器流程，**僅診斷：不可宣稱支援煙霧／CO 警報**）。`rgb_as_dimmable`：三種 RGB 燈→`dimmable_light`（257，流程 `light_dimmable`）。case 與 batch 都寫 `mapping_experiment`（名稱、原 profile、覆寫、有效流程、讀回類型），case 另有 `variant_not_original_profile: true`；摘要表在 profile 後標示變體。cover 暫不納入 | 選了表外 profile、網域不符，或同時開 `light_variant`／`extended_suite`／`bridge_child_discovery`，在 `main()` 起手以 `MappingExperimentNotApplicable`／`MappingExperimentConflictsWithOtherExperiment` 失敗；不認得的值為 `UnknownMappingExperiment`；僅單一實驗室 |

## 預設路徑上仍存在的行為差異

下列差異即使不開任何新輸入也會發生，合併前必須明確接受：

1. **終態對話的分類**：功能階段遇到 Offline Device 或載入失敗（99999）對話時，現在會停止、不輸入任何東西、保留畫面，狀態為 `device_offline`／`panel_loading_failed_99999`；舊版會繼續往下走並記成 `NOT_TESTED_CONTROL_NOT_IDENTIFIED` 或 `FAIL_OR_REVIEW_REQUIRED`。
2. **輸出多了欄位**：batch 一律有 `climate_fixture_variant`、`reverse_sample_offsets`；每個 case 有 `cleanup_steps`；功能報告有 `reverse_sample_offsets`、`sample_offsets_requested`；新增狀態值 `stop_unverified`。只增不減。
3. **清理更嚴格**：每一步（程序終止、relay stop、stack stop）都會執行並各自記錄，某一步出錯不再跳過後面；`cleanup_verified` 多了「沒有程序終止錯誤」的條件，所以舊版會判為已驗證的情況，現在可能判為未驗證。
4. **證據解析容錯**：清理後的證據 JSON 損毀時，視為未驗證並記錄解析錯誤，不再讓整筆步驟紀錄被取代。
5. **系統「沒有回應」對話**：任何畫面擷取（起始流程與配對後的控制流程共用 `capture`）遇到畫面只有 Android 系統（套件 `android`）的「… isn't responding」對話時，現在會先回應再讓流程看畫面：一律按 Wait（以框架固定的 `android:id/aerr_wait` 認定，且必須同時有 `aerr_close`）；唯一例外是實驗室自己的「Pixel Launcher isn't responding」（標題必須完全相同，且 Close app 按鈕通過同樣檢查）改按 Close app，讓系統重啟啟動器——卡住的啟動器會在每次點擊後再次跳出對話，只按 Wait 治標不治本（12-06 第 2、4 次 CI 都因此整批失敗）。Smart Life 或其他 App 的對話絕不按 Close app。每個擷取最多回應 3 次，每個對話畫面另存為 `NN-anrK.xml`，擷取中繼資料多 `system_anr_dismissed`、報告多 `system_anr_dismissals`（只有真的回應過才會出現）；仍無法排除時照舊以 `ui_checkpoint_requires_review` 結束。沒有這個對話時流程與先前完全相同。
6. **App 自己的「Loading...」進度對話**：配對完成後，若畫面階層只剩 App 自己的模態進度對話（`progress_dialog_bar` 一個、`progress_dialog_message` 一個且文字為 `Loading...`，沒有其他畫面元素、沒有其他套件），現在視為「已識別的載入畫面」：只觀察、不輸入，沿用 `observe_identified_panel_loading_only`，最多等 90 秒，逾時為 `native_panel_not_identified_within_90s`。舊版把它當未知畫面，直接以 `unknown_post_fabric_ui_requires_review` 結束——12-06 第 5 次 CI 的 leak（bridge）案例就是這樣：階層只抓到進度對話，同一格的截圖其實已是載入完成的面板。其他情形不變。

`bridge_child_discovery`（12-06 第五階段）在預設 `false` 時無新增差異：`gateway_child_card` 回傳值、batch.json 與 case 欄位都與先前相同。

`mapping_experiment`（12-06 第五階段 E4）在預設 `none` 時無新增差異：`tests/check_mapping_experiment.py` 以父 commit 的腳本逐字比對 type_control 結果、batch.json、摘要與 run_case 結果。**降階結果不等於原類型支援**：例如 `valve` 以插座身分通過，只代表「降階繞道」可用，不能記為 valve 支援。

## 離線測試

在倉庫根目錄：

```
PYTHONDONTWRITEBYTECODE=1 python3 -B tests/check_<名稱>.py     # 每個 .py 各跑一次
node --test tests/<名稱>.mjs                                      # .mjs
```

本機結果：28 通過、0 失敗（含新增的 `check_bridge_child_discovery.py`、`check_system_anr_dialog.py`、`check_mapping_experiment.py`、`check_progress_dialog_loading.py`）；`check_dns_relay_modes.py`（缺 `zeroconf`）與 `check_lock_fixture_variant.py`（缺 `voluptuous`）在沒有這兩個套件的機器上無法執行，CI 會安裝。`check_light_fixture_variant.py` 可用環境變數 `HUB_BUNDLE` 指向本機的 hub `dist/backend/cli.js`，額外核對原始碼事實。

## 仍需要 CI 才能驗證的部分

- `extended_suite` 的 App 重啟後面板重新辨識、hub 重啟接線、程序終止出錯路徑（離線只覆蓋流程本身，不含真實 App 與程序）。
- 90 秒反向觀察窗的實際耗時（每案例約多 120 秒）。
- `light_variant`、`climate_variant` 在真實 HA 的讀回，以及 Matter 端與 Smart Life 的實際效果。
- cover 控件辨識依即時 PNG，回放測試只能證明「沒有圖時會拒絕」。
- `mapping_experiment` 的 hub 實際讀回類型、Smart Life 能否配對與控制降階後的裝置。

## 已知但尚未解決

- `light_dimmable` 的面板畫面上只看到 Switch，沒有亮度控件；`humidifier` 的面板是 Fan Mode，沒有濕度控件（不是 selector 缺口）。
- `matter_subscribe_trace` 只記錄 SubscribeRequest，看不到 Lock 指令本身。
- Fan Mode 恆為 Off 的原因尚未證實。
- 系統「沒有回應」對話只在畫面擷取時回應；若對話在「擷取之後、點擊之前」才跳出，該次點擊會被對話吃掉，該指令可能因逾時而失敗（要看證據才知道是不是這個原因）。「Close app」關掉啟動器後系統是否會把主畫面叫到前景，尚未在 CI 驗證。
- `valve_as_plug`：hub 的插座 OnOff 以 `state !== "off"` 判斷開啟，valve 永遠不會是 `off`，所以 `closed` 的閥門在 App 上仍顯示「開」（已讀 hub 原始碼，離線測試不模擬此行為，實際顯示要靠 CI 畫面）；因此流程先由 HA 開閥再從 App 關／開，預期 App→HA 可通過，但最後一步 HA 關閥後 App 預期仍顯示 On（與實際相反）；這是 hub 行為，實驗如實記錄，不修改。
- 變體或改映射即使通過，也只代表「變體」可行，不能說原本的 HA 實體可用；文件中必須分開列。
