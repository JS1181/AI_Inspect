> **DRAFT, UNVERIFIED (2026-12-04).** Written from model knowledge; no web searches were run. Licences, versions, Thor compatibility and sources must be verified before use. On hold per user.

# Research: Stage 2 vision and Stage 3 3D (v0.1, 2026-12-04)

Status: RESEARCH, not a decision. Inputs: .agents/planning/INTAKE.md, docs/contracts.md v0.3. DEBT.md does not exist on this branch.

## Method and evidence caveat (read first)
- No live web searches/fetches were performed in this run. All findings come from the author's prior knowledge of public literature and library docs, NOT re-verified today.
- Confidence tags: H = well-established, M = likely but version-dependent, L = recollection, needs check. UNKNOWN = no evidence available.
- Jetson Thor specifics (JetPack 7, Blackwell GPU, aarch64 wheels) post-date much of the literature: anything about Thor wheel availability is UNKNOWN until tested on device (INTAKE R3).
- Licences must be re-checked at pin time; they change between releases.

## 1. Defect detection and tracking (Stage 2)

### 1.1 Option comparison
| Option | Fit to "same view, baseline vs current" | Jetson offline | Licence (verify) | Conf. |
|---|---|---|---|---|
| Classical diff (register, absdiff / SSIM, threshold, morphology) | Best first cut: baseline exists for every view; defects = change. Sensitive to lighting, pose error, specular change | Pure OpenCV/numpy, trivial | Apache-2.0 (OpenCV 4.5+) | H |
| SAM / SAM2 (promptable segmentation) | Not a detector. Use to get precise masks from a prompt (box/point from diff blob). SAM2 also propagates masks through ordered frames (video mode) - usable along the 24-step rotation ring | PyTorch+CUDA; ViT-H heavy, SAM2 small/base+ fine on Thor class GPU. Thor wheel availability UNKNOWN | Apache-2.0 (SAM, SAM2) | M |
| GroundingDINO / open-vocab detectors | Text prompt "crack/scratch/dent" is unreliable on tiny low-contrast defects on electronics; expect poor zero-shot recall | Heavy; works on CUDA, Thor UNKNOWN | Apache-2.0 (code); weights per release - check | M/L |
| Anomaly detection (PatchCore, Anomalib: PaDiM, FastFlow, EfficientAD) | Strong for "good reference only" training, per-view or per-pose. PatchCore needs fixed pose/lighting for best results (matches turntable). Outputs heat map, not identity | Anomalib supports PyTorch/OpenVINO; training on tens of normal images per view, minutes on GPU | Anomalib Apache-2.0; PatchCore code varies; MVTec dataset is non-commercial (do not train on it for product) | M |
| Few-shot fine-tune (YOLO/RT-DETR/U-Net on labelled crops) | Best accuracy once labelled data exists; none exists yet | Training offline on Thor feasible for small models | Ultralytics YOLO is AGPL-3.0 (commercial licence needed) - flag; RT-DETR/others differ | M |

Recommendation (M): candidate generation = classical diff on registered pairs plus optional anomaly heat map; SAM/SAM2 only to refine mask boundary (needed for mm2). Do not rely on zero-shot text detectors. Intake already names "image diffing + zero-shot SAM": consistent.

### 1.2 Alignment of current vs baseline, per view
Per-view key = (tilt_idx, angle_idx); contracts already store commanded and reported pose, so baseline/current pairing is a direct lookup (H).
Layers, cheapest first:
1. Pose prior: same commanded pose gives near-identical viewpoint; residual from turntable repeatability (R2, magnitude UNKNOWN, must be measured: scan twice without moving device).
2. Device re-seating error: operator removing/replacing device is the dominant error, likely much larger than turntable error. Needs fixtures or a global alignment per scan (UNKNOWN until user states whether device is clamped).
3. Image registration: feature-based (ORB/AKAZE/SIFT + RANSAC homography) or ECC (cv2.findTransformECC, affine/homography) or dense (RAFT/LoFTR-class learned matching; heavier). Homography is exact only for planar surfaces; 3D parts leave parallax residual that diff will flag as false defects (M). Mitigation: mask by region, compare only in textured surface patches, or use 3D model (Stage 3) to render the expected view.
4. Fiducials: small printed ArUco/AprilTag markers on the fixture (cv2.aruco, BSD/Apache) give robust sub-pixel pose and a scale reference in one go (H). Recommended; requires user consent to modify fixture.
5. Lighting: ambient lighting (INTAKE) is the biggest false-positive source; normalise (histogram match / local contrast) or add fixed lighting (user said later).

