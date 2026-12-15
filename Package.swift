// swift-tools-version: 6.2
// RawCull-test: the minimal RawCull production code needed by the performance
// and installed-AI-model runners in Scripts/. Package revisions match RawCull's
// Package.resolved; see README.md for how to resynchronize them.
import PackageDescription

/// Matches the RawCull app target: Swift 6, MainActor default isolation and
/// approachable concurrency.
let productionSettings: [SwiftSetting] = [
    .defaultIsolation(MainActor.self),
    .enableUpcomingFeature("NonisolatedNonsendingByDefault"),
    .enableUpcomingFeature("InferIsolatedConformances"),
    .enableUpcomingFeature("DisableOutwardActorInference"),
]

/// Matches RawCull's test targets: nonisolated default, approachable concurrency.
let testSettings: [SwiftSetting] = [
    .enableUpcomingFeature("NonisolatedNonsendingByDefault"),
    .enableUpcomingFeature("InferIsolatedConformances"),
]

let package = Package(
    name: "RawCull-test",
    platforms: [.macOS("27.0")],
    products: [
        .library(name: "RawCull", targets: ["RawCull"]),
    ],
    dependencies: [
        .package(url: "https://github.com/rsyncOSX/PhotoAIKit.git", revision: "26647c62d9933968d92bd00b162290cdd7c78fee"),
        .package(url: "https://github.com/rsyncOSX/PhotoAnalysisKit.git", revision: "88c7fa67348607063d47d588b922b056195dc542"),
        .package(url: "https://github.com/rsyncOSX/RawParserKit", revision: "26df4abc2178d5c07d08f3883d84d0648f5141d3"),
        .package(url: "https://github.com/rsyncOSX/RawCullCore.git", revision: "ea8ac2fc6611949af2b55ec433456bfe502cf886"),
        .package(url: "https://github.com/rsyncOSX/PhotoEvidenceKit.git", revision: "32910ddeccf869dcb95282d7fdd43465ba8c0f49"),
    ],
    targets: [
        .target(
            name: "RawCull",
            dependencies: [
                .product(name: "PhotoAIContracts", package: "PhotoAIKit"),
                .product(name: "PhotoAIStorage", package: "PhotoAIKit"),
                .product(name: "PhotoAIWorkflows", package: "PhotoAIKit"),
                .product(name: "CoreAIQwenBackend", package: "PhotoAIKit"),
                .product(name: "CoreAISAM3Backend", package: "PhotoAIKit"),
                .product(name: "CoreAICLIPBackend", package: "PhotoAIKit"),
                .product(name: "VisionFeaturePrintBackend", package: "PhotoAIKit"),
                .product(name: "PhotoAnalysisKit", package: "PhotoAnalysisKit"),
                .product(name: "RawParserKit", package: "RawParserKit"),
                .product(name: "RawCullCore", package: "RawCullCore"),
                .product(name: "PhotoEvidenceContracts", package: "PhotoEvidenceKit"),
                .product(name: "PhotoEvidenceEngine", package: "PhotoEvidenceKit"),
            ],
            swiftSettings: productionSettings
        ),
        // Installed-model Combined Review runner (Scripts/RunCombinedReviewSix.py).
        .testTarget(
            name: "RawCullTests",
            dependencies: [
                "RawCull",
                .product(name: "PhotoAIWorkflows", package: "PhotoAIKit"),
                .product(name: "CoreAISAM3Backend", package: "PhotoAIKit"),
                .product(name: "CoreAICLIPBackend", package: "PhotoAIKit"),
                .product(name: "PhotoAnalysisKit", package: "PhotoAnalysisKit"),
            ],
            swiftSettings: testSettings
        ),
        // Release sharpness / AF comparison and Combined Review input probes.
        .testTarget(
            name: "RawCullReleaseTests",
            dependencies: [
                "RawCull",
                .product(name: "PhotoAnalysisKit", package: "PhotoAnalysisKit"),
                .product(name: "PhotoAIContracts", package: "PhotoAIKit"),
                .product(name: "PhotoAIWorkflows", package: "PhotoAIKit"),
                .product(name: "CoreAIQwenBackend", package: "PhotoAIKit"),
                .product(name: "CoreAISAM3Backend", package: "PhotoAIKit"),
                .product(name: "CoreAICLIPBackend", package: "PhotoAIKit"),
                .product(name: "RawParserKit", package: "RawParserKit"),
                .product(name: "RawCullCore", package: "RawCullCore"),
            ],
            swiftSettings: testSettings
        ),
        // Real ARW catalog benchmark (Scripts/RunCatalogPerformance.py).
        .testTarget(
            name: "RawCullPerformanceTests",
            dependencies: [
                "RawCull",
                .product(name: "RawCullCore", package: "RawCullCore"),
            ],
            swiftSettings: testSettings
        ),
    ]
)
