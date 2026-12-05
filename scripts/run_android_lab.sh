#!/usr/bin/env bash
set -euo pipefail
mkdir -p artifacts runtime
python3 scripts/build_probe.py
python3 scripts/host_probe.py >artifacts/host-probe.log 2>&1 &
probe_pid=$!
trap 'kill "$probe_pid" 2>/dev/null || true; wait "$probe_pid" 2>/dev/null || true' EXIT
for attempt in $(seq 1 20); do
  if curl --fail --silent http://127.0.0.1:18888/ >/dev/null; then break; fi
  sleep 1
done
python3 scripts/android_probe.py
