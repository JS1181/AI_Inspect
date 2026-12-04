# Revopoint Dual-Axis Turntable — BLE protocol (T2, verified on Jetson AGX Thor 2026-12-04)

Sources: community reverse-engineering (opensourcemanufacturing/Revopoint-Dual-Turntable,
gyordanov/librevolve, SphaeroX/Revopoint-Dual-Axis-Turntable, MosheVB/3D-Scanner), then verified
and extended by GATT enumeration + experiments on our unit. No official Revopoint docs/SDK exist.

## Device
| Item | Value |
|---|---|
| Advertised name | `REVO_DUAL_AXIS_TABLE` |
| Address (lab unit) | `F4:BB:00:C6:2F:85` (random address type) |
| Pairing | none required |
| Chip | Freqchip FR801xH (per community docs) |
| Host stack | BlueZ (Jetson), bleak 3.1.0 + dbus-fast 5.2.0 (aarch64 wheels OK) |

## GATT
| Service | Characteristic | Props | Use |
|---|---|---|---|
| `0000ffe0-…-00805f9b34fb` | `0000ffe1-…` (handle 15), user desc `"W&R"` | read, write-without-response, notify | **command channel** |
| `02f00000-0000-0000-0000-00000000fe00` | `…ff00` read, `…ff01` write, `…ff02` read/notify (desc `"OTA Response"`), `…ff03` read | — | **firmware OTA — never write** |
| `1801` GATT | `2a05` Service Changed | read, indicate | — |

## Command format
ASCII, upper case, no spaces: `+<AXIS>,<CMD>[=<value>];`. Write to FFE1 (write-without-response).
Each command is acknowledged by a notification `+OK;`; queries answer with `+DATA=<...>;` (both as
notification and readable from FFE1). Driver splits writes at 20 bytes (default ATT MTU), like the
official app.

| Command | Effect | Verified |
|---|---|---|
| `+CT,TURNANGLE=<d>;` | rotate **relative** by d deg (+/-), 0.1 deg resolution | yes |
| `+CT,TURNSPEED=<v>;` | rotation speed; larger = slower | yes (see timing) |
| `+CT,STOP;` | stop rotation | sent on error paths only |
| `+CT,TOZERO;` | return to power-on zero (community) | not used |
| `+QT,CHANGEANGLE;` | → `+DATA=<deg>;` rotation counter | yes |
| `+QT,TURNSPEED;` | → `+DATA=17.5,90.0,2.0;` | yes (does **not** reflect writes) |
| `+CR,TILTVALUE=<d>;` | tilt **absolute**, -30..30 deg, 0.1 deg resolution | yes (T9, 2026-12-04) |
| `+QR,TILTVALUE;` | → `+DATA=5.1;` current tilt | yes |
| `+QR,TILTSPEED;` | → `+DATA=6.8,90.0,1.0;` | yes (query only; speed not changed) |
| `+CR,TOZERO;` / `+CR,STOP;` | tilt to boot zero / stop | TOZERO yes (same result as TILTVALUE=0); STOP error path only |

## Position model (driver)
- No "motion done" message: completion = poll `+QT,CHANGEANGLE;` until within 0.15 deg of target
  (arrival band), or motor stopped (2 unchanged reads) within 0.5 deg; else `TurntableError` + `+CT,STOP;`.
- Counter = firmware step count since power-on (open loop, no encoder). 0 deg reference = power-on
  position. It **wraps**: going 345 → +15 reads `0.0` (sometimes `360.0` / `-360.0`); compare modulo 360.
- `rotate_to(deg)`: shortest path delta from the cached counter, sent as relative `TURNANGLE`.
  `reported_deg` = counter expressed next to the commanded angle (e.g. `-0.1`, not `359.9`).
- Cached counter is refreshed after every move (only one BLE client can be connected).

## Timing (lab unit, default speed 17.5)
| Measurement | Value |
|---|---|
| Notify round-trip for a query | 0.24 s typical (0.22–0.54) — GATT read is 0.45–0.72 s, so driver uses notify |
| Motion start after write | ~0.2–0.3 s |
| 15 deg step (`rotate_to`, write → arrival detected) | **1.35 s mean** (0.99–1.53, n=69) |
| 90 deg move | 6.1–7.0 s at speed 2–17.5; 10.9 s at speed 35 |
| Full 24 × 15 deg revolution + return to 0 | **32.0–32.6 s** (3 runs) |
| `TURNSPEED` below ~10 | no measurable gain for 15 deg steps (acceleration-limited) |

## Repeatability (3 consecutive revolutions, 72 poses)
Reported − commanded: mean +0.01, max |e| 0.10 deg; max spread per angle across runs 0.10 deg.
Caveat: this is the firmware step counter, not an independent measurement. Physical/visual check
pending (needs camera, see T4/T7).

## Quirks
- One BLE client at a time. A crashed process can leave BlueZ connected → device stops advertising
  → scan fails. Driver falls back to connecting by address; manual fix: `bluetoothctl disconnect <addr>`.
- After one aborted connection mid-move the counter read -2.5 instead of 15 — always `home()` before a scan.
- `+OK;` acks can arrive after the next query is sent; query parser skips non-`+DATA=` notifications.
- Connection interval is long (~0.25 s steps); changing it needs root (`/sys/kernel/debug/bluetooth`). Not done.

## Reproduce
```
pip install -e ".[ble]"
python scripts/ble_spike.py scan | gatt | query
python scripts/ble_spike.py step --repeats 3 [--address F4:BB:00:C6:2F:85]
```

## Tilt axis (T9, verified on our unit 2026-12-04; empty platter)
- Driver: `RevopointTurntable.tilt_to(deg) -> PoseResult` (range [-30, 30], else ValueError) and `tilt_home()`; completion by
  polling `+QR,TILTVALUE;` (reply via notify ~0.24 s). Arrival = within 0.15 deg, or axis stopped within `tilt_tol_deg` (0.6).
  Already within 0.6 deg of target = no command (firmware does not move inside its deadband; a 0 -> 0.5 re-command just times out).
- Range verified in 5 deg steps, -30 -> +30 -> -30 -> 0: every step landed within 0.1 deg of command (full range accepted, no firmware rejection).
- Zero deadband: returns to 0 settle at **0.3-0.5** deg when approached from + and **0.2-0.3** from -, for both `TILTVALUE=0` and `TOZERO`. Reported 0 readings spread up to 0.5 deg; camera shows <=0.2 px shift between approach sides (crude check, ~<=1 deg).
- Timing (3 cycles of 0 -> +-15 -> +-30 -> 0): 15 deg move **2.6 s** (n=12, 2.34-2.9), 30 deg return **4.6 s**; 5 deg step ~1.9 s. Slower than rotation (1.35 s per 15 deg). Tilt speed left at firmware default (`TILTSPEED` 6.8, documented max 6.62; not tuned).
- Repeatability over 3 cycles (reported - commanded): +-15 spread 0.0-0.1 deg, +-30 spread 0.1 deg, 0 spread 0.5 deg (approach-side hysteresis).
- Independence: rotation at tilt +30 and -30 behaves exactly as at 0 (1.35 s per 15 deg, tilt reading unchanged); tilt and rotate
  commands sent back to back **run concurrently** (rotation finished at 30.0 while tilt was still moving to 20). The driver keeps them sequential.
- Camera framing: at +30 the platter fills the frame and tops out of it; at -30 it is nearly edge-on. Check camera position before a 3-ring sweep.
