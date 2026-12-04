"""Storage contract (docs/contracts.md) and SQLite/filesystem implementation, schema v1."""
from __future__ import annotations

import json
import os
import re
import secrets
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import cv2
import numpy as np

SCHEMA_VERSION = 1
DB_NAME = "ai_inspect.db"

_DDL = """
CREATE TABLE IF NOT EXISTS schema_version(version INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS device(
    device_id TEXT PRIMARY KEY, name TEXT, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS test_session(
    session_id TEXT PRIMARY KEY,
    device_id TEXT NOT NULL REFERENCES device(device_id),
    label TEXT, started_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS scan(
    scan_id TEXT PRIMARY KEY,
    session_id TEXT NOT NULL REFERENCES test_session(session_id),
    stage TEXT, cycle INTEGER, timestamp TEXT NOT NULL, camera_id TEXT,
    turntable_pose_json TEXT, status TEXT NOT NULL, schema_version INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS frame(
    scan_id TEXT NOT NULL REFERENCES scan(scan_id),
    angle_idx INTEGER NOT NULL, path TEXT NOT NULL,
    commanded_deg REAL, reported_deg REAL, timestamp REAL,
    PRIMARY KEY(scan_id, angle_idx));
"""


_SAFE_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}")
_WIN_RESERVED = re.compile(r"(con|prn|aux|nul|com[1-9]|lpt[1-9])(\..*)?", re.I)


def _check_id(kind: str, value: str) -> str:
    """IDs become directory names: reject separators, '..', reserved Windows names, etc."""
    if (not isinstance(value, str) or not _SAFE_ID.fullmatch(value)
            or value.endswith(".") or _WIN_RESERVED.fullmatch(value)):
        raise ValueError(f"invalid {kind} {value!r}: use 1-128 chars of [A-Za-z0-9._-], "
                         "starting alphanumeric")
    return value


@dataclass
class FrameMeta:
    angle_idx: int
    commanded_deg: float
    reported_deg: float | None
    timestamp: float


def _now() -> datetime:
    return datetime.now(timezone.utc)


