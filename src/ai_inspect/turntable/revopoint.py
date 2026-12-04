"""Revopoint dual-axis turntable driver over BLE (bleak / BlueZ).

Protocol (see docs/ble_protocol.md): ASCII commands ``+AXIS,CMD=VAL;`` written to
characteristic 0xFFE1 (service 0xFFE0); the reply ``+DATA=...;`` is read back from
the same characteristic. Rotation is relative only (``+CT,TURNANGLE=d;``); the device
keeps a cumulative angle counter since power-on (``+QT,CHANGEANGLE;``). There is no
"motion done" message, so completion is detected by polling the counter.

Angle reference: 0 deg = the table position at power-on (counter == 0 mod 360).
The sync API runs bleak on a private asyncio loop in a daemon thread.
"""
from __future__ import annotations

import asyncio
import re
import threading
import time
from collections.abc import Coroutine
from typing import Any, TypeVar

from ai_inspect.turntable.base import PoseResult, Turntable, TurntableError

DEFAULT_NAME = "REVO_DUAL_AXIS_TABLE"
SERVICE_UUID = "0000ffe0-0000-1000-8000-00805f9b34fb"
CHAR_UUID = "0000ffe1-0000-1000-8000-00805f9b34fb"
TILT_MIN, TILT_MAX = -30.0, 30.0  # community-documented firmware range (verified on our unit)
_CHUNK = 20  # bytes per write; the official app splits commands at 20 bytes (default MTU)
_DATA_RE = re.compile(r"\+DATA=([-+]?\d+(?:\.\d+)?)")

T = TypeVar("T")


def _wrap180(deg: float) -> float:
    """Map an angle to (-180, 180]."""
    d = (deg + 180.0) % 360.0 - 180.0
    return 180.0 if d == -180.0 else d