### 1.3 mm2 measurement
- Pixel area x (mm/px)^2 is valid only for a surface roughly perpendicular to the camera at known distance. Tilted surfaces under-report area by cos(theta) (H); at +-30 tilt up to ~13% error if uncorrected.
- Scale sources: (a) ArUco/checkerboard of known size at the object plane (H); (b) camera intrinsics + fixed distance (needs calibration, cv2.calibrateCamera, H); (c) per-surface normals from the Stage 3 model, giving true surface area (best, M).
- Webcam autofocus/zoom drift breaks (b); fix focus. CV60 intrinsics UNKNOWN until delivered.
- Accuracy target for mm2 is not defined in intake. UNKNOWN; must come from the user (smallest defect size to detect, acceptable growth error %).
- Pixel-limited resolution: sub-mm defects need roughly >= ~10 px across the defect for reliable area; at webcam 1080p over ~100 mm field, 1 px ~ 0.1 mm (arithmetic, depends on camera and field of view; actual UNKNOWN).

### 1.4 Defect identity tracking (target >= 98% ID continuity)
Proposed design (M, not validated):
- Defect identity lives in device coordinates, not image coordinates. Per scan: detect per view, project/associate detections across views and scans.
- Without 3D: key by (view, registered image position) and match to prior-scan defects by IoU/centroid distance after registration with Hungarian assignment (scipy.optimize.linear_sum_assignment); unmatched current = new defect; unmatched baseline = healed/occluded/missed. A defect seen in several adjacent views (15 deg apart) must be merged into one identity: cross-view association needs geometry (turntable axis + camera model) or a 3D model. This is the hard part; without it the same crack gets 2-3 IDs.
- With Stage 3 model: back-project masks onto mesh/texture atlas; identity = surface location in model frame; far more robust (M).
- Continuity metric definition is not yet defined (per defect-scan pair? per defect lifetime?). UNKNOWN: needs PM/user definition and a labelled validation set; none exists.
- Growth classification (Stable/Growing/Critical) thresholds are not given. UNKNOWN: ask user.

## 2. Stitching and multi-view fusion
- Per-view comparison is sufficient for detection and growth (H): baseline and current have identical view keys. Stitching is not required for Stage 2.
- Panorama stitching (OpenCV Stitcher, Hugin/enblend, AutoStitch-style) assumes camera rotation about its centre or a planar scene (H). A turntable gives a fixed camera and a rotating object, i.e. the opposite geometry: neighbouring views of a 3D part are not related by a homography, so Stitcher yields ghosting/seams on non-flat parts (M). Not recommended.
- Valid "stitching" analogues: (a) cylindrical/unwrapped strips for near-cylindrical objects (rare for electronics); (b) texture mapping onto a 3D model: project each view with known pose into a UV atlas, blend (OpenMVS TextureMesh, MVS-Texturing/mvs-texturing library, Open3D, nvdiffrast). Requires Stage 3.
- Recommended: no stitching in Stage 2. If a single-image overview is wanted for the timeline UI, use a contact-sheet of views (zero geometry) and defer textured model to Stage 3.

## 3. 3D reconstruction (Stage 3)

### 3.1 Method comparison
| Method | Notes for small shiny/textureless electronics | Thor offline | Licence (verify) | Conf. |
|---|---|---|---|---|
| COLMAP SfM+MVS | Gold standard; needs texture. Dense MVS needs CUDA build (aarch64 build UNKNOWN on Thor/CUDA 13). Dense MVS accuracy fails on PCB-like uniform surfaces and specular metal | Feasible if built from source; sparse part CPU-capable | BSD-3 | M |
| OpenMVS | Mesh + texture on top of COLMAP; CUDA optional | Source build | AGPL-3.0 (commercial concern, flag) | M |
| Meshroom/AliceVision | GUI, CUDA required for depth maps (NVIDIA only) | aarch64 support UNKNOWN | MPL-2.0 (AliceVision) | L |
| Instant-NGP | Fast NeRF training; limited geometry quality | CUDA/tiny-cuda-nn build; Thor/Blackwell sm support UNKNOWN | Non-commercial (NVIDIA research licence) - blocks commercial use | M |
| nerfstudio (nerfacto, splatfacto) | Convenient framework; poses via COLMAP or transforms.json; known-pose input supported | PyTorch + gsplat; aarch64 install UNKNOWN | Apache-2.0 | M |
| 3D Gaussian Splatting (original INRIA) | Great novel-view quality, poor metric surface; | CUDA rasteriser | Non-commercial research licence (INRIA) - blocks commercial; gsplat/Apache alternative exists | M |
| 2DGS / neural SDF (NeuS2, Neuralangelo) / Gaussian-mesh methods | Better surfaces than 3DGS; research code, licences vary | Heavy, UNKNOWN on Thor | varies | L |
| Structured-light/laser scanner (the turntable is Revopoint, which makes 3D scanners) | Out-of-band alternative for metric geometry: dedicated 3D scan beats photogrammetry on shiny/textureless parts | n/a (vendor software, likely Windows/not Thor) | vendor | L |

