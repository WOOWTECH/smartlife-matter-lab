# Smart Life × Home Assistant Matter Lab

用 GitHub Actions 建立可重跑的 Android 測試環境，目標是實際驗證 **Smart Life → Matter → HA**，以及 HA 狀態回傳 App。

## 2026-12-06 接續實測

[climate 溫控器再測](docs/climate-diagnostics-2026-12-06.md)：standalone run 47620185293 第二次 Error 3062（3062 前暫時 fabric1，最終 0）；bridge run 47620744482 在 App 啟動前被 Wi-Fi 前置擋住，不算 App 結果；bridge 重測 run 47626403410 前置通過、配對成功，但 Gateway 子卡 mts150 面板 Loading failed.(99999)，未點 Retry、功能 0 項。三次 HA 服務／狀態事件皆 0、清理皆已驗證。3062 與 99999 各兩次重現都不等於根因；climate 在 Smart Life 的控制仍未驗收，實體溫控器／HAOS／實體手機未測。

[風扇推送／二態鎖隔離診斷](docs/push-lock-diagnostics-2026-12-06.md)：真正App新增74項風扇、60項鎖證據hash一致且兩項清理確認。風扇收到全萬用字元屬性訂閱，這輪HA75／0的數值雙向更新，但Fan Mode仍Off；兩種原生請求條件下均可推送正確模式。鎖改為不支援open的二態fixture後，Unlock到HA unlocked成功，單次Lock仍30秒逾時，未見lock.lock／目標UDP，尚未修好。另保留40／45項hash的前兩次未到功能嘗試。配對輸入、空完成頁等待與退出取證已加隔離回歸，未將軟體測試當實體驗收。

[本次診斷與原始證據](docs/resume-diagnostics-2026-12-06.md)：清理專用 Android 三案例已驗證，並修正 ADB 失敗被誤判退出、缺少 reverse 證據仍預設成功的判定。新增15個 native 模式樣本未重現 Off 矛盾；不能據此宣告 App 模式已修復。新增真正 App 風扇／門鎖同輪取證，128項hash一致、兩項清理確認：風扇三指令到HA成功，但HA75%後App仍Off／0／0；門鎖Unlock到HA open，隨後Lock30秒未鎖回，未見指定lock.lock或目標UDP。原CI紅燈及第一輪前置失敗／雜湊差異保留。舊漏水清理缺證仍未驗證，實體手機／HAOS／實體設備尚未驗收。

**第三十三輪曾完成 10／10 次 Smart Life → Matter → HA Core 開／關與反向同步；第三十五輪第三次、第三十七輪第六次指令未完成預期轉態。單輪 10／10 只有一次，其後兩輪未達 10 次；這只證明此軟體環境中路徑曾可行，跨輪可靠度未證，重啟與交錯驗收尚未通過。**

## 26 類型實測與目前結果

**[查看 26 類逐項結果表](docs/entity-results.md)**：每類分開列 native、App 配對、控制、反向顯示與阻塞，保留各輪來源與雜湊。[映射與限制](docs/entity-mapping-limitations.md)、[如何解讀結果](docs/entity-compatibility-notes.md)及[測試計畫](docs/plans/2026-12-05-entity-type-matrix.md)可一併對照。climate 於 12-06 再測：standalone 仍 3062，bridge 配對成功但子卡面板 99999，App 控制仍未驗收（[climate 再測](docs/climate-diagnostics-2026-12-06.md)）。

**獨立 native Matter 已實跑 26／26 類、155 項所選檢查通過**；[逐類原始結果與實際 DeviceType](evidence/2026-12-05-entity-types/native/README.txt)均保留。真正 App 26 類也都曾進入配對流程；native 通過不等於 App 功能通過。環境為 HA Core 官方 Demo／隔離感測器 fixture、RiDDiX 2.1.0、Smart Life 7.2.3、Android 35 訪客模式，未涉及實體硬體或 HAOS。

已審閱的基本雙向可行性包含[雙色溫燈](evidence/2026-12-05-entity-types/reviewed-app-single-ct.json)、[一般開關燈](evidence/2026-12-05-entity-types/app-attempt-13-main.json)及[開關](evidence/2026-12-05-entity-types/app-target7-main.json)。CT 的五個 App 指令完成開啟、亮度128、色溫2754K／5780K、關閉；一般燈與開關完成開／關及 HA→App 對應畫面。App 命令階段沒有 HA API 補寫。

12-05 [七類重試的三類報告](evidence/2026-12-05-entity-types/app-target7-main.json)與[四類獨立覆核](evidence/2026-12-05-entity-types/app-target7-secondary.json)進一步確認：

| 類型 | 真正 App 的本輪結果 |
|---|---|
| 開關 | 開／關雙向基本通過 |
| 調光燈 | 基本開／關雙向通過；亮度控件未辨識，未測 |
| 風扇 | App Low／Middle／Off → HA33／66／0；HA→App 反向數字四輪中兩輪正確（12-05 第 13 批停在 0、target7 的 75／0 正確；12-06 resume 的 Speed 為 0／0、push 的 Speed 為 75／75 正確）；Fan Mode 全程 Off、原因未證，部分成功 |
| 門鎖 | openable fixture：Unlock → HAopen（unlatch）；接著Lock等待30秒仍open，失敗（12-06 二態 fixture 另見 push-lock 診斷，Lock 仍逾時） |
| 加濕器 | Low／Off可開關；反向33／60／0數字正確，Fan Mode仍Off；獨立濕度控件未測 |
| 溫度 | HA23.5／18.5，約11／31秒畫面仍21.50，未證明同步 |
| 照度 | 無錯誤碼的一般配對失敗，短暫fabric1後最終0，功能未跑 |

上述是指定範圍的軟體實測證據，原 CI failure／NOT_ACCEPTED 保留。調光燈只有基本開關通過，風扇／加濕器仍有模式不一致，不能將它們稱為完整型別雙向通過；重啟、交錯與跨輪可靠性亦未驗收。

[第一批九類](evidence/2026-12-05-entity-types/app-attempt-9a.json)、[原先被網路阻擋的九類](evidence/2026-12-05-entity-types/app-attempt-9b.json)、[最後七類](evidence/2026-12-05-entity-types/app-attempt-7c.json)及[13類補測](evidence/2026-12-05-entity-types/app-attempt-13-additional.json)的舊失敗均保留。閥門／氣壓／CO₂／PM2.5／AQI有明示暫不支援面板；其餘配對拒絕與感測器未更新須逐列看來源，不能將未測當成不支援。

[國家欄位來源覆核](evidence/2026-12-05-entity-types/onboarding-region-audit.json)已核對61個實際 onboarding XML／PNG雜湊：52次Canada、9次United States of America（9b）。已更正部分報告原先沿用USA的錯誤；這是訪客國家選單，不是實際雲端區域的判定。

第一次獨立 bridge 診斷中，[RGB／窗簾／溫控器](evidence/2026-12-05-entity-types/app-bridge-actuators.json)及[四類二態](evidence/2026-12-05-entity-types/app-bridge-binary.json)均完成加入，但停在 Gateway 唯一子卡片清單，功能未執行。[子面板七類實測的三類報告](evidence/2026-12-05-entity-types/app-bridgechild-actuators.json)與[四類二態報告](evidence/2026-12-05-entity-types/app-bridgechild-binary.json)已覆核：RGB電源逾時；窗簾面板已辨識但舊控件未測；[單項補測](evidence/2026-12-05-entity-types/app-cover-followup.json)遇Offline Device，未送功能指令；溫控器載入99999（12-06 run 47626403410 重測同樣 99999，見 [climate 再測](docs/climate-diagnostics-2026-12-06.md)）；門磁兩態畫面有更新但語意極性需注意；presence只證明一個方向變化；motion離線；leak在Done後ADB逾時。全批341個指定hash一致，[清理證據](evidence/2026-12-05-entity-types/bridgechild-cleanup-review.json)保留6類true、漏水1類false，不能稱全批清理通過。

