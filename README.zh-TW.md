<h1 align="center">Herdr-Rattle Native</h1>

<p align="center"><strong>終端重播舊訊息時，怎麼避免把同一回合算兩次？</strong></p>

<p align="center">
  <a href="docs/results/README.md">測試報告</a> ·
  <a href="docs/build.md">建置指南</a> ·
  <a href="policy/decisions/src">規則原始碼</a> ·
  <a href="README.md">English</a>
</p>

關掉視窗後，[Herdr](https://github.com/herdrdev/herdr-app) 裡的程式設計 Agent 還能繼續工作。這個 Apple Silicon 實驗把回合計數、當機恢復與已讀判斷交給 [Rattle](https://github.com/anthropics/rattle)，讓我們能驗證這些規則是否符合寫下的契約。Rust 繼續管理終端與桌面視窗。

![實機畫面：左側 Agents 從工作中切換到需要確認，繼續執行，完成後回到閒置。](docs/assets/trial.gif)

*看左側 Agents：工作中 → 需要確認 → 工作中 → 閒置。這段示範用本機腳本發送狀態訊息。[看靜態圖](docs/assets/trial.png)*

## Core 當掉之後，回合數變了嗎？

Agent 完成工作，Core 存下結果後當機。終端程序還在，最近的輸出裡也還留著舊的 `working` 與 `done`。如果每重讀一次就算一次，使用者會看到兩個回合，實際上只完成了一個。

我們用 `SIGKILL` 強制結束隔離環境裡的 Core，再用原版 `hc` 查狀態。這是[實際測試](tools/trial.py#L147-L165)的結果：

| 檢查點 | 主 Agent 狀態 | 回合數 |
| :--- | :--- | ---: |
| 子 Agent 回報完成，隨後清除子紀錄 | `working` | 0 |
| 主 Agent 完成工作 | `done` | 1 |
| Core 重啟，讀到舊輸出 | `done` | **1** |
| 下一回合經過正常交接，等待使用者確認 | `blocked` | 2 |

這就是[完整的恢復規則](policy/decisions/src/lib.rt#L23-L28)。`2` 代表工作中。`ensures` 寫下函式必須回傳的結果，最後一行是實作。

```rust
#[total]
pub fn recover(prev: u8, now: u8) -> bool
    ensures { result ≡ cond (eqb prev 2) (not (eqb now 2)) false }
{ prev == 2 && now != 2 }
```

當機前存的是 `done`，重播完也是 `done`，所以函式回傳 `false`，[Rust 保留原來的回合數](core/crates/herdr-core/src/status.rs#L134-L144)。代價是每次恢復最多補算一回合。停機期間若完成了好幾回合，這條規則無法全部還原。

## 如何試用

**這是 macOS arm64 原始碼實驗版，沒有附執行檔。** 剛下載請先看[建置指南](docs/build.md)。建置需要兩個不同版本的 Ghostty、第三方 Rattle 工具鏈與原生證明快取。如果只想核對數字，用 Python 就能[重算中位數](docs/results/README.md#check-the-numbers)。

建置完成後，從專案根目錄執行：

```sh
/usr/bin/python3 -B tools/trial.py open
```

按三次 <kbd>Enter</kbd>，依序讓工作暫停、繼續、完成。示範腳本使用繁中提示，動畫使用英文提示，兩者都用 OSC 7501 傳送狀態，不需要模型或 API 金鑰。將焦點留在試用視窗，按 <kbd>⌘</kbd> + <kbd>Q</kbd> 離開，等啟動指令結束。

> [!WARNING]
> 請用啟動腳本，不要直接開 `out/bin` 裡的程式，也不要執行上游安裝指令。試用版有獨立的家目錄、Core 和工作區，可與原版並存。正常退出後會清除暫存資料。這不是作業系統沙箱，請勿存放重要工作或執行不受信任的指令。

## 跟原版 Rust 相比

在一台 Apple M4 上，混合版與原版 Rust 的 Core 狀態判斷連續 **4,096 步**都一致。Core 通過 605 項，App 與 Shell 通過 1,475 項，Bun 腳本通過 251 項。這些測試沒有失敗，Cargo 預設略過 11 項。

| 各版本四次測量的中位數 | Rust | Rust + Rattle |
| :--- | ---: | ---: |
| Core 啟動 | 206 ms | 202 ms |
| App 啟動 | 740 ms | 690 ms |
| 送出輸入到觀察到 128 回合完成且 App 標為未讀 | 421 ms | 506 ms |
| Core 常駐記憶體 | 15.50 MiB | 15.66 MiB |
| App 常駐記憶體 | 115.37 MiB | 115.16 MiB |

四對測量中，有三對是混合版較晚反映完成狀態。這段時間包含指令啟動、程序間通訊與每 80 ms 一次的輪詢，無法單獨歸因給 Rattle。這次實驗的收穫是能直接檢查決策規則，沒有證據顯示整體穩定加速。

[測量方法與限制](docs/results/README.md) · [八筆樣本 CSV](docs/results/samples.csv) · [原始 JSON](docs/results/measurement.json) · [各測試項目統計](docs/results/cargo.csv)

## 哪些部分由 Rattle 決定？

| 問題 | Rattle 規則 | Rust 呼叫端 |
| :--- | :--- | :--- |
| 完成工作的是主 Agent 還是子 Agent？ | [狀態與回合](policy/decisions/src/herdr_core.rt) | [Core 狀態](core/crates/herdr-core/src/status.rs) |
| 重播後要不要補算回合？ | [恢復與同步](policy/decisions/src/lib.rt) | [Core 恢復](core/crates/herdr-core/src/status.rs#L127-L150) |
| 該由這個視窗提醒使用者嗎？ | [已讀與提醒](policy/decisions/src/herdr_app.rt) | [App 狀態](app/src/model.rs#L526-L565) |

Core 與 App 都直接連結[原生橋接層](policy/bridge/src/lib.rt)。Rust 負責時鐘、PTY、通訊、持久化、Ghostty 與 GPUI。沒有額外的 Rattle 服務，但未捕捉的執行期錯誤可能讓所在程序終止。

Rattle 在原生核心快取的前提下檢查了 **16 個純函式的契約**。橋接層另外編譯。這不等於證明所有輸入都與 Rust 等價，也不涵蓋整套 App、跨語言介面或 ARM64 機器碼。[證明範圍](docs/results/README.md#what-the-proof-covers)

## 參與測試

如果遇到回合重複計算或提醒發到錯誤視窗，請[回報問題](https://github.com/emilyorz/herdr-rattle-native/issues/new)，寫下初始狀態、事件順序、預期與實際結果。請用示範資料，不要貼私人終端紀錄。修改規則時，請在 [Core](core/crates/herdr-core/src/status/native_tests.rs) 或 [App](app/src/model/native_tests.rs) 的對照測試裡補上案例。

這是獨立實驗，並非 Herdr 或 Anthropic 官方發行版。感謝 [Herdr Core](https://github.com/herdrdev/herdr-core)、[Herdr App](https://github.com/herdrdev/herdr-app)、[Rattle](https://github.com/anthropics/rattle) 與 [macOS 社群移植版](https://github.com/punnerud/rattle-mpe)。

[Apache-2.0](LICENSE) · [上游版本與修改說明](NOTICE) · [第三方授權](legal/)