### 3.2 Turntable-specific points
- Fixed camera + rotating object == orbit of virtual cameras around the object (H). Known rotation per frame gives strong pose priors: poses can be set from the commanded angles plus calibrated axis (position and direction, tilt axis) relative to the camera; then COLMAP "triangulate with known poses"/point_triangulator or nerfstudio with supplied transforms avoids unstable SfM (H). Turntable repeatability (R2) bounds this; refine poses by bundle adjustment with priors.
- Critical trap: the static background and turntable platform do not rotate, yet the device does. SfM will latch on to static background features and fail or give bad poses. Fix: mask the background (SAM2 or plain colour backdrop, matte black/white), or rely on the known poses (H).
- Tilt sweep -30/0/+30 gives 3 rings x 24 views: a good coverage of top/bottom-ish surfaces is partial; underside and area contacting the platform remain unseen (M).

### 3.3 Image count
- 72 views (24 x 3 rings, 15 deg steps) is adequate for photogrammetry or splatting of a small object if overlap and texture are OK; 15 deg step typically gives sufficient overlap for textured objects (M). More rings help more than more steps per ring.
- 3 cameras: they increase viewpoint diversity per rotation step and shorten scan time, but add extrinsic calibration (cv2.stereoCalibrate / multi-cam) and sync; known fixed extrinsics are an advantage for pose priors. Whether 3 cameras beat the tilt axis is UNKNOWN (depends on object, FOV).

### 3.4 Resources on Thor (all UNKNOWN until measured)
- No benchmark evidence for Thor was found/performed. General orders of magnitude (L): COLMAP sparse for 72 images minutes on CPU; dense MVS tens of minutes on a desktop GPU; 3DGS/nerfacto training ~5-30 min on a high-end desktop GPU at ~1080p; memory several GB. Thor has large unified memory (specification to verify), so memory is unlikely the limit; software stack (CUDA 13/aarch64 builds) is the real risk.
- Time per object: UNKNOWN; plan to measure in the spike.

### 3.5 Small shiny / textureless electronics
- Specular metal, glossy plastic and uniform PCB soldermask: feature matching fails, depth maps hole-ridden, view-dependent colour breaks multi-view consistency (H).
- Mitigations: cross-polarised or diffuse (tent/dome) lighting; dulling spray (often unacceptable for a device under test; user decision); projected texture; add fiducial/texture markers on fixture, not device; depth sensor / structured light (Revopoint scanner-class) as alternative.
- Neural methods render shiny surfaces better than they reconstruct metric geometry (M).

### 3.6 Scale accuracy for mm measurement
- Monocular photogrammetry has arbitrary scale; scale from known marker/fixture size or from calibrated turntable axis radius (H). Expect absolute accuracy to depend on calibration, resolution, texture; achievable accuracy for this setup is UNKNOWN. Sub-mm defect area measured from a photogrammetric mesh is unlikely to be more accurate than direct high-res image measurement (L). Hence: use the model for identity/geometry/normal correction, keep mm2 from calibrated image pixels + normal correction.

## 4. Recommended staged approach

| Step | Content | Dependency |
|---|---|---|
| S2a | Repeatability + noise baseline: scan same static device N times; measure pose/pixel drift, false-positive diff rate | Stage 1 HW working |
| S2b | Add fiducials (ArUco) + camera calibration; per-view registration (ECC/ORB-RANSAC); diff candidates | S2a, user OK on fixture |
| S2c | SAM/SAM2 mask refinement; mm2 via scale + cos(tilt) correction; per-view defect table | S2b |
| S2d | Cross-scan matching (Hungarian) + cross-view merge via turntable geometry; classification rules | defined thresholds from user |
| S3 | Known-pose reconstruction (COLMAP triangulation or nerfstudio splatfacto/other), mask background, texture atlas; evaluate vs scanner | S2 data, lighting decision |
Anomaly detection (Anomalib) is an optional side-branch evaluated in S2c if diff false positives are high.

