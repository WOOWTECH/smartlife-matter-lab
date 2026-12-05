# Entity Type Matrix Implementation Plan

**Goal:** Attempt actual functional tests for all 26 named profiles in `fixtures/entity-types.json`, with separate results for the real Matter controller and the real Smart Life App.

**Architecture:** Reuse HA Core 2026.9.1 and RiDDiX 2.1.0. Create deterministic, task-owned HA demo entities and use native HA domain services. Each App case receives one fresh standalone node and an empty guest App session. Sensor fixture changes are explicitly labelled simulated measurements. A failure ends that case and is retained; the batch continues with the next profile. Do not substitute independent-controller success for App success.

**Tech Stack:** Existing Python 3.14/HA runtime, existing Node/matter.js 0.18 dependencies, disposable Android 15 GitHub runner, genuine signed Smart Life 7.2.3 guest App.

User explicitly requires reuse of the original team; continue with Helmholtz. No new worktree or dependency environment is needed. No phone unlock, vendor login, production changes or migration is authorized by this plan.

## 1. Fixture and independent functional matrix

Create `scripts/entity_lab_ha.py`, `scripts/entity_protocol_matrix.mjs` and `scripts/run_entity_protocol_matrix.py`. Helmholtz owns these files. HA uses `SMARTLIFE_LAB_ROOT`, `SMARTLIFE_ENTITY_CATALOGUE`, and optional `SMARTLIFE_HA_PORT`. Save a private token in root/ha-token and public entity inventory without credentials. Register native demo entities for all profiles. A whitelisted `matter_lab.set_fixture` service updates only sensor/binary sensor fixtures; actuator commands use real domain services.

Run the protocol matrix in a new task-owned QA directory using the existing runtimes, after a 0.5 GiB storage check. Inspect actual Matter Descriptor/cluster capabilities and run applicable bidirectional controls: power, brightness, temperature, color, cover positions/stop, thermostat mode/setpoint, fan speed, lock, valve, humidifier, and two sensor readings. Record unsupported mappings and failures individually; never abort the remaining profiles. Record and stop only owned PIDs.

## 2. Profile-aware standalone node

Main owns `scripts/matter_stack.py`, `scripts/entity_profiles.py`, workflow and Android integration changes. Select a catalogue profile via `SMARTLIFE_ENTITY_PROFILE`; legacy behavior without it stays unchanged. Use the new HA fixture launcher and mount the catalogue read-only. Export exactly the selected entity and record its full relevant HA attributes in snapshots.

## 3. Genuine App batch

Create `scripts/run_entity_app_batch.py`, `scripts/smartlife_type_control.py` and `.github/workflows/entity-types.yml`. Use sequential batches and one Android runtime per batch, with no competing workflows. Save each profile's artifacts separately before resetting its disposable empty guest session. Do not touch a personal phone/account.

Manual setup-code entry with the already-proven genuine DNS-record relay avoids assuming that the emulator image camera can change QR between cases. Keep all actual setup codes and tokens private. Retain genuine App completion, fresh device panels, HA observations and command timestamps. Only operate visible, identified controls. Unknown panels or controls remain unverified and are retained for review; do not pretend success.

Sensor cases change their own simulated measurement twice and collect fresh App evidence after each change. Actuator cases require actual App inputs and causal HA transitions before any reverse HA writes. Do not continue an actuator case after a failed command by retrying or writing HA to match it. Other profiles may still proceed independently.

## 4. Verification and publication

Run AST/JSON/workflow validation, targeted profile selection/identity checks, existing legacy regressions when touched, and actual independent/App cases. Review the original team's implementation and evidence. Publish a per-profile matrix and text evidence with tested commit/artifact hashes. Existing binary-publication restrictions remain: no new or modified image uploads to public source. Keep private original artifacts and unique evidence. Full-function PASS requires all declared applicable cases; pairing alone is not a functional PASS.
