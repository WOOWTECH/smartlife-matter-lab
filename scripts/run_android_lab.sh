#!/usr/bin/env bash
set -euo pipefail
mkdir -p artifacts runtime
python3 scripts/build_probe.py
if [[ "${SMARTLIFE_PAIRING_METHOD:-manual}" == qr* && "${SMARTLIFE_MATTER_PAIRING:-false}" == "true" ]]; then
  python3 scripts/matter_stack.py verify
else
  python3 scripts/matter_stack.py start
fi
pids=()
if [[ "${SMARTLIFE_MATTER_PAIRING:-false}" == "true" ]]; then
  python3 scripts/matter_network.py >runtime/matter-network.log 2>&1 &
  pids+=("$!")
  python3 scripts/matter_stack.py observe >runtime/matter-observer.log 2>&1 &
  pids+=("$!")
  if command -v tcpdump >/dev/null; then
    sudo -n tcpdump -Z "$(id -un)" -l -n -q -i any 'udp port 15540 or udp port 5540 or udp port 5353' >artifacts/matter-udp.txt 2>runtime/matter-tcpdump.log &
    pids+=("$!")
  fi
fi
python3 scripts/host_probe.py >artifacts/host-probe.log 2>&1 &
probe_pid=$!
pids+=("$probe_pid")
trap 'python3 scripts/android_dns_relay.py stop; for pid in "${pids[@]}"; do kill "$pid" 2>/dev/null || true; wait "$pid" 2>/dev/null || true; done; python3 scripts/smartlife_diagnostics.py' EXIT
for attempt in $(seq 1 20); do
  if curl --fail --silent http://127.0.0.1:18888/ >/dev/null; then break; fi
  sleep 1
done
app_probe_exit=0
python3 scripts/android_probe.py || app_probe_exit=$?
if [[ "${SMARTLIFE_PAIRING_METHOD:-manual}" == "qr_then_android_control" || "${SMARTLIFE_PAIRING_METHOD:-manual}" == "qr_guest_dns_relay" ]]; then
  python3 scripts/android_matter_control.py
fi

exit "$app_probe_exit"
