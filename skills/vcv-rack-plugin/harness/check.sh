#!/bin/bash
# Build and check the code the references are made from. See README.md.
#   RACK_DIR=/path/to/Rack-SDK ./check.sh [WORK_DIR]
# Everything is built in WORK_DIR (default: a new temporary folder), never in this folder.
set -euo pipefail
: "${RACK_DIR:?set RACK_DIR to an unpacked Rack SDK 2.6.6}"
RACK_DIR=$(cd "$RACK_DIR" && pwd)
HERE=$(cd "$(dirname "$0")" && pwd)
WORK=${1:-$(mktemp -d)}
mkdir -p "$WORK"
WORK=$(cd "$WORK" && pwd)
cp -R "$HERE"/. "$WORK"/
cd "$WORK"
echo "work folder: $WORK"

CXX=${CXX:-c++}
# The SDK has its own include/plugin.hpp: put -Isrc first so the harness's is found.
FLAGS=(-std=c++11 -Wall -Wextra -Wno-unused-parameter -I"$RACK_DIR/include" -I"$RACK_DIR/dep/include")
WERROR="-Werror"
if [ "$(uname)" = Darwin ]; then
	FLAGS+=(-stdlib=libc++)
	# Clang only: keep libc++'s #warning about the SDK's macOS 10.9 target a warning. GCC rejects this flag.
	WERROR+=" -Wno-error=#warnings"
	LIBPATH=DYLD_LIBRARY_PATH
else
	LIBPATH=LD_LIBRARY_PATH
fi

build() {  # build DIR LOG: make dist with every warning an error (on macOS, except the one above)
	if ! make -C "$1" -j4 dist RACK_DIR="$RACK_DIR" EXTRA_FLAGS="$WERROR" > "$2" 2>&1; then
		tail -40 "$2"
		return 1
	fi
	ls "$1"/dist/*.vcvplugin
}

echo "== sampler plugin (module-template.md)"
build sampler sampler-build.log
echo "== examples plugin (the other references)"
build . build.log

echo "== module tests against libRack"
"$CXX" -Isrc -Isampler/src "${FLAGS[@]}" -O2 -o build/test_examples tests/test_examples.cpp \
	build/src/*.cpp.o sampler/build/src/Sampler.cpp.o -L"$RACK_DIR" -lRack
env "$LIBPATH=$RACK_DIR" ./build/test_examples

echo "== thread handoffs under ThreadSanitizer (no Rack)"
TSAN=("$CXX" -Isrc -Isampler/src -std=c++11 -O1 -g -pthread -fsanitize=thread)
"${TSAN[@]}" -o build/test_threads tests/test_threads.cpp
TSAN_OPTIONS=halt_on_error=1 ./build/test_threads
if TSAN_OPTIONS=halt_on_error=1:abort_on_error=0 ./build/test_threads --race > build/race.log 2>&1 \
	|| ! grep -q "ThreadSanitizer: data race" build/race.log; then
	echo "ThreadSanitizer did not report the deliberate race: its results above prove nothing"; exit 1
fi
echo "control: ThreadSanitizer reports the plain-float race"

echo "== snippets (compiled, not run)"
"$CXX" -Isrc -Isampler/src "${FLAGS[@]}" -fsyntax-only tests/snippets.cpp

echo "== tests/run.sh fails when a test fails and ignores tests/module/"
F="$WORK/runner-fixture"
mkdir -p "$F/tests/module"
cp tests/run.sh "$F/tests/"
printf 'int main() { return 0; }\n' > "$F/tests/test_pass.cpp"
printf 'int main() { return 7; }\n' > "$F/tests/test_seven.cpp"
printf '#include <rack.hpp>\nint main() { rack::engine::Module m; return 0; }\n' > "$F/tests/module/module_tests.cpp"
set +e
(cd "$F" && RACK_DIR="$RACK_DIR" tests/run.sh > out-fail.txt 2>&1); failing=$?
rm "$F/tests/test_seven.cpp"
(cd "$F" && RACK_DIR="$RACK_DIR" tests/run.sh > out-pass.txt 2>&1); passing=$?
set -e
grep -q "FAIL (exit 7): tests/test_seven.cpp" "$F/out-fail.txt" || { cat "$F/out-fail.txt"; exit 1; }
if [ "$failing" -ne 1 ] || [ "$passing" -ne 0 ] || grep -q module "$F/out-pass.txt"; then
	echo "runner: exit $failing with a failing test, $passing without"; exit 1
fi
echo "runner: exit 1 with a test returning 7, exit 0 without, tests/module/ not built"

echo "== smoke.sh fails when Rack exits nonzero, even with a clean log (stand-in Rack)"
set +e
RACK="$WORK/tests/fake_rack.sh" FAKE_RACK_EXIT=7 ./smoke.sh "$WORK" > smoke-fail.txt 2>&1; failing=$?
RACK="$WORK/tests/fake_rack.sh" FAKE_RACK_EXIT=0 ./smoke.sh "$WORK" > smoke-pass.txt 2>&1; passing=$?
set -e
if [ "$failing" -eq 0 ] || ! grep -q "^Rack exited 7; its output" smoke-fail.txt || [ "$passing" -ne 0 ]; then
	cat smoke-fail.txt smoke-pass.txt
	echo "smoke.sh: exit $failing when Rack exits 7, $passing when it exits 0"; exit 1
fi
echo "smoke.sh: exit $failing when Rack exits 7 with a clean log, exit 0 when it exits 0"

echo "== benchmark (informational)"
"$CXX" -Isrc "${FLAGS[@]}" -O3 -o build/bench_process tests/bench_process.cpp \
	$(ls build/src/*.cpp.o | grep -v BlockFx) -L"$RACK_DIR" -lRack
env "$LIBPATH=$RACK_DIR" ./build/bench_process

echo "== the CI workflow in ci-cd.md, with fixtures"
python3 "$HERE/ci_check.py"

echo "== references match this harness"
python3 "$HERE/sync_docs.py"
echo "all checks passed"
