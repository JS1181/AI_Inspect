"""RevopointTurntable tests against a fake BLE client (no bleak, no hardware)."""
import asyncio

import pytest

from ai_inspect.turntable.base import TurntableError
from ai_inspect.turntable.revopoint import RevopointTurntable, _wrap180


class FakeClient:
    """Fake BleakClient. Models the firmware's cumulative counter.

    A TURNANGLE write sets a target; every counter query advances the counter by
    `step` toward it (or never moves if `frozen`). Replies go out via read_gatt_char
    or, when `driver._notify` is set, as notifications (preceded by a stale +OK;).
    """

    def __init__(self, driver, counter=0.0, step=100.0, frozen=False, stop_at=None):
        self.driver, self.counter, self.step = driver, counter, step
        self.frozen, self.stop_at = frozen, stop_at
        self.target = counter
        self.writes: list[str] = []
        self.reads = 0
        self.last_reply = b"+OK;"
        self.silent_notify = False  # notify enabled but no reply ever arrives
        self.disconnected = False
        # tilt axis: independent of rotation; firmware may land `tilt_land_offset` short of target
        self.tilt, self.tilt_target = 0.0, 0.0
        self.tilt_step, self.tilt_frozen, self.tilt_land_offset = 100.0, False, 0.0

    async def write_gatt_char(self, _uuid, data, response=False):
        cmd = bytes(data).decode()
        self.writes.append(cmd)
        if cmd.startswith("+CT,TURNANGLE="):
            self.target = self.counter + float(cmd.split("=")[1].rstrip(";"))
        elif cmd.startswith("+CR,TILTVALUE="):
            t = float(cmd.split("=")[1].rstrip(";"))
            self.tilt_target = t - self.tilt_land_offset if t > self.tilt else t + self.tilt_land_offset
        elif cmd.startswith("+QR,TILTVALUE"):
            if not self.tilt_frozen:
                delta = self.tilt_target - self.tilt
                self.tilt += max(-self.tilt_step, min(self.tilt_step, delta))
            self.last_reply = f"+DATA={self.tilt:.1f};".encode()
            if self.driver._notify:
                self.driver._replies.put_nowait(self.last_reply)
        elif cmd.startswith("+QT,CHANGEANGLE"):
            if not self.frozen:
                delta = self.target - self.counter
                move = max(-self.step, min(self.step, delta))
                self.counter += move
                if self.stop_at is not None and abs(self.counter - self.stop_at) < 1e-9:
                    self.target = self.counter
            if not self.silent_notify:
                self.last_reply = f"+DATA={self.counter % 360:.1f};".encode()
            if self.driver._notify and not self.silent_notify:
                self.driver._replies.put_nowait(b"+OK;")
                self.driver._replies.put_nowait(self.last_reply)

    async def read_gatt_char(self, _uuid):
        self.reads += 1
        return self.last_reply

    async def disconnect(self):
        self.disconnected = True


def make(counter=0.0, **kw):
    drv_kw = dict(poll_s=0.0, reply_delay_s=0.0, reply_timeout_s=0.05, start_timeout_s=0.2, move_timeout_s=0.5)
    client_kw = {k: kw.pop(k) for k in ("step", "frozen", "stop_at") if k in kw}
    tilt_kw = {k: kw.pop(k) for k in ("tilt", "tilt_step", "tilt_frozen", "tilt_land_offset") if k in kw}
    drv_kw.update(kw)
    tt = RevopointTurntable(**drv_kw)
    tt._replies = None
    client = FakeClient(tt, counter, **client_kw)
    client.tilt = client.tilt_target = tilt_kw.get("tilt", 0.0)
    client.tilt_step = tilt_kw.get("tilt_step", 100.0)
    client.tilt_frozen = tilt_kw.get("tilt_frozen", False)
    client.tilt_land_offset = tilt_kw.get("tilt_land_offset", 0.0)
    tt._tilt = client.tilt
    tt._client = client
    tt._pos = counter
    return tt, client


def amove(tt, start, delta):
    async def go():
        tt._replies = asyncio.Queue()
        return await tt._amove(start, delta)
    return asyncio.run(go())


