import time

from ai_inspect.camera import MockCamera
from ai_inspect.gui import ScanController
from ai_inspect.orchestrator import ScanConfig, ScanOrchestrator
from ai_inspect.storage import Storage
from ai_inspect.turntable import MockTurntable


def _drain(ctl, timeout=10):
    evs, end = [], time.time() + timeout
    while time.time() < end:
        while not ctl.events.empty():
            evs.append(ctl.events.get())
            if evs[-1][0] in ("done", "error"):
                return evs
        time.sleep(0.01)
    raise AssertionError("timeout")


def test_controller_real_storage(tmp_path):
    st = Storage(tmp_path)
    orch = ScanOrchestrator(MockTurntable(), MockCamera(), st, ScanConfig(frames=4, settle_s=0))
    ctl = ScanController(orch, "dev", "sess")
    assert ctl.start()
    evs = _drain(ctl)
    assert [e[1:] for e in evs if e[0] == "progress"] == [(i, 4) for i in range(1, 5)]
    assert evs[-1][0] == "done"
    assert (tmp_path / "dev" / "sess" / evs[-1][1] / "scan.json").is_file()
    st.close()


def test_controller_reports_error():
    class Boom:
        def run(self, *a, **k):
            raise RuntimeError("camera gone")

    ctl = ScanController(Boom(), "d", "s")
    ctl.start()
    assert _drain(ctl)[-1] == ("error", "camera gone")


def test_main_builds_orchestrator_from_config(tmp_path, monkeypatch):
    import sys

    import ai_inspect.__main__ as m

    seen = {}
    monkeypatch.setattr(m, "run_gui", lambda orch, dev, sess: seen.update(orch=orch, dev=dev))
    monkeypatch.setattr(sys, "argv", ["ai_inspect", "--root", str(tmp_path)])
    monkeypatch.delenv("AI_INSPECT_TURNTABLE", raising=False)
    monkeypatch.delenv("AI_INSPECT_CAMERA", raising=False)
    m.main()
    assert type(seen["orch"].turntable).__name__ == "MockTurntable"
    assert seen["dev"] == "device_001"
    seen["orch"].storage.close()
