沒有mcp的backend端點另外拉出來測試，mcp server是因應功能開端點不會因為backend沒有對應就開端點。
另外我想知道現在mcp server是否因應之前定義好的沒有再另外多開，之前已經整理過一次mcp server，但數量好像又變多了。
然後開立一個phase 4.5，是因應這次檢查發現，有哪些地方是需要因應mac到windows需要做的改動，幫我列出計劃書跟要改的地方跟測試方法。
這部分整理完再進phase 5。

`resource_register`  要啟用並修正 。
需要讓discord可以在windows原生執行。
Bash/tmux 輔助腳本和 `scripts/mcp_smoke_mac.py`  移除。
兩輪生成即可，MP4也要，但不是每輪，而是每一次相關功能有牽涉到才需要測試。