### Minimal spike plan (proposal)
| Spike | Work | Output | Est. effort (author estimate, not measured) |
|---|---|---|---|
| SP1 Install check on Thor | pip/conda-install check of torch+CUDA, OpenCV (CUDA?), SAM2, Anomalib, COLMAP build | matrix of what installs | 0.5-1 day |
| SP2 Diff baseline | 2 scans of one device with a synthetic and a real scratch; ECC/ORB register + diff | false-positive rate, px drift | 1-2 days |
| SP3 Known-pose recon | 72-image scan; poses from commanded angles; COLMAP or nerfstudio; background mask | mesh/splat, runtime, memory, visual quality | 2-3 days |
| SP4 Scale/mm2 test | ArUco + known-size reference feature; measure a ruled defect | mm2 error % | 1 day |
Total ~4.5-7 engineer-days. AI token cost: UNKNOWN (not estimated here; fiscal controller must estimate; Stage 2 budget re-vault applies).

## 5. Risks
| Id | Risk | Level |
|---|---|---|
| V1 | Thor/aarch64/CUDA wheels missing for torch, SAM2, tiny-cuda-nn, gsplat, COLMAP-CUDA | high, UNKNOWN |
| V2 | Re-seating variance and ambient light cause diff false positives | high |
| V3 | Same defect yields multiple IDs across views, breaking 98% continuity | high |
| V4 | Shiny/textureless devices defeat photogrammetry | high |
| V5 | Licence: AGPL (OpenMVS, Ultralytics), non-commercial (Instant-NGP, original 3DGS, MVTec data) | med |
| V6 | mm2 error on tilted surfaces; unknown camera intrinsics (CV60) | med |
| V7 | Ground truth / labelled set for 98% target does not exist | high |

## 6. Questions for the user
1. Is the device clamped in a repeatable fixture, and may we add fiducial markers to the fixture?
2. Smallest defect (mm) to detect; required mm2 accuracy; Stable/Growing/Critical thresholds?
3. Define ID continuity (per defect per scan? tolerated merges/splits?) and who labels the validation set.
4. Lighting: fixed diffuse lighting planned, when? Are dulling sprays or paint acceptable for 3D?
5. Is a Revopoint 3D scanner (or other metric scanner) available as ground truth or alternative to photogrammetry?
6. Commercial/internal use: are AGPL and non-commercial licences acceptable?
7. Is a textured 3D model a hard Stage 3 deliverable, or is defect-on-model identity the main value?
8. 3 cameras: purchase planned, and will they be synchronised/fixed rigidly?

## 7. Data-contract change proposals (PROPOSALS ONLY, not applied)
- Add `fiducial_id`/`calibration_id` references to scan; new table `calibration(calibration_id, camera_id, intrinsics_json, mm_per_px, created_at)`.
- Stage 2 tables: `defect(defect_id PK, device_id, first_scan_id, status)`, `defect_observation(defect_id, scan_id, tilt_idx, angle_idx, mask_path, area_px, area_mm2, bbox_json, confidence, method, registration_json)`, `defect_class(defect_id, scan_id, class IN Stable/Growing/Critical, rule_version)`. Masks stored as files, referenced by path (sidecar mirror rule kept).
- `scan.json`: add `baseline_scan_id`, `registration_error_px` per frame.
- `FrameMeta`: add `camera_id` per frame (needed when 3 cameras; frame PK becomes (scan_id, camera_id, tilt_idx, angle_idx)); flat `idx` formula would need camera dimension. Requires schema v3 and user approval.
- Stage 3: `model_artifact(scan_id/device_id, kind mesh|splat, path, scale_source, poses_json)`.

## 8. Sources (to verify; not fetched in this run)
- Kirillov et al., Segment Anything (2023); Ravi et al., SAM 2 (2024), github.com/facebookresearch/sam2 (Apache-2.0).
- Liu et al., Grounding DINO (2023), github.com/IDEA-Research/GroundingDINO.
- Roth et al., PatchCore, CVPR 2022; Anomalib, github.com/openvinotoolkit/anomalib.
- Schonberger and Frahm, COLMAP, colmap.github.io (BSD-3); OpenMVS github.com/cdcseacave/openMVS (AGPL-3.0); AliceVision/Meshroom.
- Mildenhall et al., NeRF (2020); Muller et al., Instant-NGP (2022); Kerbl et al., 3D Gaussian Splatting (2023); nerfstudio docs nerf.studio; gsplat (Apache-2.0).
- OpenCV docs: Stitcher, findTransformECC, aruco, calibrateCamera.
- Evangelidis and Psarakis, ECC alignment (2008).
- Bergmann et al., MVTec AD dataset licence CC BY-NC-SA 4.0.
