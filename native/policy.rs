// SPDX-License-Identifier: Apache-2.0
//! Single host boundary for both executables. No foreign memory ownership.
#![allow(dead_code)]
mod generated {
    include!(env!("HERDR_RATTLE_BINDINGS"));
}
pub(crate) use ffi::Plan;
use generated::herdr as ffi;

pub fn word(value: Option<&str>) -> u8 {
    match value {
        None => 0,
        Some("idle") => 1,
        Some("working") => 2,
        Some("done") => 3,
        Some("blocked") => 4,
        Some("error") => 5,
        Some(_) => 7,
    }
}

// Safety: these exports take scalars by value. They perform only comparisons,
// control flow and guarded subtraction, never indexing or retaining pointers.
// Generated wrappers initialize the runtime before calling any export.
macro_rules! bind {
    ($name:ident ($($arg:ident : $ty:ty),*) -> $out:ty) => {
        pub fn $name($($arg:$ty),*) -> $out {
            unsafe {ffi::$name($($arg),*)}
        }
    };
}
bind!(hr_step(prev:u8, event:u8, child:bool, count:u64, exists:bool, same:bool)->Plan);
bind!(hr_recover(prev:u8, now:u8)->bool);
bind!(hr_changed(word:bool, turn:bool)->bool);
bind!(hr_restart(keep:bool, loss:bool)->bool);
bind!(hr_hold(live:bool, seen:u64, news:u64)->bool);
bind!(hr_offset(exact:bool, saved:u64, raw:u64, size:u64)->u64);
bind!(hr_seen(prev:u8, now:u8, looking:bool, old:bool)->bool);
bind!(hr_alert(prev:u8, now:u8, looking:bool, sub:bool, owned:bool)->u8);
bind!(hr_sync(turn:u64, next:u64, has:bool, had:bool, last:u64, before:u64)->bool);
bind!(hr_status(word:u8, seen:bool, shared:bool, turn:u64, last:u64)->u8);
bind!(hr_priority(word:u8)->u8);
bind!(hr_slot(request:u64, first:u64, last:u64)->u64);

pub fn prune(id: &str, key: &str) -> bool {
    // Safety: both immutable buffers live through the call. hr_prune checks
    // both lengths before indexing, reads only, and retains no pointers.
    unsafe { ffi::hr_prune(id.as_bytes(), key.as_bytes()) }
}
