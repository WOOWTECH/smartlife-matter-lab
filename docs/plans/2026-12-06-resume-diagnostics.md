# Smart Life Resume Diagnostics — 2026-12-06

Goal: advance the recorded timeouts, mode differences and cleanup evidence gap using the original team, without treating software fixtures as physical acceptance.

Main owns cleanup evidence, device availability and any new GitHub workflow. Helmholtz owns fresh fan/humidifier protocol attribute probes in qa/mode-diagnostics-20261206. Reuse the existing tree and runtimes; preserve the 26-profile source/results and previous failures.

1. Check remote main and active/queued CI before any dispatch; record local USB/ADB and available device connections. Ask for the test HA endpoint and an owner-unlocked phone if unavailable. No vendor login, phone unlock, production write or migration.
2. Add a red-capable cleanup regression: a successful get-state followed by a failed /proc read must not prove process exit; an ADB timeout must leave explicit unverified evidence. Run before editing scripts/android_dns_relay.py.
3. Preserve stage-specific failure evidence; distinguish an observed absent process from unreadable transport. Verify exact run/case/serial/script ownership and never signal an unidentified PID or remove another forwarding target. Regressions cover both healthy and failure paths.
4. Independently read previously untested FanControl fanMode/percent/speed fields against actual HA transitions. Keep protocol diagnostics separate from old real App UI mode observations and physical claims.
5. If no active CI and the local regressions pass, run a single narrowly scoped disposable Android cleanup diagnostic. It exercises task-owned process/forward cleanup, not Smart Life control or physical HAOS. Collect original artifacts, hashes and cleanup status including failures.
6. Review actual evidence, stop only owned processes, verify preserved source/report hashes, publish concise resumption evidence and concrete physical access gaps. Do not rewrite the old leak cleanup=false or old App failures.

Focused follow-up: after cleanup CI 47596378450 completed and was reviewed, validate the passive HA event observer independently in HA-only mode. Add an opt-in selected-entity observer to the existing App workflow, requiring both subscription acknowledgements and exact process identity immediately before App launch. Register and verify its cleanup including the workflow fallback. Run fan,lock once sequentially in standalone topology to distinguish service arrival/state changes from App taps and timeouts. Preserve any failure and do not substitute native commands or HA writes during the App command phase. This adds causal evidence; it does not repeat the original 26-type acceptance matrix or prove physical operation.
