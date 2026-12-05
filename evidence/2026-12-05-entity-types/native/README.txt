Independent native Matter entity matrix — 2026-12-05

26/26 final profiles and 155 checks PASS. These are real Matter commissioning and native Home Assistant Demo service tests, not Smart Life App acceptance or physical-device certification.

Versions: HA Core 2026.9.1; RiDDiX home-assistant-matter-hub 2.1.0; @matter/main 0.18.0; Node v22.23.5.
Each selected result has one functional standalone endpoint, no Aggregator or Bridged Basic Information, one commissioned fabric, a closed controller and a deleted owned bridge. All owned native services were stopped.

Files:
  summary.json — versions, source hashes, actual observed DeviceTypes, result hashes and scope.
  results/*.json — 26 byte-identical final results, including Descriptor clusters and command/value evidence.
  retests.json — initial 23 PASS / 3 FAIL, source-backed harness corrections and final strict lock selection.
  SHA256SUMS — integrity hashes for every other file in this directory.

Actual functional endpoint DeviceTypes (decimal ID @ revision):
Profile | Observed DeviceTypes | Checks | Result
light_onoff | 256 @ 4 | 6 | PASS
light_dimmable | 257 @ 4 | 8 | PASS
light_ct | 269 @ 5 | 10 | PASS
light_rgb | 269 @ 5 | 10 | PASS
light_rgbw | 269 @ 5 | 10 | PASS
light_rgbww | 269 @ 5 | 10 | PASS
cover | 514 @ 7 | 6 | PASS
climate | 769 @ 7 | 7 | PASS
fan | 43 @ 5 | 8 | PASS
switch | 266 @ 5 | 6 | PASS
temperature | 770 @ 3 | 4 | PASS
humidity | 775 @ 3 | 4 | PASS
illuminance | 262 @ 4 | 4 | PASS
pressure | 773 @ 3 | 4 | PASS
co2 | 44 @ 1 | 4 | PASS
pm25 | 44 @ 1 | 4 | PASS
air_quality | 44 @ 1 | 4 | PASS
contact | 21 @ 2 | 4 | PASS
motion | 263 @ 4 | 4 | PASS
presence | 263 @ 4 | 4 | PASS
leak | 21 @ 2 | 4 | PASS
smoke | 118 @ 2, 17 @ 1 | 4 | PASS
carbon_monoxide | 118 @ 2, 17 @ 1 | 4 | PASS
lock | 10 @ 4 | 8 | PASS
valve | 66 @ 1 | 6 | PASS
humidifier | 43 @ 5 | 8 | PASS

Interpretation limits:
- Numeric and binary sensors use the allowlisted matter_lab.set_fixture service; actuator tests use official HA Demo native services.
- CT and RGB/RGBW/RGBWW light profiles all advertised ExtendedColorLight (269); separate RGBW/RGBWW white channels were not independently exposed/tested.
- Cover values use opposite HA open-percent and Matter closed-percent polarity.
- The three-speed fan quantizes a 60% Matter command to approximately 66–67% in HA.
- OPEN-capable lock unlockDoor unlatches (HA open); unboltDoor unlocks (HA unlocked). This software fixture explicitly allows operation without a PIN.
- Humidifier was observed as Fan (43); valve as WaterValve (66); leak as ContactSensor (21).
- Smoke and carbon monoxide each advertised both 118 and 17; the additional advertised type is retained in the raw Descriptor.
- Sensor checks used two values/states with source-defined polarity; tests do not cover every optional command, boundary, persistence or race.
- Development/test attestation was used; production DCL trust validation was not exercised.
- Final delivered source hashes are provided, but attempts used successive harness revisions. Failed attempts were not rewritten as passes.
- No images, pairing payloads, credentials, fabric keys, raw logs or private absolute paths are included.
