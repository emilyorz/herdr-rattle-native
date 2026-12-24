#!/bin/bash
# Rebuild in a prepared, network-denied Apple Silicon Rattle laboratory.
# Write only a NEW directory; never replace the running candidate in place.
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd -P)
lab=$(cd "${RATTLE_LAB:?set RATTLE_LAB to the private toolchain root}" && pwd -P)
out=${1:-"$root/out/policy"}
[[ "$out" = /* && ! -e "$out" && ! -L "$out" ]] || { printf 'Pass a new absolute directory.\n' >&2; exit 2; }
[[ $(uname -sm) = 'Darwin arm64' ]]
[[ $(git -C "$lab/port" rev-parse HEAD) = e55aea5994e86983059ef7f77f05e139abdb7888 ]]
git -C "$lab/port" diff --exit-code HEAD -- rattle/tools/rattle-mac rattle/tools/prove rattle/tools/cargo rattle/library
cd "$lab"
printf '05f614ad5bede6a1458276c4a89bca8214e7f8834dce2878b129820a6de05654  bin/rattle\n' | shasum -a 256 -c -
work=$(mktemp -d "$lab/work/native.XXXXXXXX")
slot=${work##*/}
cp -R "$root/policy" "$work/src"
# Proof only covers the decisions crate. library.sh is a separate compilation.
bash iso /bin/bash ../port/rattle/tools/prove/rattle-prove --rattle "$lab/bin/rattle" --source "$lab/port/rattle" --target aarch64-macos --threads 3 --prove-only --work "$work/proof" decisions="$work/src/decisions",core
for part in contracts theorem typing interface; do test -s "$work/proof/decisions.$part"; done
test -f "$work/proof/decisions.done"
bash iso env RUSTC="$lab/rust95/bin/rustc" RATTLE_STORE="$lab/store/hrn" bash ../port/rattle/tools/rattle-mac/library.sh --crates "$slot/src/library.crates" "$slot/lib"
diff -qr "$root/policy" "$work/src"
mkdir -p "$(dirname "$out")"
mkdir "$out"
cp "$work/lib/"{librattle_build_objects.a,rattle_bindings.rs,rattle.h} "$out/"
cp -R "$work/src" "$out/source"
printf 'Proof files: %s/proof\n' "$work"
shasum -a 256 "$out/librattle_build_objects.a" "$out/rattle_bindings.rs" "$work/proof/decisions.theorem"
