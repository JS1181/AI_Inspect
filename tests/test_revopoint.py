"""RevopointTurntable tests against a fake BLE client (no bleak, no hardware)."""
import asyncio

import pytest

from ai_inspect.turntable.base import TurntableError
from ai_inspect.turntable.revopoint import RevopointTurntable, _wrap180


class _RT(RevopointTurntable):
    """Stub the tilt methods (Turntable v0.3) until the Revopoint driver implements them (J-sweep)."""

    def tilt_to(self, deg):
        raise NotImplementedError

    def tilt_home(self):
        raise NotImplementedError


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

    async def write_gatt_char(self, _uuid, data, response=False):
        cmd = bytes(data).decode()
        self.writes.append(cmd)
        if cmd.startswith("+CT,TURNANGLE="):
            self.target = self.counter + float(cmd.split("=")[1].rstrip(";"))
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
    drv_kw.update(kw)
    tt = _RT(**drv_kw)
    tt._replies = None
    client = FakeClient(tt, counter, **client_kw)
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
    tt = _RT()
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
    tt = _RT()
    with pytest.raises(TurntableError, match="connection lost"):
        asyncio.run(tt._awrite("+CT,STOP;"))


def test_write_splits_into_20_byte_chunks():
    tt, c = make()
    asyncio.run(tt._awrite("+CT,TURNANGLE=123.4;+CT,TURNSPEED=2.00;"))
    assert all(len(w) <= 20 for w in c.writes) and "".join(c.writes) == "+CT,TURNANGLE=123.4;+CT,TURNSPEED=2.00;"
