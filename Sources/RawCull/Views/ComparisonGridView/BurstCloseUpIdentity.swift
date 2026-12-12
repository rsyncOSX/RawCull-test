import Foundation

// RawCull-test excerpt of RawCull/Views/ComparisonGridView/BurstCloseUpsView.swift.
// Only `revision(_:)` is copied: the face strip and face evidence cache use it. The
// close-up view and `source(_:raw:)` depend on the zoom/full-size preview stack.
nonisolated enum BurstCloseUpIdentity {
    static func revision(_ url: URL) -> String {
        let attributes = try? FileManager.default.attributesOfItem(atPath: url.path)
        let size = (attributes?[.size] as? NSNumber)?.int64Value ?? -1
        let modified = (attributes?[.modificationDate] as? Date)?.timeIntervalSince1970 ?? 0
        let inode = (attributes?[.systemFileNumber] as? NSNumber)?.uint64Value ?? 0
        return "\(url.standardizedFileURL.absoluteString)|\(size)|\(modified)|\(inode)"
    }
}
