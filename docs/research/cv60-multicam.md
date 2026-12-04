> **DRAFT (2026-12-04).** Desk research on public Zebra pages; no hardware tested. User confirmed the camera is the USB series; USB3 Vision vs UVC still UNKNOWN. On hold per user.

# Zebra CV60-AS09MU-000W: integration and 3-camera rig (research, 2026-12-04)

Status: desk research from public Zebra pages only; no hardware tested. Confidence: H/M/L. UNKNOWN = no evidence found.

## 1. Model number and interfaces
| Item | Finding | Conf |
|---|---|---|
| Family | CV60 = Zebra area-scan machine vision camera, 29x29x51.1 mm, 65 g, C-mount [S1,S2,S3] | H |
| "AS09" | Likely area scan, 8.9 MP class. 8.9 MP = Sony IMX267 Pregius, 4096x2160, 1" format [S1,S2] | M (inferred from naming) |
| "MU" | NOT documented. Public GigE pages list AS02/05/09/12 **MC** only [S3]. "M"=mono, "U"=USB is an inference; the USB 3.0 series has 4 mono + 4 colour models [S2] | L |
| "-000W" | UNKNOWN (likely config/kit/region suffix) | - |
| Sensor/rate | 8.9 MP: USB3 32 fps, GigE 12 fps at full res [S1,S2]. Mono = visible+NIR [S2] | H |
| Lens/focus | C-mount, lens sold separately; no built-in lens, autofocus or lighting found [S2,S3] | M; UNKNOWN for this SKU |
| Exposure/I/O | Timed, trigger-width, auto; 1 opto-in, opto-out, 4 pulse generators, software trigger, 6-pin Hirose I/O [S2] | H |
| Power | USB: 5 V, 4.2 W; 6-pin 10-25 V; GigE also PoE 36-57 V [S2,S3] | H |
| Interface | USB 3.0 series [S2] and GigE series [S1,S3] both exist. Which one "MU" is = UNKNOWN until label/PO checked | L |
| Protocol | GigE product guide says GenICam compliant, SFNC feature names, GVCP events, CaptureWorks utility [S4]. USB3 Vision / UVC: not stated on USB spec sheet [S2] | M for GigE, UNKNOWN for USB |
| SDK | A third-party copy of the guide mentions an SDK; downloads page empty in a static fetch [S5]. Linux ARM64 SDK: UNKNOWN. Zebra pocket guide mentions only "Linux (64-bit)" [S7] | L |
| Not found | MQTT, FTP, PLC protocols for CV60: none found | UNKNOWN |

## 2. Python/Linux integration options (Jetson AGX Thor, aarch64, offline)
| Path | Works if | Notes | Verdict |
|---|---|---|---|
| UVC/V4L2 via OpenCVCamera | Camera enumerates as /dev/video* | Industrial USB cameras are normally USB3 Vision, not UVC; no evidence CV60 is UVC | Unlikely; test with `lsusb`, `v4l2-ctl --list-devices` |
| GenICam via Aravis (+ PyGObject) | Camera is USB3 Vision or GigE Vision (GenICam) | LGPL, `apt install libaravis-0.8-dev gir1.2-aravis-0.8`, mirror packages for offline. Needs udev rule for Zebra USB VID (from `lsusb`) and larger usbfs buffer (`usbcore.usbfs_memory_mb`) [S8,S9] | **Preferred** |
| harvesters + vendor GenTL .cti | Zebra ships aarch64 .cti | Availability UNKNOWN | Fallback only |
| Zebra SDK | aarch64 build + licence | UNKNOWN; vendor lock, offline licence risk | Avoid unless Aravis fails |
| GigE Vision over PoE switch | GigE variant | Same Aravis path, same adapter | Same adapter |

Adapter design `GenICamCamera(Camera)` (new file camera/genicam.py, Aravis behind it):
- ctor `(device_id, exposure_us=None, gain_db=None, trigger="software"|"free")`; `camera_id` = `"cv60-<DeviceSerialNumber>"` (stable across ports; critical for 3 units).
- `open()`: connect by serial, PixelFormat Mono8 (or BayerRG8 if colour), ExposureAuto Off, fixed ExposureTime/Gain, ROI, TriggerMode; start stream with ~4 buffers.
- `flush()`: pop and discard all queued buffers (non-blocking pop loop until none); replaces OpenCV's fixed 5 reads (DEBT D8). In software-trigger mode there is nothing stale: a buffer exists only after a trigger.
- `grab()`: software mode = execute TriggerSoftware, then `timeout_pop_buffer` (e.g. 2 s), copy to ndarray, requeue buffer, convert Mono8 to 3-channel BGR to honour the contract; timestamp = host clock (camera tick kept as extra metadata later). Raise `CameraError` on timeout/incomplete buffer.
- Focus: manual on the C-mount lens, locked by the user; no software control unless lens is motorised (UNKNOWN). Exposure/gain via GenICam nodes; optional `set_exposure()` only if D8 expansion approved.
- Tests: MockCamera unchanged; adapter unit-tested with a fake Aravis module; hardware test skipped by default.

## 3. Three-camera rig
Per frame (8.9 MP, Mono8): 4096x2160 = ~8.85 MB raw; BGR in RAM ~26.5 MB.