class RevopointTurntable(Turntable):
    def __init__(
        self,
        address: str | None = None,
        name: str = DEFAULT_NAME,
        speed: float | None = None,
        tol_deg: float = 0.5,
        arrive_tol_deg: float = 0.15,
        poll_s: float = 0.05,
        stable_reads: int = 2,
        start_timeout_s: float = 3.0,
        move_timeout_s: float = 60.0,
        scan_timeout_s: float = 10.0,
        reply_delay_s: float = 0.05,
        reply_timeout_s: float = 1.0,
        tilt_tol_deg: float = 0.6,
        tilt_arrive_tol_deg: float = 0.15,
        tilt_timeout_s: float = 20.0,
    ) -> None:
        self.address = address
        self.name = name
        self.speed = speed
        self.tol_deg = tol_deg
        self.arrive_tol_deg = arrive_tol_deg
        self.poll_s = poll_s
        self.stable_reads = stable_reads
        self.start_timeout_s = start_timeout_s
        self.move_timeout_s = move_timeout_s
        self.scan_timeout_s = scan_timeout_s
        self.reply_delay_s = reply_delay_s
        self.reply_timeout_s = reply_timeout_s
        self.tilt_tol_deg = tilt_tol_deg
        self.tilt_arrive_tol_deg = tilt_arrive_tol_deg
        self.tilt_timeout_s = tilt_timeout_s
        self._notify = False
        self._replies: asyncio.Queue[bytes] | None = None
        self._pos: float | None = None  # cached cumulative counter (only one BLE client allowed)
        self._tilt: float | None = None  # cached tilt reading
        self._client: Any = None
        self._loop: asyncio.AbstractEventLoop | None = None
        self._thread: threading.Thread | None = None

    # ---- event loop plumbing -------------------------------------------------
    def _run(self, coro: Coroutine[Any, Any, T], timeout: float | None = None) -> T:
        if self._loop is None:
            coro.close()
            raise TurntableError("not connected")
        fut = asyncio.run_coroutine_threadsafe(coro, self._loop)
        try:
            return fut.result(timeout)
        except TurntableError:
            raise
        except Exception as exc:  # bleak/D-Bus errors, timeouts
            fut.cancel()
            raise TurntableError(f"BLE error: {exc!r}") from exc

    def _start_loop(self) -> None:
        self._loop = asyncio.new_event_loop()
        self._thread = threading.Thread(target=self._loop.run_forever, name="revopoint-ble", daemon=True)
        self._thread.start()

    def _stop_loop(self) -> None:
        if self._loop is not None:
            self._loop.call_soon_threadsafe(self._loop.stop)
            if self._thread is not None:
                self._thread.join(timeout=5)
            self._loop.close()
        self._loop = None
        self._thread = None

    # ---- async primitives ----------------------------------------------------
    async def _aconnect(self) -> None:
        from bleak import BleakClient, BleakScanner

        if self.address:
            dev = await BleakScanner.find_device_by_address(self.address, timeout=self.scan_timeout_s)
        else:
            dev = await BleakScanner.find_device_by_name(self.name, timeout=self.scan_timeout_s)
        if dev is None and self.address:
            dev = self.address  # stale BlueZ connection stops advertising; connect by address
        if dev is None:
            raise TurntableError(f"turntable not found ({self.name}); powered on, other client connected?")
        client = BleakClient(dev, disconnected_callback=self._on_disconnect)
        await client.connect()
        if client.services.get_characteristic(CHAR_UUID) is None:
            await client.disconnect()
            raise TurntableError("characteristic 0xFFE1 not found; not a Revopoint turntable?")
        self._client = client
        self.address = client.address
        self._replies = asyncio.Queue()
        try:  # replies arrive as notifications ~0.24 s vs ~0.55 s for a GATT read
            await client.start_notify(CHAR_UUID, lambda _h, d: self._replies.put_nowait(bytes(d)))
            self._notify = True
        except Exception:  # noqa: BLE001 - fall back to read polling
            self._notify = False

    def _on_disconnect(self, _client: Any) -> None:
        self._client = None

    async def _awrite(self, cmd: str) -> None:
        if self._client is None:
            raise TurntableError("connection lost")
        data = cmd.encode("ascii")
        for i in range(0, len(data), _CHUNK):
            await self._client.write_gatt_char(CHAR_UUID, data[i : i + _CHUNK], response=False)

    async def _aquery(self, cmd: str) -> str:
        if self._notify:
            while not self._replies.empty():  # drop stale replies
                self._replies.get_nowait()
            await self._awrite(cmd)
            deadline = time.monotonic() + self.reply_timeout_s
            try:
                while True:  # skip late "+OK;" acks from earlier commands
                    raw = await asyncio.wait_for(self._replies.get(), max(0.0, deadline - time.monotonic()))
                    text = raw.decode("ascii", errors="replace")
                    if text.startswith("+DATA="):
                        return text
            except asyncio.TimeoutError:
                pass  # fall through to a direct read
        else:
            await self._awrite(cmd)
            await asyncio.sleep(self.reply_delay_s)
        if self._client is None:
            raise TurntableError("connection lost")
        raw = await self._client.read_gatt_char(CHAR_UUID)
        return bytes(raw).decode("ascii", errors="replace")

    async def _aangle(self) -> float:
        reply = await self._aquery("+QT,CHANGEANGLE;")
        m = _DATA_RE.search(reply)
        if m is None:
            raise TurntableError(f"unexpected angle reply: {reply!r}")
        return float(m.group(1))

    async def _amove(self, start: float, delta: float) -> float:
        """Send a relative move and poll the cumulative counter until it reaches the target.

        The counter is the firmware's step count, so reaching the target means the motor
        has finished stepping; mechanical settling is the orchestrator's settle_s.
        """
        target = start + delta
        await self._awrite(f"+CT,TURNANGLE={delta:.1f};")
        t0 = time.monotonic()
        last = start
        stable = 0
        moved = False
        while True:
            await asyncio.sleep(self.poll_s)
            a = await self._aangle()
            elapsed = time.monotonic() - t0
            # counter wraps (e.g. 345 + 15 reads 0.0, not 360.0): compare modulo 360
            moved = moved or abs(_wrap180(a - start)) > 0.05
            stable = stable + 1 if abs(_wrap180(a - last)) < 0.05 else 0
            last = a
            err = abs(_wrap180(a - target))
            # tight arrival band: mid-deceleration reads within 0.5 deg are common
            if err <= self.arrive_tol_deg:
                return a
            if moved and stable >= self.stable_reads:  # motor stopped
                if err <= self.tol_deg:
                    return a
                await self._awrite("+CT,STOP;")
                raise TurntableError(f"stopped at {a:.1f}, target {target:.1f}")
            if not moved and elapsed > self.start_timeout_s:
                raise TurntableError(f"no motion within {self.start_timeout_s}s (counter {a:.1f})")
            if elapsed > self.move_timeout_s:
                await self._awrite("+CT,STOP;")
                raise TurntableError(f"move timeout at {a:.1f}, target {target:.1f}")

    async def _atilt(self) -> float:
        reply = await self._aquery("+QR,TILTVALUE;")
        m = _DATA_RE.search(reply)
        if m is None:
            raise TurntableError(f"unexpected tilt reply: {reply!r}")
        return float(m.group(1))

    async def _atilt_move(self, start: float, target: float) -> float:
        """Absolute tilt move; poll the tilt reading until it arrives or the motor stops.

        The firmware has ~0.2-0.5 deg of deadband near 0 (returns land on 0.3-0.5), so a stopped
        axis within ``tilt_tol_deg`` of target counts as arrived.
        """
        await self._awrite(f"+CR,TILTVALUE={target:.1f};")
        t0 = time.monotonic()
        last = start
        stable = 0
        moved = False
        while True:
            await asyncio.sleep(self.poll_s)
            a = await self._atilt()
            elapsed = time.monotonic() - t0
            moved = moved or abs(a - start) > 0.15
            stable = stable + 1 if abs(a - last) < 0.05 else 0
            last = a
            err = abs(a - target)
            if err <= self.tilt_arrive_tol_deg:
                return a
            if moved and stable >= self.stable_reads:  # axis stopped
                if err <= self.tilt_tol_deg:
                    return a
                await self._awrite("+CR,STOP;")
                raise TurntableError(f"tilt stopped at {a:.1f}, target {target:.1f}")
            if not moved and elapsed > self.start_timeout_s:
                raise TurntableError(f"no tilt motion within {self.start_timeout_s}s (reading {a:.1f})")
            if elapsed > self.tilt_timeout_s:
                await self._awrite("+CR,STOP;")
                raise TurntableError(f"tilt timeout at {a:.1f}, target {target:.1f}")

    # ---- Turntable contract --------------------------------------------------
    def connect(self) -> None:
        if self._client is not None:
            return
        self._start_loop()
        try:
            self._run(self._aconnect(), timeout=self.scan_timeout_s + 30)
            if self.speed is not None:
                self._run(self._awrite(f"+CT,TURNSPEED={self.speed:.2f};"), timeout=5)
                time.sleep(0.15)
            self._pos = self._run(self._aangle(), timeout=5)  # also checks the protocol answers
        except Exception:
            self.close()
            raise

    def close(self) -> None:
        if self._loop is not None and self._client is not None:
            try:
                self._run(self._client.disconnect(), timeout=10)
            except TurntableError:
                pass
        self._client = None
        self._pos = None
        self._tilt = None
        self._stop_loop()

    def current_angle(self) -> float:
        """Cumulative counter since power-on (degrees, may exceed +-360); refreshes the cache."""
        self._pos = self._run(self._aangle(), timeout=5)
        return self._pos

    def home(self) -> None:
        self.rotate_to(0.0)

    def rotate_to(self, deg: float) -> PoseResult:
        if not 0.0 <= deg < 360.0:
            raise ValueError(f"deg must be in [0, 360), got {deg}")
        cur = self._pos if self._pos is not None else self.current_angle()
        delta = round(_wrap180(deg - cur), 1)  # shortest path; scans run forward
        if abs(delta) <= self.tol_deg:
            final = cur
        else:
            self._pos = None  # unknown until the move completes
            final = self._run(self._amove(cur, delta), timeout=self.move_timeout_s + 10)
        self._pos = final
        # reported expressed next to commanded (e.g. 0 -> -0.1, not 359.9)
        return PoseResult(commanded_deg=deg, reported_deg=round(deg + _wrap180(final - deg), 2))

    # ---- tilt axis (additive; independent of rotate_to) ----------------------
    def current_tilt(self) -> float:
        """Tilt reading in degrees; refreshes the cache."""
        self._tilt = self._run(self._atilt(), timeout=5)
        return self._tilt

    def tilt_to(self, deg: float) -> PoseResult:
        """Absolute tilt in [-30, 30] deg; blocks until the axis arrives."""
        if not TILT_MIN <= deg <= TILT_MAX:
            raise ValueError(f"tilt deg must be in [{TILT_MIN}, {TILT_MAX}], got {deg}")
        cur = self._tilt if self._tilt is not None else self.current_tilt()
        if abs(deg - cur) <= self.tilt_tol_deg:
            final = cur  # already there (firmware will not move inside its deadband)
        else:
            self._tilt = None  # unknown until the move completes
            final = self._run(self._atilt_move(cur, deg), timeout=self.tilt_timeout_s + 10)
        self._tilt = final
        return PoseResult(commanded_deg=deg, reported_deg=round(final, 2))

    def tilt_home(self) -> None:
        self.tilt_to(0.0)
