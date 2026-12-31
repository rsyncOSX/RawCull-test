# RawCull-test: performance, installed-AI-model and new-feature tests on real photos.
#
#   make test-minimal            every test on a small set of photos
#   make test-full               every test on the whole catalog
#   make quality-report          write Docs/QualityReport.md from the latest full run
#   make eyestatetest            one test, on the small set
#   make eyestatetest SET=full   one test, on the whole catalog
#
# All results go to a new folder in RESULTS. README.md lists every test.

PYTHON ?= python3
SET ?= minimal
RESULTS ?= $(HOME)/RawCullTestResults
TEST_IMAGES ?= $(HOME)/TestImages
RELEASE_MODELS ?= $(HOME)/ModelAssets/Release/Models

# Your own photos instead of the set: IMAGE for one photo, CATALOG for a folder (RELEASE_CATALOG
# is the older name), PHOTOS for burst-agreement. ARGS holds extra arguments for one test.
IMAGE ?=
RELEASE_CATALOG ?=
CATALOG ?= $(RELEASE_CATALOG)
PHOTOS ?= $(CATALOG)

ifneq ($(strip $(SOFT_ARGS)$(PERF_ARGS)$(REVIEW_ARGS)$(AGREEMENT_ARGS)),)
$(error SOFT_ARGS, PERF_ARGS, REVIEW_ARGS and AGREEMENT_ARGS are now all called ARGS)
endif

RUN = $(PYTHON) -B Scripts/RunTests.py
OPTIONS = --results "$(RESULTS)" --images "$(TEST_IMAGES)" --models "$(RELEASE_MODELS)"

# No photos needed.
PLAIN = models check-drift test-scripts test combinedinputstest
# One photo: IMAGE.
SINGLE = qwentest combinedreviewtest
# A folder: CATALOG.
FOLDER = eyestatetest eyestatecheck releasesharpnesstest releaseafcomparison combinedselectiontest \
	combined-review catalog-performance soft-frames

.PHONY: help build test-minimal test-full quality-report burst-agreement $(PLAIN) $(SINGLE) $(FOLDER)

help:
	@sed -n '3,9p' Makefile | cut -c3-

test-minimal:
	$(RUN) all --set minimal $(OPTIONS)

test-full:
	$(RUN) all --set full $(OPTIONS)

quality-report:
	$(RUN) report --results "$(RESULTS)" $(if $(FROM),--run "$(FROM)")

build:
	swift build --build-tests

# $(origin ARGS) keeps "ARGS=" (no extra arguments) different from ARGS not given (the default ones).
EXTRA = $(if $(filter undefined,$(origin ARGS)),,--extra="$(ARGS)")

$(PLAIN):
	$(RUN) $@ --set $(SET) $(OPTIONS)

$(SINGLE):
	$(RUN) $@ --set $(SET) $(OPTIONS) --photos "$(IMAGE)" $(EXTRA)

$(FOLDER):
	$(RUN) $@ --set $(SET) $(OPTIONS) --photos "$(CATALOG)" $(EXTRA)

burst-agreement:
	$(RUN) $@ --set $(SET) $(OPTIONS) --photos "$(PHOTOS)" $(EXTRA)