# ---- _wrap180 ---------------------------------------------------------------
@pytest.mark.parametrize("deg,expected", [
    (0, 0), (90, 90), (180, 180), (-180, 180), (181, -179), (345, -15), (360, 0), (-190, 170), (720.5, 0.5),
])
def test_wrap180(deg, expected):
    assert _wrap180(deg) == pytest.approx(expected)


# ---- _amove -------------------------------------------------------------------
def test_amove_arrives():
    tt, c = make(counter=0.0, step=5.0)
    assert amove(tt, 0.0, 15.0) == pytest.approx(15.0)
    assert any(w.startswith("+CT,TURNANGLE=15.0") for w in c.writes)
    assert "+CT,STOP;" not in c.writes


def test_amove_wrap_345_to_0():
    """Counter wraps to 0.0 (not 360.0); arrival is judged modulo 360."""
    tt, c = make(counter=345.0, step=5.0)
    c.counter = 345.0
    a = amove(tt, 345.0, 15.0)
    assert abs(_wrap180(a - 360.0)) <= tt.arrive_tol_deg
    assert "+CT,STOP;" not in c.writes


def test_amove_stable_within_tol_returns():
    """Motor stops 0.4 deg short: stable reads, within tol_deg (0.5) -> accepted."""
    tt, c = make(counter=0.0, step=100.0)
    orig_write = c.write_gatt_char

    async def short_write(uuid, data, response=False):
        await orig_write(uuid, data, response)
        if bytes(data).decode().startswith("+CT,TURNANGLE="):
            c.target = c.counter + 14.6
    c.write_gatt_char = short_write
    a = amove(tt, 0.0, 15.0)
    assert a == pytest.approx(14.6)
    assert "+CT,STOP;" not in c.writes


def test_amove_stable_outside_tol_stops_and_raises():
    tt, c = make(counter=0.0)
    orig_write = c.write_gatt_char

    async def short_write(uuid, data, response=False):
        await orig_write(uuid, data, response)
        if bytes(data).decode().startswith("+CT,TURNANGLE="):
            c.target = c.counter + 10.0  # stalls 5 deg short
    c.write_gatt_char = short_write
    with pytest.raises(TurntableError, match="stopped at"):
        amove(tt, 0.0, 15.0)
    assert c.writes[-1] == "+CT,STOP;"


def test_amove_no_motion_times_out_without_stop():
    tt, c = make(counter=0.0, frozen=True, start_timeout_s=0.05)
    with pytest.raises(TurntableError, match="no motion"):
        amove(tt, 0.0, 15.0)
    assert "+CT,STOP;" not in c.writes  # nothing moved, nothing to stop


def test_amove_move_timeout_sends_stop():
    """Counter keeps creeping (never stable, never arrives) -> move timeout + STOP."""
    tt, c = make(counter=0.0, step=0.2, move_timeout_s=0.05, poll_s=0.002)
    with pytest.raises(TurntableError, match="move timeout"):
        amove(tt, 0.0, 300.0)
    assert c.writes[-1] == "+CT,STOP;"


# ---- rotate_to (full sync path on the private loop) -----------------------------
def run_rotate(tt, deg):
    tt._start_loop()
    try:
        return tt.rotate_to(deg)
    finally:
        tt._stop_loop()


def test_rotate_to_moves_and_reports():
    tt, c = make(counter=0.0, step=20.0)
    r = run_rotate(tt, 15.0)
    assert r.commanded_deg == 15.0 and r.reported_deg == pytest.approx(15.0, abs=0.2)
    assert tt._pos == pytest.approx(15.0)


def test_rotate_to_tolerance_skip_sends_nothing():
    tt, c = make(counter=10.0)
    r = run_rotate(tt, 10.3)  # delta 0.3 <= tol 0.5
    assert c.writes == []
    assert r.reported_deg == pytest.approx(10.0)


def test_rotate_to_uses_shortest_path():
    tt, c = make(counter=350.0, step=100.0)
    c.counter = 350.0
    run_rotate(tt, 10.0)
    assert "+CT,TURNANGLE=20.0;" in c.writes


