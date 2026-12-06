# 2026-12-06 接續診斷：逾時、模式與清理證據

本次沿用原工作樹與 Helmholtz 成員；先核對 CI 無執行中或排隊工作，再執行清理專用診斷及單輪風扇、門鎖 App 診斷。原 [26 類逐項結果](entity-results.md)、155 項 native 檢查與舊失敗均保留；新增結果不併入原通過數。沒有進行服務遷移或生產設備操作。

## 清理機制：新增實際 Android 程序證據

原程式可能把 ADB 讀取失敗誤當程序消失；ADB timeout 也可能在寫入清理報告前中斷。另有缺少 reverse 移除欄位仍預設成功的判定。已先以會失敗的回歸案例重現，再修正成：只有成功讀到當次程序不存在、reverse 不存在，以及 run／case／serial／精確程序身分符合，才能驗證通過。失聯或讀取失敗會落盤為 `unverified`，不宣告清理成功。

[清理 CI 47596378450](https://github.com/WOOWTECH/smartlife-matter-lab/actions/runs/47596378450)使用拋棄式 Android 35，實際啟動 Node 程序及 ADB reverse。三項結果如下：

| 案例 | 觀察與判定 |
|---|---|
| 正常退出 | SIGTERM 後程序消失、reverse 移除；另外獨立查詢確認 |
| 忽略 SIGTERM | 轉為 SIGKILL 後程序消失、reverse 移除；另外獨立查詢確認 |
| 不可達 serial | 故障注入當下 exit 2、`unverified`、程序仍存在；恢復原 serial 後才清理並驗證通過 |

這是實際 Android 程序 fixture；未安裝 Smart Life，也未測 Matter 控制或實體設備。[原始摘要](../evidence/2026-12-06-resume/android-cleanup/summary.json)與[故障當下報告](../evidence/2026-12-06-resume/android-cleanup/unavailable_serial/fault-unavailable.json)均保留。ZIP SHA256：`8e1965b20362fcec390c1a0fb2dde75acf73c4c7570c620535c56273b74a4833`；五項內部雜湊一致。

**舊漏水案例的 guest relay 清理證據仍未驗證。** 新的 fixture 通過不能補成舊案例已清乾淨。

## 模式差異：縮小橋接器假說，App 尚未證明修復

原 App 風扇與加濕器畫面在 HA 已開啟時，數字更新但模式仍選 Off。新增獨立原生 Matter 實讀，取樣 HA 更新後約 0.25／2／10 秒的 FanControl mode、百分比、speed 欄位：[15 個新樣本與完整報告](../evidence/2026-12-06-resume/native-mode/report.json)。

| HA 狀態 | 原生 Matter 實讀 |
|---|---|
| 風扇 on、75% | fanMode 3／High，百分比75、speed3 |
| 加濕器 on、目標33 | fanMode 1／Low，百分比33、speed1 |
| 加濕器 on、目標60 | fanMode 2／Medium，百分比60、speed2 |
| 關閉 | fanMode0、百分比0、speed0 |

新樣本未出現 Off 與 On 的矛盾；但與舊 App 是不同配對 session，沒有重現其先前 App 寫入歷史，也沒有證明 App 的訂閱接收或顯示正確。App 綁定、快取與訂閱消費仍是假說，不能直接指認唯一根因。兩個測試節點刪除後 GET 404，四個己有程序均已退出。

## 新增被動 HA 事件稽核

`entity_service_audit.mjs` 訂閱 `call_service`／`state_changed` 全域事件，落盤前只保存選定 fixture 與允許欄位，不送服務命令；只保存允許的數值、狀態與 context。token 只透過私有檔案讀取，不放在程序參數或公開證據。App 啟動前必須收到兩個訂閱 ACK，並確認當次 PID、start ticks、完整 argv、cwd 及 ready；補清理也驗證這些身分，避免停止外來程序。

[HA-only 校準](../evidence/2026-12-06-resume/ha-service-audit/report.json)實收到2次服務事件、2次狀態變更，兩組 context 相符；僅驗證觀察器，沒有 App／Hub／Matter。最終17項觀察器離線測試與9項程序身分測試通過。HA-only 後曾補輸出滿額／關閉逾時收尾，整合時再加入安全身分比較與 Node 版本；交付報告保留實跑與當時來源 hash 的差異，最新 CI 版本另記。

`call_service` 在服務 handler 執行前發出，只證明服務被呼叫；不能單獨證明執行完成、App 來源或實體動作。缺事件也須先核對觀察器完整性、exact entity target 與 allowlist。

真正 App 的取證方式：在 Actions 的既有 **Smart Life entity type matrix** 選 `profiles=fan,lock`、`topology=standalone`、`ha_service_audit=true`，其餘沿用驗證過的 APK 雜湊。App 指令階段只操作 App、唯讀取 HA，保留逾時，不重點或用 HA 補寫成成功。`ha-service-events.jsonl` 在停止後納入每項證據 SHA256。

第一輪 [47597378518](https://github.com/WOOWTECH/smartlife-matter-lab/actions/runs/47597378518)在 App 啟動前被身分檢查擋住；風扇尚未配對、門鎖未嘗試，不能列為 App 控制失敗。觀察器曾訂閱成功並正常關閉，服務與狀態事件各0。原產物16個指定雜湊中15個一致、1個 relay 清理報告被後續 fallback 重寫；[差異記錄](../evidence/2026-12-06-resume/app-precondition-failure/integrity-difference.json)保留預期／實際 digest，不回填成全部通過。

主線[真 Node 短程序觀測](../evidence/2026-12-06-resume/observer-startup/actual-node-observation.json)重現啟動立即 `/proc/cmdline=[]`、約0.2秒後完整；另[真 HA-only 整合](../evidence/2026-12-06-resume/observer-startup/ha-only-integration.json)在同樣 symlink／18123 介面正常通過。五個[受控故障案例](../evidence/2026-12-06-resume/observer-startup/empty-argv-hook.json)證明：把瞬間空 argv 寫成預期身分，後續即使程序正常也會拒絕。原 CI 私有 manifest 未保存，因此當輪唯一原因仍不能追認。

已改為保存預期 argv 與實讀 start ticks，雙 ACK 後仍要求完整現存 argv／cwd／ticks 相符；新增只保存 bool／長度／位置的比較證據，未知 argv 不公開。fallback 只處理未驗證資源，補清理寫到獨立目錄，保留原個案證據與 SHA256。這兩個缺口均有修正前失敗、修正後通過的回歸證據。

修正後單輪 [47598540473](https://github.com/WOOWTECH/smartlife-matter-lab/actions/runs/47598540473)已完成。[原始個案](../evidence/2026-12-06-resume/app-focused/batch.json)、[獨立審閱](../evidence/2026-12-06-resume/app-focused/reviewed-outcome.json)與[128項雜湊索引](../evidence/2026-12-06-resume/app-focused/verified-original-files.json)均保存；71個風扇、57個門鎖 hash 全部一致。

| 本輪實際 App 操作 | HA 服務／狀態與畫面 | 判定 |
|---|---|---|
| 風扇 Low／Middle／Off | 分別觀察到 set_percentage約33.33／66.67、turn_off；HA33／66／0，context與狀態相符，各指令視窗3個目標UDP | App→HA三項基本控制通過 |
| HA風扇開啟75%，不操作App | HA turn_on及on75確認；約10.7／30.6秒畫面仍Off，Speed Setting與Current Speed均0 | 反向同步失敗；不能沿用舊輪數字75成功結論 |
| 門鎖 Unlock | 觀察到lock.open及locked→opening→open；視窗5個目標UDP | 到達HA並完成unlatch；不是HA unlocked |
| 隨後門鎖 Lock | 30個HA樣本均open；約32.5秒完整視窗內指定lock.lock事件0、目標UDP0，capture kernel drop0；畫面仍選Lock | 再次逾時；失敗縮小到已觀察的HA鎖服務之前，唯一根因未定 |

風扇共5個服務／5個狀態事件（含兩個有標記的HA反向服務），門鎖1個服務／2個狀態事件。兩項在ready及實際App launch前所有身分比較均成立，雙訂閱有效、最後正常closed／exit0。App命令階段測試HA寫入0、獨立控制器0；缺事件不是觀察器未啟動的空結果。

本輪直接查看風扇18／21、門鎖17 PNG，原成員另[獨立覆核](../evidence/2026-12-06-resume/app-focused/independent-event-review.json)。影像保存在原CI產物與本機取證目錄；公開專案只增加文字及影像hash，沒有新PNG上傳。**原CI仍為failure，兩類不能宣告完整雙向通過。** [兩個個案及最後補清理](../evidence/2026-12-06-resume/app-focused/final-cleanup.json)均確認relay／reverse／HA-Matter stack／觀察器已停止；本輪128個hash未再被fallback改寫。

這些事件支持門鎖第二次操作未觀測到達指定HA鎖服務；不支持「已收到lock.lock但HA處理超時」的說法。仍不能唯一區分App選中選項no-op、觸控處理、送出路徑或其他前置語意。風扇則仍需同session的原生訂閱／推送證據，才能再分服務端報告與App接收／顯示；本輪沒有把不同session的native讀值當作App推送通過。

門鎖的[靜態來源及舊證據覆核](../evidence/2026-12-06-resume/lock-source-review.json)另確認：`Unlock→HA open` 符合所選 Unbolting 映射，既有 native 曾在 open 後約2.1秒完成 lockDoor→locked。舊 App Lock 視窗30個 HA 樣本仍 open，目標 UDP0、kernel drop0；支持服務之前未送出／未到達的假說，不能直接歸因 fixture 不支援上鎖，也不能指認唯一 App 根因。

## 現場驗收缺少的條件

本機未安裝 adb／docker，USB 未觀察到 Android 手機；Tailscale daemon 未啟動，因此無法列出同網路測試端。既有任務沒有現場測試 HA 位址。這些是本次可見條件，不代表現場沒有設備。

需要現場提供可測 HA Core／HAOS 的連線方式與可用時段，以及同 LAN 的 Android 手機。手機解鎖與 Smart Life 供應商登入仍由現場人員處理。沒有這些條件，不能宣告 HAOS、實體手機、實體窗簾／燈／溫控器／風扇／感測器或雲端遠端控制已驗收。

本次重用既有 Python／Node runtime，每項新增測試／產物按上限執行容量檢查，保留30GiB。沒有移除其他任務檔案。完整診斷索引見[接續摘要](../evidence/2026-12-06-resume/resumption-summary.json)。
