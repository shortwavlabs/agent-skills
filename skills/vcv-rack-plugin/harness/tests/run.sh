#!/bin/bash
# Build and run each tests/test_*.cpp as its own executable. Exits nonzero if any test fails to build or run.
set -uo pipefail
: "${RACK_DIR:?set RACK_DIR to the Rack SDK}"
CXX=${CXX:-c++}
mkdir -p build/tests
status=0
for src in tests/test_*.cpp; do
	exe="build/tests/$(basename "$src" .cpp)"
	if ! "$CXX" -std=c++11 -O2 -Wall -Wextra -Isrc -I"$RACK_DIR/include" -I"$RACK_DIR/dep/include" -o "$exe" "$src"; then
		echo "BUILD FAILED: $src"
		status=1
		continue
	fi
	if "$exe"; then
		echo "PASS: $src"
	else
		echo "FAIL (exit $?): $src"
		status=1
	fi
done
exit $status
