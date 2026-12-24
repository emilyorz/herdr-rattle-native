// SPDX-License-Identifier: Apache-2.0
use std::{env, fs, path::Path};

// Refuse an unbuilt or stale archive. Never silently fall back to Rust rules.
fn verify(src: &Path, frozen: &Path) {
    for entry in fs::read_dir(src).expect("policy inputs") {
        let item = entry.unwrap();
        let path = item.path();
        let twin = frozen.join(item.file_name());
        if item.file_type().unwrap().is_dir() {
            verify(&path, &twin);
        } else {
            assert!(
                item.file_type().unwrap().is_file()
                    && twin.is_file()
                    && fs::read(&path).unwrap() == fs::read(twin).unwrap(),
                "Rattle inputs changed. Rebuild the native policy first: {}",
                path.display()
            );
        }
    }
}

pub fn link(root: &str) {
    assert_eq!(env::var("TARGET").unwrap(), "aarch64-apple-darwin");
    let root = Path::new(root).canonicalize().unwrap();
    let lib = root.join("out/policy");
    let src = root.join("policy");
    println!("cargo:rerun-if-changed={}", src.display());
    println!("cargo:rerun-if-changed={}", lib.display());
    let frozen = lib.join("source");
    verify(&src, &frozen);
    verify(&frozen, &src);
    println!("cargo:rustc-link-search=native={}", lib.display());
    println!("cargo:rustc-link-lib=static=rattle_build_objects");
    println!("cargo:rustc-env=HERDR_RATTLE_BINDINGS={}", lib.join("rattle_bindings.rs").display());
}
