// Part of RattleStim. Apache License 2.0; see LICENSE and NOTICE.
//! How many shots `sample_dem` draws for a last batch of fewer than 1,024, chosen when the program is built. It is
//! here because Rattle takes `cfg(feature)` only in `.rs` files.

/// The two ways. Full batches draw the same in both.
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum DemDraw {
    /// All 1,024, as Stim does, writing the shots asked for. A seed gives Stim's bytes (the default).
    AsStim,
    /// The shots asked for only, as rule D1 (docs/DESIGN.md) says everywhere else. The feature `d1_dem_draw`.
    ShotsAskedFor,
}

/// The way of this build.
#[cfg(not(feature = "d1_dem_draw"))]
pub const DEM_DRAW: DemDraw = DemDraw::AsStim;
#[cfg(feature = "d1_dem_draw")]
pub const DEM_DRAW: DemDraw = DemDraw::ShotsAskedFor;
