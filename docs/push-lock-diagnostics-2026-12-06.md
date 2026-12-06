# 風扇推送與門鎖能力隔離診斷（2026-12-06）

本次沿用原團隊、工作樹與手動 CI，集中診斷 Smart Life 風扇反向同步及 Lock 逾時。原真正 App run47598540473 的失敗、26類／155項 native 結果、39個保護檔案均保留。以下為軟體實測，未包含實體 HAOS／手機／設備驗收。

| 本次焦點 | 實際結果 |
|---|---|
| 真正 App 風扇 | Low／Middle／Off→HA33／66／0通過；HA75／0的畫面數字更新，但模式仍Off，部分成功 |
| 真正 App 二態鎖 | Unlock→HA unlocked；單次Lock30秒仍unlocked，失敗保留 |
| 工具與清理 | 配對輸入、空完成列表等待、PID退出及stop後容器證據已有回歸；功能兩輪清理確認 |
| 實體驗收 | 缺現場測試HA端點／存取與持有人可操作手機，仍阻塞 |


## 原生風扇：有真正後續推送

[原生報告](../evidence/2026-12-06-push-lock/native-fan-push.json)使用新的 standalone 風扇、原有 HA2026.9.1／RiDDiX2.1.0／Matter.js0.18.0。明確訂閱 endpoint1 的 FanControl514／屬性0–6與 OnOff6／0，請求2／10秒，停用自動訂閱與重訂閱。

初始報告另計，HA75%與0各收到一次後續報告，約159／146ms；75%時 fanMode3、percent75、speed3，0時均歸零。觀察期間對實際 ClientInteraction 方法計數，read／subscribe／invoke／write均為0。因此這次確實觀察到推送，不能把初次讀取當成更新。這只能排除「此版本完全無法推送」；不能證明另一個 App 工作階段訂閱正確、收到報告或畫面已修好。

## 真正 App 的訂閱與新一輪畫面

