# climate 溫控器 Smart Life 再測（2026-12-06）

本頁整理 12-06 對 `climate.lab_thermostat`（HA 軟體溫控器 fixture）的三次真正 App 執行。全部是 GitHub 託管 Android API 35 模擬器、Smart Life 7.2.3 訪客模式的軟體實驗室結果（有啟動 App 的 #19、#21 onboarding 國家為 Canada；#20 沒有啟動 App）；實體手機、HAOS、實體溫控器／冷氣皆未驗收。**climate 在 Smart Life 的控制測試仍為「未驗收」**：三次都沒有進入可操作的溫控面板，功能指令 0 項。

三次的 head 皆為 `f8665d91527ba929e8c6319c4b854e7cbf7aa83b`，沒有修改程式碼或 fixture。整理後的機器可讀摘要見 [climate-runs-2026-12-06.json](../evidence/2026-12-06-climate/climate-runs-2026-12-06.json)（以下「欄位」均指該檔 `runs[]` 內的欄位，括號內為原始 artifact 檔名）。

| Run | 拓撲 | 結果 | fabric 時間線 | HA 事件（服務／狀態） | 清理 |
| --- | --- | --- | --- | --- | --- |
| [#19／47620185293](https://github.com/WOOWTECH/smartlife-matter-lab/actions/runs/47620185293) | standalone | Error 3062「This Matter device is not supported.」 | 0→1→1（commissioned=true）→0 | 0／0 | 已驗證 |
| [#20／47620744482](https://github.com/WOOWTECH/smartlife-matter-lab/actions/runs/47620744482) | bridge | App 啟動前環境前置停止，不是 App 結果 | 只有 0 | 0／0 | 已驗證 |
| [#21／47626403410](https://github.com/WOOWTECH/smartlife-matter-lab/actions/runs/47626403410) | bridge | 配對成功；子卡 mts150 面板 Loading failed.(99999) | 0→1→1（commissioned=true） | 0／0 | 已驗證 |

## #19 standalone：第二次 3062

- `app_pairing=failed_app_error_3062`、`pairing_confirmed=false`（`entity-types/batch.json` cases[0]）。
- 終態畫面為 `smartlife-guest/15.png`，SHA256 `3c5536f3…922d20f5`（欄位 `captures_png_sha256["15.png"]`），已直接查看：Error 3062 與 Add again／Report Issue，未點擊。同目錄 `smartlife.png` 是 App 啟動時的隱私權對話框，不是終態。
- `fabric_timeline_epoch`（`matter-observations.jsonl`）：fabric 曾到 1 且 commissioned=true，約 16 秒後回到 0；與 12-05 的 9a 一樣是 3062 前的暫時 fabric（[app-attempt-9a.json](../evidence/2026-12-05-entity-types/app-attempt-9a.json) climate 的 `fabric_history`：最大 1、曾 commissioned=true、最終 0）。暫時 fabric 不能代替 App 完成配對。
- 終態 `matter-network-host.json` 在同一主機、埠 15540 列出兩筆 commissionable 服務：DT=769（Thermostat，discriminator 4056）與 DT=116（Robotic Vacuum Cleaner，discriminator 3399）。DT=116 那筆在 App 啟動時的轉播中不存在【驗】；依原始碼推論它是 fabric 歸 0 後節點重置的結果【推】。現有證據不支持它是 3062 的原因，理由與限制見下方〈終態的 DT=116 記錄〉。
- `declared_evidence_sha256_count=49`；ZIP SHA256 `eda74310…5e7dc4`（欄位 `zip_sha256`）。
- 兩次獨立 runner 的 standalone 都得到 3062（9a＝12-05、#19＝12-06），結果一致，**但一致不等於根因已定位**。

## #20 bridge：被環境前置擋住

- `batch_status=BLOCKED_COMMON_LAB_PRECONDITION`、`lab_precondition_error=LabDefaultWifiTransportNotObservedBeforeApp`；`android.smart_life_app=installed`（只安裝、未啟動），配對、控制、反向同步皆為 `not_run`（`android-report.json`）。
- `wifi_samples`（`wifi-state.json`）：25 筆樣本中 `ready` 為 0 筆、`wifi_validated` 為 0 筆（Wi-Fi 全程沒有通過網路驗證）；唯一一筆 `active_validated=true` 是第 1 筆，當時作用中的是行動網路（`active_cellular=true`、`active_wifi=false`），不是 Wi-Fi。根因未證明。
- `declared_evidence_sha256_count=18`；ZIP SHA256 `a9ed40ec…ae20f31`；清理已驗證。
- 這是環境前置失敗，**不算 App 失敗，也不併入 bridge 診斷統計**。12-05 原 target7 也曾發生同類 Wi-Fi 前置停止。

## #21 bridge 重測：配對成功、面板 99999

- Wi-Fi 前置通過：`wifi_samples` 5 筆皆 `wifi_validated=true`、`ready=true`（連續 2 筆 ready 後才啟動 App）。
- `app_pairing=app_completion_and_commissioned_node_observed`、`pairing_confirmed=true`；手動碼配對（`smartlife-guest/report.json` 的整體 `status=ui_probe_error` 是面板載入失敗後的停止狀態，不影響 `pairing_confirmed`）。`12.png` 顯示「1 device(s) added successfully／Matter Gateway Fallback／Added successfully」。
- `14.png`：Gateway 頁、「Online device: 0 item」、唯一子卡 **mts150**（溫控器圖示）。點開子卡一次後，`15.png`（狀態列 8:15）與 `16.png`（8:16）皆為「Loading failed. Please try again later.(99999)」＋ Retry，**未點 Retry**；收集器在步驟 16 以 `stop_visible_panel_failure_without_input` 停止。注意 15.xml 沒有任何文字標籤（被分類為載入中），99999 文字是在 16.xml 與兩張 PNG 中確認；PNG 已直接查看。
- `fabric_timeline_epoch`：0→1→1（commissioned=true），到收集結束仍為 1；之後由清理流程停止容器（`final_cleanup_all_verified=true`）。
- HA 被動稽核全程 subscribed，`call_service=0`、`state_changed=0`；`functional={}`，功能測試 0 項。
- `declared_evidence_sha256_count=54`；ZIP SHA256 `a1338de9…c2142`（欄位 `zip_sha256`，3,375,730 bytes）。
- 與 12-05 bridgechild7 一致：當時子卡同為 mts150，14.xml 為 Loading failed.(99999)，但沒有 PNG（[app-bridgechild-actuators.json](../evidence/2026-12-05-entity-types/app-bridgechild-actuators.json)）。

## 目前可以與不能下的結論

- 「環境前置失敗」已不能解釋 bridge 路徑：#21 前置通過仍得到 99999。
- 99999 在兩次獨立 runner 上重現，**但重現不等於根因**；只有兩個樣本，暫時性雲端錯誤也尚未完全排除。
- standalone（3062）與 bridge（配對成功、面板 99999）的行為不同，但兩者是否同一成因未證明。
- 同一個 12-05 bridge run（47539369597）中，RGB、窗簾、門窗、存在感測器的子卡面板都能載入，只有 climate 是 99999（[app-bridgechild-actuators.json](../evidence/2026-12-05-entity-types/app-bridgechild-actuators.json) 的 `profiles[].result`、[app-bridgechild-binary.json](../evidence/2026-12-05-entity-types/app-bridgechild-binary.json) 的 `profiles[].reviewed_status`；motion 另有 Offline Device 對話框，是不同現象）。所以 99999 較像與 climate 的裝置描述有關，而不是 bridge 路徑整體失效；這是觀察，不是根因。Gateway 頁的 `Online device: 0 item` 在這些子卡都出現，包括面板能載入的 RGB 與窗簾，因此它不能解釋 99999。
- 測試裝置 VID/PID 為開發用 0xFFF1／0x8000（DNS-SD TXT `VP=65521+32768`）。「mts150 是雲端產品目錄的後備範本名稱」只是推測，未證實。
- Tuya 公開的 Matter 支援裝置類型清單是韌體 SDK 清單，**不等於** Smart Life 對第三方溫控器提供可用面板。
- 實體溫控器、冷氣（Room Air Conditioner 0x0072）、使用者登入帳號與其他國家設定均未測。
- standalone 失敗案例終態 DNS-SD 的第二筆 DT=116 記錄：現有證據不支持它是 3062 的原因（它不在 App 啟動時的廣告中；依原始碼推論是失敗後節點重置的結果，未直接觀察；見下一節），不能用來解釋 3062。

## 終態的 DT=116 記錄：現有證據不支持它是 3062 的原因

#19 的終態 DNS-SD 有兩筆 commissionable 記錄（見上方 #19 一節），12-05 的多個 standalone 失敗案例也有同樣現象。這曾被懷疑是「兩筆記錄並存而干擾 App 配對」。跨輪核對後，現有證據不支持這個假設：App 啟動時的廣告只有一筆，DT=116 只在 App 啟動之後才見到（出現時間的上下界見本節「未證實的部分」）。下表整理自 [dt116-crosstab-2026-12-06.json](../evidence/2026-12-06-climate/dt116-crosstab-2026-12-06.json)：85 個有 `matter-network-host.json` 的案例目錄（只掃維護者本機各輪 artifact 解壓目錄；公開倉庫 `evidence/` 內另有 1 份位元組相同的複本不重複計入，若計入為 86 個、未啟動 App 24 個，結論不變），其中 62 個有啟動 App 配對（本接手任務自己的複本不算）。

| 62 個 App 案例 | 個數 |
| --- | --- |
| 有 DT=116 記錄，fabric 序列 0→1→0 | 11 |
| 無 DT=116，fabric 升到 1 後維持 | 48 |
| 無 DT=116，從未出現 fabric（3007） | 3 |
| 有 DT=116 但 fabric 序列不同，或 fabric 0→1→0 但沒有 DT=116 | 0 |

（fabric 序列判讀時略過 `fabric_count=null` 的取樣列；11 個案例中 illuminance（entity-app-13）與 carbon_monoxide（entity-app-7c）的原始序列是 0→1→null→0。）

- 23 個沒有啟動 App 的案例都沒有 DT=116 記錄；bridge（DT=14）的 16 個 App 案例也都沒有。
- 有轉播資料的 59 個 App 案例（其餘 3 個是沒有轉播的 3007），App 啟動前的 guest 轉播（`android-report.json` 的 `dns_relay_before_app`、`dns_relay_at_launch`）都只有 1 筆 commissionable 記錄（lab 轉播是一筆服務一個封包：85 個案例目錄中有 `dns_relay` 欄位的 82 個，逐一核對 `packet_count == sum(service_counts)` 全部成立）。所以 **App 啟動時的廣告只有一筆**【驗】；DT=116 那筆是 App 啟動之後才見到的【驗】，是否晚於 fabric 歸 0 沒有直接觀察【推】，因為配對期間沒有 DNS-SD 快照。
- 11 個有 DT=116 的案例，兩筆記錄的 discriminator 全都不同；其中 9 個是 3062，另 2 個是 illuminance 的 `real_setup_code_submitted_not_confirmed`、`failed_app_pairing_reason_unknown`。
- 【推】機制，只靠讀原始碼（行號對應的 `dist/backend/cli.js` 為 SHA256 `ac9599b1…aacfa82` 的那一份，完整值見 [entity-compatibility-notes.md](entity-compatibility-notes.md)〈3062 的來源與對照限制〉）：RiDDiX 2.1.0 的 server-mode 節點建立時預設廣告 DT=116（`ServerModeServerNode` 建構子，行 180841 起，取自 `RoboticVacuumCleanerDevice` 的 `deviceType: 116`，行 171989），之後才由 `updateAdvertisedDeviceType`（行 180947，原始碼註解寫著 default is vacuum）改成實體類型；這個呼叫只在實體結構或識別資訊改變時才會再次執行（行 204060、204135）。matter.js 0.18.0 的 `CommissioningServer`（行 113442 起）在節點沒有 fabric、沒有 session 時呼叫 `endpoint.erase()`（`#resetWhenIdle`，行 113523）；但 hub 在行 178491 設定 `server.eraseOnline = () => this.resetAfterLastFabric()`，節點上線時 `erase()` 改走它（`eraseNode`，行 180820），實際路徑是 `resetAfterLastFabric`（行 178940）→ `runFactoryReset`（行 178908 起）：停止 bridge、`factoryResetNode`（行 180827，erase 並更新 root unique id）、再 `start()`。discriminator 設為 -1 時由 `CommissioningServer.initialize` 隨機產生（行 113452），與「兩筆記錄的 discriminator 全都不同」相容。因此 fabric 回到 0 之後，節點可能以預設的 DT=116 與新的 discriminator 重新廣告，與終態觀察相符。重置重啟後是否會再次呼叫 `updateAdvertisedDeviceType`（決定重新廣告的是 DT=116 還是實體類型）沒有追 `lastServerNodeIdentity` 的生命週期，未查證。
- 未證實的部分：(1) DT=116 記錄最早出現的時間：證據只能界定在 App 啟動時的轉播（只有 1 筆）到清理時的轉播之間；配對期間沒有 DNS-SD 快照，所以「在 fabric 歸 0 之後才出現」是推論。9 個可計算的案例中，清理時的轉播晚於 fabric 回到 0 約 0.41～2.45 秒（另 2 個案例序列含 null，無法計算），與「歸 0 後重置」相符，但沒有排除「配對中就已出現」。(2) hub 日誌不在 artifact 內，重置事件本身未直接觀察；fabric 是被 App 移除還是 fail-safe 逾時，證據沒有區分。
- 實務影響：(1) lab 的 DNS-SD 監聽器不處理服務移除，終態聯集不能用來推斷 App 配對當時的廣告內容，要看 `dns_relay_before_app`；(2) discriminator 已改變，3062 之後同一組手動碼能否原樣重試，未驗證。
- 這條線索目前**不足以解釋 3062**，也無法解釋為什麼 climate、cover、RGB 燈、濕度、照度、煙霧、一氧化碳失敗，而其他類型成功；3062 根因仍未定位。

## 前團隊靜態審查（未跑 CI、未操作 App）

[source-review-summary.json](../evidence/2026-12-06-climate/source-review-summary.json) 摘錄前團隊對 RiDDiX bundle 的審查：

- 實際 native 描述：Thermostat 769 rev7，server clusters 3／513／516／6／1029／29。
- 原始碼推導：HA `supported_features=387`（target temperature 1＋range 2＋turn off 128＋turn on 256）會產生 OnOff cluster 6；`current_humidity=40` 會加入 RelativeHumidityMeasurement 1029；沒有 FanControl。原 native 7 項檢查沒有完整讀回必要屬性或 FeatureMap。
- 假設排序：H1（standalone 與 bridge 子卡的產品／DeviceType 後備目錄或面板路由不同）優先；H2（額外 OnOff）、H3（額外濕度量測）、H4（Heat／Cool／Auto 能力組合）、H5（初始 Off／設定值微調）均暫緩，無強因果證據。
- 建議原文：先做同 head 的 bridge 對照（#21 已完成，結果為 99999）；不要只憑原始碼候選就改 fixture、VID/PID、屬性或環境；沒有可安全辨識的實際面板前不送功能指令。

## 證據保存

三個 artifact 依 workflow 設定保留 7 天，預計 2026-12-13 到期。整包 ZIP 已另存於維護者的本機任務目錄，並核對 SHA256 與上表 `zip_sha256` 相同（#21 另與 GitHub 標示的 artifact digest 相同）。本 repo 只收錄 [整理後摘要與雜湊](../evidence/2026-12-06-climate/SHA256SUMS)，不收錄 PNG、XML 或原始日誌。
