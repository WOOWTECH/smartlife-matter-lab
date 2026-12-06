2026-12-06 接續診斷文字證據

resumption-summary.json：總索引、各種證據範圍與現場缺口。
android-cleanup/：實際Android程序fixture；3案例通過。不是Smart Life／Matter／實機控制。
native-mode/：新的15個FanControl模式／百分比／speed讀值。不同於舊App session；不能證明App推送。
ha-service-audit/：HA-only觀察器校準，2服務+2狀態事件。交付與當時來源hash保留。
observer-startup/：真Node短暫空cmdline、真HA整合、5個受控hook及17項觀察器測試。
lock-source-review.json：舊53hash與pinned來源語意，未重跑舊測試。
app-precondition-failure/：47597378518，App未啟動；15hash一致、1relay報告被fallback改寫，差異原樣保留。
app-focused/：47598540473，真正App兩類配對及控制；128hash全一致，兩類清理驗證。風扇反向失敗、門鎖Lock逾時，原CI為failure。

原始新App產物：https://github.com/WOOWTECH/smartlife-matter-lab/actions/runs/47598540473/artifacts/15966610065
ZIP SHA256：52475c737f356c0c5089c2f7e682b000c1e4965f6baffdf2d66db14ea1eb0633
GitHub標示到期：2026-12-13T02:39:00Z。本機QA原包與PNG另已保存，公開專案未新增PNG。

原26類native155項與舊App結果未改寫；不代表實體手機、HAOS或實體設備驗收，也不是負責人已人工核可。
