import dataclasses
import logging

import numpy as np
import pytest

from ai_inspect.camera import Camera, CameraError, Frame, MockCamera
from ai_inspect.orchestrator import ScanConfig, ScanOrchestrator
from ai_inspect.storage import FrameMeta, Storage
from ai_inspect.turntable import MockTurntable, TurntableError


@dataclasses.dataclass(frozen=True)
class MetaV2:
    angle_idx: int
    commanded_deg: float
    reported_deg: float | None
    timestamp: float
    tilt_idx: int = 0
    commanded_tilt_deg: float = 0.0
    reported_tilt_deg: float | None = None


HAS_V2 = "tilt_idx" in {f.name for f in dataclasses.fields(FrameMeta)}


@pytest.fixture(autouse=True)
def v2_meta(monkeypatch):
    """Until storage v2 (FrameMeta tilt fields) is merged, give the orchestrator a v2-shaped FrameMeta."""
    if not HAS_V2:
        monkeypatch.setattr("ai_inspect.orchestrator.scan.FrameMeta", MetaV2)


class FakeStorage:
    def __init__(self):
        self.frames, self.finalized, self.created, self.failed = [], [], [], []
        self.expected = []

    def create_scan(self, device_id, session_id, stage, cycle, camera_id):
        self.created.append((device_id, session_id, stage, cycle, camera_id))
        return "scan_1"

    def save_frame(self, scan_id, idx, img, meta):
        self.frames.append((scan_id, idx, img, meta))
        return f"frame_{idx:02d}.png"

    def finalize_scan(self, scan_id, expected_frames=None):
        self.finalized.append(scan_id)
        self.expected.append(expected_frames)

    def fail_scan(self, scan_id, reason):
        self.failed.append((scan_id, reason))


def raiser(exc):
    def f(*a, **k):
        raise exc
    return f


def make(tt=None, cam=None, **cfg):
    st = FakeStorage()
    cfg.setdefault("settle_s", 0)
    return ScanOrchestrator(tt or MockTurntable(), cam or MockCamera(), st, ScanConfig(**cfg)), st


def test_24_frames_at_15_deg():
    orch, st = make()
    progress = []
    assert orch.run("d", "s", "pre", 0, on_progress=lambda i, n: progress.append((i, n))) == "scan_1"
    assert [f[1] for f in st.frames] == list(range(24))
    assert [f[3].commanded_deg for f in st.frames] == [i * 15 for i in range(24)]
    assert progress[-1] == (24, 24) and st.finalized == ["scan_1"]


def test_order_rotate_settle_flush_grab(monkeypatch):
    events = []
    tt, cam = MockTurntable(), MockCamera()
    orig_rot, orig_flush, orig_grab = tt.rotate_to, cam.flush, cam.grab
    tt.rotate_to = lambda d: (events.append("rot"), orig_rot(d))[1]
    cam.flush = lambda: (events.append("flush"), orig_flush())[1]
    cam.grab = lambda: (events.append("grab"), orig_grab())[1]
    monkeypatch.setattr("ai_inspect.orchestrator.scan.time.sleep", lambda s: events.append(f"sleep{s}"))
    orch, _ = make(tt, cam, frames=2, settle_s=0.7)
    orch.run("d", "s", "pre", 0)
    assert events == ["sleep0.7"] + ["rot", "sleep0.7", "flush", "grab"] * 2  # first sleep = tilt settle


def test_repeatable_poses_and_logging(caplog):
    caplog.set_level(logging.INFO)
    runs = []
    for _ in range(2):
        orch, st = make(MockTurntable(jitter_deg=0.2, seed=1))
        orch.run("d", "s", "pre", 0)
        runs.append([(f[1], f[3].commanded_deg) for f in st.frames])
    assert runs[0] == runs[1]
    assert any("commanded=15.00 reported=" in r.message for r in caplog.records)
    assert all(abs(f[3].reported_deg - f[3].commanded_deg) <= 0.2 for f in st.frames)


