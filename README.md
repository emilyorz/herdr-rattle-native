<h1 align="center">Herdr-Rattle Native</h1>

<p align="center"><strong>How do you replay a terminal without counting the same agent turn twice?</strong></p>

<p align="center">
  <a href="docs/results/README.md">Results</a> ·
  <a href="docs/build.md">Build guide</a> ·
  <a href="policy/decisions/src">Rules</a> ·
  <a href="README.zh-TW.md">繁體中文</a>
</p>

[Herdr](https://github.com/herdrdev/herdr-app) keeps coding agents running after you close the terminal window. This Apple Silicon experiment uses [Rattle](https://github.com/anthropics/rattle) to check the rules for counting turns, recovering from crashes and marking work as read. Rust still runs the terminals and draws the desktop app.

![Herdr on Apple Silicon: an agent moves from Working to Needs you, resumes, and returns to Idle when the user sees it finish.](docs/assets/trial.gif)

*Agents sidebar: Working → Needs you → Working → Idle. A local shell sends the status messages. [Still image](docs/assets/trial.png)*

## What happens after a crash?

An agent finishes a task. Herdr Core saves the result, then crashes. The terminal survives, but its recent output still contains the old `working` and `done` messages. Counting those messages again would turn one completion into two.

We killed the isolated Core with `SIGKILL` and asked the original `hc` client what it saw:

| Checkpoint | Root status | Turn |
| :--- | :--- | ---: |
| A child reports completion and its records are cleared | `working` | 0 |
| The parent finishes | `done` | 1 |
| Core restarts and reads the old output | `done` | **1** |
| The next turn survives a clean handover and requests input | `blocked` | 2 |

Here's the [entire Rattle rule](policy/decisions/src/lib.rt#L23-L28). The value `2` means `working`. The `ensures` line states what the function must return; the last line implements it.

```rust
#[total]
pub fn recover(prev: u8, now: u8) -> bool
    ensures { result ≡ cond (eqb prev 2) (not (eqb now 2)) false }
{ prev == 2 && now != 2 }
```

The saved and final states were both `done`, so the rule returned `false`. [Rust](core/crates/herdr-core/src/status.rs#L134-L144) kept the counter at **1**. The trade-off: recovery counts at most one transition out of `working`. It cannot reconstruct every turn that happened while Core was down. [See the crash test](tools/trial.py#L147-L165).

## Try it

**Source preview · macOS arm64 · no prebuilt app.** A fresh clone needs the [build guide](docs/build.md), including two Ghostty revisions and a third-party Rattle toolchain. If you only want to inspect the results, [download the samples](docs/results/samples.csv) or [recalculate the medians](docs/results/README.md#check-the-numbers) with Python alone.

After building, run this from the repository root:

```sh
/usr/bin/python3 -B tools/trial.py open
```

Press <kbd>Enter</kbd> three times to pause, resume and finish. Quit the trial window with <kbd>⌘</kbd> + <kbd>Q</kbd>. The demo sends OSC 7501 messages without a model or API key. Its prompts are in Traditional Chinese; the recording uses English prompts with the same status sequence.

> [!WARNING]
> Use the launcher, not the binaries in `out/bin`. It creates a disposable home, socket and workspace. Files there disappear on normal exit. This is not an OS sandbox. Keep real work out of the trial.

## How did it compare with Rust?

On one Apple M4, the hybrid build matched the original Rust status logic at **4,096 consecutive steps**. The local test runs passed 605 Core tests, 1,475 App and shell tests, and 251 script tests. No tests failed. Cargo skipped 11 by default.

| Median of four runs per build | Rust | Rust + Rattle |
| :--- | ---: | ---: |
| Core ready | 206 ms | 202 ms |
| App ready | 740 ms | 690 ms |
| 128 turns until the app reported unread completion | 421 ms | 506 ms |
| Core resident memory | 15.50 MiB | 15.66 MiB |
| App resident memory | 115.37 MiB | 115.16 MiB |

The hybrid took longer in three of four bursts. The timing includes command startup, IPC and 80 ms polling. These runs do not establish a speedup or isolate the cost of Rattle.

[Method and limitations](docs/results/README.md) · [All eight samples](docs/results/samples.csv) · [Raw JSON](docs/results/measurement.json) · [Test counts by target](docs/results/cargo.csv)

## Where the rules live

| Question | Rattle decision | Rust caller |
| :--- | :--- | :--- |
| Did the parent finish, or only a child? | [Root and turn rules](policy/decisions/src/herdr_core.rt) | [Core status](core/crates/herdr-core/src/status.rs) |
| Is this new work or replayed output? | [Recovery and sync](policy/decisions/src/lib.rt) | [Core recovery](core/crates/herdr-core/src/status.rs#L127-L150) |
| Should this window alert the user? | [Attention and routing](policy/decisions/src/herdr_app.rt) | [App model](app/src/model.rs#L526-L565) |

Both programs link the [native bridge](policy/bridge/src/lib.rt) directly. Rust owns the clocks, PTYs, sockets, storage, Ghostty and GPUI. There's no separate Rattle server, so an uncaught runtime trap can take down the host process.

Rattle checked the contracts of **16 pure functions** against a cached native core. The bridge is compiled separately. The checks do not prove the Rust hosts, the ABI, the linked executables or the ARM64 machine code. [Proof scope](docs/results/README.md#what-the-proof-covers)

## Contributing

Found a sequence that counts a turn twice or rings the wrong window? [Open an issue](https://github.com/emilyorz/herdr-rattle-native/issues/new) with the starting state, ordered events, expected result and observed result. Use synthetic messages, not private terminal logs. For a rule change, include a regression case alongside the [Core](core/crates/herdr-core/src/status/native_tests.rs) or [App](app/src/model/native_tests.rs) comparison tests.

## Credits and license

An independent experiment based on [Herdr Core](https://github.com/herdrdev/herdr-core), [Herdr App](https://github.com/herdrdev/herdr-app), [Rattle](https://github.com/anthropics/rattle) and the [community macOS port](https://github.com/punnerud/rattle-mpe). No upstream endorsement is implied.

[Apache-2.0](LICENSE) · [Source revisions and notices](NOTICE) · [Third-party licenses](legal/)
