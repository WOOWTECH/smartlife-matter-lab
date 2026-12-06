# 如何解讀逐類 Smart Life 實測

本實驗使用 HA Core 官方 Demo 實體、RiDDiX 2.1.0、真正 Smart Life 7.2.3 Android 訪客 App。數值與二態感測器的環境讀值由隔離 fixture 產生；燈、風扇等致動器則經 HA 原生服務操作。這能驗證軟體控制路徑，尚不代表實體硬體或 HAOS 部署已驗證。

| 觀察 | 可以得出的結論 | 尚不能得出的結論 |
|---|---|---|
| 獨立 Matter 控制器使 HA 轉態 | 該映射與協定操作在此環境可行 | Smart Life 能配對、控制或顯示 |
| 一度 fabric 1、commissioned true | 曾建立 fabric | App 完成加入並保留配對 |
| App 顯示加入成功卡 | 本輪 App 配對完成 | 功能控件、HA 轉態、反向同步均通過 |
| App 點擊後連續兩筆 HA 變成目標值 | 該次操作有對應轉態；仍須檢查起始狀態及期間沒有 HA 寫入 | 長時間穩定、多次重複或實體負載正確 |
| HA 改值後 App 兩張畫面顯示對應值 | 該次反向同步已有可覆核證據 | 其他型別與單位換算都正確 |
| 本輪 App Error 3062 | 這組 App／映射／拓撲被拒絕；原始提示保留 | 所有同類產品都不支援、或已定位根因 |
| 未辨識控件／載入中停止 | 採證尚未完成，應檢查實際畫面 | 裝置不受支援，或測項已通過 |

## 本輪環境的國家欄位更正

[61 次 onboarding 來源覆核](../evidence/2026-12-05-entity-types/onboarding-region-audit.json)發現，單 CT、9a、7c、13 類、第一次 bridge 七類及 targeted 七類重試均顯示 Canada；9b 九類顯示 United States of America。先前部分整理文件沿用 USA，現已更正，原始產物與 Git 歷史保留。這只是訪客 onboarding 的國家選單，不代表已辨識實際雲端服務區域，也與 HA fixture 的 TW 欄位不同。

9b 的網路阻擋與後續 13 類成功進入配對，同時改變了國家選單與前置檢查，不能把改善只歸因於網路檢查。第一次 bridge 與 9a／7c 都是 Canada，但拓撲對照仍不能單獨定位 3062 根因。

## 已確認的採證缺口

[第一批九類](../evidence/2026-12-05-entity-types/app-attempt-9a.json)中，開關燈、調光燈和風扇已配對，但原生面板的可見控件沒有 clickable 標記。新 selector 僅允許原始畫面已覆核的 `HomeScene_SwitchView_Switch` 或完整 `Fan Mode` 選項配置，使用當次 XML 邊界量測座標。功能是否通過仍要等新的 App 操作與 HA 觀測，XML 重播本身不算實測通過。

溫度成功卡後曾只出現 `panel_status_layout`／`panel_loading_back`。新增約 90 秒、完全不送輸入的觀察；未知畫面仍停止。亮度控件在第一批調光燈畫面尚未出現，不能提前假設完整調光可用。

[13 類補測的四類覆核](../evidence/2026-12-05-entity-types/app-attempt-13-main.json)已取得真正操作結果：一般燈 App 開／關與 HA 反向開／關均有對應畫面；風扇 App Low／Middle／Off 使 HA 百分比變為 33／66／0，但 HA 反向 75／0 時面板仍為 Off。調光燈只完成 App 開啟，亮度尚未辨識；溫度面板維持初始 21.50，未反映 HA 的 23.5／18.5。不能把這四種結果合稱全套通過。

[targeted 七類重試](../evidence/2026-12-05-entity-types/app-target7-main.json)與[四類獨立覆核](../evidence/2026-12-05-entity-types/app-target7-secondary.json)已補上真正操作及 10／30 秒反向畫面。開關基本雙向通過；調光燈的基本開關雙向通過，但亮度沒有控件可驗證。風扇 App Low／Middle／Off 對應 HA33／66／0；HA75／0 反向數字正確，但 Fan Mode 仍為 Off。溫度兩個值在約11／31秒仍顯示21.50；照度為未提供錯誤碼的一般配對失敗，雖短暫 commissioned=true，最後仍為 fabric0／false。

