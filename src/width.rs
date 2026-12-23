// Part of RattleStim. Apache License 2.0; see LICENSE and NOTICE.
//! The word width of the program, chosen when it is built: 64 bits with the feature `w64`, 128 with `w128`,
//! and 256 otherwise. It is here because Rattle takes `cfg(feature)` only in `.rs` files.

/// The number of 64 bit lanes of a vector word.
#[cfg(feature = "w64")]
pub const LANES: usize = 1;
#[cfg(all(feature = "w128", not(feature = "w64")))]
pub const LANES: usize = 2;
#[cfg(not(any(feature = "w64", feature = "w128")))]
pub const LANES: usize = 4;