def test_error_mid_scan_homes_and_closes():
    tt, cam = MockTurntable(), MockCamera()
    n = {"c": 0}
    orig = cam.grab

    def flaky():
        n["c"] += 1
        if n["c"] == 4:
            raise CameraError("boom")
        return orig()

    cam.grab = flaky
    orch, st = make(tt, cam)
    with pytest.raises(CameraError):
        orch.run("d", "s", "pre", 0)
    assert tt.calls[-1] == ("home", None) and not tt.connected and not cam.is_open
    assert st.finalized == [] and len(st.frames) == 3


def test_cleanup_failure_does_not_mask_error():
    tt, cam = MockTurntable(), MockCamera()
    tt.home = raiser(RuntimeError("home failed"))
    cam.grab = raiser(CameraError("orig"))
    orch, _ = make(tt, cam)
    with pytest.raises(CameraError, match="orig"):
        orch.run("d", "s", "pre", 0)
    assert not tt.connected and not cam.is_open


def test_camera_swap_needs_no_orchestrator_change():
    """A3: any Camera subclass works; orchestrator only uses the interface."""
    class Other(MockCamera):
        pass

    orch, st = make(cam=Other("cv60-like"), frames=4)
    orch.run("d", "s", "pre", 0)
    assert st.created[0][4] == "cv60-like" and len(st.frames) == 4


# ---- error paths (F-A1) -------------------------------------------------------
class Recorder:
    """Wraps a device's home/close/open/connect to log call order into a shared list."""

    def __init__(self, events):
        self.events = events

    def wrap(self, obj, prefix, names):
        for n in names:
            orig = getattr(obj, n)
            setattr(obj, n, lambda *a, _o=orig, _n=n, **k: (self.events.append(f"{prefix}.{_n}"), _o(*a, **k))[1])


def test_connect_failure_closes_everything_and_creates_no_scan():
    events = []
    tt, cam = MockTurntable(), MockCamera()
    Recorder(events).wrap(tt, "tt", ["tilt_home", "home", "close"])
    Recorder(events).wrap(cam, "cam", ["open", "close"])
    tt.connect = raiser(TurntableError("no ble"))
    orch, st = make(tt, cam)
    with pytest.raises(TurntableError, match="no ble"):
        orch.run("d", "s", "pre", 0)
    assert "cam.open" not in events and "tt.home" not in events  # never connected: no home
    assert events.count("tt.close") == 1 and events.count("cam.close") == 1
    assert st.failed == []
    assert st.created == [] and st.frames == [] and st.finalized == []


def test_camera_open_failure_homes_and_closes_turntable():
    events = []
    tt, cam = MockTurntable(), MockCamera()
    Recorder(events).wrap(tt, "tt", ["tilt_home", "home", "close"])
    Recorder(events).wrap(cam, "cam", ["close"])
    cam.open = raiser(CameraError("no webcam"))
    orch, st = make(tt, cam)
    with pytest.raises(CameraError, match="no webcam"):
        orch.run("d", "s", "pre", 0)
    assert events == ["tt.tilt_home", "tt.home", "tt.close", "cam.close"]
    assert st.created == [] and not tt.connected


def test_rotate_failure_mid_scan_propagates_and_cleans_up():
    events = []
    tt, cam = MockTurntable(), MockCamera()
    Recorder(events).wrap(tt, "tt", ["tilt_home", "home", "close"])
    Recorder(events).wrap(cam, "cam", ["close"])
    orig, n = tt.rotate_to, {"c": 0}

    def flaky(deg):
        n["c"] += 1
        if n["c"] == 6:
            raise TurntableError("connection lost")
        return orig(deg)

    tt.rotate_to = flaky
    orch, st = make(tt, cam)
    with pytest.raises(TurntableError, match="connection lost"):
        orch.run("d", "s", "pre", 0)
    assert len(st.frames) == 5 and st.finalized == []
    assert events == ["tt.tilt_home", "tt.home", "tt.close", "cam.close"]


