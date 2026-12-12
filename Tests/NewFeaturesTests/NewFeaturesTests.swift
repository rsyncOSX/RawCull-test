@testable import NewFeatures
import Testing

/// Each staged feature adds its own suite here: fast fixture tests run always;
/// tests against real photos or installed models are opt-in through
/// `RAWCULL_NEWFEATURE_*` environment variables (see Docs/NewFeatures.md).
@Suite("New features staging")
struct NewFeaturesTests {
    @Test func `staging module links against copied RawCull code`() {
        #expect(NewFeatures.conventionsVersion == 1)
    }
}
