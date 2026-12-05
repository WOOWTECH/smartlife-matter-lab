#!/usr/bin/env bash
set -euo pipefail
# android-emulator-runner has installed the requested SDK before this executes.
python3 scripts/build_probe.py
python3 scripts/run_entity_app_batch.py
