# Phase 3 scope: one RTX 4090, owner-chosen target

2026-12-07 · CTY, Claude Code session.

> 1.手上只有一台NVIDIA是4090 ti。
> 2.安裝沒問題但沒紀錄，有問題的是執行shell這段，所以後來改成開放整個powershell。
> 3.現在我打算功能完成一部分後再到windows測試，因為windows能做測試的時間很有限，在晚上7~8點之間。
> 4.我希望資源是可以透過mac傳遞到windows去的。
> 5.comfyui的安裝如果想透過worker，也是需要考量進去的點。
> 以這樣為前提去討論整個Phase 3，如果有必要，就拆3,3.5，不一定要把所有工作壓在一次做完，重點每個階段驗證都有意義，且第一階段不是指測試安裝。

> 4090會優先使用，但不保證會用哪個，且同時只會有一邊在跑圖，4090我可能用來玩遊戲，當下就不該用來跑圖。

> 自動模式->不需要。
> 都是由我決定，只是防萬一，如果這個GPU 90%的防呆會造成整個設計複雜，就先略過他。

> 同意取消 3.6

> 1.phase3期間需要更新的部分我會手動pull最新，但是資源我不會手動複製，一樣透過worker傳遞，另外worker要有簡易的一鍵啟動的在專案中。
> 2.正式驗收我預期我需要的動作就是pull專案，並且兩點下專案中的bash就會自動完成設定讓worker開啟，然後mac就可以開始操作。
> 3.從零安裝以及更新和補裝都要。
> 4.由Mac主導windows更新，powershell端點功能多開這個，或是你有其他更好的任何方法由mac主導都可以。

> 名稱即可。
> 預設是Mac資源，所以這部分應該還好。

Meaning:

- One Windows worker exists: the owner's RTX 4090 machine. Installing the worker
  works; the PowerShell control was opened fully because restricted shell
  execution failed. Multi-worker registry, heartbeat, load balancing and
  concurrent jobs leave Phase 3.
- The Windows machine is available for testing only about 19:00–20:00. Work is
  built and checked on the Mac first; Windows time is for real acceptance runs.
- Models reach Windows from the Mac. Installing and updating ComfyUI through the
  worker is in scope.
- Phase 3 is split into Phase 3 and Phase 3.5; each ends with meaningful real
  runs. Phase 3's first step is a real generation, not an install test.
- The owner chooses the target. The 4090 is the default; there is no automatic
  selection and no silent fallback to the Mac. One job runs at a time. When the
  owner games on the 4090 they stop the worker themselves. A GPU-utilization
  guard (refuse above 90 %) is kept only because it is small.
- The planned Phase 3.6 (durable queue and automatic selection) is cancelled; the
  durable queue goes to the backlog.
- During Phase 3 the owner pulls the latest project on Windows by hand; models
  are never copied by hand and always reach Windows through the worker. The
  repo provides a one-click start script for the worker.
- Before an acceptance run the owner only pulls the project and double-clicks
  that script; setup and worker start are automatic, then the Mac drives.
- Phase 3.5 covers ComfyUI install from zero as well as updates and custom-node
  installs.
- The Mac drives Windows project updates (through the PowerShell control or any
  better Mac-driven method).
- Custom nodes are compared by name only. The Mac is the reference; the worker's
  Python is a fixed version installed by the scripts, so prerequisites are only
  the NVIDIA driver and Git.