| Topic | Analysis | Conf |
|---|---|---|
| USB bandwidth | One cam at 32 fps = ~283 MB/s, near the practical ~400 MB/s of one USB3 controller. Three free-running on one hub is not feasible. We grab on demand (software trigger), so load is low, but use separate host ports/controllers, powered hub, short certified cables | M |
| Thor ports | Count of independent USB controllers and NIC speeds on Thor: UNKNOWN (check spec) | UNKNOWN |
| GigE/PoE | ~12 fps x 8.85 MB = ~106 MB/s (~0.85 Gb/s) per camera; 3 free-running saturate a 1 GbE uplink, on-demand grabs fine. PoE switch gives power+data on one cable (3.7 W per camera) [S3]; static IPs per camera | M |
| Sync | Object is static during exposure (settle_s before grab), so sequential software trigger is sufficient; skew of tens of ms is irrelevant. Hardware trigger (opto-in, shared line) only needed if motion during exposure or sub-ms alignment; adds wiring | M |
| camera_id | Serial-based per camera; serial -> physical position (A/B/C) in config | H |
| Calibration | Intrinsics per camera (ChArUco, lens locked); extrinsics camera-to-turntable-axis only if views are fused in 3D. Stage 2 need: UNKNOWN | M |
| Frame count | 72 positions x 3 cameras = 216 frames/scan, 72 per camera | H |
| Time/disk | Sequential 3-cam grab ~3x grab+convert per position. Per-grab ~0.1-0.3 s and PNG encode of 8.9 MP ~0.3-0.8 s are unmeasured guesses; likely +2-3 min per scan vs one camera; mitigate with parallel grab threads and a writer thread. Disk ~1-2 GB/scan | L |

### Proposed contract changes (proposals only, not implemented)
1. Orchestrator: accept `cameras: Sequence[Camera]`; per position: rotate_to, settle, then for each camera flush() and grab() (optionally thread pool), save. Single `camera=` stays as a 1-element list so A3 holds.
2. Storage layout: `<root>/<device>/<session>/<scan_id>/<camera_id>/frame_<idx:02d>.png`; scan.json lists cameras.
3. FrameMeta gains `camera_id` (default empty for back-compat); frame PK becomes (scan_id, camera_id, tilt_idx, angle_idx): schema v3 migration. `scan.camera_id` becomes a list or `scan_camera` table; `create_scan(..., camera_ids)`.
4. Expected frames = tilts x frames x cameras passed to finalize_scan; one camera timeout fails the scan (recommended).
5. Camera ABC (D8): optional `info()` (width, height, pixel_format, serial) and `set_exposure(us)`; intrinsics stored per camera_id in config.
6. Calibration artefacts `calibration/<camera_id>.json`, versioned, referenced from scan.json.

## 4. Risks, unknowns, questions, spike
Risks: (a) "MU" meaning/interface unverified; (b) no confirmed USB3 Vision/GenICam statement for USB series, no confirmed aarch64 SDK; (c) Zebra downloads/licence may need login (offline lab: fetch installers beforehand); (d) 3 x 8.9 MP CPU/disk/PNG time; (e) lens and lighting not included, consistent lighting matters more than the camera; (f) USB3 cable/hub fragility, port-order changes (use serials); (g) cross-illumination/reflections between cameras.

Questions for user: 1) Exact label/PO for MU: USB or GigE, mono? 2) Lenses, working distance, FOV? 3) Lighting/strobe? 4) 3D fusion needed or per-view inspection only? 5) Does the turntable move during exposure? 6) Free USB/NIC ports on Thor? 7) Can Zebra downloads be fetched once on an online machine? 8) Camera placement per tilt/angle?

Recommended decision: GenICam/Aravis as primary path behind a new `GenICamCamera` adapter; no Zebra SDK dependency; no contract change until the single-camera spike passes, then one v0.4 multi-camera proposal for architect/PM approval.

Minimal spike (est. 1-1.5 days, 1 dev + 1 camera, no purchase; +0.5 day if 2nd/3rd camera available):
1. (1 h) Identify interface: `lsusb -v` or `arv-tool-0.8`; record VID/PID and bInterfaceClass (0xEF/0x05 = USB3 Vision, 0x0E = UVC).
2. (2 h) Install Aravis on Thor, grab a frame with `arv-camera-test`; log pixel formats, exposure range, trigger nodes.
3. (3 h) Prototype GenICamCamera plus skippable hardware test; time 72 grabs + PNG encode.
4. (2 h) Test flush, timeout, reconnect; confirm offline install.
5. (4 h) With 3 cameras: separate ports, serial mapping, parallel vs sequential grab time, sustained disk/CPU.
Exit: go/no-go note and v0.4 contract proposal. Cost: dev time; token usage UNKNOWN.

## Sources
- S1 https://www.zebra.com/us/en/products/spec-sheets/industrial-machine-vision-fixed-scanners/machine-vision-cameras/cv60.html (GigE spec sheet)
- S2 https://www.zebra.com/us/en/products/spec-sheets/industrial-machine-vision-fixed-scanners/machine-vision-cameras/cv60-usb3.html (USB 3.0 spec sheet)
- S3 https://docs.zebra.com/us/en/machine-vision/vision-cameras/cv60-area-scan-camera-product-reference-guide/specifications/specifications.html
- S4 https://docs.zebra.com/us/en/machine-vision/vision-cameras/cv60-area-scan-camera-product-reference-guide/about-this-guide.html
- S5 https://www.zebra.com/ap/en/support-downloads/industrial-machine-vision-and-fixed-scanners/machine-vision-cameras/cv60.html (downloads not visible)
- S6 https://www.zebra.cn/content/dam/support-dam/en/documentation/unrestricted/guide/product/cv60-prg-en.pdf (not fully read)
- S7 https://www.sodavision.com/wp-content/uploads/2025/05/zebra-fis-and-mv-pocket-guide.pdf
- S8 https://www.teledynevisionsolutions.com/support/support-center/application-note/iis/getting-started-with-aravis-in-linux/
- S9 https://en.wikipedia.org/wiki/USB3_Vision ; https://aravis-project.discourse.group/t/aravis-on-ultrascale-using-usb3/124
