// Apache-2.0. Test-only original methods from Herdr App v0.1.21 model.rs.
use super::*;
#[derive(Default)]
struct Original {
    agents: HashMap<String, Agent>,
    seq: u64,
}
#[allow(clippy::all)]
impl Original {
    pub fn set_word(&mut self, address: &str, word: Option<String>, app: Option<String>, looking: bool) -> bool {
        let a = self.agents.entry(address.to_owned()).or_insert_with(|| Agent {
            seen: true,
            ..Default::default()
        });
        a.app = app.or(a.app.take());
        if a.word == word {
            return false;
        }
        let was_busy = matches!(a.word.as_deref(), Some("working" | "blocked"));
        match word.as_deref() {
            Some("working" | "blocked") => a.seen = true,
            // A finish you didn't watch is "done" until you look at it.
            Some(_) if was_busy => a.seen = looking,
            _ => {}
        }
        a.word = word;
        self.seq += 1;
        a.seq = self.seq;
        a.since = now_ms();
        true
    }

    /// Herdr's attention rule for a change of 7501 word: needing you always
    /// alerts; finishing alerts only if the person wasn't looking.
    pub fn alert(prev: Option<&str>, new: Option<&str>, looking: bool) -> Option<Alert> {
        let blocked = |w: Option<&str>| matches!(w, Some("blocked" | "error"));
        let busy = |w: Option<&str>| matches!(w, Some("working" | "blocked" | "error"));
        if blocked(new) && !blocked(prev) {
            Some(Alert::Blocked)
        } else if busy(prev) && new.is_some() && !busy(new) && !looking {
            Some(Alert::Done)
        } else {
            None
        }
    }

    pub fn set_turn(&mut self, address: &str, turn: u64, seen_turn: Option<u64>) -> bool {
        let Some(a) = self.agents.get_mut(address) else { return false };
        let changed = (a.turn, a.seen_turn) != (turn, seen_turn);
        (a.turn, a.seen_turn) = (turn, seen_turn);
        changed
    }

    /// What the UI shows: working, blocked, done (finished, unseen), idle, or None (not an agent).
    pub fn status(&self, address: &str) -> Option<&'static str> {
        let a = self.agents.get(address)?;
        Some(match a.word.as_deref()? {
            "working" => "working",
            "blocked" | "error" => "blocked",
            _ if a.seen_turn.map_or(!a.seen, |s| a.turn > s) => "done",
            _ => "idle",
        })
    }
}
#[test]
fn native_attention_matches_original_with_full_width_turns() {
    let words = [
        None,
        Some("working"),
        Some("blocked"),
        Some("idle"),
        Some("error"),
        Some("done"),
        Some("custom"),
        Some("other"),
    ];
    for before in words {
        for after in words {
            for looking in [false, true] {
                for seen in [false, true] {
                    let mut old = Original::default();
                    let mut new = Model::default();
                    let a = Agent {
                        word: before.map(String::from),
                        seen,
                        ..Default::default()
                    };
                    old.agents.insert("t1".into(), a.clone());
                    new.agents.insert("t1".into(), a);
                    assert_eq!(
                        old.set_word("t1", after.map(String::from), Some("omp".into()), looking),
                        new.set_word("t1", after.map(String::from), Some("omp".into()), looking)
                    );
                    assert_eq!(Original::alert(before, after, looking), Model::alert(before, after, looking));
                    let (a, b) = (&old.agents["t1"], &new.agents["t1"]);
                    assert_eq!((&a.app, &a.word, a.seen, a.seq), (&b.app, &b.word, b.seen, b.seq));
                    for turn in [0, 256, 1 << 63, u64::MAX] {
                        for last in [None, Some(0), Some(255), Some(1 << 63), Some(u64::MAX)] {
                            assert_eq!(old.set_turn("t1", turn, last), new.set_turn("t1", turn, last));
                            assert_eq!(old.status("t1"), new.status("t1"));
                        }
                    }
                }
            }
        }
    }
}
#[test]
fn native_space_moves_never_cross_machine_boundaries() {
    let mut m = Model::default();
    for n in ["a", "b", "c"] {
        m.add_space(n, n, "/", Tab::new(n, "", n, n));
    }
    m.spaces.iter_mut().find(|s| s.id == "c").unwrap().machine = Some("remote".into());
    assert!(m.move_space("a", usize::MAX));
    assert!(m.move_space("c", 0));
    assert_eq!(m.spaces.iter().map(|s| s.id.as_str()).collect::<Vec<_>>(), ["b", "a", "c"]);
}
