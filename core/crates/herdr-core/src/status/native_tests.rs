// Apache-2.0. Test-only oracle, Herdr Core v0.1.23 status.rs:72-137.
use super::tests::{report, terminal};
use super::*;
#[allow(clippy::all)]
mod original {
    use super::*;
    const MAX_RECORDS: usize = 256;
    fn working(t: &Terminal) -> bool {
        t.status.as_ref().is_some_and(|s| s.state == "working")
    }

    fn end_turn(t: &mut Terminal, was_working: bool) -> bool {
        let ended = was_working && !working(t);
        if ended {
            t.turn += 1;
        }
        ended
    }

    fn stuck(t: &Terminal) -> Option<&str> {
        t.status.as_ref().map(|s| s.state.as_str()).filter(|w| *w == "blocked" || *w == "error")
    }

    fn word(t: &Terminal) -> Option<String> {
        t.status.as_ref().map(|s| s.state.clone())
    }

    fn stamp(t: &mut Terminal, was: Option<String>) {
        if word(t) != was {
            t.status_ms = Some(crate::runtime::now_ms());
        }
    }

    pub fn apply(t: &mut Terminal, r: &StatusReport) -> Change {
        let (was_working, was_word) = (working(t), word(t));
        let was = stuck(t).map(String::from);
        t.reported = true;
        if r.state == "clear" {
            if r.id.is_empty() {
                t.status = None;
                t.records.clear();
            } else {
                let child = format!("{}/", r.id);
                t.records.retain(|id, _| *id != r.id && !id.starts_with(&child));
            }
        } else if r.id.is_empty() {
            t.status = Some(Status::from(r));
        } else {
            // Over the limit, the record updated longest ago goes (approximated by first id).
            if !t.records.contains_key(&r.id) && t.records.len() >= MAX_RECORDS - 1 {
                let oldest = t.records.keys().next().cloned().expect("non-empty");
                t.records.remove(&oldest);
            }
            t.records.insert(r.id.clone(), Status::from(r));
        }
        stamp(t, was_word);
        Change {
            status: true,
            root_report: r.id.is_empty(),
            turn_ended: end_turn(t, was_working),
            stuck: stuck(t).is_some() && stuck(t) != was.as_deref(),
        }
    }

    /// The program ended: its status facts reset.
    pub fn reset(t: &mut Terminal) -> Change {
        let (was_working, was_word) = (working(t), word(t));
        let had = t.status.is_some() || !t.records.is_empty();
        t.status = None;
        t.records.clear();
        stamp(t, was_word);
        Change { status: had, turn_ended: end_turn(t, was_working), ..Default::default() }
    }
}

#[test]
fn native_history_matches_original_after_every_step() {
    let (mut old, mut new) = (terminal(), terminal());
    for i in 0..4096u64 {
        // Full capacity, replacement at capacity, prefix lookalikes, then mixed histories.
        let id = match i {
            0..=254 => format!("k{i:03}"),
            255 => "k130".into(),
            256 => "k999".into(),
            _ => ["", "a", "a/b", "ab", "a/b/c", "子/一", "子", "", "", ""][((i * 17 + i / 7) % 10) as usize].into(),
        };
        let word = if i < 257 {
            "working"
        } else {
            ["done", "error", "clear", "idle", "working", "blocked", "custom", "other"][((i * 3 + i / 41) % 8) as usize]
        };
        let mut e = report(word, &id);
        e.progress = Some((i % 101) as u8);
        e.message = format!("訊息 {i}");
        e.title = "台北".into();
        e.app = "agent".into();
        e.kind = Some("auth");
        new.status_ms = Some(7);
        old.status_ms = Some(7);
        let (x, y) = if i > 260 && i % 193 == 0 {
            (original::reset(&mut old), reset(&mut new))
        } else {
            (original::apply(&mut old, &e), apply(&mut new, &e))
        };
        assert_eq!(x, y, "change at {i}");
        assert_eq!(
            (&old.status, &old.records, old.reported, old.turn, old.status_ms == Some(7)),
            (&new.status, &new.records, new.reported, new.turn, new.status_ms == Some(7)),
            "state at {i}"
        );
    }
}
#[test]
fn native_replay_reduces_final_word_once_even_at_counter_limit() {
    let mut t = terminal();
    apply(&mut t, &report("done", ""));
    t.turn = u64::MAX;
    t.status_ms = Some(33);
    let history = [report("working", ""), report("done", ""), report("working", ""), report("done", "")];
    let change = recover(&mut t, &history);
    assert_eq!(change, Change::default());
    assert_eq!((t.turn, t.status_ms), (u64::MAX, Some(33)));
    t.turn = 99;
    apply(&mut t, &report("working", ""));
    assert_eq!(recover(&mut t, &history), Change { root_report: true, status: true, ..Change::default() });
    assert_eq!(t.turn, 100);
    assert_eq!(recover(&mut t, &history), Change::default());
    assert_eq!(t.turn, 100);
}
