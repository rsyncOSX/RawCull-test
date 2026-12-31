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
    let output: URL

    /// The catalog comes only from RAWCULL_RELEASE_DIRECTORY (the Makefile's RELEASE_CATALOG):
    /// there is no silent fallback folder. Results go to RAWCULL_RELEASE_OUTPUT, never into the catalog.
    init(environment: [String: String]) throws {
        guard let path = environment["RAWCULL_RELEASE_DIRECTORY"], !path.isEmpty else {
            throw ReleaseRunError.message("Set RELEASE_CATALOG to a folder of ARW files (RAWCULL_RELEASE_DIRECTORY is not set).")
        }
        guard let results = environment["RAWCULL_RELEASE_OUTPUT"], !results.isEmpty else {
            throw ReleaseRunError.message("Set RAWCULL_RELEASE_OUTPUT to a results folder outside the catalog.")
        }
        directory = URL(fileURLWithPath: path, isDirectory: true).standardizedFileURL
        output = URL(fileURLWithPath: results, isDirectory: true).standardizedFileURL
        guard output.path != directory.path, !output.path.hasPrefix(directory.path + "/") else {
            throw ReleaseRunError.message("The results folder must be outside the catalog: \(output.path)")
        }
        try FileManager.default.createDirectory(at: output, withIntermediateDirectories: true)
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