def test_rotate_to_near_zero_reports_small_negative_not_359():
    tt, c = make(counter=0.0)
    c.counter = 359.9
    tt._pos = 359.9
    r = run_rotate(tt, 0.0)  # delta 0.1 -> skipped; reported next to commanded
    assert r.reported_deg == pytest.approx(-0.1, abs=0.01)


def test_rotate_to_rejects_out_of_range():
    tt, _ = make()
    for bad in (-1.0, 360.0):
        with pytest.raises(ValueError):
            tt.rotate_to(bad)


def test_rotate_to_not_connected_raises():
    tt = RevopointTurntable()
    tt._pos = 0.0
    with pytest.raises(TurntableError, match="not connected"):
        tt.rotate_to(15.0)


def test_rotate_to_failure_clears_cached_pose():
    tt, c = make(counter=0.0, frozen=True, start_timeout_s=0.05)
    with pytest.raises(TurntableError):
        run_rotate(tt, 15.0)
    assert tt._pos is None  # unknown after a failed move; next call re-reads the counter


# ---- _aquery: notify vs read fallback -------------------------------------------
def query(tt):
    async def go():
        tt._replies = asyncio.Queue()
        return await tt._aquery("+QT,CHANGEANGLE;")
    return asyncio.run(go())


def test_query_read_fallback_when_notify_off():
    tt, c = make(counter=12.0, step=0.0)
    tt._notify = False
    assert query(tt) == "+DATA=12.0;"
    assert c.reads == 1


def test_query_notify_skips_stale_ok_and_does_not_read():
    tt, c = make(counter=12.0, step=0.0)
    tt._notify = True
    assert query(tt) == "+DATA=12.0;"
    assert c.reads == 0


def test_query_notify_timeout_falls_back_to_read():
    tt, c = make(counter=12.0, step=0.0)
    tt._notify = True
    c.silent_notify = True
    c.last_reply = b"+DATA=7.0;"
    assert query(tt) == "+DATA=7.0;"
    assert c.reads == 1


def test_angle_bad_reply_raises():
    tt, c = make()
    tt._notify = False
    c.last_reply = b"+OK;"

    async def go():
        tt._replies = asyncio.Queue()
        c.write_gatt_char = _noop_write
        return await tt._aangle()
    with pytest.raises(TurntableError, match="unexpected angle reply"):
        asyncio.run(go())


async def _noop_write(*a, **k):
    return None


def test_write_without_connection_raises():
    tt = RevopointTurntable()
    with pytest.raises(TurntableError, match="connection lost"):
        asyncio.run(tt._awrite("+CT,STOP;"))


def test_write_splits_into_20_byte_chunks():
    tt, c = make()
    asyncio.run(tt._awrite("+CT,TURNANGLE=123.4;+CT,TURNSPEED=2.00;"))
    assert all(len(w) <= 20 for w in c.writes) and "".join(c.writes) == "+CT,TURNANGLE=123.4;+CT,TURNSPEED=2.00;"


# ---- tilt axis (v0.3) ---------------------------------------------------------------
def run_tilt(tt, deg):
    tt._start_loop()
    try:
        tt._replies = asyncio.run_coroutine_threadsafe(_mkq(), tt._loop).result(2)
        return tt.tilt_to(deg)
    finally:
        tt._stop_loop()


async def _mkq():
    return asyncio.Queue()


def tilt_writes(c):
    return [w for w in c.writes if w.startswith("+CR,")]


def test_tilt_to_moves_and_reports():
    tt, c = make(tilt=0.0, tilt_step=5.0)
    r = run_tilt(tt, 15.0)
    assert r.commanded_deg == 15.0 and r.reported_deg == pytest.approx(15.0, abs=0.2)
    assert tilt_writes(c) == ["+CR,TILTVALUE=15.0;"] and tt._tilt == pytest.approx(15.0)


@pytest.mark.parametrize("target", [-30.0, 30.0])
def test_tilt_to_accepts_range_limits(target):
    tt, c = make(tilt_step=20.0)
    assert run_tilt(tt, target).reported_deg == pytest.approx(target, abs=0.2)


