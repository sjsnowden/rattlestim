// Part of RattleStim. Apache License 2.0; see LICENSE and NOTICE.
//! What the graphlike search's `ignore_ungraphlike_errors` skips, chosen when the program is built. It is here
//! because Rattle takes `cfg(feature)` only in `.rs` files.

/// The two rules. They differ only on errors written in parts (with `^`), and only when the option is on.
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum IgnoreRule {
    /// Every error written in parts is skipped, as Stim 1.16.0's code does and its unit test asserts (the default).
    AsStim,
    /// An error is skipped only if a part of it has more than two detectors, as Stim's documentation says. The
    /// feature `graphlike_ignore_as_documented`.
    AsDocumented,
}

/// The rule of this build.
#[cfg(not(feature = "graphlike_ignore_as_documented"))]
pub const IGNORE_RULE: IgnoreRule = IgnoreRule::AsStim;
#[cfg(feature = "graphlike_ignore_as_documented")]
pub const IGNORE_RULE: IgnoreRule = IgnoreRule::AsDocumented;
