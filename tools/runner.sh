#!/bin/bash
# Keep Darwin sockaddr_un paths short, without writing outside the scratch tree.
set -eu
case "${1##*/}" in
  herdr_core-*|settings-*)
    case "$1" in /*) ;; *) set -- "$PWD/$1" "${@:2}";; esac
    dir=$(mktemp -d "${HC_TEST_TMPDIR:?}/hc-unit.XXXXXXXX")
    mkdir "$dir/work"
    cd "$dir/work"
    export HC_TEST_TMPDIR=..
    # A test makes a symlink inside ../hc-c-N to ../hc-c-N/kept. Using .
    # instead of .. would change the target relative to the link's location.
    ;;
esac
exec "$@"
