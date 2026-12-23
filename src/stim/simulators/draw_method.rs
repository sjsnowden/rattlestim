// Part of RattleStim. Apache License 2.0; see LICENSE and NOTICE.
//! How `sample_dem`, `detect` and `sample` draw their noise, chosen when the program is built (rule D2 (docs/DESIGN.md)). It is here
//! because Rattle takes `cfg(feature)` only in `.rs` files.

/// The two ways.
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum DrawMethod {
    /// Stim's: one generator, each instruction drawn on its own (the default).
    AsStim,
    /// Rule D2 (docs/DESIGN.md): places pooled by rate, a stream for each batch of 1,024 shots. Stim's statistics, not its bytes.
    /// The feature `fast_draw`.
    Pooled,
}

/// The way of this build.
#[cfg(not(feature = "fast_draw"))]
pub const DRAW_METHOD: DrawMethod = DrawMethod::AsStim;
#[cfg(feature = "fast_draw")]
pub const DRAW_METHOD: DrawMethod = DrawMethod::Pooled;
