# AI_Inspect

Offline lab subsystem: turntable multi-angle capture of devices under reliability test.
Stage 1: one button -> 24 frames over 360 deg, saved per scan with JSON metadata. Contracts: `docs/contracts.md`.

## Install (Jetson AGX Thor, Linux aarch64, JetPack; Python 3.11+)
```
python3 -m venv .venv && . .venv/bin/activate     # if ensurepip is missing: python3 -m venv --without-pip .venv, then bootstrap pip
pip install -e ".[ble,dev]"                       # numpy, opencv-python, bleak (aarch64 wheels exist)
```
System needs: BlueZ running (`systemctl is-active bluetooth`), a webcam on V4L2, and tkinter (`python3 -c "import tkinter"`; apt `python3-tk` if missing).
Install needs internet once; after that the app needs none.

## Run
Defaults are mocks (no hardware). Select real devices with env vars or flags:
```
export AI_INSPECT_TURNTABLE=revopoint AI_INSPECT_CAMERA=opencv
export AI_INSPECT_BLE_ADDRESS=F4:BB:00:C6:2F:85   # optional; default finds REVO_DUAL_AXIS_TABLE by name
python -m ai_inspect.config scan --gui            # GUI with a Scan button
python -m ai_inspect.config scan                  # one headless scan, prints total time
```
Other variables: `AI_INSPECT_CAMERA_INDEX` (0), `_CAMERA_WIDTH/_HEIGHT` (640x480), `AI_INSPECT_SETTLE_S` (0.5), `AI_INSPECT_BLE_SPEED`, `AI_INSPECT_ROOT` (`./data`). See `src/ai_inspect/config.py`.
`python -m ai_inspect` (T6 entry point) still uses mocks only.
Output: `<root>/<device>/<session>/<scan_id>/frame_NN.png` + `scan.json`; `data/` and `*.db` are git-ignored.

## Offline operation
No network is used at runtime (BLE via local BlueZ, webcam via V4L2, local filesystem).
Check: `unshare -Un --map-user=$(id -u) --map-group=$(id -g) sh -c '<run command>'` runs with no network interfaces.

## Hardware notes
- Turntable: `REVO_DUAL_AXIS_TABLE`, protocol in `docs/ble_protocol.md`. Power-on position is 0 deg; the scan homes at the end.
  Only one BLE client at a time; after a crash run `bluetoothctl disconnect <addr>`.
- Webcam: `/dev/video0` (HDR_CAMERA-A), YUYV 640x480 @30 fps. 720p/1080p drop to 5 fps. The driver keeps 4 stale buffered frames, so `flush_reads=5` is needed.

## Tests
`pytest` (hardware-free; mocks only).
