2026-12-06 climate（溫控器）Smart Life 再測：整理後摘要

本目錄只放由原始 GitHub Actions artifact 整理出的 JSON 摘要、雜湊與文字，不含 PNG、XML 或原始日誌。
原始 artifact 的 ZIP SHA256 列於 climate-runs-2026-12-06.json 的 zip_sha256；每個欄位旁的 source_fields 指出原始檔名。
artifact 保留 7 天（預計 2026-12-13 到期）；整包 ZIP 已另存於維護者的本機任務目錄，雜湊與上方相同。

- climate-runs-2026-12-06.json：run #19（standalone）、#20（bridge，App 前環境前置停止）、#21（bridge 重測）的狀態、fabric 時間線（epoch 秒）、HA 被動稽核事件數、清理、Wi-Fi 樣本計數與各截圖 PNG 的 SHA256。
- dt116-crosstab-2026-12-06.json：終態 DNS-SD 的第二筆 DT=116 記錄與 fabric 時間線的跨案例核對（85 個案例目錄、62 個有啟動 App 的案例；只掃維護者本機各輪 artifact 解壓目錄，公開倉庫 evidence/ 內 1 份位元組相同的複本不重複計入；本接手任務自己的複本不算）。由原始 artifact 整理，不含本機路徑或憑證；結論與限制見 docs/climate-diagnostics-2026-12-06.md〈終態的 DT=116 記錄〉。
- source-review-summary.json：前團隊靜態原始碼審查（未跑 CI、未操作 App）的假設 H1–H5、建議與「未下結論」清單原文。
- SHA256SUMS：本目錄其他檔案的 SHA256。

範圍：GitHub 託管 Android API 35 模擬器、Smart Life 7.2.3 訪客模式；有啟動 App 的 #19、#21 onboarding 國家為 Canada（#20 沒有啟動 App）。實體手機、HAOS、實體溫控器皆未驗收。climate 在 Smart Life 的控制為「未驗收」。
