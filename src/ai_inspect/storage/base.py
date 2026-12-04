"""Storage contract (docs/contracts.md) and SQLite/filesystem implementation, schema v1."""
from __future__ import annotations

import json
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
        if self._db.execute("SELECT 1 FROM schema_version").fetchone() is None:
            self._db.execute("INSERT INTO schema_version VALUES(?)", (SCHEMA_VERSION,))
        self._db.commit()

    def close(self) -> None:
        self._db.close()

    def create_scan(self, device_id: str, session_id: str, stage: str,
                    cycle: int, camera_id: str) -> str:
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
        path = self._scan_dir(scan_id) / f"frame_{idx:02d}.png"
        ok, buf = cv2.imencode(".png", img)  # imencode+write: safe for non-ASCII Windows paths
        if not ok:
            raise ValueError(f"PNG encode failed for frame {idx}")
        path.write_bytes(buf.tobytes())
        rel = path.relative_to(self.root).as_posix()
        with self._db:
            self._db.execute(
                "INSERT OR REPLACE INTO frame(scan_id, angle_idx, path, commanded_deg,"
                " reported_deg, timestamp) VALUES(?,?,?,?,?,?)",
                (scan_id, meta.angle_idx, rel, meta.commanded_deg, meta.reported_deg,
                 meta.timestamp))
        return path

    def finalize_scan(self, scan_id: str) -> None:
        frames = [dict(r) for r in self._db.execute(
            "SELECT angle_idx, path, commanded_deg, reported_deg, timestamp FROM frame"
            " WHERE scan_id=? ORDER BY angle_idx", (scan_id,))]
        pose = [{k: f[k] for k in ("angle_idx", "commanded_deg", "reported_deg")} for f in frames]
        with self._db:
            self._db.execute(
                "UPDATE scan SET status='complete', turntable_pose_json=? WHERE scan_id=?",
                (json.dumps(pose), scan_id))
        row = self._db.execute(
            "SELECT s.*, t.device_id FROM scan s JOIN test_session t USING(session_id)"
            " WHERE s.scan_id=?", (scan_id,)).fetchone()
        scan = dict(row)
        scan["turntable_pose"] = json.loads(scan.pop("turntable_pose_json"))
        sidecar = {"schema_version": SCHEMA_VERSION, "scan": scan, "frames": frames}
        (self._scan_dir(scan_id) / "scan.json").write_text(
            json.dumps(sidecar, indent=2), encoding="utf-8")

    def _scan_dir(self, scan_id: str) -> Path:
        row = self._db.execute(
            "SELECT t.device_id, s.session_id FROM scan s JOIN test_session t USING(session_id)"
            " WHERE s.scan_id=?", (scan_id,)).fetchone()
        if row is None:
            raise KeyError(f"unknown scan_id {scan_id}")
        return self.root / row["device_id"] / row["session_id"] / scan_id
