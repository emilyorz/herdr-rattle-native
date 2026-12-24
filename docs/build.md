# Build and run on Apple Silicon

[Project](../README.md) · [Test results](results/README.md) · [Source revisions](../NOTICE)

This is a research build for `aarch64-apple-darwin`. We tested the build with a prepared Rattle toolchain and proof cache, not a clean machine. Neither is bundled. If you only want to check the benchmark math, [use Python without building anything](results/README.md#check-the-numbers).

> [!CAUTION]
> The install instructions inside the upstream `app/` and `core/` trees target regular Herdr. Do **not** run `just install`, launch the binaries directly or start a default server for this trial. Use the isolated launcher below.

## 1. Prepare the source trees

The measured build used macOS 15.5, Xcode Command Line Tools, Rust/Cargo 1.95.0, Zig 0.16.0, Bun 1.4.2 and the system Python 3.9.6. The desktop tests need a logged-in Mac desktop. The integration checks also require the stock `hc` v0.1.23 at `~/.local/bin/hc`.

```sh
git clone https://github.com/emilyorz/herdr-rattle-native.git
cd herdr-rattle-native
```

Run the next block from the repository root in a fresh checkout. The two Ghostty revisions differ. The snapshot does not contain their working trees or top-level submodule entries.

```sh
(
  set -eu
  ghostty() {
    dest="$1/vendor/ghostty"
    test ! -e "$dest" && test ! -L "$dest" || exit 1
    mkdir -p "$1/vendor"
    git clone --no-checkout --filter=blob:none https://github.com/ghostty-org/ghostty.git "$dest"
    git -C "$dest" checkout --detach "$2"
    test "$(git -C "$dest" rev-parse HEAD)" = "$2"
  }
  ghostty core 1e5cdb865807abc990181efb8ebfa9122955cce2
  ghostty app 291fd050b9e9c293c8adb6a140742649b7e42d3a
)
```

## 2. Prepare the native Rattle toolchain

This is a manual prerequisite. The build uses the [community macOS port at the tested revision](https://github.com/punnerud/rattle-mpe/tree/e55aea5994e86983059ef7f77f05e139abdb7888) and its [pinned binary release](https://github.com/punnerud/rattle-mpe/releases/tag/rattle-native-aarch64-macos-2026-12-22b). Review the [port instructions](https://github.com/punnerud/rattle-mpe/blob/e55aea5994e86983059ef7f77f05e139abdb7888/rattle/tools/rattle-mac/README.md) and verify the release files before using them. The port and its prebuilt components are trust assumptions.

| Release asset | SHA-256 |
| :--- | :--- |
| `rattle-aarch64-macos` | `05f614ad5bede6a1458276c4a89bca8214e7f8834dce2878b129820a6de05654` |
| `rattle-lib-aarch64-macos.tar.gz` | `31bd206849cbc63e14c9fff542344a0288f4c296db10c986b12cfc3bfe3599ba` |

Use a dedicated toolchain directory under `~/.hermes/cache/scratch/` and export its absolute path, for example `export RATTLE_LAB="$HOME/.hermes/cache/scratch/rattle-lab"`. The scripts use this path convention but do not need a Hermes account or a model key. Keep a copy of your toolchain outside scratch if your system cleans it automatically.

```text
$RATTLE_LAB/
  port/                              checkout at e55aea5994e86983059ef7f77f05e139abdb7888
  bin/                               rattle, BUILDINFO, SHA256SUMS, bash (5), python3
  share/rattle/rattle-lib-aarch64-macos/     unpacked matching library
  rust95/bin/rustc                   from a working Rust 1.95.0 toolchain
  work/  home/  tmp/  store/         private directories
  store/proof/                       prepared native proof cache
  iso  v0.sb                         copies from tools/lab/
```

Copy [iso](../tools/lab/iso) and [v0.sb](../tools/lab/v0.sb) into the lab. Replace `YOUR_MAC_LOGIN` **in the lab copy only** with your macOS short account name. Check that the absolute paths match. Keep the network denial and file restrictions intact. Use native core contracts, not an x86 proof cache. If prerequisites are missing, stop here rather than substituting an unverified compiler or disabling the checks.

## 3. Build the policy and Rust hosts

Run from the repository root. `tools/policy.sh` requires a new output directory. It checks the pinned port and compiler, runs the source-level contract checks, then builds the library separately. Cargo compares the current policy sources with the build snapshot and rejects stale inputs.

```sh
(
  set -eu
  : "${RATTLE_LAB:?Set RATTLE_LAB to the prepared native toolchain directory}"
  export RATTLE_LAB
  test ! -e out/bin
  test ! -L out/bin
  bash tools/policy.sh
  export CARGO_INCREMENTAL=0 CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_TEST_DEBUG=0
  (cd core && cargo build --locked)
  (cd app && cargo build --locked)
  mkdir out/bin
  for name in core app; do
    cp -p "$name/target/debug/herdr-$name" "out/bin/herdr-$name"
    codesign --verify --strict "out/bin/herdr-$name"
  done
  ln -s herdr-core out/bin/hc
)
```

Do not overwrite a running Mach-O executable. For later builds, stage fresh files in a new directory, verify them, and switch only while the trial is closed. After `cargo test`, run `cargo build --locked` again before staging binaries. To compare two policy builds, use a fresh absolute output path as the argument to `tools/policy.sh` and compare individual archive members, not just archive timestamps.

## 4. Choose a trial

Run from the repository root after building. `tools/trial.py` creates a private Core, separate home, socket, XDG directories and App identity. It disables updates, telemetry and sounds. Normal shutdown removes the temporary workspace. This isolates Herdr state, **not** arbitrary commands on the Mac. Do not open sensitive work or run untrusted commands.

```sh
mkdir -p "$HOME/.hermes/cache/scratch"
/usr/bin/python3 -B tools/trial.py open
```

Press Enter to request input, Enter to resume, and Enter to finish. Quit the trial window with Command-Q and wait for the launcher to exit. The local demo uses a shell, not a model.

| Command after building | Purpose |
| :--- | :--- |
| `/usr/bin/python3 -B tools/trial.py ui` | Use the stock `hc` and `printf` to check workspace movement, unseen completion and read state. |
| `/usr/bin/python3 -B tools/trial.py smoke` | Deliberately kill the verified **trial** daemon, restart it, then test a clean handover. |
| `/usr/bin/python3 -B tools/trial.py ui --ollama-port PORT` | Replace `PORT` with the port of a dedicated local Ollama server with `qwen3:0.6b`. Requires `~/.bun/bin/omp`. The test uses offline print mode; the shell supplies status messages. |

The benchmark takes a separate directory under `~/.hermes/cache/scratch/` containing the Rust control binaries `herdr-core`, `herdr-app` and `hc`. Use the upstream revisions in [NOTICE](../NOTICE) with the same Ghostty revisions, Core dependency lockfile and Cargo profiles. Pass the directory as the sole argument to [`tools/bench.py`](../tools/bench.py). The installed stock client, not the control directory's `hc`, queries both builds.

## Regression suites

Use a disposable test home and separate XDG directories. Keep socket paths short. The recorded Core run used `HC_SESSION=test-hrn`, an absolute `HC_TEST_TMPDIR`, and `CARGO_TARGET_AARCH64_APPLE_DARWIN_RUNNER` set to `/bin/bash` followed by a space and the absolute path to [tools/runner.sh](../tools/runner.sh). From `core/`, the commands were `cargo fmt --all -- --check`, `cargo deny check`, `cargo clippy --locked --all-targets -- -D warnings` and `cargo test --locked --no-fail-fast`.

For App tests, also isolate `HERDR_APP_HOME` and `HERDR_TEST_TMPDIR`, set `HERDR_APP_NO_UPDATE=1`, `HERDR_TELEMETRY=0` and `HERDR_APP_NO_SOUND=1`. Point `HERDR_CORE_DIRS` to the absolute `out/bin` directory and put it first on `PATH`. From `app/`, use `bun install --frozen-lockfile --ignore-scripts`, `bun run test:scripts` and `cargo test --locked --no-fail-fast -p herdr-app -p herdr-shell`.