def test_tilt_to_skips_within_tolerance():
    tt, c = make(tilt=10.0)
    r = run_tilt(tt, 10.5)  # |delta| 0.5 <= tilt_tol_deg 0.6
    assert tilt_writes(c) == [] and r.reported_deg == pytest.approx(10.0)
    assert r.commanded_deg == 10.5


def test_tilt_to_moves_just_outside_tolerance():
    tt, c = make(tilt=10.0, tilt_step=1.0)
    run_tilt(tt, 10.7)  # delta 0.7 > 0.6 -> a move is sent
    assert tilt_writes(c) == ["+CR,TILTVALUE=10.7;"]


@pytest.mark.parametrize("bad", [-30.1, 30.1, 90.0, -45.0])
def test_tilt_to_rejects_out_of_range_without_io(bad):
    tt, c = make()
    with pytest.raises(ValueError):
        tt.tilt_to(bad)
    assert c.writes == []


def test_tilt_deadband_stop_within_tol_is_accepted():
    """Firmware lands 0.4 deg short (known deadband near 0): stopped within tol -> arrived, no STOP."""
    tt, c = make(tilt=20.0, tilt_step=5.0, tilt_land_offset=0.4)
    r = run_tilt(tt, 0.0)
    assert r.reported_deg == pytest.approx(0.4, abs=0.01)
    assert "+CR,STOP;" not in c.writes


def test_tilt_stall_outside_tol_sends_stop_and_raises():
    tt, c = make(tilt=20.0, tilt_step=5.0, tilt_land_offset=2.0)  # stops 2 deg short
    with pytest.raises(TurntableError, match="tilt stopped at"):
        run_tilt(tt, 0.0)
    assert c.writes[-1] == "+CR,STOP;"
    assert tt._tilt is None  # unknown after a failed move


def test_tilt_no_motion_raises_without_stop():
    tt, c = make(tilt=0.0, tilt_frozen=True, start_timeout_s=0.05)
    with pytest.raises(TurntableError, match="no tilt motion"):
        run_tilt(tt, 15.0)
    assert "+CR,STOP;" not in c.writes
    assert tt._tilt is None


def test_tilt_timeout_sends_stop():
    tt, c = make(tilt=0.0, tilt_step=0.2, tilt_timeout_s=0.05, poll_s=0.002)
    with pytest.raises(TurntableError, match="tilt timeout"):
        run_tilt(tt, 30.0)
    assert c.writes[-1] == "+CR,STOP;"


def test_tilt_home_goes_to_zero():
    tt, c = make(tilt=15.0, tilt_step=5.0)
    tt._start_loop()
    try:
        tt._replies = asyncio.run_coroutine_threadsafe(_mkq(), tt._loop).result(2)
        tt.tilt_home()
    finally:
        tt._stop_loop()
    assert tilt_writes(c) == ["+CR,TILTVALUE=0.0;"] and tt._tilt == pytest.approx(0.0, abs=0.2)


def test_tilt_reads_counter_when_cache_empty():
    tt, c = make(tilt=12.0)
    tt._tilt = None
    r = run_tilt(tt, 12.2)  # read 12.0 first, then within tol -> no move
    assert any(w.startswith("+QR,TILTVALUE") for w in c.writes) and tilt_writes(c) == []
    assert r.reported_deg == pytest.approx(12.0)


def test_tilt_does_not_disturb_rotation_cache():
    tt, c = make(counter=100.0, tilt_step=50.0)
    run_tilt(tt, 20.0)
    assert tt._pos == 100.0
    assert not any(w.startswith("+CT,") for w in c.writes)


def test_tilt_bad_reply_raises():
    tt, c = make()
    tt._notify = False

    async def go():
        c.write_gatt_char = _noop_write
        c.last_reply = b"+OK;"
        return await tt._atilt()
    with pytest.raises(TurntableError, match="unexpected tilt reply"):
        asyncio.run(go())


def test_tilt_to_not_connected_raises():
    tt = RevopointTurntable()
    tt._tilt = 0.0
    with pytest.raises(TurntableError, match="not connected"):
        tt.tilt_to(10.0)
