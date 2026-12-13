@testable import RawCull
import Foundation

nonisolated enum ReleaseRunError: Error, LocalizedError {
    case message(String)
    var errorDescription: String? {
        switch self { case let .message(text): text }
    }
}

nonisolated struct ReleaseRunConfiguration {
    let directory: URL

    /// The catalog comes only from RAWCULL_RELEASE_DIRECTORY (the Makefile's RELEASE_CATALOG):
    /// the tests scan it and write their reports into it, so there is no silent fallback folder.
    init(environment: [String: String]) throws {
        guard let path = environment["RAWCULL_RELEASE_DIRECTORY"], !path.isEmpty else {
            throw ReleaseRunError.message("Set RELEASE_CATALOG to a folder of ARW files (RAWCULL_RELEASE_DIRECTORY is not set).")
        }
        directory = URL(fileURLWithPath: path, isDirectory: true)
    }

    static func discoverARWFiles(in directory: URL) throws -> [URL] {
        try FileManager.default.contentsOfDirectory(at: directory, includingPropertiesForKeys: [.isRegularFileKey])
            .filter { url in
                guard url.pathExtension.lowercased() == "arw" else { return false }
                return try url.resourceValues(forKeys: [.isRegularFileKey]).isRegularFile == true
            }
            .sorted { $0.lastPathComponent < $1.lastPathComponent }
    }
}