[第一批 App 校準](https://github.com/WOOWTECH/smartlife-matter-lab/actions/runs/47521454024)的雙色燈、窗簾、溫度感測器均出現 Error 3007，fabric 0，尚未測到功能操作。三類轉送器送出 0 包，回報 `LiveDnsSourceUnavailable`；新手動模式漏啟動真正 DNS 來源的程式條件已定位並修正，新增 App 前的來源／當次 PID／實際送包檢查。回歸測試已重現修正前失敗及修正後通過，仍需以真正 App 重測確認，不能據此判定三類裝置不受支援。

[第二批十類](https://github.com/WOOWTECH/smartlife-matter-lab/actions/runs/47523456740)均已產生真正 DNS 來源，但 guest Node 讀取 HTTP 來源時回報 `ENETUNREACH`，送出 0 包。前置檢查因此停止，**Smart Life 尚未啟動**；十類都完成清理，不能列為 App 功能測試失敗或不支援。後續單 CT 已實際驗證測試專用的 `adb reverse --no-rebind` 來源通道。此通道僅搬運真實節點的 DNS 原始記錄，App 的配對／控制仍走真正 Matter UDP；原 Android 路由故障的根因尚未確認。[ADB 官方介面](https://android.googlesource.com/platform/packages/modules/adb/+/refs/heads/main/docs/user/adb.1.md)。

新增 Actions **Smart Life entity type matrix**：`profiles=all` 依序測全部，或填 catalogue 中以逗號分隔的 ID。真正 App 以空訪客資料逐項加入新的單一 standalone 節點，手動輸入本輪真實設定碼，搭配真實 DNS 記錄轉播；不執行獨立控制器補操作。App 失敗立即保留；上一項清理未確認完成就不開始下一項。先校準 `light_ct,cover,temperature`，再繼續其餘類型，校準不是完成全部。

窗簾位置／停止、雙色燈亮度與冷暖、全彩燈顏色、溫控器模式／設定溫度、風扇速度、開關、七種數值感測器與六種二態感測器、門鎖、閥門、加濕器分項記錄。讀值透過 task-owned 感測器 fixture 注入；致動器使用 HA 原生服務。模擬鎖明確設定 `lockWithoutPin=true`，不涉及實際門鎖。

```sh
python3 tests/check_entity_app_guards.py
python3 tests/check_dns_relay_modes.py
python3 tests/check_dns_forward_ownership.py
```

這個腳本只驗證收集器隔離與失敗保留，不代表 App 測試通過。新類型必須看自己的真實操作與證據；橋接器來源碼支援也不能代替 App 相容性實測。

## 先前燈具可靠性實測：第三十七輪第六次關燈失敗

[第三十七輪 CI](https://github.com/WOOWTECH/smartlife-matter-lab/actions/runs/47515421658)通過新的 App 前唯讀網路等待，真正 Smart Life 掃碼加入成功，**SL-01 PASS**。前五次 App 開／關皆造成對應 HA 轉態；第六次關燈後，30 秒內保存的 **30 筆 HA 讀值全部 on**，逾時即時畫面仍是 White／亮度 71% 的開燈控制頁。未自動重點，App 階段 HA API 寫入為 0。[完整操作、取樣、畫面雜湊及證據](evidence/2026-12-05-smartlife-app/pairing-attempt-37.json)。

| 本輪測項 | 實際結果 |
|---|---|
| 真正 Smart Life 配對 | PASS，fabric 1／commissioned true |
| App 十次開／關 | 前五次 PASS，第六次 off 逾時；整項 FAIL |
| HA 反向同步 | 本輪尚未執行；第三十三輪既有審閱證據保留 |
| App／Hub 重啟、快速交錯 | 尚未執行 |

與第三十五輪不同，第六次 tap 後有 **18 個雙向目標 UDP 封包**，出現在約 +0.559～0.610 秒及 +4.985～4.995 秒，包含 Hub 回覆；kernel drop 為 0。這只能證明有網路交換，**封包標頭不能證明它們是 Off 指令，也不能定位 App、Matter 或 HA 哪一層失敗。** 獨立控制器完全跳過、attempts 為空；整輪 190 個指定 Matter UDP 都在 App 階段。

已實際查看關燈成功頁、第六次點擊前與逾時後畫面，均與對應紀錄相符。原始 CI failure／NOT_ACCEPTED 保留；最終測試燈為 on，隨後容器停止、轉播退出、臨時網路還原，沒有把 HA 補寫成 off 掩蓋失敗。原團隊另找出非 relay 模式的前置檢查縮排問題，已修正並重播 manual／qr／relay 的成功與拒絕情境；這項局部檢查不算其他模式的 Android 實測。

後續定位需要輸入／App 指令確認、Matter 命令與 HA 事件的同時證據，或與負責人解鎖的同 LAN 實體手機比較；現有封包標頭不足以判定根因。尚未操作個人手機、供應商帳號、HAOS 或正式服務。

## 前一輪環境檢查：第三十六輪停在 App 前網路條件

[第三十六輪原始證據](evidence/2026-12-05-smartlife-app/pairing-attempt-36.json)顯示 Wi-Fi 已開啟且有通過驗證的 Wi-Fi network，但啟動 App 前的當次觀測 `active_wifi=false`。收集器依既有條件停止；App 尚未啟動，配對、控制、逾時畫面、重啟與交錯皆未測到。**這輪是環境前置失敗，不能列為已觀察到的 App 控制失敗。** App 階段 fabric 0、目標 Matter UDP 0；後續獨立控制器五項檢查通過，仍完全排除於 App 驗收。

先前啟用網路時也曾反覆出現 ready／not-ready。接續讓 App 啟動前重新唯讀取樣，只有連續兩筆符合原本 `ready()` 才放行；保留全部失敗與成功樣本。不重新設定網路、不操作 App、不更改網路驗證結果。最多 12 筆、觀測期限 45 秒，單筆執行中兩個 adb 呼叫各有 15 秒上限；晚於期限返回的樣本不能通過。這是前置等待調整，尚未確認 Android 波動根因，也不保證之後 App 網路全程穩定。

本輪原始 CI 為 failure／NOT_ACCEPTED；測試容器停止、臨時 ULA 移除、link-local 還原，最終 HA off。已核對原團隊、工作樹及 CI，沿用 Helmholtz 審查，沒有建立第二個團隊或重跑執行中的工作。

## 最新限制：第三十五輪第三次開燈未轉態

[第三十五輪 CI 與原始證據](evidence/2026-12-05-smartlife-app/pairing-attempt-35.json)在新的 runner 成功配對，前兩次開／關通過；第三次開燈等待 30 秒仍未觀察到 HA on。第三次 tap 後直到 capture 結束沒有新增目標 Matter UDP，kernel drop 為 0。不能據此判定指令已到達 Hub；目前無法分辨觸控未被 App 接收，或 App 收到後未送出命令。

這個結果限制第三十三輪 10／10 成功的解讀：**單輪成功已證明可行，但尚未證明跨輪可靠。** 原收集器在逾時拋錯時遺失局部取樣，也沒有保留逾時當下 App 畫面；已補上完整取樣、tap 返回時間與一次即時畫面。接續取證不自動重點，也不寫 HA 補成成功。SL-04 重啟與 SL-05 交錯仍未到達。

## 已通過的單輪核心路徑：第三十三輪

[第三十三輪 CI](https://github.com/WOOWTECH/smartlife-matter-lab/actions/runs/47511180135)已完成 **10／10 次真正 App 開／關**：每次只點 App 電源按鈕、唯讀查 HA，HA 狀態皆連續兩次符合預期。HA 反向開、關期間完全不操作 App，各兩張實際畫面均確認對應開啟控制頁／關閉月亮頁。獨立控制器整輪跳過，App 階段有 213 個指定 Matter UDP 封包。

| 驗收 | 本輪結果 |
|---|---|
| SL-01 真正 Smart Life 配對 | PASS |
| SL-02 十次 App 控制 HA | 10／10 PASS |
| SL-03 HA 狀態回傳 App | 開／關各兩張畫面，審閱 PASS |
| SL-04 App／Hub 重啟保留配對 | 尚未完成：App 重開出現 AI 引導／Skip，收集器停止 |
| SL-05 快速交錯 | 尚未執行 |
| SL-06 Tuya hub 遠端控制 | 缺實際 Tuya hub，未測 |

[完整原始操作](evidence/2026-12-05-smartlife-app/pairing-attempt-33.json)與[逐次檢查、畫面雜湊及審閱範圍](evidence/2026-12-05-smartlife-app/reviewed-acceptance-33.json)已保存。原始 CI 仍為 failure／NOT_ACCEPTED，畫面審閱結果另列；沒有改寫原始判定。**核心雙向控制路徑已實測通過，整套驗收仍待重啟與交錯結果。**

本輪條件包含通知、相機、位置、藍牙權限預授予並確認生效，避開前輪系統權限對話不同步；不涵蓋首次系統授權流程，也不代表 framework 快取根因已解決。仍為單一軟體燈、Smart Life 訪客、Android 15 模擬器、HA Core 與 RiDDiX Standalone，尚未測實體手機、HAOS 或實體設備。

App 重開後的實際 XML 為唯一 `Skip / tv_skip` 與 `Your AI Assistant for Living / tv_subTitle`，當次焦點屬於 Smart Life，沒有輸入欄位。下一輪只在這個精確頁面點一次可見 Skip，再重新辨識既有裝置，不把跳過引導當成重連成功。測試容器與轉播程序已停止，臨時網路還原，最終 HA 為 off。

## 後續重啟實驗：第三十四輪環境故障

[第三十四輪](evidence/2026-12-05-smartlife-app/pairing-attempt-34.json)在真正 Android「Pixel Launcher isn't responding」對話框停止。實際截圖與 XML 一致，尚未開始 App 配對；不是已觀察到 Smart Life 控制失敗。十次開關的既有第三十三輪證據保留，重啟與交錯仍未完成。接續使用相同程式於新的拋棄式 runner 重試一次。

## 前次核心路徑：第三十輪


[第三十輪 CI](https://github.com/WOOWTECH/smartlife-matter-lab/actions/runs/47503971526)使用真正簽章的 Smart Life 7.2.3 訪客模式、Android 15 模擬器、HA Core 2026.9.1 DemoLight 與 RiDDiX 2.1.0 Standalone，完成以下實測。

| 操作 | 實際觀測 | 結果 |
|---|---|---|
| Smart Life 掃真正節點 QR 並加入 | Cyprus / Added successfully；fabric 1、commissioned true | 通過 |
| App 電源按鈕開燈 | HA off → on，亮度 180；此階段沒有 HA API 寫入 | 通過 |
| App 電源按鈕關燈 | HA on → off；此階段沒有 HA API 寫入 | 通過 |
| HA 開燈，完全不操作 App | App 自動顯示 White、Temperature 44%、亮度 71%；兩張連續截圖一致 | 審閱通過 |
| HA 關燈，完全不操作 App | App 自動回到月亮畫面；兩張連續截圖一致 | 審閱通過 |

App 點擊後，第一筆對應 HA 狀態分別在約 1.045 秒與 1.027 秒被取樣到，後續再讀一次確認；這是取樣觀測，不是精確延遲基準。獨立 Matter 控制器本輪完全跳過，沒有配對或控制；114 個指定 Matter UDP 封包都在 App 階段。

**原始 CI 仍為 failure／NOT_ACCEPTED，原因是反向畫面當時等待審閱。** 現已逐張查看實際圖像並核對因果紀錄，另保存 `PASS_SINGLE_CYCLE_SOFTWARE_FEASIBILITY_REVIEWED`，沒有改寫原始產物或冒稱 CI 已綠燈。這是 Codex 的證據審閱，不代表負責人已人工核可。

- [完整操作與原始判定](evidence/2026-12-05-smartlife-app/pairing-attempt-30.json)
- [審閱結論、逐張畫面 SHA-256、適用範圍](evidence/2026-12-05-smartlife-app/reviewed-acceptance-30.json)
- [原始 CI 截圖與 XML 產物](https://github.com/WOOWTECH/smartlife-matter-lab/actions/runs/47503971526/artifacts/15925894204)，GitHub 標示到期日為 2026-12-12（12-06 的 run 約 12-13 到期）；到期後 GitHub 連結失效，整包已在維護者的本機任務目錄保存並驗證雜湊，本 repo 只保留摘要與雜湊。

本輪使用自有 UiDump 即時探針，清除快取、refresh 並核對前後焦點；已通過原先通知權限／首頁導覽的卡點。Wi-Fi 是預設且通過 Internet 驗證的連線；模擬行動數據已關閉。真正節點的 DNS 記錄轉播仍是這個模擬器環境的一部分，不能直接當成同 LAN 實機部署已驗證。

這次證明單一軟體燈的雙向開／關路徑；尚未驗證調光、色溫調整、多裝置、長時間穩定性或斷線重連。最終 HA 為 off；測試容器、轉播程序與臨時網路均已清理。既定 SL-02 的 10 次 App 開關本輪只完成 2 次；SL-04 重啟保留配對與 SL-05 快速交錯尚未測。接續補足可在隔離環境執行的測項；SL-06 有 Tuya hub 才能測的遠端控制、實體手機／HAOS 部署仍需實際環境。

## 接續實測：第三十二輪仍遇到系統視窗不同步

[第三十二輪 CI](https://github.com/WOOWTECH/smartlife-matter-lab/actions/runs/47510224635)沒有走到配對；第 08 張實際畫面已是首頁 AI 導覽，但自有 UiDump、clearCache 與前後焦點觀測仍回報舊通知權限視窗。三次無效操作後停止。這證明現有新鮮度檢查仍有限制，無法宣告所有舊視窗問題已解決。[完整證據](evidence/2026-12-05-smartlife-app/pairing-attempt-32.json)。

接續在同一拋棄式模擬器中，啟動 App 前預授予標準通知與相機權限，並保存 Android 真正回報的 granted flags；位置與藍牙本來已採相同方式。這是移除系統權限對話轉場的測試環境設定，沒有登入供應商帳號或改寫 App 回應。仍需下一輪實測，不能先宣告它解決框架快取根因。

本輪 App fabric 0、指定 Matter UDP 0；之後獨立控制器 mDNS 配對及五項 HA 檢查 PASS，仍排除於 App 驗收。十次開關、重啟及交錯未執行；測試容器與轉播程序停止、臨時網路還原。

## 接續實測：第三十一輪的收集器檢查點

[第三十一輪 CI](https://github.com/WOOWTECH/smartlife-matter-lab/actions/runs/47509319468)再次真正加入裝置，第一個 App 電源點擊讓 HA off → on；但精確畫面雜湊不符，收集器立即停止。十次開關、App／Hub 重啟與六次交錯都尚未完成。[原始結果與差異分析](evidence/2026-12-05-smartlife-app/pairing-attempt-31.json)。

逐張查看後，開啟面板與第三十輪相同；數值比較確認舊內容範圍只在標題漸層的 `(13,414)` 差一個像素、色階 1。下方功能區完全相同。接續把精確比對範圍設為 `(0,450)-(1080,2320)`，保留月亮／亮度／色溫與電源控制區的逐像素核對；前景 package、單一已配對裝置名與節點身分另行驗證。沒有採用模糊相似度，也不從 HA 狀態猜 App 狀態。

原始 CI 仍保留 SL-01 FAIL／完整 NOT_ACCEPTED，因為它把收集器錯誤列為不接受條件；不改寫第三十輪的單次雙向可行性證據。第三十一輪最終 HA 是 on，隨後測試容器停止、轉播程序退出、臨時網路還原。下一輪沿用待測十次開關、保留配對重啟與交錯測項。

## 前一輪：第二十九輪


[第二十九輪 CI](https://github.com/WOOWTECH/smartlife-matter-lab/actions/runs/47502334171)確認關閉模擬行動數據後，預設連線為 Wi-Fi，且 Internet 驗證通過；啟動 App 前再次核對仍相同。沒有修改 captive portal 或驗證結果。這是自有探針觀測，尚非 Smart Life 自己的連線證明。[完整證據與畫面雜湊](evidence/2026-12-05-smartlife-app/pairing-attempt-29.json)。

這輪卡在 UI 收集器：第 05–08 張新建 XML 仍顯示通知權限對話，但第 08 張實際截圖已是首頁 AI 導覽與 Got It。三次無效點擊後工具停止，沒有開始配對或電源測試。新檔案不保證 accessibility 內容新鮮；下一輪每次改用自有即時探針，要求清除快取、refresh、明確成功回報，並核對擷取前後焦點視窗及 XML 所屬 package；不一致就有界重取或停止。

App 階段 fabric 0、指定 Matter UDP 0；之後獨立控制器透過 mDNS 配對與五項 HA 雙向檢查皆 PASS，排除於 App 驗收。這輪 SL-01 FAIL、完整路徑 NOT_ACCEPTED；不改寫第二十五、二十七輪的 App 配對成功。測試容器與轉播程序已停止，臨時網路已還原。

[第二十八輪](evidence/2026-12-05-smartlife-app/pairing-attempt-28.json)曾觀察 Wi-Fi 無 Internet 驗證、預設為行動網路，App 停於 Turn on Wi-Fi 提示。第二十九輪已完成預設連線修正的驗證，但尚未重走到該 App 提示，因此不宣告所有 App 網路問題已解決。

## 最近確認的 App 面板：第二十七輪

[第二十七輪 CI](https://github.com/WOOWTECH/smartlife-matter-lab/actions/runs/47499540113)再次完成真正 App 配對，SL-01 PASS。本輪沒有 Wi-Fi 提示；自有探針確認 Wi-Fi 已開啟且存在通過網路驗證的 Wi-Fi 連線，但預設連線布林值全為 false，不能據此推論 Smart Life 自己的連線選擇。[完整證據、畫面雜湊及限制](evidence/2026-12-05-smartlife-app/pairing-attempt-27.json)。

Done 後觀察 90.35 秒並核對實際截圖，面板已顯示 Cyprus、月亮圖案與底部藍色電源按鈕；不是白屏。問題是 accessibility 只有頁面名稱與裝置名稱，沒有提供 WebView 內的電源按鈕。原生開關選擇器因此沒有動作。**App 開關與反向同步仍未測，完整路徑 NOT_ACCEPTED。**

下一輪以這張已審閱的實際畫面辨識電源符號，對應單一實驗燈，再記錄 App 點擊造成的 HA 狀態變化及 HA 反向變化時的 App 畫面。圖片變化本身不會被當成開關語意；新畫面須逐一核對。

本輪結束後的診斷 logcat 含有無法以 UTF-8 解碼的位元組，使後續獨立控制器階段未執行；驗收使用 `matter-final.json`，並非獨立控制器結果。已修正收集器以替代字元解碼並計數，診斷錯誤不再阻斷 App 快照。兩個測試容器、轉播程序及臨時網路均完成清理。

## 前一輪：第二十六輪

[第二十六輪 CI](https://github.com/WOOWTECH/smartlife-matter-lab/actions/runs/47497702274)停在 App 的「Turn on Wi-Fi / Wi-Fi is required to search for devices」前置提示。App 階段 fabric 0、指定 Matter UDP 0，尚未進入配對或 Done 後的面板，因此這輪沒有驗證面板等待修正。[完整證據與雜湊](evidence/2026-12-05-smartlife-app/pairing-attempt-26.json)。

之後獨立 Android Matter.js 控制器透過 mDNS 完成配對，五項 HA 雙向開關檢查全部 PASS；其結果仍排除於 App 驗收。App 的 SL-01 FAIL、完整路徑 NOT_ACCEPTED；不改寫第二十五輪已觀察到的 App 配對成功。轉播程序、測試容器及臨時網路均完成清理。

第二十五輪成功與第二十六輪提示都列出 eth0、wlan0，介面存在不足以說明 Wi-Fi 開啟狀態或預設連線。下一輪使用自有探針讀取公開 Android API，分別記錄 Wi-Fi 是否開啟、是否有 Wi-Fi 網路及預設 Wi-Fi／Ethernet 連線；啟動 App 前明確開啟實驗模擬器 Wi-Fi。若提示重現，記錄狀態並操作可見提示，再接續原本的 App 控制面板測試。

## 已確認的 App 配對：第二十五輪

[第二十五輪 CI](https://github.com/WOOWTECH/smartlife-matter-lab/actions/runs/47496589420)已辨識單一成功卡片，保存真正 App 的「Cyprus / Added successfully」畫面並點下 Done。節點 fabric 1、`commissioned=true`，App 階段有 91 個指定 Matter UDP 封包；獨立控制器跳過。**SL-01 PASS，完整路徑 NOT_ACCEPTED。** [完整證據與雜湊](evidence/2026-12-05-smartlife-app/pairing-attempt-25.json)。

<img src="evidence/2026-12-05-smartlife-app/pairing-success-25.png" width="260" alt="真正 Smart Life 成功加入 Cyprus 燈泡的畫面">

Done 後約 6 秒，第一次 XML 擷取是包含 21 個節點的 miniapp WebView 外框，但沒有文字標籤，工具停止於未知 UI。該畫面尚未保留截圖，因此不能斷定實際白屏、尚在載入或 accessibility 沒有提供內容。下一輪針對這個具體檢查點設定 90 秒面板觀察期限（單次 adb 擷取另有逾時，整體可能稍長），空白 WebView 改用自己的即時 accessibility 探針交叉檢查，並保留已離開掃碼流程的面板畫面。仍只操作可明確辨識的電源控制。

實際 HA `friendly_name=null`，所以目前不能把 Cyprus 說成 HA 設定的名稱；名稱以本輪 App 成功卡片為準，最後仍須靠操作造成 `light.matter_lab` 的狀態變化確認對應。測試容器與臨時網路已清理。

## 前一輪：第二十四輪


[第二十四輪 CI](https://github.com/WOOWTECH/smartlife-matter-lab/actions/runs/47495643435)的實際 App XML 顯示 **「1 device(s) added successfully」→「Cyprus」→「Added successfully」→「Done」**。同時節點 fabric 1、`commissioned=true`，App 階段有 88 個指定 Matter UDP 封包；獨立控制器跳過。[完整證據](evidence/2026-12-05-smartlife-app/pairing-attempt-24.json)。

這輪測試工具預設顯示名稱為 WOOW Lab Light，因此在成功頁停止，尚未點 Done 或進入控制頁。CI 的 SL-01／完整路徑仍保留原始 FAIL，沒有改寫歷史判定；人工核對的新 XML 已確認 App 明確顯示加入成功。這次停止原因是工具的名稱假設，**不是 App 配對失敗**。接續會從同一訪客工作階段的單一成功卡片取實際裝置名，只開啟該裝置面板，再驗證 App 開關與 HA 反向同步。

第二十四輪的全程序 logcat 摘要還出現 3 次 `error_3004`，但 Smart Life 當時主要 PID 的同項計數為 0，App 明確顯示加入成功。這說明跨程序的錯誤字串計數不能直接當成 App 配對失敗或根因；驗收仍須同時核對來源程序、可見 UI 與節點狀態。

測試仍是國際版 Smart Life 7.2.3 訪客模式、Android 15 模擬器、HA Core DemoLight 與 RiDDiX Standalone；沒有輸入供應商帳號，也尚未測實體設備或 HAOS 部署。兩個容器、轉播程序及臨時網路均完成清理。

## 前一輪：第二十三輪


[第二十三輪 CI](https://github.com/WOOWTECH/smartlife-matter-lab/actions/runs/47494176232)修正過期畫面擷取後，Smart Life 訪客模式讀取真正節點 QR，顯示 **Uncertified Device → Add Anyway**。按下可見按鈕後，節點變為 fabric 1、`commissioned=true`，App 階段觀測到 88 個指定 Matter UDP 封包。獨立控制器因已有 fabric 而跳過，這次節點狀態來自 App。[完整證據與產物雜湊](evidence/2026-12-05-smartlife-app/pairing-attempt-23.json)。

但最後 UI 仍為「Linking device … / Keep the network stable.」，測試程式在發現 fabric 時停止。**這只證明節點端 commissioning 完成，尚未證明 App 完成加入裝置、開關 HA 或反向同步。** SL-01 與完整路徑仍未通過；兩個測試容器停止，網路還原，轉播程序正常退出。

自己的 UiDump 探針已在 HMS 提醒畫面實際成功擷取一次，其餘 11 次使用新建 UIAutomator XML。下一輪保留相同 DNS 轉播，延長 fabric 出現後的 UI 觀察；只有明確辨識實驗燈與原生開關才操作。App 開／關期間只讀 HA；反向同步期間只由 HA 寫入、不觸碰 App。每個方向都要求兩次狀態變化，未知 UI 留待檢查，不能僅因 fabric 或無錯誤讓驗收通過。

## 前一輪：第二十二輪


[第二十二輪 CI](https://github.com/WOOWTECH/smartlife-matter-lab/actions/runs/47492050158)將真實節點的完整 DNS 記錄轉播到 Android；獨立 Matter.js 控制器透過 **mDNS 發現並完成配對**，`fabric=1`、`commissioned=true`，開／關 HA 與 HA 反向回報五項檢查全部通過，共觀測到 93 個指定 Matter UDP 封包。[完整證據與產物雜湊](evidence/2026-12-05-smartlife-app/pairing-attempt-22.json)。

| 同一輪的階段 | 實際結果 |
|---|---|
| 真實 DNS 轉播 | 398 次送出、796 次本地收包；欄位／完整 TXT／TTL 核對通過；包含 commissionable 及 operational 記錄 |
| 獨立 Android 控制器 | mDNS 配對完成；基準關燈、Matter 開／關 HA、HA 開／關回報皆 PASS |
| Smart Life App | 未進行配對；App 階段 fabric 0、指定 Matter UDP 0 |
| Smart Life 驗收 | SL-01 FAIL，獨立控制器結果排除 |
| 清理 | 轉播程序正常退出，兩個測試容器停止，臨時網路設定還原 |

第二十二輪初始 Java HTTP 探針未通過；稍後 UDP 與獨立 Node 控制器成功。身分與時序不同，不能把後者推論為所有 App 網路已驗證。

App 截圖實際顯示首頁的 AI 導覽，但第 05–39 張 XML 都仍是通知權限畫面，導致測試工具反覆點擊舊座標。這輪**不能當成 Error 3007 的重測結果**。下一輪先修正自己的畫面擷取：刪除舊檔、確認新結構；必要時以自有探針即時讀取可見 UI，並限制無效重複操作。 Android [UIAutomator 原始碼](https://android.googlesource.com/platform/frameworks/testing/+/master/uiautomator/cmds/uiautomator/src/com/android/commands/uiautomator/DumpCommand.java)顯示，等待閒置逾時會直接返回、不寫新 XML；這是需要防範的機制，但本輪沒有保留該錯誤輸出，尚不能斷定就是這個分支。

<img src="evidence/2026-12-05-smartlife-app/app-tour-with-stale-hierarchy-22.png" width="200" alt="第二十二輪實際畫面：首頁 AI 導覽與 Got It，與舊通知權限 XML 不同">

## 前一輪：第二十一輪

[第二十一輪 CI](https://github.com/WOOWTECH/smartlife-matter-lab/actions/runs/47489480531)確認 Android 原生 Node 的介面列舉、IPv4／ULA UDP echo、IPv4 multicast bind/join 都通過。Matter.js 自動發現仍找不到節點；補上控制器初始化後，已知 IP 配對實際交換 40 個指定 Matter UDP 封包，節點新增 fabric 1，但 `commissioned=false`，最後被 150 秒 watchdog 結束。這是部分配對進展；HA 開關／反向同步尚未執行。[完整證據](evidence/2026-12-05-smartlife-app/pairing-attempt-21.json)。

| 同一輪的階段 | Fabric | 主機指定 Matter UDP | 結果 |
|---|---|---|---|
| Smart Life App | 0 | 0 | QR 後搜尋，Error 3007 |
| 獨立 Android 控制器 | 1 | 新增 40 | 尚未 commissioned；逾時 |
| Smart Life 驗收 | 使用 App 階段 0 | 獨立控制器排除 | SL-01 FAIL；完整路徑未通過 |

權限錯誤日誌計數不能解讀為所有 socket 被阻擋：本輪 socket 實測已通過。仍須分開判定原生服務發現與配對完成階段；下一輪會轉播真實節點的即時完整 DNS 記錄到 guest，再測相同 App 與控制器。沒有保留協定 payload trace，因此不把 fabric 狀態說成逐封包驗證 PASE／AddNOC。

## 如何判讀配對失敗

Tuya [Android SDK 的 Matter 配對文件](https://developer.tuya.com/en/docs/app-development/matter_device_pair?id=Kcr7qt6rp3hi6)將 3007 列為建立 PASE 會話逾時，3004 才是 mDNS 掃描逾時。這提供調查方向，但文件版本與實際 Smart Life 7.2.3 的內部實作未逐一對應，不能僅由錯誤碼斷定登入、認證或網路的根因。

| 看到的證據 | 可以確認 | 尚不能確認 |
|---|---|---|
| 原始 QR 解碼一致、App 進入搜尋 | 相機輸入與掃碼操作已前進 | 已找到正確 Matter 節點 |
| Android 探針發現服務、UDP echo 成功 | 該探針身分的服務發現與該位址可達 | Smart Life 自己的解析與 PASE 成功 |
| 指定 Matter UDP 有封包 | 主機看到該連接埠的實際通訊 | 封包已通過認證或是哪個協定階段 |
| 節點 fabric 從 0 增為 1 | 節點新增 fabric 資料 | commissioned=true、App 顯示成功或可以控制 HA |
| App 成功卡片＋同輪節點 commissioned | App 明確顯示裝置加入成功 | App 開關能否改變 HA、HA 是否會回傳 App |
| 獨立控制器配對／控制通過 | 同環境下獨立控制器的對照成立 | Smart Life App 也通過 |

每輪先鎖定 App 階段的快照；僅當 App fabric 為 0 時才執行獨立控制器；因此後者即使建立 fabric，也不會使 Smart Life 驗收轉綠。登入與實體手機對照尚未執行；如需進行，手機解鎖及供應商登入仍由持有人處理。

```mermaid
flowchart LR
  subgraph Runner[拋棄式 GitHub runner]
    HA[HA Core 測試燈] <--> Hub[RiDDiX Matter 節點]
    Hub -. 真實 DNS 記錄 .-> Source[私有即時 DNS 來源]
  end
  subgraph Guest[同一 Android 模擬器]
    Relay[本地 DNS 轉播器]
    App[先測 Smart Life App]
    Control[保存 App 快照後測獨立控制器]
    Relay -. 服務公告 .-> App
    Relay -. 服務公告 .-> Control
  end
  Source -. 完整記錄與雜湊 .-> Relay
  App <-->|待驗證的 Matter 控制| Hub
  Control <-->|獨立對照| Hub
```

虛線是裝置發現資訊；實線是要驗證的 Matter 控制路徑。轉播器沒有建立替代裝置，也沒有把獨立控制器的結果回填給 App。


## Android 控制器啟動對照：第二十輪

[第二十輪 CI](https://github.com/WOOWTECH/smartlife-matter-lab/actions/runs/47487766668)保留了 App 與獨立控制器的分開快照。Smart Life 再次讀碼、搜尋後出現 3007；App 階段 fabric=0、指定 Matter UDP=0。Linux Node 22.23.5 已在同一 Android guest 成功執行，Matter.js 也完成建立／啟動；但自動發現與已知 IP 配對兩模式都在配對階段拋錯，未建立 fabric，尚未形成有效的 Matter 配對對照。自動發現日誌有權限拒絕訊號，具體 syscall 尚未確認。[完整證據](evidence/2026-12-05-smartlife-app/pairing-attempt-20.json)。

已知 IP 測試程式需先初始化 `ControllerBehavior`，下一輪補上，並記錄遮罩後錯誤鏈、`os.networkInterfaces()`、UDP echo 與 multicast bind/join。這是獨立控制器的診斷修正，不代表 Smart Life 已成功，也不推論它受同一權限限制。第二十輪的測試容器與臨時網路均已清理。

## QR 配對重現：第十九輪

[CI 執行](https://github.com/WOOWTECH/smartlife-matter-lab/actions/runs/47485364131)使用 Smart Life 7.2.3 訪客模式、Android 15 x86_64 模擬器、HA Core 2026.9.1 與 RiDDiX 2.1.0 Standalone。修正相機裁切後，App 從掃碼頁進入「Searching for devices」，最後顯示「Error 3007 / Device Pairing Timeout」。[完整證據、提交與產物雜湊](evidence/2026-12-05-smartlife-app/pairing-attempt-19.json)。

| 測項 | 實際結果 |
|---|---|
| 原始 Matter QR | 來源獨立解碼正確；Smart Life 讀碼後開始搜尋 |
| 節點就緒 | running；IPv4 / IPv6 UDP 15540 均監聽 |
| Android 通訊探針 | 發現同一真實節點；IPv4 / ULA echo 通過 |
| Smart Life 配對 | Error 3007；fabric=0、commissioned=false |
| 主機端指定 Matter UDP | 15540 / 5540 封包 0；總擷取 557、核心丟包 0 |
| App 控制 HA／HA 反向同步 | 未執行，不能宣告成功 |
| 清理 | 兩個測試容器停止；原 link-local 恢復、臨時 ULA 移除 |

通訊探針不等於 Smart Life 原生配對堆疊；全程序日誌計數也不能歸因到 App。訪客模式、ARM 原生碼轉譯、模擬網路與 App 行為尚未分離，不能由這些結果推論「一定需要登入」或「實體手機不支援」。真正配對 QR 與輸入內容未公開。

可選 `pairing_method=qr_then_android_control` 會先完成 App 嘗試、保存 `matter-app-final.json`，再停止 App，於**同一 Android guest、同一節點**執行 Matter.js 0.18.0 控制器。先測 mDNS 配對；若 fabric 仍為 0，才測已知 IP 配對。結果另存 `android-matter-control.json`，包含配對、開關與反向同步；驗收始終使用 App 階段快照，不能把獨立控制器建立的 fabric 算給 Smart Life。第二十輪已通過 Android Node 啟動；第二十一輪已知 IP 配對新增 fabric，但完整配對與控制仍未通過。另有 `qr_guest_dns_relay` 實驗模式，會於 App 前啟動真實 DNS 記錄的 guest 轉播，再執行相同獨立控制器對照；第二十二輪已驗證獨立控制器完成配對及雙向開關，第二十三輪 App 已建立 fabric 且節點 commissioned（此為當時狀態；後續第 24、25、30、33 輪已有 App 完成畫面與開關控制證據，見上文）。此輪關閉 runner DNS-SD proxy，改由 guest 轉播即時原始 DNS 記錄，因此比較的是公告位置與轉播方式的替換。來源僅允許同一真實節點，保留完整 TXT、PTR／subtype、SRV 及位址；每包 SHA256 與欄位 round-trip 核對，來源／封包過期即停止轉播。原始 DNS 封包與配對資料不會上傳。

## 前期網路對照與相機修正

[第十一輪](https://github.com/WOOWTECH/smartlife-matter-lab/actions/runs/47475356339)取得進展：一般 UDP 服務可發現且 echo 通過；原始 Matter 廣播仍不可見，改由 DNS-SD proxy 發布**同一真實節點**後，Android 能發現 Matter 服務，解析出的 IPv4 與 IPv6 ULA 均 echo 通過，link-local 則逾時。Smart Life 本身仍回報 3007，沒有觀測到 Matter UDP 15540 / 5540 封包、fabric=0。[原始對照結果](evidence/2026-12-05-smartlife-app/pairing-attempt-11.json)。第十二輪已排除 link-local 廣播，只剩 Android echo 確認可達的 IPv4 與 ULA，但 App 仍是 3007、fabric 0、Matter 配對 UDP 封包為 0。[第十二輪證據](evidence/2026-12-05-smartlife-app/pairing-attempt-12.json)。因此「混有不可達位址」不足以解釋這次 App 逾時。

第十三輪改用原始 QR 相機輸入，Smart Life 一直停在掃碼頁，沒有開始配對；fabric 0。日誌確認相機已初始化，但這輪未量測預覽能否解碼，因此不能判定 QR 配對本身失敗。[第十三輪證據](evidence/2026-12-05-smartlife-app/pairing-attempt-13.json)。後續縮小 QR 留白，並增加來源圖片與實際相機預覽的獨立解碼檢查，只保存布林結果與座標，不保存預覽影像或配對內容。

第十四輪已獨立解碼來源圖片，內容與節點原始 QR 相同；但首次相機預覽沒有偵測到 QR，App 仍停在 scanner、fabric 0。這定位到尚未驗證的相機呈現環節，不足以判定 QR 配對或 Smart Life 支援性。[第十四輪證據](evidence/2026-12-05-smartlife-app/pairing-attempt-14.json)。

第十五輪以不含配對資料的公開文字 QR 做相機對照，沒有啟動 HA／Matter。來源圖片可解碼，但 Smart Life 相機預覽呈現白底、沒有 QR，三次獨立解碼皆失敗。[對照證據](evidence/2026-12-05-smartlife-app/camera-control-15.json)。這是相機輸入未通過，不能用來判定 Matter 配對相容性。

<img src="evidence/2026-12-05-smartlife-app/camera-white-preview.png" width="200" alt="公開文字 QR 相機對照：Smart Life 掃碼預覽只有白底，沒有 QR">

第十六輪增加獨立 Android Camera API 對照，實際取得 18 個 NV21 影格。來源 QR 完整置中，但相機影格內的圖案旋轉 90 度後移到頂端，部分遭裁切；Smart Life 仍是白底。這排除了「完全沒有送入 QR 像素」的假設，下一步僅把來源畫布由橫向 640×480 改為直向 480×640，保留 QR 內容、大小與圖形後端。[第十六輪證據與像素配準](evidence/2026-12-05-smartlife-app/camera-control-16.json)。

| 公開來源圖 | Android 相機實際取得的影格 |
|---|---|
| <img src="evidence/2026-12-05-smartlife-app/camera-source-16.png" width="320" alt="來源圖片中完整置中的公開 QR"> | <img src="evidence/2026-12-05-smartlife-app/camera-frame-clipped-16.png" width="320" alt="相機原始影格中 QR 移至頂端並遭裁切"> |

第十七輪證實單改直向畫布仍會裁切；Smart Life 右側已能看到 QR 片段，但無法解碼。[第十七輪證據](evidence/2026-12-05-smartlife-app/camera-control-17.json)。[AOSP 相機轉換原始碼](https://android.googlesource.com/platform/external/qemu/+/9f3d6a29379342823a903f19c29f996988c1cac8/android/android-emu/android/camera/camera-format-converters.c)中的先縮放、後從左上原點裁切旋轉，與第十六輪像素配準吻合。下一輪恢復 640×480，將同一 QR 中心左移至 (110,240)，並量測 Smart Life 的串流尺寸；這只是模擬器輸入配置修正，不修改 App 或配對內容。

<img src="evidence/2026-12-05-smartlife-app/camera-app-clipped-17.png" width="200" alt="Smart Life 預覽右側看得到遭裁切的公開 QR 片段">

第十八輪左移後，獨立 Camera API 已完整解碼出相同公開文字；Smart Life 也顯示完整 QR，並反覆跳出「Scan the device's QR code」提示。這輪 CI 仍失敗：提示框出現後沒有產生預覽解碼紀錄，不能把它改稱配對成功。相機傳入已有足夠證據，接著以相同位置配置測試真正 Matter QR。[第十八輪證據](evidence/2026-12-05-smartlife-app/camera-control-18.json)。

<img src="evidence/2026-12-05-smartlife-app/camera-app-qr-dialog-18.png" width="200" alt="Smart Life 顯示完整公開 QR 與要求裝置 QR 的提示框">

## 較早的 App 配對紀錄

[第八輪實測](https://github.com/WOOWTECH/smartlife-matter-lab/actions/runs/47470434605)已啟動 HA Core 2026.9.1 + RiDDiX 2.1.0，匯出一個測試燈，授予 App 必要藍牙／位置權限，並輸入節點實際產生的配對碼。Smart Life 開始搜尋，最後顯示 **Error 3007 / Device Pairing Timeout**；Matter fabric 仍為 0、HA 燈仍為 off。這輪未遇到帳號登入或裝置憑證警告。

<img src="evidence/2026-12-05-smartlife-app/pairing-timeout-3007.png" width="250" alt="實際 Smart Life Error 3007 配對逾時畫面">

[完整操作與結果證據](evidence/2026-12-05-smartlife-app/pairing-attempt-8.json)。[Tuya SDK 文件](https://developer.tuya.com/en/docs/app-development/matter_device_pair?id=Kcr7qt6rp3hi6)將 3007 定義為建立 PASE session 逾時，不能單憑它認定是帳號、憑證或橋接器不支援。該輪 runner 僅有 IPv6 link-local 位址；後續已測試增加 ULA，結果見下方。

第九輪加入 runner IPv6 ULA 後，結果仍是 3007。Android 的實際 `_matterc._udp` 探針沒有發現服務；tcpdump 已確認啟動、156 個封包、核心丟包 0，沒有 Matter UDP 15540 / 5540 封包。[第九輪證據](evidence/2026-12-05-smartlife-app/pairing-attempt-9.json)。此結果尚不足以區分 Hub 廣播與模擬器轉送問題，不能據此判定 Smart Life 不支援這個節點。

[第十輪](https://github.com/WOOWTECH/smartlife-matter-lab/actions/runs/47474119580)確認節點 **running、IPv4 / IPv6 UDP 15540 均在監聽**，主機解析到真正 Matter 服務、CM=1、測試 ULA 與 port。轉送器原封轉送 36 個 mDNS 封包後，Android 仍無服務，App 仍是 3007、fabric 0。[前後對照證據](evidence/2026-12-05-smartlife-app/pairing-attempt-10.json)。新驗收步驟因此正確將這輪 CI 標為失敗；不表示 App 安裝或證據收集失敗。

## 真正 Smart Life App 的進展

[第六輪實測](https://github.com/WOOWTECH/smartlife-matter-lab/actions/runs/47468104518)使用通過完整 APK 簽章驗證的國際版 `com.tuya.smartlife` 7.2.3，在 Android 15 模擬器完成：安裝 → 開啟 App → Try as Guest → 訪客首頁 → 右上角「＋」→ Scan → Enter Setup Code → **Enter Setup Code of Matter Device**。到這一步未輸入個人帳號，也沒有遇到要求登入的阻擋。

| 訪客首頁 | Matter 配對碼輸入頁 |
|---|---|
| <img src="evidence/2026-12-05-smartlife-app/guest-home.png" width="250" alt="真正 Smart Life 訪客首頁"> | <img src="evidence/2026-12-05-smartlife-app/matter-entry.png" width="250" alt="真正 Smart Life Matter 配對碼輸入頁，尚未輸入配對碼"> |

[逐步操作與雜湊證據](evidence/2026-12-05-smartlife-app/guest-matter-entry.json)。這證明訪客模式可到達 Matter 輸入頁，**不等於訪客能完成配對**。App 曾提示缺少 HMS Core，關閉提示後仍能進首頁；其對後續配對的影響尚未判定。APK 來自 Aptoide 鏡像，憑證與獨立公開記錄一致，版本較舊；不代表目前 Google Play 最新版本或實體手機的行為。

## 前置網路實測（第二輪歷史紀錄）

[第二輪 Actions 執行成功](https://github.com/WOOWTECH/smartlife-matter-lab/actions/runs/47463572014)。在 GitHub 的真實 Android 15 模擬器執行網路探針，結果如下；未使用模擬的 Smart Life 回應。

| 測項 | 實際結果 |
|---|---|
| Android 啟動、Google Play 存在 | 通過，API 35；系統回報 x86_64 / arm64-v8a 與 native bridge |
| Android → runner HTTP | 通過 |
| Android mDNS 發現及解析主機服務 | 通過 |
| 連線到 mDNS 解析出的服務位址 | 通過 |
| Android → 主機別名 `fec0::2` 的 IPv6 UDP echo | 通過 |
| Smart Life 安裝、登入 | 未執行；截圖停在 Google Play「Sign in」 |
| Smart Life Matter 配對、控制 HA、反向同步 | 未執行 |

原始 [Android 報告](evidence/2026-12-05/android-report.json)、[主機報告](evidence/2026-12-05/host-probe.json)及 [run / commit / artifact 雜湊](evidence/2026-12-05/provenance.json)已保存在 repo。[完整截圖與產物](https://github.com/WOOWTECH/smartlife-matter-lab/actions/runs/47463572014/artifacts/15908677091)保留至 2026-12-12 UTC；需登入有權限的 GitHub 帳號。

IPv6 echo 只證明這個 emulator 主機別名可往返，不代表 Matter 節點位址可達或認證／配對成功。此輪沒有啟動 HA 或 Matter 裝置。這是第二輪的歷史紀錄；後續已安裝簽章驗證過的 Smart Life，並加入真實 HA / Matter 節點與訪客配對操作。最新進度見上方 App 實測段落。

## 重現已成功的軟體核心路徑

```mermaid
flowchart LR
  HA[HA Core DemoLight] <--> HUB[RiDDiX Standalone]
  HUB <--> MATTER[真正 Matter 節點]
  MATTER <--> APP[Smart Life 訪客 App]
```

第三十三輪已實測的組合：HA Core 2026.9.1、RiDDiX 2.1.0 Standalone、國際版 Smart Life 7.2.3、Android 15 模擬器。單一 `light.matter_lab` 透過 serverMode 匯出；App 中顯示 Cyprus，對應關係由實際點擊造成這盞 HA 燈的狀態變化確認。

1. 在本 repo 的 Actions 選擇 **Android Smart Life lab readiness → Run workflow**。
2. 填入自己已核對來源、檔案 SHA-256 與發行者憑證 SHA-256 的國際版單一 APK。工作流程會先核對 package、簽章與檔案，再安裝。
3. 設定 `matter_pairing=true`、`matter_ipv6_ula=true`、`matter_routable_only=true`、`pairing_method=qr_guest_dns_relay`；`matter_mdns_reflector=false`、`matter_dns_proxy=false`、`camera_control=false`。
4. 工作流程自動產生本輪真正節點 QR，讓真正 App 以訪客模式掃碼；開發憑證會出現可見的 Uncertified Device／Add Anyway。QR 與 HA Token 留在私有 runtime，掃碼畫面不保留。
5. 檢查 `smartlife-guest/report.json` 的每次操作、`matter-app-final.json` 的 App 階段快照，以及獨立控制器是否跳過。App 點擊階段只能讀 HA；反向同步階段只寫 HA、不操作 App。
6. 依各輪證據評估結果：第三十三輪 10／10 通過不抵銷第三十五輪的未轉態。fabric 增加、獨立控制器成功或 CI 前置環境成功，都不能單獨代表 Smart Life 完整通過。

這個設定包含模擬器內的真實 DNS 記錄轉播、預授予權限與臨時 IPv6 路由調整；結果限於該隔離環境。HAOS add-on、實體設備、一般區域網路與 Tuya hub 遠端控制另列為未測項目。

### 在本機驗證網路等待的收集器邏輯

```sh
python3 tests/check_wifi_preflight.py
```

只用 Python 標準函式庫重播「先失敗後穩定、反覆變動、永不就緒、逾時才返回」等情況，確認必須期限內連續兩次 ready，並保存全部樣本。這不是 Smart Life 模擬器，也沒有執行 Matter 配對；輸出 PASS 只代表這段等待邏輯通過檢查。

## 啟動環境

在 **Actions → Android Smart Life lab readiness → Run workflow** 手動啟動。沒有排程或 push 自動啟動；同時最多一輪，此 workflow（android-lab.yml）25 分鐘上限，產物保留 7 天；entity-types.yml 為 180 分鐘、cleanup-evidence.yml 為 20 分鐘。此 repo 已依擁有者指示改為公開；僅執行沒有個人帳號的隔離測試。

預設使用 Ubuntu 24.04、KVM、Android API 35 x86_64、Google Play Store 系統映像。所有 action 固定到已查核的 commit。GitHub Token 只有讀取程式碼的權限，不交給 Android；提供給設定工作的個人 Token 未加入 repo 或 Secrets。

不填 APK 時會開啟 Smart Life 的 Play Store 頁面，保存畫面與登入需求。Tuya 官方國際版下載頁目前導向 Google Play。中國區入口的 `com.tuya.smartlifeiot` 與這裡要驗證的國際版 `com.tuya.smartlife` 不同，不混用結果。

已有合法取得的國際版 APK 時，可填入三個欄位：

- `apk_url`：HTTPS 下載 URL。
- `apk_sha256`：該檔案的 SHA-256。
- `apk_certificate_sha256`：從可信來源獨立核對的發行者憑證 SHA-256。

程式會檢查檔案雜湊、Android 簽章和 package name，才安裝及啟動。僅支援單一 APK；split APK / APK bundle 需另做安裝流程。不要把密碼填入 workflow input。沒有 APK 時，Google Play 登入需要帳號持有人操作；此流程不建立帳號或猜測登入資訊。

提供 APK 後會進一步執行 `scripts/smartlife_guest.py`，依畫面上可見的按鈕操作訪客模式與新增裝置，保存逐步 UI XML 和截圖。遇到帳號表單或未識別的畫面時停止並記錄；這個公開 workflow 不接收個人帳號或密碼。[Tuya 官方文件列有訪客模式](https://developer.tuya.com/en/docs/iot/user-manual-for-tuya-smart-v3177?id=K9obrofrfk4sk)，但是否能操作 Matter 必須由實測判定。

勾選 `matter_pairing` 時會嘗試在同一 runner 啟動隔離的 HA Core 2026.9.1（官方 DemoLight）與 RiDDiX 2.1.0 Standalone 節點，將它即時產生的真實配對碼輸入 App。只保存 fabric 數量與該測試燈的 HA 狀態；Token、配對碼、fabric 私鑰及原始服務日誌保留在不會上傳的 `runtime/`。含配對碼的文字會遮蔽，輸入欄位非空時不截圖。這個選項正在實測，不能把提交配對碼視為配對成功。

配對實驗會在這台拋棄式模擬器預先授予 App 的藍牙掃描／連線／廣播與前景位置權限，並記錄 Android 回報的權限狀態。若 runner 有 tcpdump，僅記錄 Matter UDP 15540 / 5540 / mDNS 5353 的封包標頭及長度，不保存封包內容。這些都是測試環境設定，沒有操作個人手機或正式 HA。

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
| `smart_life_matter_pairing` | 區分尚未執行、已提交真實配對碼及觀察到 fabric；不能單憑提交就判定成功 |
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

`matter_ipv6_ula` 是隔離 runner 的可選路由實驗：在 Hub 啟動前加入 `fd00:574f:4f57::1/128`，讓節點真的廣播該位址；結束時移除。Android 額外探針直接發現 `_matterc._udp`，對解析出的每個位址量測同主機專用 UDP echo，結果保存為 `matter-discovery-android.json`。這不會修改 Smart Life 或代替它配對。

`matter_mdns_reflector` 是下一個可選隔離實驗：先用 Android 探針量測原始 Matter DNS-SD，再在 runner 實體介面與 loopback 之間原封轉送 IPv4 mDNS，重測後才由 Smart Life 配對。它不修改 App、配對碼或 Matter 認證。主機只保存標準 DNS-SD 公開欄位及封包計數；所有程序隨這輪結束。`acceptance.json` 將 SL-01 配對結果與控制／反向同步分開，後兩項在沒有證據時保持未執行。

`matter_dns_proxy` 使用不同的 DNS-SD 回應器重新發布主機已發現的**同一真實節點**；保留服務名稱、SRV port、TXT 與 IPv4/IPv6 位址，並由真實 discriminator 產生標準 discovery subtype。它只改廣播回應方式，沒有替換 Matter 裝置或完成任何配對。在此前另測 `_matterlab._udp` 作為一般 UDP 服務對照。

`matter_routable_only` 必須搭配 ULA，在這台拋棄式 runner 的 Hub 啟動前暫移 link-local 位址，使真實節點只廣播可路由位址；結束時先停容器，再恢復原 link-local、移除新增 ULA。此選項僅供 CI 診斷，未對任何個人手機或正式網路執行。

`pairing_method=qr` 使用節點原始 QR payload，預先產生只存於 runtime 的圖片，以 Android 官方 `-camera-back imagefile:...` 餵給真正相機，讓 Smart Life 自己掃碼。這與手動碼對照發現方式資訊的差異，不注入或偽造 App 配對回應。進入 Scan 後不保存任何截圖，避免相機預覽洩漏 QR；文字仍做輸入遮蔽，配對結果以 App UI XML、fabric 及 HA 狀態判定。

`camera_control=true` 需搭配 `pairing_method=qr`、`matter_pairing=false`，只把公開文字 `WOOW CAMERA PROBE 20261205` 送入相機。此模式不啟動 HA／Matter，允許保留公開圖的預覽截圖；其 `camera-acceptance.json` 只驗收相機呈現，Smart Life 配對始終為 NOT_RUN。一般真實 QR 模式仍不保存掃碼後截圖。預覽檢查最多三次，診斷例外不會中止 App 操作。
