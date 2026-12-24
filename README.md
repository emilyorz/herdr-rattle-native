# Herdr-Rattle Native（Apple Silicon 試用版）

這份 GitHub 原始碼快照包含 Core、App、Rattle 決策規則、測試和建置工具，不含執行檔、編譯器、Ghostty 工作目錄或本機測試輸出。以下測量來自原開發機。新下載的副本請先看[重建與證明範圍](#重建與證明範圍)。準備實驗環境時，將 `tools/lab/v0.sb` 複製到實驗目錄，在該副本中把 `YOUR_MAC_LOGIN` 換成自己的 macOS 短帳號，保留原本的路徑限制。

這是在 Mac 上跟原版並存的實驗版。**不要單獨開 out/bin 裡的執行檔**，那樣會失去試用環境的隔離。已完成建置並放在 `~/work/herdr-rattle-native` 的副本，請在終端機執行：

```sh
/usr/bin/python3 -B ~/work/herdr-rattle-native/tools/trial.py open
```

視窗會顯示「Herdr-Rattle／狀態示範」。按 Enter 三次，觀察工作中 → 等你確認 → 已繼續 → 完成。你正在看的工作完成後會顯示閒置。這是發送真實 OSC 7501 狀態的本機腳本，不是模型推論。把焦點留在試用視窗按 ⌘Q 正常結束；等啟動指令退出。試用目錄、終端與設定都會清除，不要存工作。可重新執行，不必停原版。

這是分開的 HOME、XDG、socket、App home 和 Core，不繼承原來的環境或已登入的模型；自動更新、遙測及音效關閉。不是 OS 沙箱：不要開私人專案或在裡面執行不信任的指令，暫存目錄外的操作不會還原。不要在這份專案執行上游的安裝指令。

## 改了哪裡

- `core/` v0.1.23：原始 OSC 解碼後，Rattle 決定根和子記錄要怎麼改、何時結束回合、卡住、異常重播與交接起點、保留及重啟條件。Rust 保有記錄和時鐘、異常原因分類、持久化、事件送出、PTY、程序、Unix Socket、Ghostty 及 `hc` API。重播只比較持久化狀態與最終根狀態；不是把停機期間已不可見的每個回合補回來。回合數到 u64 上限時飽和，不回繞。
- `app/` v0.1.21：Rattle 決定已讀、共享回合差異、提醒歸屬、顯示狀態、注意力優先序與工作區／分頁移動位置。Rust 繼續持有 Agent 清單、視窗歸屬、選取、輸入、狀態同步傳輸、通知送出及 GPUI 畫面。沒有把整套 Herdr 或所有 Agent 管理改成 Rattle。
- `policy/decisions/` 是純規則，`policy/bridge/` 是 13 個原生 ABI 入口。`native/` 是兩邊共用的 Rust 呼叫與連結層。沒有逐次啟動外部程式或退回原版規則。編譯時比對 policy 來源快照；這不等於驗證物件碼。Rattle runtime 每個使用它的程序有常駐執行緒；未捕捉的 Rattle trap 可能終止整個程序。
- 附帶修正：macOS 分段 CSI 延長到 180 ms，單按 Esc 仍是 50 ms；Copy 測試改用實際 macOS 快捷鍵。依 Core 的依賴檢查，`serde_json` 鎖至 1.0.157，更新 notices。上游版本與授權見 `NOTICE`。

## 驗收與解讀

在專案目錄使用 `/usr/bin/python3 -B tools/trial.py smoke`；原版 `~/.local/bin/hc` 必須存在。先檢查私有程序與 socket，再對自己的 Core 做 SIGKILL 及正常交接，核對 PTY、狀態時間、內容和回合。`/usr/bin/python3 -B tools/trial.py ui` 測兩個工作區及已讀，使用 printf。兩個模式都不會操作使用者的現有終端。

`ui --ollama-port PORT` 需要另外啟動的本機 Ollama（qwen3:0.6b）及 `~/.bun/bin/omp`。先在暫用 HOME 索引模型，再跑真正的離線 `omp -p`，核對 READY、退出碼與 App 的 working → done → idle。狀態來自包住指令的 shell，不是 OMP 自動偵測或互動式擴充。試用 `open` 不需要 Ollama 或這個模型。提醒驗證到 App 決策和 UI 狀態，不是 macOS 通知中心送達測試。

用原版 Rust 函式逐步比對 4,096 次 Core 歷史，另比對 App 的完整寬度計數器邊界、非標準狀態、提醒與已讀。已在這台 Mac 執行 Core 測試、App 與 herdr-shell、Bun scripts，並另外執行雙 viewer 和桌面暫存測試。未啟用的項目含舊版跨版本、平台限定、會改寫 API 基準、下載發行版及其他預設忽略案例。此 fork 僅接受 aarch64-apple-darwin，未跑 Windows 交叉檢查或其他平台 CI。依賴檢查通過，仍有已撤回版本警告，App 的 vendored QuickJS 也有編譯警告。

`tools/bench.py` 的參數是 scratch 內同工具鏈、相同依賴鎖檔的原版程式目錄，內含 `herdr-core`、`hc` 及 `herdr-app`。實際使用兩組原生 dev build、同一版原始 hc 及新建暫用工作區；暖機後交錯測四對，資料見本機 `out/results/measurement.json`。128 回合從送出輸入到讀到 Core 完成和 App 未讀狀態的中位數，Rust 421 ms、混合版 506 ms。Core / App 啟動各 206 / 740 ms 與 202 / 690 ms。Core / App 常駐記憶體快照各 15.50 / 115.37 MiB 與 15.66 / 115.16 MiB。CPU 秒數是程序從啟動起的累積值，不含其他程序。包含 CLI、資料傳輸和 80 ms 輪詢，樣本少且波動大，不代表純函式耗時、正式發行版效能或穩定加速。兩份執行檔各增約 277 / 226 KiB。新增約 210 行 Rattle 與 86 行共用 Rust（含註解、空行；不含測試、產生碼、證明腳本）；這版讓規則較容易驗證，不是減少整體程式碼或工具鏈成本。

## 重建與證明範圍

本機 `out/bin` 與 `out/policy` 已建好；Git 不包含這些產物、工具鏈與 Ghostty vendor 工作目錄。使用者執行試用版不需要編譯器或 proof cache。以下為工程設定，不是通用安裝器。

1. macOS 15.5 arm64、Xcode Command Line Tools、Rust/Cargo 1.95.0、Zig 0.16.0、Bun。Core 及 App 的 `vendor/ghostty` 分別用 `ghostty-org/ghostty` 的 `1e5cdb865807abc990181efb8ebfa9122955cce2` 和 `291fd050b9e9c293c8adb6a140742649b7e42d3a`。基準來源固定在本機 `2c4a38f09fa5bd502b05dea3a8eaeaf1e7cbf01c`。
2. 只有改動 policy 或從全新 checkout 建置才需重建靜態庫。`tools/policy.sh` 需要預先準備的獨立 `RATTLE_LAB`。目錄內 `port/` 是 NOTICE 所列的 macOS port checkout；`bin/` 有其原生 `rattle`、BUILDINFO、SHA256SUMS、Bash 5 與 Python 3，使用同 release 的標準庫、`rust95/bin/rustc`、`work/`、`home/`、`tmp/`、`store/`。`tools/lab/` 保存這台機器的 iso 與 v0.sb 範本，放在 lab 根目錄；lab 在此使用者 scratch 下，限制讀寫且不允許網路。編譯器與函式庫來自第三方 `rattle-native-aarch64-macos-2026-12-22b`，SHA-256 分別為 `05f614ad5bede6a1458276c4a89bca8214e7f8834dce2878b129820a6de05654`、`31bd206849cbc63e14c9fff542344a0288f4c296db10c986b12cfc3bfe3599ba`。使用原生快取，不能沿用 x86 contracts。`bash tools/policy.sh` 只建新的 `out/policy`，也可指定另一個全新的絕對目錄作比對。比對 `.a` 時要比各成員，封裝時間不同。
3. 設 `CARGO_INCREMENTAL=0 CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_TEST_DEBUG=0`，在 `core/` 和 `app/` 分別 `cargo build --locked`。把兩個 `target/debug/herdr-*` 主程式各自先複製到新的檔案、驗簽、再移到 `out/bin/`，`hc` 是同目錄 `herdr-core` 的相對符號連結。不要就地覆寫正在用的 Mach-O。測試用 `cargo test` 後要再 `cargo build`，測試版連結輸出可能不同。
4. Core 測試：設隔離 HOME、XDG、HC_SESSION=test-hrn、短的絕對 `HC_TEST_TMPDIR`、`CARGO_TARGET_AARCH64_APPLE_DARWIN_RUNNER="/bin/bash $PWD/tools/runner.sh"`（PWD 為專案根），在 core 執行 `cargo fmt --all -- --check`、`cargo deny check`、`cargo clippy --locked --all-targets -- -D warnings`、`cargo test --locked --no-fail-fast`。App 使用隔離 HOME、XDG、HERDR_APP_HOME、HERDR_TEST_TMPDIR 和 HC_SESSION，`HERDR_CORE_DIRS` 與 PATH 優先指向 `out/bin`；在 app 執行 `bun install --frozen-lockfile --ignore-scripts`、`bun run test:scripts`、`cargo test --locked --no-fail-fast -p herdr-app -p herdr-shell`。

本機 Rattle `--prove-only` 在原生 core 前提下檢查 `decisions` 的 16 個純函式契約（interface、contracts、theorem、typing）。上游 Rattle core 包含未證模組，編譯器及標準庫未獨立自舉。靜態庫另建，沒有全程式 verdict；這不是與 Rust 全輸入等價、ABI、GPUI、PTY、恢復 I/O 或 ARM64 機器碼的證明。