def test_cleanup_order_on_success_is_tilt_home_home_then_closes():
    events = []
    tt, cam = MockTurntable(), MockCamera()
    Recorder(events).wrap(tt, "tt", ["tilt_home", "home", "close"])
    Recorder(events).wrap(cam, "cam", ["close"])
    orch, st = make(tt, cam, frames=3)
    orch.run("d", "s", "pre", 0)
    assert events == ["tt.tilt_home", "tt.home", "tt.close", "cam.close"]
    assert st.finalized == ["scan_1"]


def test_home_failure_still_closes_both_in_order():
    events = []
    tt, cam = MockTurntable(), MockCamera()
    Recorder(events).wrap(tt, "tt", ["tilt_home", "close"])
    Recorder(events).wrap(cam, "cam", ["close"])
    tt.home = raiser(TurntableError("home timeout"))
    orch, _ = make(tt, cam, frames=2)
    orch.run("d", "s", "pre", 0)  # scan succeeded; cleanup errors are only logged
    assert events == ["tt.tilt_home", "tt.close", "cam.close"]


# ---- contract v0.2 (F-A1b) --------------------------------------------------------
class MinimalCamera(Camera):
    """Smallest possible non-Mock adapter (stand-in for the CV60): only the interface."""

    def __init__(self):
        self.log = []

    @property
    def camera_id(self):
        return "cv60-stub"

    def open(self):
        self.log.append("open")

    def close(self):
        self.log.append("close")

    def flush(self):
        self.log.append("flush")

    def grab(self):
        return Frame(np.zeros((4, 4, 3), np.uint8), 1.0, self.camera_id)


def test_camera_id_is_abstract_property():
    class NoId(Camera):
        open = close = flush = grab = lambda self: None

    with pytest.raises(TypeError):
        NoId()
    assert MockCamera("x").camera_id == "x"


def test_non_mock_camera_adapter_runs_unchanged_orchestrator():
    cam = MinimalCamera()
    orch, st = make(cam=cam, frames=24)
    orch.run("d", "s", "pre", 0)
    assert st.created[0][4] == "cv60-stub" and len(st.frames) == 24
    assert cam.log[0] == "open" and cam.log[-1] == "close" and cam.log.count("flush") == 24


def test_success_finalizes_with_expected_frames_and_never_fails():
    orch, st = make(frames=6)
    orch.run("d", "s", "pre", 0)
    assert st.expected == [6] and st.failed == []


def test_error_mid_scan_calls_fail_scan_with_reason():
    tt = MockTurntable()
    orig, n = tt.rotate_to, {"c": 0}

    def flaky(deg):
        n["c"] += 1
        if n["c"] == 4:
            raise TurntableError("link dropped")
        return orig(deg)

    tt.rotate_to = flaky
    orch, st = make(tt)
    with pytest.raises(TurntableError):
        orch.run("d", "s", "pre", 0)
    assert len(st.failed) == 1 and st.failed[0][0] == "scan_1"
    assert "TurntableError" in st.failed[0][1] and "link dropped" in st.failed[0][1]
    assert st.finalized == [] and not tt.connected


def test_fail_scan_error_does_not_mask_original_and_still_cleans_up():
    tt, cam = MockTurntable(), MockCamera()
    cam.grab = raiser(CameraError("orig"))
    orch, st = make(tt, cam)
    st.fail_scan = raiser(RuntimeError("db gone"))
    with pytest.raises(CameraError, match="orig"):
        orch.run("d", "s", "pre", 0)
    assert not tt.connected and not cam.is_open


def test_keyboard_interrupt_fails_scan_and_cleans_up():
    tt, cam = MockTurntable(), MockCamera()
    cam.grab = raiser(KeyboardInterrupt())
    orch, st = make(tt, cam)
    with pytest.raises(KeyboardInterrupt):
        orch.run("d", "s", "pre", 0)
    assert len(st.failed) == 1 and not tt.connected and tt.calls[-1] == ("home", None)


def test_finalize_count_mismatch_ends_failed_and_cleans_up():
    orch, st = make(frames=3)

    def bad_finalize(scan_id, expected_frames=None):
        raise ValueError("2 frames saved, expected 3")

    st.finalize_scan = bad_finalize
    with pytest.raises(ValueError):
        orch.run("d", "s", "pre", 0)
    assert len(st.failed) == 1 and not orch.turntable.connected


