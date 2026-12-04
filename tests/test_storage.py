import json
import sqlite3

import numpy as np
import pytest

from ai_inspect.storage import SCHEMA_VERSION, FrameMeta, Storage


@pytest.fixture
def st(tmp_path):
    s = Storage(tmp_path)
    yield s
    s.close()


def _scan(st, n=3):
    sid = st.create_scan("dev1", "sess1", "pre_drop", 2, "mock")
    for i in range(n):
        img = np.full((8, 8, 3), i, np.uint8)
        st.save_frame(sid, i, img, FrameMeta(i, i * 15.0, None if i == 1 else i * 15.1, 100.0 + i))
    return sid


def test_schema_and_layout(st, tmp_path):
    sid = _scan(st)
    assert sid.startswith("scan_")
    d = tmp_path / "dev1" / "sess1" / sid
    assert (d / "frame_00.png").is_file() and (d / "frame_02.png").is_file()
    db = sqlite3.connect(tmp_path / "ai_inspect.db")
    assert db.execute("SELECT version FROM schema_version").fetchone()[0] == SCHEMA_VERSION
    assert db.execute("SELECT COUNT(*) FROM frame").fetchone()[0] == 3
    assert db.execute("SELECT status FROM scan").fetchone()[0] == "in_progress"
    db.close()


def test_finalize_sidecar_mirrors_rows(st, tmp_path):
    sid = _scan(st)
    st.finalize_scan(sid)
    side = json.loads((tmp_path / "dev1" / "sess1" / sid / "scan.json").read_text())
    assert side["schema_version"] == SCHEMA_VERSION
    assert side["scan"]["status"] == "complete"
    assert side["scan"]["device_id"] == "dev1" and side["scan"]["cycle"] == 2
    assert [f["angle_idx"] for f in side["frames"]] == [0, 1, 2]
    assert side["frames"][1]["reported_deg"] is None
    assert side["scan"]["turntable_pose"][2]["commanded_deg"] == 30.0
    assert all((tmp_path / f["path"]).is_file() for f in side["frames"])


def test_reuse_device_session_and_reopen(tmp_path):
    s = Storage(tmp_path)
    a = s.create_scan("d", "s", "x", 0, "c")
    b = s.create_scan("d", "s", "x", 1, "c")
    s.close()
    assert a != b
    s2 = Storage(tmp_path)  # reopen: idempotent schema, single version row
    assert s2._db.execute("SELECT COUNT(*) FROM schema_version").fetchone()[0] == 1
    assert s2._db.execute("SELECT COUNT(*) FROM device").fetchone()[0] == 1
    s2.close()


def test_unknown_scan(st):
    with pytest.raises(KeyError):
        st.save_frame("nope", 0, np.zeros((2, 2, 3), np.uint8), FrameMeta(0, 0, None, 0))


def test_finalize_expected_frames_mismatch(st, tmp_path):
    sid = _scan(st, n=3)
    with pytest.raises(ValueError):
        st.finalize_scan(sid, expected_frames=24)
    side = json.loads((tmp_path / "dev1" / "sess1" / sid / "scan.json").read_text())
    assert side["scan"]["status"] == "failed"
    assert "3 frames saved, expected 24" in side["scan"]["failure_reason"]
    st.finalize_scan(sid, expected_frames=3)  # matching count completes
    assert st._db.execute("SELECT status FROM scan").fetchone()[0] == "complete"


def test_finalize_unknown_scan_keyerror(st):
    with pytest.raises(KeyError):
        st.finalize_scan("nope")


def test_duplicate_frame_rejected_and_file_kept(st, tmp_path):
    sid = _scan(st, n=1)
    p = tmp_path / "dev1" / "sess1" / sid / "frame_00.png"
    before = p.read_bytes()
    with pytest.raises(sqlite3.IntegrityError):
        st.save_frame(sid, 0, np.full((8, 8, 3), 99, np.uint8), FrameMeta(0, 0.0, None, 1.0))
    assert p.read_bytes() == before


def test_sidecar_atomic_no_tmp_left(st, tmp_path):
    sid = _scan(st)
    st.finalize_scan(sid)
    assert not list((tmp_path / "dev1" / "sess1" / sid).glob("*.tmp"))


@pytest.mark.parametrize("bad", ["", ".", "..", "a/b", "a\b", "../x", "C:", "con", "x.", " a", "a:b"])
def test_unsafe_ids_rejected(st, bad):
    with pytest.raises(ValueError):
        st.create_scan(bad, "s", "x", 0, "c")
    with pytest.raises(ValueError):
        st.create_scan("d", bad, "x", 0, "c")


def test_schema_version_mismatch_on_open(tmp_path):
    Storage(tmp_path).close()
    db = sqlite3.connect(tmp_path / "ai_inspect.db")
    db.execute("UPDATE schema_version SET version=99")
    db.commit()
    db.close()
    with pytest.raises(RuntimeError):
        Storage(tmp_path)


def test_fail_scan_keeps_partial_frames(st, tmp_path):
    sid = _scan(st, n=2)
    st.fail_scan(sid, "camera gone")
    side = json.loads((tmp_path / "dev1" / "sess1" / sid / "scan.json").read_text())
    assert side["scan"]["status"] == "failed"
    assert side["scan"]["failure_reason"] == "camera gone"
    assert [f["angle_idx"] for f in side["frames"]] == [0, 1]
    assert st._db.execute("SELECT status FROM scan").fetchone()[0] == "failed"


def test_fail_scan_unknown_keyerror(st):
    with pytest.raises(KeyError):
        st.fail_scan("nope", "x")
