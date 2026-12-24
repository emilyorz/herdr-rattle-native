# Test results and benchmarks

[Project](../../README.md) · [Build guide](../build.md) · [Original JSON](measurement.json) · [Benchmark CSV](samples.csv) · [Cargo CSV](cargo.csv)

**The recovered terminal still reported turn 1.** It kept the same terminal process, address, status and timestamp after the Core daemon was killed and restarted. The hybrid also matched the original Rust implementation throughout a 4,096-step status history. The timing results were mixed: no consistent performance advantage emerged.

These are local measurements from December 23, 2026, not GitHub Actions results. The [source snapshot](https://github.com/emilyorz/herdr-rattle-native/tree/11e785427ce2018adc7e905a9ca429edc858f5be) contains the tested Core, App, policy, bindings source and harnesses. The public sandbox template replaces the machine-specific login with a placeholder. The repository does not include the binaries or compiler cache.

## Test runs

| Suite | Passed | Failed | Ignored in this run |
| :--- | ---: | ---: | ---: |
| Core workspace, Cargo | 605 | 0 | 3 |
| App and `herdr-shell`, Cargo | 1,475 | 0 | 8 |
| App scripts, Bun (13 files) | 251 | 0 | Not reported |

The [Cargo CSV](cargo.csv) lists top-level suite summaries. It excludes nested child invocations and separates the final `core-recheck` from the main run. Bun reported 2,121 assertions. The two opt-in App checks for multiple viewers and transient desktop state passed separately. They remain in the ignored column above.

The first attempts exposed macOS socket paths that were too long, split keyboard input that timed out and a copy test using the wrong shortcut. We shortened the isolated paths, allowed 180 ms for a partial CSI sequence on macOS while retaining 50 ms for a lone Escape, and corrected the copy test. After moving that timeout constant into the platform module, we reran Core libraries, `m2` and `m3` (253 passed, 0 failed, 1 ignored), rebuilt, then ran the end-to-end checks and benchmark. The recheck overlaps the full run and is not added to it.

The dependency check initially flagged [RUSTSEC-2026-0649](https://rustsec.org/advisories/RUSTSEC-2026-0649.html). Core now pins `serde_json` 1.0.157. The check passed with yanked-package warnings. The App build also emitted warnings from vendored QuickJS code. This run did not cover every opt-in test, older Core interoperability, Linux or Windows.

## Behavior checks

| Check | Observed result |
| :--- | :--- |
| [Core differential test](../../core/crates/herdr-core/src/status/native_tests.rs#L76-L112) | The native implementation and the original Rust `apply`/`reset` functions agreed after each step of one deterministic history. The test checks root state, child records, turn, change flags and whether the timestamp changed. |
| [Replay at the counter limit](../../core/crates/herdr-core/src/status/native_tests.rs#L113-L129) | A repeated tail did not increment a completed turn again. The counter stayed at `u64::MAX` rather than wrapping. |
| [App differential test](../../app/src/model/native_tests.rs#L65-L107) | Compared 256 combinations of prior state, next state, focus and seen status, then 5,120 turn/seen-turn combinations including absent markers, zero and `u64::MAX`. These are loop iterations, not extra test cases. |
| [Crash and handover](../../tools/trial.py#L135-L165) | The original `hc` saw turns `0 → 1 → 1 → 2`. A verified private daemon received `SIGKILL`; the terminal process survived. Clean handover preserved the terminal on the next turn. |
| [Workspace and agent](../../tools/trial.py#L168-L212) | A second workspace moved to the first position. With the viewer away, the first workspace showed `done`; selecting it changed the display to `idle`. The local `omp -p` process returned `READY` and exited 0. |

The OMP check used OMP 19.4.1 with local Ollama `qwen3:0.6b` and tools disabled. The surrounding shell emitted OSC 7501. This tests the status path, not automatic detection in interactive OMP or delivery through macOS Notification Center. The README animation is a separate scripted demo: four actual App captures, cropped and timed for readability.

## Benchmark design

- **Host:** Apple M4, 16 GiB memory, macOS 15.5, arm64. Rust/Cargo 1.95.0, Zig 0.16.0, native development builds. No emulation.
- **Control:** Herdr Core v0.1.23 and App v0.1.21 with their original Rust decisions. We matched the Core dependency lockfile to the hybrid build. [Pinned sources](../../NOTICE).
- **Candidate:** the same hosts with native Rattle rules plus the changes listed in [NOTICE](../../NOTICE). This is a comparison of two builds, not a microbenchmark of a single function.
- **Order:** [the harness](../../tools/bench.py) discarded one warm-up pair, then alternated which build ran first. Each observation used a fresh private workspace and the same original `hc` v0.1.23 client. No model ran during the benchmark.
- **Timing:** Core startup includes trial setup and identity checks. App startup ends at a successful status query. The burst starts before `hc send` and ends after Core reports turn 128 and the App reports `done` for the inactive workspace. These are observed states, not screen-paint timestamps.
- **Resource sampling:** `ps` reports resident memory once after the burst and cumulative CPU time since each process started. This is neither peak memory nor CPU time for the burst alone. Child processes are excluded.

## Measurements

Medians of four observations per build. The [unmodified benchmark output](measurement.json) includes byte sizes and SHA-256 digests for all four executables. The [CSV](samples.csv) preserves the original run order and precision.

| Metric | Rust | Rust + Rattle |
| :--- | ---: | ---: |
| Core startup (ms) | 205.855 | 201.827 |
| App startup (ms) | 740.005 | 689.700 |
| 128-turn burst (ms) | 421.414 | 505.900 |
| Core RSS (KiB) | 15,872 | 16,032 |
| App RSS (KiB) | 118,136 | 117,920 |
| Core CPU (s) | 0.155 | 0.160 |
| App CPU (s) | 0.685 | 0.660 |

The Core executable grew by 283,232 bytes and the App by 231,232 bytes. Those are file sizes, not memory measurements.

### Every burst, in milliseconds

| Pair | First build | Rust | Rust + Rattle |
| ---: | :--- | ---: | ---: |
| 1 | Hybrid | 350.317 | 466.789 |
| 2 | Rust | 352.511 | 567.983 |
| 3 | Hybrid | 490.317 | 512.037 |
| 4 | Rust | 999.471 | 499.763 |

The hybrid took longer in the first three pairs. The fourth pair went the other way, with the Rust build taking almost a second. We kept that observation. The gap between medians was about 84 ms, close to the 80 ms polling interval. Command startup, scheduling and IPC are included. Four pairs on one machine cannot establish how much of that gap, if any, came from Rattle.

## Check the numbers

From the root of a clone, use Python 3 without building Herdr. This reads only the recorded samples and checks every reported median. Expect `upstream 421.414 ms` and `hybrid 505.9 ms`.

```sh
python3 - <<'PY'
import json, statistics
from pathlib import Path

data = json.loads(Path('docs/results/measurement.json').read_text())
for build, expected in data['medians'].items():
    runs = [s for s in data['samples'] if s['build'] == build]
    assert sorted(s['pair'] for s in runs) == [1, 2, 3, 4]
    for metric, value in expected.items():
        actual = round(statistics.median(s[metric] for s in runs), 3)
        assert actual == value, (build, metric, actual, value)
    print(build, expected['burst_observed_ms'], 'ms')
PY
```

## What the proof covers

The [policy build](../../tools/policy.sh) ran `--prove-only` for the [decisions crate](../../policy/decisions/src/), checking 16 pure functions against their written contracts with a cached native Rattle core. The interface, contracts, theorem and typing stages completed. The compiler and standard library were not independently bootstrapped; the upstream core includes unproved modules.

The [bridge](../../policy/bridge/src/lib.rt) exposes 13 native entry points and was compiled separately. The archive members and generated bindings matched on a local rebuild, but the proof files were not byte-identical. There is no whole-program verdict. The contracts do not establish full equivalence to Rust, validate the specification itself or prove terminal I/O, crash persistence, the ABI, GPUI or ARM64 machine code.