def test_camera_open_failure_creates_no_scan_so_no_fail_scan():
    cam = MockCamera()
    cam.open = raiser(CameraError("no webcam"))
    orch, st = make(cam=cam)
    with pytest.raises(CameraError):
        orch.run("d", "s", "pre", 0)
    assert st.created == [] and st.failed == []


@pytest.mark.skipif(not HAS_V2, reason="needs storage v2 (FrameMeta tilt fields), T-A2")
def test_real_storage_complete_and_failed_sidecars(tmp_path):
    import json
    real = Storage(tmp_path)
    try:
        ok = ScanOrchestrator(MockTurntable(), MockCamera("cam-a"), real, ScanConfig(frames=4, settle_s=0))
        sid = ok.run("dev", "sess", "pre", 0)
        side = json.loads((tmp_path / "dev" / "sess" / sid / "scan.json").read_text())
        assert side["scan"]["status"] == "complete" and len(side["frames"]) == 4
        assert side["scan"]["camera_id"] == "cam-a"

        cam = MockCamera("cam-a")
        orig, n = cam.grab, {"c": 0}

        def flaky():
            n["c"] += 1
            if n["c"] == 3:
                raise CameraError("lens cap")
            return orig()

        cam.grab = flaky
        bad = ScanOrchestrator(MockTurntable(), cam, real, ScanConfig(frames=4, settle_s=0))
        with pytest.raises(CameraError):
            bad.run("dev", "sess", "post", 1)
        dirs = [d for d in (tmp_path / "dev" / "sess").iterdir() if d.name != sid]
        side = json.loads((dirs[0] / "scan.json").read_text())
        assert side["scan"]["status"] == "failed" and "lens cap" in side["scan"]["failure_reason"]
        assert len(side["frames"]) == 2
    finally:
        real.close()


# ---- tilt sweep (contract v0.3, T-A1) ---------------------------------------------
SWEEP = (-30.0, 0.0, 30.0)