門鎖實際 Unlock 讓 HA locked→open，屬於 unlatch，不能稱為 unlocked；接著 Lock 等待30秒仍為open，收集器停止。加濕器 Fan Mode Low／Off 可使 HA 開／關，Low 同時把目標濕度40改成33。HA反向33／60／關閉時，Speed Setting／Current Speed 顯示33／60／0，但 Fan Mode 仍為Off；環境 current_humidity 一直是35，不能把 Current Speed 稱為實際濕度讀值。沒有辨識到獨立濕度設定控件，因此加濕器只列部分成功。App命令階段均沒有HA補寫。

採證器後續僅允許「未找到控件且未送輸入」的亮度／濕度附加測項保留 `NOT_TESTED` 後繼續已辨識的開關與反向測試。未知主電源仍停止；任何已送出的命令若超時也停止，不重試或用 HA 寫入補成成功。

同一批原始面板也確認：開關是底部 `Power` 字樣正上方的可見電源符號，門鎖是 `Lock Status` 下唯一的 `Lock`／`Unlock`，加濕器則被映射成 `Fan Mode` 面板。新選點要求相應型別、完整語意配置、唯一節點和當次量測邊界。加濕器的 Low／Off 僅作電源測試，不能稱為原生濕度設定介面。一般「Failed to add the device」和明確 `Error 3062` 均保留為停止終態，不會點 Add again；原因未知時不補造錯誤碼。

## 3062 的來源與對照限制

