# RawCull-test: performance, installed-AI-model and new-feature tests.
# Targets mirror RawCull's Makefile; the Swift package scheme replaces RawCull.xcodeproj.

PYTHON ?= python3
SCHEME = RawCull-test
DESTINATION = platform=macOS,arch=$(shell uname -m)
XCODE_TEST = xcodebuild test -scheme $(SCHEME) -destination '$(DESTINATION)' \
	-onlyUsePackageVersionsFromResolvedFile -enableCodeCoverage NO -parallel-testing-enabled NO
# Release builds need testability for @testable import RawCull.
XCODE_RELEASE_TEST = $(XCODE_TEST) -configuration Release ENABLE_TESTABILITY=YES

RELEASE_CATALOG ?= $(HOME)/Downloads
RELEASE_MODELS ?= $(HOME)/ModelAssets/Release/Models
RELEASE_QWEN ?= $(RELEASE_MODELS)/Qwen/qwen3_vl_2b
RELEASE_SAM3 ?= $(RELEASE_MODELS)/SAM3
RELEASE_CLIP ?= $(RELEASE_MODELS)/CLIP-DataComp
RELEASE_TEST_DERIVED_DATA ?= $(CURDIR)/build/ReleaseTests
INPUT_PROBE_OUTPUT ?= /tmp/rawcull-combined-input-probe
EYESTATE_OUTPUT ?= /tmp/rawcull-eye-state
# Qwen bundle for eye state; set EYESTATE_QWEN= (empty) for aperture only.
EYESTATE_QWEN ?= $(RELEASE_QWEN)

.PHONY: test build eyestatetest eyestatecheck test-scripts check-drift models \
	combinedinputstest releasesharpnesstest releaseafcomparison \
	combinedreviewtest combinedselectiontest combined-review catalog-performance qwentest \
	burst-agreement soft-frames

# Fast tests: everything that needs no photos or models (opt-in tests are skipped).
test:
	swift test

build:
	swift build --build-tests

# Eye state on real photos (RawCull's Intelligence/EyeState). Needs raw files (ARW, NEF, CR2, CR3, ...) with people in RELEASE_CATALOG;
# uses Qwen from EYESTATE_QWEN when set.
# Writes eye-state-report.json and eye-state-labels.csv to EYESTATE_OUTPUT.
eyestatetest:
	TEST_RUNNER_RAWCULL_EYESTATE_RUN=1 \
	TEST_RUNNER_RAWCULL_EYESTATE_DIRECTORY="$(RELEASE_CATALOG)" \
	TEST_RUNNER_RAWCULL_EYESTATE_OUTPUT="$(EYESTATE_OUTPUT)" \
	TEST_RUNNER_RAWCULL_EYESTATE_QWEN="$(EYESTATE_QWEN)" \
	$(XCODE_TEST) -configuration Debug -only-testing:RawCullTests/EyeStateRealPhotoTests

# Eye-state accuracy with Qwen on the labeled catalog (opt-in; needs the photos and Qwen).
# Fails if closed faces caught drop below 10 or any open face is called closed.
eyestatecheck: eyestatetest
	$(PYTHON) -B Scripts/CheckEyeStateAccuracy.py "$(EYESTATE_OUTPUT)/eye-state-labels.csv"

# Script tests (temporary fixtures and mocked xcodebuild; no photos or models needed).
# The explicit Test*.py pattern matters: unittest's default test*.py misses these files.
test-scripts:
	$(PYTHON) -B -m unittest discover -s Scripts -p 'Test*.py' -v

# Which copied files differ from the sibling RawCull checkout.
check-drift:
	sh Scripts/CheckRawCullDrift.sh

# Lists the installed model bundles the runners default to.
models:
	@for m in "$(RELEASE_QWEN)" "$(RELEASE_SAM3)" "$(RELEASE_CLIP)"; do \
		if [ -d "$$m" ]; then echo "ok       $$m"; else echo "missing  $$m"; fi; done

# ---- Installed AI models ----------------------------------------------------

# Qwen/CLIP input-contract probes against the installed models (Debug for @testable deps).
combinedinputstest:
	TEST_RUNNER_RAWCULL_INPUT_PROBE_RUN=1 \
	TEST_RUNNER_RAWCULL_INPUT_PROBE_MODELS="$(RELEASE_MODELS)" \
	TEST_RUNNER_RAWCULL_INPUT_PROBE_OUTPUT="$(INPUT_PROBE_OUTPUT)" \
	TEST_RUNNER_RAWCULL_INPUT_PROBE_REPOSITORY="$(CURDIR)" \
	$(XCODE_TEST) -configuration Debug \
		-only-testing:RawCullReleaseTests/CombinedReviewInputProbe

# Sharpness comparisons on RELEASE_CATALOG, without loading Qwen or SAM 3.
releasesharpnesstest:
	TEST_RUNNER_RAWCULL_RELEASE_SHARPNESS_RUN=1 \
	TEST_RUNNER_RAWCULL_RELEASE_DIRECTORY="$(RELEASE_CATALOG)" \
	$(XCODE_RELEASE_TEST) -only-testing:RawCullReleaseTests/ReleaseSharpnessTest \
		-derivedDataPath "$(RELEASE_TEST_DERIVED_DATA)"