class Storage:
    def __init__(self, root: Path | str):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(self.root / DB_NAME, check_same_thread=False)  # GUI scans run in a worker thread; one scan at a time
        self._db.row_factory = sqlite3.Row
        self._db.executescript(_DDL)
        versions = [r[0] for r in self._db.execute("SELECT version FROM schema_version")]
        if not versions:
            self._db.execute("INSERT INTO schema_version VALUES(?)", (SCHEMA_VERSION,))
        elif versions != [SCHEMA_VERSION]:
            self._db.close()
            raise RuntimeError(f"unsupported schema_version {versions} in {DB_NAME} "
                               f"(this code supports {SCHEMA_VERSION}); migrate first")
        self._db.commit()

    def close(self) -> None:
        self._db.close()

    def create_scan(self, device_id: str, session_id: str, stage: str,
                    cycle: int, camera_id: str) -> str:
        _check_id("device_id", device_id)
        _check_id("session_id", session_id)
        now = _now()
        scan_id = f"scan_{now:%Y%m%dT%H%M%S}_{secrets.token_hex(2)}"
        with self._db:
            self._db.execute(
                "INSERT OR IGNORE INTO device(device_id, name, created_at) VALUES(?,?,?)",
                (device_id, device_id, now.isoformat()))
            self._db.execute(
                "INSERT OR IGNORE INTO test_session(session_id, device_id, label, started_at)"
                " VALUES(?,?,?,?)", (session_id, device_id, session_id, now.isoformat()))
            self._db.execute(
                "INSERT INTO scan(scan_id, session_id, stage, cycle, timestamp, camera_id,"
                " status, schema_version) VALUES(?,?,?,?,?,?,?,?)",
                (scan_id, session_id, stage, cycle, now.isoformat(), camera_id,
                 "in_progress", SCHEMA_VERSION))
        self._scan_dir(scan_id).mkdir(parents=True, exist_ok=True)
        return scan_id

    def save_frame(self, scan_id: str, idx: int, img: np.ndarray, meta: FrameMeta) -> Path:
        """Duplicate (scan_id, idx) raises sqlite3.IntegrityError; the file is untouched then."""
        path = self._scan_dir(scan_id) / f"frame_{idx:02d}.png"
        ok, buf = cv2.imencode(".png", img)  # imencode+write: safe for non-ASCII Windows paths
        if not ok:
            raise ValueError(f"PNG encode failed for frame {idx}")
        rel = path.relative_to(self.root).as_posix()
        with self._db:  # row first: a duplicate aborts before the file is overwritten
            self._db.execute(
                "INSERT INTO frame(scan_id, angle_idx, path, commanded_deg,"
                " reported_deg, timestamp) VALUES(?,?,?,?,?,?)",
                (scan_id, meta.angle_idx, rel, meta.commanded_deg, meta.reported_deg,
                 meta.timestamp))
            path.write_bytes(buf.tobytes())  # failure here rolls the row back
        return path

    def finalize_scan(self, scan_id: str, expected_frames: int | None = None) -> None:
        """Write scan.json and mark complete. If expected_frames is given and the frame count
        differs, the scan is failed (reason recorded in the sidecar) and ValueError is raised."""
        n = self._frame_count(scan_id)  # KeyError for unknown scan_id
        if expected_frames is not None and n != expected_frames:
            reason = f"{n} frames saved, expected {expected_frames}"
            self.fail_scan(scan_id, reason)
            raise ValueError(f"scan {scan_id}: {reason}")
        self._close_scan(scan_id, "complete", None)

    def fail_scan(self, scan_id: str, reason: str) -> None:
        """Mark status='failed' and write scan.json with the frames saved so far plus reason."""
        self._frame_count(scan_id)  # KeyError for unknown scan_id
        self._close_scan(scan_id, "failed", reason)

    def _frame_count(self, scan_id: str) -> int:
        self._scan_dir(scan_id)
        return self._db.execute("SELECT COUNT(*) FROM frame WHERE scan_id=?",
                                (scan_id,)).fetchone()[0]

    def _close_scan(self, scan_id: str, status: str, reason: str | None) -> None:
        scan_dir = self._scan_dir(scan_id)
        frames = [dict(r) for r in self._db.execute(
            "SELECT angle_idx, path, commanded_deg, reported_deg, timestamp FROM frame"
            " WHERE scan_id=? ORDER BY angle_idx", (scan_id,))]
        pose = [{k: f[k] for k in ("angle_idx", "commanded_deg", "reported_deg")} for f in frames]
        with self._db:
            self._db.execute(
                "UPDATE scan SET status=?, turntable_pose_json=? WHERE scan_id=?",
                (status, json.dumps(pose), scan_id))
        row = self._db.execute(
            "SELECT s.*, t.device_id FROM scan s JOIN test_session t USING(session_id)"
            " WHERE s.scan_id=?", (scan_id,)).fetchone()
        scan = dict(row)
        scan["turntable_pose"] = json.loads(scan.pop("turntable_pose_json"))
        if reason is not None:  # no DB column in schema v1; reason lives in the sidecar
            scan["failure_reason"] = reason
        sidecar = {"schema_version": SCHEMA_VERSION, "scan": scan, "frames": frames}
        tmp = scan_dir / "scan.json.tmp"
        tmp.write_text(json.dumps(sidecar, indent=2), encoding="utf-8")
        os.replace(tmp, scan_dir / "scan.json")  # atomic: never a half-written sidecar

    def _scan_dir(self, scan_id: str) -> Path:
        row = self._db.execute(
            "SELECT t.device_id, s.session_id FROM scan s JOIN test_session t USING(session_id)"
            " WHERE s.scan_id=?", (scan_id,)).fetchone()
        if row is None:
            raise KeyError(f"unknown scan_id {scan_id}")
        return self.root / row["device_id"] / row["session_id"] / scan_id