[風扇真正 App run47617203060](https://github.com/WOOWTECH/smartlife-matter-lab/actions/runs/47617203060)完成配對與Low／Middle／Off→HA33／66／0，App指令階段沒有HA API補寫。[逐項證據](../evidence/2026-12-06-push-lock/app-fan-subscription.json)核對74／74hash，HA audit5服務／5狀態事件並正常關閉，relay與容器清理已驗證，Hub／HA實際stop後exit0。

只收到1個SubscribeRequest，屬性路徑為endpoint／cluster／attribute全萬用字元（JSON為null），min0／max65535、keepSubscriptions=false，另有1個event path但未收集內容。trace有完整開始／結尾、沒有截斷或寫入錯誤。因此不能再以這輪證據稱App完全沒有訂閱FanControl；仍不能從請求單獨證明接受、協商間隔或ReportData送達。

| 比較 | 原生明確訂閱隔離 | 本輪真正 App |
|---|---|---|
| 屬性請求 | endpoint1／FanControl514屬性0–6、OnOff6／0 | 全萬用字元 |
| 請求min／max秒 | 2／10 | 0／65535 |
| HA75之後 | 後續callback含mode3、percent75、speed3 | 畫面Fan Mode仍Off，Speed Setting／Current Speed為75／75 |
| 證據邊界 | 原生callback證明此新工作階段接收值 | 沒有取得App解碼後值或輸出的ReportData內容 |

HA75後約10.643／30.684秒的兩張畫面均為Off／75／75；HA0後對應畫面Off／0／0。75的兩張App區域逐像素相同，0的兩張原PNG整檔相同。圖片預覽曾顯示不完整，但已由原始像素比較排除『原檔黑畫面』，未改圖或補圖。數值基本同步本輪有證據，模式仍不一致，整體只列部分成功。

原run47598540473的Off／0／0反向失敗與紅燈不變。新一輪數字更新不能當作跨輪穩定修復，也不能歸因於診斷hook或配對工具修正；尚未對齊所有輪次變因。已進一步完成[萬用字元原生隔離](../evidence/2026-12-06-push-lock/native-fan-wildcard.json)：屬性[{}]、min0／max65535、keepfalse，1初始＋2後續報告；HA75／0分別136／122ms回傳正確mode3／0、percent75／0、speed3／0，觀察read／重訂閱／invoke／write均0。本次native實際協商max60，App的協商值未收集。未帶入App未知的event path，data-version／工作階段亦不同，不能稱整份App請求複製；這兩個請求條件本身未重現模式故障。仍需App工作階段實際ReportData及接收後映射的證據。

## 門鎖：明確另列二態能力變體

原 openable DemoLock 的 Unlock 造成 HA open，後續 Lock30秒仍open，期間沒有指定lock.lock／目標UDP。保留原來源與catalogue，另以官方 DemoLock(openable=False) 建立 `binary_no_open`，只允許單一 standalone lock；啟動必須實際讀到 supported_features0，預設仍為原本 openable。

[HA 原生隔離報告](../evidence/2026-12-06-push-lock/ha-only-binary-lock.json)完成 locked→unlock→unlocked→lock→locked，2個服務／4個狀態事件、observer正常關閉。這不是 Matter／App 功能驗收。

第一次[真正 App 變體嘗試](https://github.com/WOOWTECH/smartlife-matter-lab/actions/runs/47614242814)在配對碼輸入頁遇到 `StopIteration`，fabric0，沒有功能操作。40／40指定hash一致。該次relay的TERM後proc讀取失敗，雖guest回報stopped且reverse移除，仍缺正面PID不存在證據；原 cleanup=false 與 CI failure 保留。不能從這次推論變體相容或不相容。

第二次[真正 App 變體嘗試](https://github.com/WOOWTECH/smartlife-matter-lab/actions/runs/47616390198)成功提交碼、fabric1／commissionedtrue，但完成頁只有空rvDeviceList與停用Done，沒有成功卡／名稱，收集器立即unknown停止，尚未送Unlock／Lock。45／45hash一致；relay明確absent、reverse移除，Hub／HA在stop後實測exit0且owner／ID核對通過。本輪cleanup已驗證，仍不是App功能成功。依此原頁加入30秒有限唯讀等待：只接受精確APP／焦點／空清單／disabledDone骨架，不按鍵、不設配對成功；完整成功卡仍沿用原判定。4項回歸及實際12.xml唯讀重播通過。

第三次[真正 App 二態鎖 run47617918941](https://github.com/WOOWTECH/smartlife-matter-lab/actions/runs/47617918941)已到達成功卡與控制面板，[功能證據](../evidence/2026-12-06-push-lock/app-binary-control.json)60／60hash一致。Unlock造成唯一lock.unlock與locked→unlocking→unlocked；接著單次Lock等待32.661秒、30筆樣本全部unlocked，指定lock.lock為0、目標UDP為0，沒有HA補寫或獨立控制器補操作。捕獲drop0；Unlock時間窗5包不能單憑標頭解碼命令，Lock零包也不證明App接受了tap。Unlock後／Lock前／逾時三張PNG整檔相同，仍選中Lock，與HA unlocked不一致。反向測試因Lock失敗未執行。

本輪relay正面absent／reverse移除、audit正常關閉，Hub／HA在stop後exit0與owner／ID驗證，cleanup=true。二態變體改掉open/unlatch語意，仍未消除Lock逾時；不能把原問題只歸因於Unlatched狀態，亦不能稱鎖已修好。三輪CI紅燈都保留。

[同變體原生 Matter 對照](../evidence/2026-12-06-push-lock/native-binary-lock.json)亦已完成：實際DoorLock unbolting=false、requirePinForRemoteOperation=false。每項只呼叫一次unlockDoor／lockDoor，HA分別經unlocking→unlocked、locking→locked；LockState訂閱另有1初始＋2後續報告，值2／1，零Matter read／重訂閱、零測試器HA API補寫。callback約232／218ms，HA終態首次讀到約2305／2291ms，不能把早到的callback當作HA或實體鎖已完成。本次3程序exit0且消失、節點刪除後404、無task埠監聽。此新工作階段排除『二態fixture普遍不能執行lockDoor／推送LockState』，仍不能代替App工作階段的命令與回報證據。

## 工具修正與診斷邊界

配對碼輸入原本無條件Back，若IME尚未開啟會離開頁面；回歸先重現StopIteration，再改為輸入一次、僅唯讀重新確認同一可見表單與Next，不保存帶真實碼的畫面。4項測試涵蓋未開IME、Next延遲、錯碼／缺欄位、外來頁面。

退出probe的原始失敗也先重現。TERM後有限觀察期間允許再讀unknown，但唯有後續成功取得明確absent才可通過；過渡讀取錯誤保留並標示由正面不存在證據解決。持續失聯仍unverified，不會對未知／外來PID補送KILL。5項清理回歸及既有owner／fallback檢查通過；這些是隔離回歸，不代替本輪Android清理證據。

容器退出碼改為stop後、rm前以同一container ID核對owner及State。原pre-stop數值另外保存；8項回歸包含實際137不得被舊0遮蔽，及身分不符／仍運行／inspect失敗拒絕移除。程序已停止與正常exit0分開解讀。原產物沒有失敗瞬間完整視窗／proc dump；Back／IME與proc消失是隔離回歸可重現的機制，尚不能宣稱它們是該次異常唯一已證根因。

訂閱觀測預設關閉，只允許單一standalone fan加HA被動事件稽核。從固定image複製的CLI必須符合原SHA256與唯一函式錨點，掛載隔離副本，不修改原image。只保存數值路徑、間隔與旗標，限制記錄數與大小；完整嚴格schema及退出結尾驗證後才匯出，不記錄PIN／raw request／session／fabric資料。

[原生觀測校準](../evidence/2026-12-06-push-lock/native-fan-trace-calibration.json)精確記到上述路徑，1初始＋2後續report，觀察零輪詢。hook在handleSubscribeRequest驗證前，故單靠trace只證明收到哪些請求，不能證明它們被接受或送達App。trace_closed也不等於exit0，退出碼另列。

## 現場驗收條件

仍缺可用的測試HA端點／存取及同LAN手機條件；手機解鎖、供應商登入由持有人處理。本次沒有執行正式服務操作或遷移。現有Android模擬器中的真實Smart Life與HA軟體fixture，可以驗證協定與App行為，不能替代實體硬體驗收。原教學站在目前帳號仍NOT_FOUND；目前更新目的地為此公開GitHub。
