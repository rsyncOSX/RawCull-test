import Foundation

/// Staging module for RawCull features under development.
///
/// Each feature lives in its own folder (for example `EyeState/`) and is written
/// against the copied RawCull code in `Sources/RawCull` with the app's compiler
/// settings. When it is feature complete and its tests pass, the folder is moved
/// into RawCull. See `Docs/NewFeatures.md`.
nonisolated enum NewFeatures {
    /// Bumped when the staging conventions change.
    static let conventionsVersion = 1
}