releaseafcomparison:
	TEST_RUNNER_RAWCULL_AF_COMPARISON_RUN=1 \
	TEST_RUNNER_RAWCULL_RELEASE_DIRECTORY="$(RELEASE_CATALOG)" \
	$(XCODE_RELEASE_TEST) -only-testing:RawCullReleaseTests/ReleaseSharpnessTest \
		-derivedDataPath "$(RELEASE_TEST_DERIVED_DATA)"

# Installed Qwen answers one vision request: make qwentest IMAGE=/path/to/photo.ARW
# The test reads a local copy, build/QwenTest/photo.*, overwritten on every run: macOS can
# stop the test process from opening files on external drives.
qwentest:
	@test -n "$(IMAGE)" || (echo 'Set IMAGE to a photo file'; exit 1)
	@mkdir -p build/QwenTest
	image="$(IMAGE)"; copy="$(CURDIR)/build/QwenTest/photo.$${image##*.}"; \
	cp "$$image" "$$copy" && \
	TEST_RUNNER_RAWCULL_QWEN_RUN=1 \
	TEST_RUNNER_RAWCULL_QWEN_BUNDLE="$(RELEASE_QWEN)" \
	TEST_RUNNER_RAWCULL_QWEN_IMAGE="$$copy" \
	$(XCODE_TEST) -configuration Debug -only-testing:RawCullTests/QwenRealModelTests

# Single image Combined Review: make combinedreviewtest IMAGE=/path/to/photo.ARW
# Reads a local copy, build/CombinedReviewTest/photo.*, for the same reason as qwentest.
combinedreviewtest:
	@test -n "$(IMAGE)" || (echo 'Set IMAGE to a photo file'; exit 1)
	@mkdir -p build/CombinedReviewTest
	image="$(IMAGE)"; copy="$(CURDIR)/build/CombinedReviewTest/photo.$${image##*.}"; \
	cp "$$image" "$$copy" && \
	TEST_RUNNER_RAWCULL_COMBINED_REVIEW_RUN=1 \
	TEST_RUNNER_RAWCULL_COMBINED_REVIEW_IMAGE="$$copy" \
	TEST_RUNNER_RAWCULL_COMBINED_REVIEW_QWEN="$(RELEASE_QWEN)" \
	TEST_RUNNER_RAWCULL_COMBINED_REVIEW_SAM3="$(RELEASE_SAM3)" \
	TEST_RUNNER_RAWCULL_COMBINED_REVIEW_CLIP="$(RELEASE_CLIP)" \
	$(XCODE_TEST) -only-testing:RawCullTests/CombinedReviewRealModelTests

# Six-ARW source/crop probe and bounded selection comparison (Qwen only).
combinedselectiontest:
	TEST_RUNNER_RAWCULL_COMBINED_SELECTION_RUN=1 \
	TEST_RUNNER_RAWCULL_COMBINED_SELECTION_DIRECTORY="$(RELEASE_CATALOG)" \
	TEST_RUNNER_RAWCULL_COMBINED_REVIEW_QWEN="$(RELEASE_QWEN)" \
	$(XCODE_TEST) -only-testing:RawCullTests/CombinedReviewRealModelTests

# Full Combined Review regression on every ARW in CATALOG: make combined-review CATALOG=/path REVIEW_ARGS='--output /tmp/x'
REVIEW_ARGS ?=
combined-review:
	@test -n "$(CATALOG)" || (echo 'Set CATALOG to a folder containing ARW files'; exit 1)
	$(PYTHON) -B Scripts/RunCombinedReviewSix.py --directory "$(CATALOG)" --models "$(RELEASE_MODELS)" $(REVIEW_ARGS)

# ---- Burst agreement --------------------------------------------------------

# How often RawCull's burst pick is a frame you tagged or exported in DxO PhotoLab:
# make burst-agreement PHOTOS=/path/to/archive AGREEMENT_ARGS='--keyword web'
PHOTOS ?=
AGREEMENT_ARGS ?=
burst-agreement:
	@test -n "$(PHOTOS)" || (echo 'Set PHOTOS to the folder that holds your photo folders'; exit 1)
	$(PYTHON) -B Scripts/RunBurstAgreement.py "$(PHOTOS)" --clip "$(RELEASE_CLIP)" $(AGREEMENT_ARGS)

# How well the sharpness score finds frames you rejected as soft. Reject them in RawCull
# with X before burst analysis, then use File > Export Ratings to XMP:
# make soft-frames CATALOG=/path/to/card
# SOFT_ARGS=--head measures around the animal's head instead of the focus point;
# SOFT_ARGS=--outline measures inside its outline in the full-size preview.
SOFT_ARGS ?=
soft-frames:
	@test -n "$(CATALOG)" || (echo 'Set CATALOG to the folder with the rejected frames'; exit 1)
	$(PYTHON) -B Scripts/RunSoftFrames.py "$(CATALOG)" --clip "$(RELEASE_CLIP)" --sam3 "$(RELEASE_SAM3)" $(SOFT_ARGS)

# ---- Performance ------------------------------------------------------------

# Example: make catalog-performance CATALOG="/Volumes/Photos/Catalog" PERF_ARGS='--output /tmp/rawcull-before'
CATALOG ?=
PERF_ARGS ?=
catalog-performance:
	@test -n "$(CATALOG)" || (echo 'Set CATALOG to a folder containing ARW files'; exit 1)
	$(PYTHON) -B Scripts/RunCatalogPerformance.py "$(CATALOG)" $(PERF_ARGS)
