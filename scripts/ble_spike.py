#!/usr/bin/env python3
"""Revopoint dual-axis turntable BLE spike (standalone demo).

  python scripts/ble_spike.py scan                 # list BLE devices, highlight turntable
  python scripts/ble_spike.py gatt                 # enumerate services/characteristics
  python scripts/ble_spike.py query                # read angle/speed/tilt (no motion)
  python scripts/ble_spike.py tilt [--repeats N]  # tilt 0 -> +-15 -> +-30 -> 0 (platter must be clear)
  python scripts/ble_spike.py step [--repeats N] [--step 15] [--speed S]
                                                   # step-and-settle 0..360, back to 0
Needs: pip install -e ".[ble]"   (bleak, BlueZ on Linux). Only one BLE client at a time.
"""
from __future__ import annotations

import argparse
import asyncio
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from bleak import BleakClient, BleakScanner  # noqa: E402

from ai_inspect.turntable.revopoint import CHAR_UUID, DEFAULT_NAME, RevopointTurntable  # noqa: E402


async def _find(address: str | None):
    if address:
        return await BleakScanner.find_device_by_address(address, timeout=10)
    return await BleakScanner.find_device_by_name(DEFAULT_NAME, timeout=10)


async def cmd_scan(_args) -> None:
    found = await BleakScanner.discover(timeout=8, return_adv=True)
    for dev, adv in sorted(found.values(), key=lambda x: -x[1].rssi):
        mark = "  <== turntable" if (dev.name or "") == DEFAULT_NAME else ""
        print(f"{dev.address}  rssi={adv.rssi:4d}  {dev.name or '-'}{mark}")


async def cmd_gatt(args) -> None:
    dev = await _find(args.address)
    if dev is None:
        sys.exit("turntable not found")
    async with BleakClient(dev) as c:
        print(f"{dev.address} {dev.name}")
        for s in c.services:
            print(f"service {s.uuid}  {s.description}")
            for ch in s.characteristics:
                print(f"  char {ch.uuid} handle={ch.handle} props={','.join(ch.properties)}")
                for d in ch.descriptors:
                    try:
                        val = bytes(await c.read_gatt_descriptor(d.handle))
                    except Exception as exc:  # noqa: BLE001
                        val = repr(exc).encode()
                    print(f"    desc {d.uuid} = {val!r}")


async def cmd_query(args) -> None:
    dev = await _find(args.address)
    if dev is None:
        sys.exit("turntable not found")
    async with BleakClient(dev) as c:
        for q in ("+QT,CHANGEANGLE;", "+QT,TURNSPEED;", "+QR,TILTVALUE;", "+QR,TILTSPEED;"):
            await c.write_gatt_char(CHAR_UUID, q.encode(), response=False)
            await asyncio.sleep(0.05)
            print(f"{q:20s} -> {bytes(await c.read_gatt_char(CHAR_UUID)).decode(errors='replace')}")


def cmd_step(args) -> None:
    tt = RevopointTurntable(address=args.address, speed=args.speed)
    tt.connect()
    try:
        print(f"connected {tt.address}; counter={tt.current_angle():.1f}")
        t = time.monotonic()
        tt.home()
        print(f"home: {time.monotonic() - t:.2f}s counter={tt.current_angle():.1f}")
        n = round(360 / args.step)
        errs: dict[int, list[float]] = {i: [] for i in range(n)}
        step_times: list[float] = []
        for r in range(args.repeats):
            t_run = time.monotonic()
            for i in range(n):
                t = time.monotonic()
                p = tt.rotate_to(i * args.step)
                dt = time.monotonic() - t
                if i:
                    step_times.append(dt)
                errs[i].append(p.reported_deg - p.commanded_deg)
                print(f"run{r} i={i:2d} cmd={p.commanded_deg:6.1f} rep={p.reported_deg:7.2f} {dt:5.2f}s")
            t = time.monotonic()
            p = tt.rotate_to(0.0)
            print(f"run{r} return-to-0 rep={p.reported_deg:.2f} {time.monotonic() - t:.2f}s;"
                  f" run total {time.monotonic() - t_run:.1f}s")
        all_err = [e for v in errs.values() for e in v]
        print("\n== summary ==")
        print(f"step time ({args.step} deg): mean {statistics.mean(step_times):.2f}s "
              f"min {min(step_times):.2f} max {max(step_times):.2f} (n={len(step_times)})")
        print(f"reported-commanded error: mean {statistics.mean(all_err):+.2f} "
              f"max|e| {max(map(abs, all_err)):.2f} deg")
        if args.repeats > 1:
            spread = max(max(v) - min(v) for v in errs.values())
            print(f"repeatability (max spread per angle across runs): {spread:.2f} deg")
        print(f"final counter {tt.current_angle():.1f}")
    finally:
        tt.close()


def cmd_tilt(args) -> None:
    tt = RevopointTurntable(address=args.address)
    tt.connect()
    try:
        tt.tilt_home()
        for r in range(args.repeats):
            for t in (15.0, 30.0, 0.0, -15.0, -30.0, 0.0):
                t0 = time.monotonic()
                p = tt.tilt_to(t)
                print(f"run{r} tilt cmd={t:6.1f} rep={p.reported_deg:6.2f} {time.monotonic() - t0:5.2f}s")
    finally:
        try:
            tt.tilt_home()
        finally:
            tt.close()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["scan", "gatt", "query", "step", "tilt"])
    ap.add_argument("--address", help="BLE address (skip name scan)")
    ap.add_argument("--repeats", type=int, default=1)
    ap.add_argument("--step", type=float, default=15.0)
    ap.add_argument("--speed", type=float, default=None, help="+CT,TURNSPEED value (smaller = faster)")
    args = ap.parse_args()
    if args.cmd == "step":
        cmd_step(args)
    elif args.cmd == "tilt":
        cmd_tilt(args)
    else:
        asyncio.run({"scan": cmd_scan, "gatt": cmd_gatt, "query": cmd_query}[args.cmd](args))


if __name__ == "__main__":
    main()
