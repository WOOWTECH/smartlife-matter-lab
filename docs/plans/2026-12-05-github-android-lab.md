# GitHub Android Smart Life Lab Implementation Plan

**Goal:** Run the real Smart Life Android app on a manually triggered GitHub runner and collect reproducible evidence of app launch and Matter-network prerequisites.

**Architecture:** Public repository, as authorized by the owner after history review; disposable Ubuntu runner with KVM and Android emulator. Resolve the official Tuya distribution destination; optionally accept an operator-pinned HTTPS APK, verify file and certificate digests, and collect screenshots and explicit readiness statuses. A separate Android network probe exercises host TCP and mDNS discovery; bootstrap success is never reported as Smart Life Matter acceptance.

**Tech Stack:** GitHub Actions, Android SDK/API 35, Python standard library, Java Android NsdManager, pinned upstream actions.

1. Create official distribution resolver and optional APK downloader with pinned file and signer certificate digests.
2. Create Android bootstrap probe; preserve install/launch failure and version evidence.
3. Compile a minimal Android network probe using SDK tools and run against a task-owned host responder.
4. Add workflow_dispatch-only workflow with 25-minute cap, read-only repository token and short artifact retention.
5. Validate sources locally; push to WOOWTECH/smartlife-matter-lab; dispatch one run and inspect actual artifacts.
6. Correct observed implementation failures, record actual limitations and keep Smart Life login/pairing as not_run until proven.

Execution: continue in the current authorized session. No new runtime or dependency tree is installed on pi1.

Follow-up authorized by owner: review history, make the repository public, obtain a publisher-signed international APK, execute visible guest-mode UI actions on disposable Android, and inspect where real Matter pairing becomes available or blocked. Keep personal credentials out of this public workflow. Add HA/Matter services only when the actual app flow can use them.
