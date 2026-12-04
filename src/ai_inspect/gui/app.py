"""One-button Scan GUI (tkinter, stdlib). Calls ScanOrchestrator.run only.

TODO(branding): Zebra branding applies but the brand guideline file is unverified
(BRANDING_UNVERIFIED). Styling is deliberately neutral until it is confirmed.
"""
from __future__ import annotations

import queue
import threading
from typing import Callable


class ScanController:
    """Runs orchestrator.run in a worker thread; reports via a thread-safe queue.

    Messages: ("progress", done, total) | ("done", scan_id) | ("error", message).
    """

    def __init__(self, orchestrator, device_id: str, session_id: str,
                 stage: str = "baseline", cycle: int = 0):
        self.orchestrator = orchestrator
        self.args = (device_id, session_id, stage, cycle)
        self.events: queue.Queue = queue.Queue()
        self._thread: threading.Thread | None = None

    @property
    def running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def start(self) -> bool:
        if self.running:
            return False
        self._thread = threading.Thread(target=self._work, daemon=True)
        self._thread.start()
        return True

    def _work(self) -> None:
        try:
            scan_id = self.orchestrator.run(
                *self.args, on_progress=lambda d, t: self.events.put(("progress", d, t)))
            self.events.put(("done", scan_id))
        except Exception as exc:  # surface any failure to the UI
            self.events.put(("error", str(exc) or type(exc).__name__))


def run_gui(orchestrator, device_id: str, session_id: str,
            stage: str = "baseline", cycle: int = 0) -> None:
    import tkinter as tk
    from tkinter import ttk

    ctl = ScanController(orchestrator, device_id, session_id, stage, cycle)
    root = tk.Tk()
    root.title("AI Inspect")
    root.geometry("360x180")
    status = tk.StringVar(value="Ready")
    bar = ttk.Progressbar(root, maximum=100, length=300)
    button = ttk.Button(root, text="Scan")

    def poll() -> None:
        try:
            while True:
                ev = ctl.events.get_nowait()
                if ev[0] == "progress":
                    bar["value"] = 100 * ev[1] / ev[2]
                    status.set(f"Capturing {ev[1]}/{ev[2]}")
                elif ev[0] == "done":
                    status.set(f"Done: {ev[1]}")
                    button.state(["!disabled"])
                else:
                    status.set(f"Error: {ev[1]}")
                    button.state(["!disabled"])
        except queue.Empty:
            pass
        root.after(100, poll)

    def on_scan() -> None:
        bar["value"] = 0
        if ctl.start():
            button.state(["disabled"])
            status.set("Starting...")

    button.configure(command=on_scan)
    button.pack(pady=(20, 10), ipadx=20, ipady=8)
    bar.pack(pady=5)
    ttk.Label(root, textvariable=status, wraplength=330).pack(pady=5)
    poll()
    root.mainloop()
