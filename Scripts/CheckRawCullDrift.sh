#!/bin/sh
# Compares the RawCull code and scripts copied into RawCull-test with a RawCull
# checkout (default: the sibling ../RawCull). Read only; changes nothing.
#   same       identical to RawCull
#   changed    differs: adapted here on purpose (see README) or RawCull moved on
#   excerpt    part of a RawCull file, copied on purpose; not compared
#   only here  not in RawCull: moved here (see CLEANUP.md) or new in RawCull-test
# The last line sums up; only "changed" needs a look. Exits 1 when anything changed.
set -eu
here=$(cd "$(dirname "$0")/.." && pwd)
rawcull=${1:-"$here/../RawCull"}
[ -d "$rawcull/RawCull" ] || { echo "RawCull checkout not found: $rawcull" >&2; exit 2; }
compare() { # local-path rawcull-path
    if grep -q "RawCull-test excerpt\|Copied unchanged from RawCull" "$1"; then echo "excerpt    $1"
    elif [ ! -f "$2" ]; then echo "only here  $1"
    elif cmp -s "$1" "$2"; then echo "same       $1"
    else echo "changed    $1"; fi
}
cd "$here"
report=$(mktemp)
trap 'rm -f "$report"' EXIT
{
find Sources/RawCull -name '*.swift' | sort | while read -r f; do
    compare "$f" "$rawcull/RawCull/${f#Sources/RawCull/}"
done
for f in Scripts/*; do
    case "$f" in Scripts/CheckRawCullDrift.sh) continue ;; esac
    compare "$f" "$rawcull/$f"
done
for pair in "Tests/RawCullTests:RawCullTests" "Tests/RawCullReleaseTests:RawCullReleaseTests" \
            "Tests/RawCullPerformanceTests:RawCullPerformanceTests"; do
    for f in "${pair%%:*}"/*.swift; do compare "$f" "$rawcull/${pair#*:}/$(basename "$f")"; done
done
# Package pins: every revision pinned here must equal RawCull's.
python3 - "$here/Package.resolved" "$rawcull/RawCull.xcodeproj/project.xcworkspace/xcshareddata/swiftpm/Package.resolved" <<'PY'
import json, sys
pins = lambda path: {p["identity"]: p["state"].get("revision") for p in json.load(open(path))["pins"]}
here, rawcull = pins(sys.argv[1]), pins(sys.argv[2])
for name, revision in sorted(here.items()):
    print(("same       " if rawcull.get(name) == revision else "changed    ") + "pin " + name)
PY
} > "$report"
cat "$report"
awk '/^same/ { same++ } /^changed/ { changed++ } /^excerpt/ { excerpt++ } /^only here/ { only++ }
    END { printf "\n%d changed: %s (%d same, %d excerpts, %d only here)\n", changed,
          changed ? "see the changed lines above" : "in sync", same, excerpt, only
          exit (changed ? 1 : 0) }' "$report"
