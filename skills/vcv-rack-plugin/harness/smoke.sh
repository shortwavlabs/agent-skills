#!/bin/bash
# Load both example plugins in Rack, headless, from a disposable profile in WORK_DIR. Run ./check.sh WORK_DIR first.
#   RACK_DIR=/path/to/Rack-SDK RACK=/path/to/Rack ./smoke.sh WORK_DIR
# macOS: RACK="/Applications/VCV Rack 2 Free.app/Contents/MacOS/Rack" (or ...Pro.app). Never the user's own profile.
# A pass needs Rack to exit 0 as well as a clean log: check.sh tests that with tests/fake_rack.sh.
set -euo pipefail
: "${RACK_DIR:?set RACK_DIR to the Rack SDK used by check.sh}"
: "${RACK:?set RACK to the Rack 2 executable}"
HERE=$(cd "$(dirname "$0")" && pwd)
WORK=$(cd "${1:?usage: smoke.sh WORK_DIR}" && pwd)
PROFILE="$WORK/rack-profile"
rm -rf "$PROFILE"
mkdir -p "$PROFILE"

make -C "$WORK/sampler" install RACK_DIR="$RACK_DIR" RACK_USER_DIR="$PROFILE" > "$WORK/install.log" 2>&1
make -C "$WORK" install RACK_DIR="$RACK_DIR" RACK_USER_DIR="$PROFILE" >> "$WORK/install.log" 2>&1
# Headless Rack runs until its standard input closes. With pipefail, a failure here is Rack's own exit status.
rack_status=0
sleep 3 | "$RACK" -u "$PROFILE" -h "$HERE/tests/smoke.vcv" > "$WORK/rack-stdout.log" 2>&1 || rack_status=$?

LOG="$PROFILE/log.txt"
if [ ! -f "$LOG" ]; then
	echo "Rack exited $rack_status and wrote no $LOG; its output: $WORK/rack-stdout.log"
	exit 1
fi
status=0
for plugin in "SkillCheck 2.0.0" "SamplerExample 2.0.0"; do
	grep -q "Loaded plugin $plugin" "$LOG" || { echo "not loaded: $plugin"; status=1; }
done
created=$(grep "Creating module" "$LOG" | grep -vc "Creating module widget" || true)
modules=$(grep -c '"model"' "$HERE/tests/smoke.vcv")
[ "$created" -eq "$modules" ] || { echo "created $created of $modules modules"; status=1; }
if grep -E "^\[[0-9.]+ (warn|fatal) |[Ee]rror" "$LOG"; then
	echo "warnings or errors in $LOG"
	status=1
fi
if [ "$rack_status" -ne 0 ]; then
	echo "Rack exited $rack_status; its output: $WORK/rack-stdout.log"
	status=1
fi
grep -m1 "VCV Rack" "$LOG" | sed 's/^\[[^]]*\] //' || true
grep -E "Loaded plugin (SkillCheck|SamplerExample)" "$LOG" | sed 's/^\[[^]]*\] //' || true
echo "Rack exited $rack_status; created $created of $modules modules; log: $LOG"
exit $status
