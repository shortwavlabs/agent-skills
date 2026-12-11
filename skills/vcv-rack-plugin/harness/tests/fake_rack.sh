#!/bin/bash
# Stand-in for Rack, used by check.sh to test smoke.sh: takes Rack's -u PROFILE -h PATCH, writes the log a clean
# run would (both plugins loaded, every module in the patch created), then exits with $FAKE_RACK_EXIT.
set -euo pipefail
while [ $# -gt 0 ]; do
	case "$1" in
		-u) profile=$2; shift 2 ;;
		-h) patch=$2; shift 2 ;;
		*) shift ;;
	esac
done
{
	echo "[0.002 info adapters/standalone.cpp:153 main] VCV Rack 2.6.6 (stand-in)"
	echo "[0.700 info src/plugin.cpp:240 loadPlugin] Loaded plugin SamplerExample 2.0.0"
	echo "[0.800 info src/plugin.cpp:240 loadPlugin] Loaded plugin SkillCheck 2.0.0"
	jq -r '.modules[] | "[1.011 info src/engine/Engine.cpp:1463 fromJson] Creating module \(.plugin) \(.model)"' "$patch"
} > "$profile/log.txt"
exit "${FAKE_RACK_EXIT:?set FAKE_RACK_EXIT}"
