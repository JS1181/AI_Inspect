import logging

import pytest

from ai_inspect.camera import CameraError, MockCamera
from ai_inspect.orchestrator import ScanConfig, ScanOrchestrator
from ai_inspect.turntable import MockTurntable


class FakeStorage:
    def __init__(self):
        self.frames, self.finalized, self.created = [], [], []

    def create_scan(self, device_id, session_id, stage, cycle, camera_id):
        self.created.append((device_id, session_id, stage, cycle, camera_id))
        return "scan_1"

    def save_frame(self, scan_id, idx, img, meta):
        self.frames.append((scan_id, idx, img, meta))
        return f"frame_{idx:02d}.png"

    def finalize_scan(self, scan_id):
        self.finalized.append(scan_id)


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
    assert events == ["rot", "sleep0.7", "flush", "grab"] * 2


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