def test_sweep_72_frames_flat_idx_and_meta():
    orch, st = make(frames=24, tilts=SWEEP)
    progress = []
    orch.run("d", "s", "pre", 0, on_progress=lambda i, n: progress.append((i, n)))
    assert [f[1] for f in st.frames] == list(range(72))  # flat, unique
    metas = [f[3] for f in st.frames]
    assert [m.tilt_idx for m in metas] == [i // 24 for i in range(72)]
    assert [m.angle_idx for m in metas] == [i % 24 for i in range(72)]
    assert [m.commanded_deg for m in metas] == [(i % 24) * 15 for i in range(72)]
    assert [m.commanded_tilt_deg for m in metas] == [SWEEP[i // 24] for i in range(72)]
    assert progress[0] == (1, 72) and progress[-1] == (72, 72) and len(progress) == 72
    assert st.expected == [72] and st.finalized == ["scan_1"] and st.failed == []


def test_sweep_call_order_tilt_settle_rings_then_home(monkeypatch):
    events = []
    tt, cam = MockTurntable(), MockCamera()

    def spy(obj, name, with_arg):
        orig = getattr(obj, name)

        def f(*a, **k):
            events.append(f"{name}{a[0]}" if with_arg else name)
            return orig(*a, **k)
        setattr(obj, name, f)

    for n in ("tilt_to", "rotate_to"):
        spy(tt, n, True)
    for n in ("tilt_home", "home"):
        spy(tt, n, False)
    for n in ("flush", "grab"):
        spy(cam, n, False)
    monkeypatch.setattr("ai_inspect.orchestrator.scan.time.sleep", lambda s: events.append("sleep"))
    orch, _ = make(tt, cam, frames=2, tilts=(-30.0, 30.0), settle_s=0.1)
    orch.run("d", "s", "pre", 0)

    def ring(t):
        return [f"tilt_to{t}", "sleep", "rotate_to0.0", "sleep", "flush", "grab",
                "rotate_to180.0", "sleep", "flush", "grab"]
    assert events == ring(-30.0) + ring(30.0) + ["tilt_home", "home"]


def test_sweep_error_mid_ring_fails_scan_and_cleans_up():
    tt, cam = MockTurntable(), MockCamera()
    orig, n = tt.rotate_to, {"c": 0}

    def flaky(deg):
        n["c"] += 1
        if n["c"] == 30:  # tilt ring 1, angle 5
            raise TurntableError("stall")
        return orig(deg)

    tt.rotate_to = flaky
    orch, st = make(tt, cam, tilts=SWEEP)
    with pytest.raises(TurntableError):
        orch.run("d", "s", "pre", 0)
    assert len(st.frames) == 29 and st.finalized == [] and "stall" in st.failed[0][1]
    assert tt.calls[-2:] == [("tilt_home", None), ("home", None)]
    assert not tt.connected and not cam.is_open


def test_tilt_to_failure_on_last_ring_cleans_up_and_fails_scan():
    tt, cam = MockTurntable(), MockCamera()
    orig = tt.tilt_to

    def tilt(d):
        if d == 30.0:
            raise TurntableError("tilt jam")
        return orig(d)

    tt.tilt_to = tilt
    orch, st = make(tt, cam, tilts=SWEEP)
    with pytest.raises(TurntableError, match="tilt jam"):
        orch.run("d", "s", "pre", 0)
    assert len(st.frames) == 48 and len(st.failed) == 1
    assert tt.calls[-2:] == [("tilt_home", None), ("home", None)]
    assert not tt.connected and not cam.is_open


def test_first_tilt_failure_leaves_no_frames():
    tt = MockTurntable()
    tt.tilt_to = raiser(TurntableError("jam"))
    orch, st = make(tt, tilts=SWEEP)
    with pytest.raises(TurntableError):
        orch.run("d", "s", "pre", 0)
    assert st.frames == [] and len(st.failed) == 1 and not tt.connected


def test_tilt_home_failure_still_homes_and_closes():
    tt, cam = MockTurntable(), MockCamera()
    tt.tilt_home = raiser(TurntableError("no tilt feedback"))
    orch, st = make(tt, cam, frames=2, tilts=(30.0,))
    orch.run("d", "s", "pre", 0)  # scan itself succeeded
    assert tt.calls[-1] == ("home", None) and not tt.connected and not cam.is_open
    assert st.finalized == ["scan_1"]


def test_default_is_single_ring_at_zero_tilt():
    orch, st = make()
    orch.run("d", "s", "pre", 0)
    assert len(st.frames) == 24 and st.expected == [24]
    assert {f[3].commanded_tilt_deg for f in st.frames} == {0.0}


def test_mock_tilt_range_and_jitter():
    tt = MockTurntable(jitter_deg=0.1, seed=3)
    tt.connect()
    r = tt.tilt_to(-30.0)
    assert r.commanded_deg == -30.0 and abs(r.reported_deg + 30.0) <= 0.1 and tt.tilt_deg == -30.0
    for bad in (-30.1, 31):
        with pytest.raises(ValueError):
            tt.tilt_to(bad)
    tt.tilt_home()
    assert tt.tilt_deg == 0.0


def test_turntable_tilt_methods_are_abstract():
    from ai_inspect.turntable import Turntable

    class NoTilt(Turntable):
        def connect(self): ...
        def close(self): ...
        def home(self): ...
        def rotate_to(self, deg): ...

    with pytest.raises(TypeError):
        NoTilt()


def test_config_tilts_env():
    from ai_inspect.config import load_config

    assert load_config({}).tilts == (0.0,)
    assert load_config({"AI_INSPECT_TILTS": "-30,0,30"}).tilts == (-30.0, 0.0, 30.0)
    for bad in ("45", "abc", "-31,0"):
        with pytest.raises(ValueError):
            load_config({"AI_INSPECT_TILTS": bad})


def test_build_orchestrator_passes_tilts(tmp_path):
    from ai_inspect.config import AppConfig, build_orchestrator

    orch = build_orchestrator(AppConfig(tilts=SWEEP, root=tmp_path))
    assert orch.cfg.tilts == SWEEP and orch.cfg.total_frames == 72
    orch.storage.close()
