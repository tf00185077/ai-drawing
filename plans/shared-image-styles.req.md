# Shared image styles requirements

## Earlier instructions and clarification

> 只保留可讀取到完整資源的，模型有缺少的style preset就直接封存。

> preset是為了兼容舊資料的過度態，之後用mcp server存下來都會是image，對嗎?
> 用/draw選了image的內容帶出參數，我在後來discord畫面調整參數後送出，我調整的參數是否會生效?

## Current request

> 那安排計畫書，把preset資源拿掉，反正現在從頭開始，原本preset的內容也都是不能用的了。
> 這次計劃書寫好後一樣交給claude審核，這輪計畫書目的是:
> 要將discord的bot的出圖片和mcp的儲存格是以及prompt workbench三者作閉環，我需要1.以後跟agent說儲存特定style後，agent儲存資源 2.該資源可以被discord的bot的指令讀取，不用再重新啟動專案 3.prompt workbecnh可以讀取並且載入該資源 4.prompt worknbmech可以透過UI介面對該style preset新增/修改內容或是新增一筆style preset。
> 計劃書要涵蓋動機跟目的，寫好後交給claude審核。

## Project rules

- `AGENTS.md`
- `AGENTS.md#what-tests-to-keep`
- `docs/CURRENT.md`
- `docs/roadmap/ROADMAP.md#phase-rules`
- `docs/roadmap/PHASE-6.md#verification`
- `docs/roadmap/PHASE-6.5.md#verification-exit-and-demo`
- `docs/roadmap/PHASE-8.md`
- `docs/OPERATING-POLICY.md`
- `docs/decisions/verification.md`
- `docs/memory/mcp-resource-style-expectation.md`