涂鴉的 [Supported Matter Device Types](https://developer.tuya.com/en/docs/iot-device-dev/Matter_Product_Feature_List?id=Kd2wjfpuhgmrw) 列有 Extended Color Light 與 Window Covering 的 App 映射，但頁面更新日期為 2024-08-19。文件列表不能替代固定 App 版本的結果。[互通文件](https://developer.tuya.com/en/docs/iot/interoperability?id=Kd5alaz2qujgj)另說明第三方產品可透過 QR 或手動設定碼加入；本實驗使用當次真正節點的手動碼。

涂鴉公開的 [iOS Matter SDK error enum](https://tuya.github.io/tuyasmart_home_ios_sdk_api_reference/ios-arm64_2_thing_smart_matter_kit_8framework_2_headers_2_thing_smart_matter_kit_errors_8h_source.html) 將 `3062` 命名為 `kThingSmartMatterPidNotExist`，註解是 matter pid not exist。這是產品識別／分類映射值得檢查的線索；來源是 iOS SDK，不能直接證明 Android 7.2.3 使用相同路徑，也不能單憑名稱定位本次拒絕原因。實驗保留原開發 VID/PID（DNS-SD TXT `VP=65521+32768`，即 0xFFF1／0x8000），不以其他廠商身分繞過。climate 的 standalone 在 12-05（9a）與 12-06（run 47620185293）兩次獨立 runner 都得到 3062，且 3062 前都曾短暫 fabric1；兩次一致不等於根因。bridge 子卡名稱 mts150 是否為雲端後備範本名稱只是推測。Tuya 公開的支援裝置類型清單是韌體 SDK 清單，不等於 Smart Life 對第三方溫控器提供面板。

涂鴉的 [Matter Sub-Device Config File](https://developer.tuya.com/en/docs/connect-subdevices-to-gateways/tuyaos-gateway-datapoint-engine?id=Kcmcy0x2r5936) 另說明，Matter 與 Tuya DP 的轉換使用配置檔，首次接入時可由 App／相容閘道向雲端取得。這能解釋為何協定屬性可讀，仍需要另外驗證 App 的品類與面板映射；它只是架構背景，尚未證明本次拒絕或顯示問題由哪個配置造成。文件更新於 2023-06-09，不能代替本輪固定版本 App 的實測。

原團隊檢查實際安裝的 [RiDDiX 2.1.0](https://github.com/RiDDiX/home-assistant-matter-hub/releases/tag/v2.1.0) bundle：有色彩能力時會同時加入 XY、ColorTemperature 與 HueSaturation。改用 XY fixture 仍會加入 HS，因此不是移除 HS 的有效對照。這也排除「建構程式漏加 CT」這個特定猜測；尚未證明全部實際屬性回應正確或定位 3062。

另以兩個新建、初始關閉的 CT／RGB 節點[實際讀取 ColorControl 屬性](../evidence/color-attribute-native.json)：兩者 current mireds 均為 250，CT 有效範圍 153–500，RGB 為 125–667，FeatureMap 與 colorCapabilities 相符。18 個指定欄位皆可讀，額外讀取 CT 不支援的兩個 HS 欄位所產生的錯誤原樣保留。這排除了本次「RGB 初始 CT 缺值或零值」假設；完整規範符合性、其他屬性與 3062 根因仍未證明。這項探針沒有 App 操作、HA 寫入或致動命令。

standalone 失敗案例（3062 等）的終態 DNS-SD 另有一筆 DT=116（Robotic Vacuum Cleaner）的 commissionable 記錄。跨輪核對 62 個 App 案例：這筆記錄只出現在 fabric 曾升到 1 又回到 0 的 11 個案例，其餘 51 個都沒有；App 啟動前的轉播（59 個有轉播資料的案例）都只有一筆記錄。現有證據不支持它是 3062 的原因：它不在 App 啟動時的廣告中，出現時間只能界定在 App 啟動之後、清理之前（配對期間沒有 DNS-SD 快照，確切時間未觀察）；依原始碼推論是失敗後節點重置的結果，未直接觀察。見 [climate 診斷](climate-diagnostics-2026-12-06.md)〈終態的 DT=116 記錄〉。

來源檔 `dist/backend/cli.js` SHA256：`ac9599b1e45272181184a46e5a3a2dc72d8896601d34ceedc2253e8faaacfa82`。相關 bundle 行為位於 190044–190050、190101–190109；standalone／bridge 分派位於 204307 起。

新的 `topology=bridge` 選項會使用現成 `featureFlags.serverMode=false`，保留原 fixture、VID/PID 及功能類型，另行記錄單實體 bridge 結果。預設仍為 standalone。這項對照測拓撲相容性，不能單獨隔離 HS、認證、雲端分類或其他原因，也不會覆寫原始 26 類結果。

[第一次 bridge 七類](../evidence/2026-12-05-entity-types/app-bridge-actuators.json)全部完成 App 加入；RGB、窗簾、溫控器與先前 standalone 的 3062 有所不同。但七者均停在 Gateway 清單，顯示 `Online device: 0 item` 和唯一子卡片，尚未進入子裝置面板，因此沒有功能命令或 10／30 秒反向寫值。[四類二態的獨立覆核](../evidence/2026-12-05-entity-types/app-bridge-binary.json)亦保留此未測範圍。

後續收集器只在本 case 已完成配對、明確 bridge 拓撲、唯一已覆核子卡片及穩定 App 前景下，點一次卡片文字位置，避開右上選單。若仍留在 Gateway 清單，不能因子名稱存在就視為已進控制面板，也不重點。子卡片的產品名稱（例如 Color Light）不代表 HA 感測器映射類型；仍須看實際子面板及 HA 因果結果。

[後續真正子面板七類](../evidence/2026-12-05-entity-types/app-bridgechild-actuators.json)已完成，並有[四類二態獨立覆核](../evidence/2026-12-05-entity-types/app-bridgechild-binary.json)。RGB確實進入月亮／電源頁，但一次點擊後30筆HA狀態均off；停止後沒有補寫或重點。窗簾原生頁的箭頭、暫停、滑桿可見，舊selector未識別，這是待補測的採證缺口。溫控器子頁XML回報載入失敗99999；舊guard在存圖前停止，因此不能把啟動時的privacy PNG當作錯誤畫面。12-06 bridge 重測 run 47626403410 在 Wi-Fi 前置通過後再次配對成功，子卡同為 mts150，點開一次後 15／16.png 均為 Loading failed.(99999)，未點 Retry、未送功能指令；此前 run 47620744482 在 App 啟動前被環境前置擋住，不計入。99999 兩次重現不等於根因，暫時性雲端錯誤亦未完全排除。見 [climate 再測](climate-diagnostics-2026-12-06.md)。

門磁兩態畫面確實改變，但「磁鐵靠近／分離」與HA door實體on=open的意義相反，不能只比對On／Off字樣就宣告完整語意正確。presence初始HAoff與之後HAon的三張完整PNG相同，只有最後HAoff改變Open高亮，故不能判兩值全通過。motion的Offline Device說明含router password，被舊guard誤分類為登入表單；修正後仍應停止於離線終態。leak在Done後ADB dumpsys逾時，尚未進子面板。

[單一窗簾補測](../evidence/2026-12-05-entity-types/app-cover-followup.json)已完成：12圖為加入成功、13為Gateway、14實際PNG為Offline Device卡片遮住窗簾面板。新guard正確分類、保留畫面且完全不送功能指令；新箭頭／暫停／滑桿selector只有12項真實XML／PNG重播檢查，這次未在App執行到。46個指定hash一致，HA維持closed／position0，該新案例的host／guest relay與ADB reverse清理均已確認；它不會改寫前一輪漏水cleanup=false。

[最後清理覆核](../evidence/2026-12-05-entity-types/bridgechild-cleanup-review.json)確認漏水案例主機stack已停、網路還原，但guest relay缺退出與ADB reverse移除的終態證據，仍保留cleanup=false。模擬器結束指令也回報TCP5554拒絕連線，不能據此補造guest PID已退出。舊fallback遇到relay stop非零時會提前raise，已改為仍執行本任務host stack stop，另列錯誤且維持失敗判定。後續單窗簾工作使用新GitHub-hosted Ubuntu VM；[GitHub文件](https://docs.github.com/en/actions/concepts/runners/github-hosted-runners)的隔離保證不等於上一輪relay清理成功。

另以新的隔離 cover／contact bridge 節點[實際讀取 reachable](../evidence/2026-12-05-entity-types/bridge-reachability-native.json)：兩者子端點2均為 `reachable=true`、clusterRevision6，Descriptor 類型分別符合 WindowCovering／ContactSensor 加 BridgedNode，HA 維持 closed／off。沒有 HA 寫入或致動命令。這不能證明前一輪 App 讀到什麼，也不能把其 Online0 解讀成這個屬性為 false。初次清理的 TCP TIME_WAIT／strict-bind 失敗及稍後普通 bind 確認埠釋放，均分別保留；案例未重跑。

兩種模式的預期導覽不同，圖中的後續步驟仍需各自取得實測證據：

```mermaid
flowchart LR
    HA[HA 單一隔離實體] --> Hub[RiDDiX]
    Hub --> S[Standalone 節點]
    S --> SP[App 裝置面板]
    Hub --> B[Matter Bridge]
    B --> G[App Gateway 清單]
    G --> C[唯一子裝置卡片]
    C --> CP[子裝置面板]
    SP --> V[App 操作與 HA 轉態核對]
    CP --> V
    V --> R[HA 改值與 App 畫面核對]
```

所有原始失敗、未測到的項目、清理與畫面雜湊均保留；覆核結論另存，不能將原始紅燈 CI 改寫為全套驗收成功。

## 感測器的短窗與接續觀察

[最後七類原始覆核](../evidence/2026-12-05-entity-types/app-attempt-7c.json)中，四個二態感測器配對完成，但在每次 HA 改值後約 7 秒的原採證窗內，面板沒有相應變化，目標 UDP 標頭也為 0。漏水截圖的差異僅在狀態列，不能算狀態同步。這些結果尚未證明反向同步，也不足以定位是否訂閱、連線或其他原因。

target retry 與子面板版本在 HA 服務連續兩筆穩定後的第 10／30 秒各取得一張新畫面，全程不送 App 輸入。bridge 感測器對照同時改變拓撲與觀察時間，因此即使成功，也不能將改善單獨歸因於其中一項。

遇到網路前置失敗時，新增探針只透過既有 shell Node 對兩個固定公開 HTTPS 端點做唯讀 GET，丟棄 body／headers，不重試、不跟隨 redirect、不修改 Android 設定。此 Node 使用 GNU glibc lookup，並未配置 Android netd resolver；其 DNS 失敗不能直接稱為 Android 或 Smart Life 的 DNS 故障。它也不能證明 vendor App 的連線情況。
