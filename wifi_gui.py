"""Simple Tkinter GUI for the `wifi_scanner` utility.

Usage:
    python wifi_gui.py          # starts GUI
    python wifi_gui.py --test   # run a single scan and print JSON (headless)
"""
from __future__ import annotations
import argparse
import json
import threading
import queue
import time
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

from wifi_scanner import scan


class WifiGUI(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("Wi‑Fi Scanner")
        self.geometry("780x420")
        self._queue: queue.Queue = queue.Queue()
        self._running = False
        self._last_scan = []
        self._create_widgets()
        self.after(200, self._process_queue)

    def _create_widgets(self) -> None:
        frm = ttk.Frame(self)
        frm.pack(fill=tk.BOTH, expand=True, padx=8, pady=8)

        # Controls
        ctrl = ttk.Frame(frm)
        ctrl.pack(fill=tk.X)
        self.refresh_btn = ttk.Button(ctrl, text="Refresh", command=self.trigger_scan)
        self.refresh_btn.pack(side=tk.LEFT)

        self.cont_var = tk.BooleanVar(value=False)
        self.cont_chk = ttk.Checkbutton(ctrl, text="Continuous", variable=self.cont_var, command=self._toggle_cont)
        self.cont_chk.pack(side=tk.LEFT, padx=(8, 0))

        ttk.Label(ctrl, text="Interval(s):").pack(side=tk.LEFT, padx=(8, 0))
        self.interval_var = tk.DoubleVar(value=5.0)
        self.interval_spin = ttk.Spinbox(ctrl, from_=1, to=3600, increment=1, textvariable=self.interval_var, width=6)
        self.interval_spin.pack(side=tk.LEFT)

        ttk.Button(ctrl, text="Save JSON…", command=self._save_json).pack(side=tk.RIGHT)

        # Treeview for results
        cols = ("ssid", "bssid", "signal", "channel", "security")
        self.tree = ttk.Treeview(frm, columns=cols, show="headings")
        self.tree.heading("ssid", text="SSID")
        self.tree.heading("bssid", text="BSSID")
        self.tree.heading("signal", text="Signal")
        self.tree.heading("channel", text="Channel")
        self.tree.heading("security", text="Security")
        self.tree.column("ssid", width=220)
        self.tree.column("bssid", width=180)
        self.tree.column("signal", width=80, anchor=tk.CENTER)
        self.tree.column("channel", width=80, anchor=tk.CENTER)
        self.tree.column("security", width=160)
        self.tree.pack(fill=tk.BOTH, expand=True, pady=(8, 0))

        self.tree.bind("<Double-1>", self._on_double)

        # status
        self.status = ttk.Label(self, text="Ready")
        self.status.pack(fill=tk.X)

    def _on_double(self, event) -> None:
        sel = self.tree.selection()
        if not sel:
            return
        item = self.tree.item(sel[0])
        bssid = item.get("values", [None, None])[1]
        if bssid:
            self.clipboard_clear()
            self.clipboard_append(bssid)
            messagebox.showinfo("Copied", f"BSSID {bssid} copied to clipboard")

    def _save_json(self) -> None:
        if not self._last_scan:
            messagebox.showinfo("No data", "No scan results to save")
            return
        path = filedialog.asksaveasfilename(defaultextension=".json", filetypes=[("JSON files","*.json"), ("All files","*.*")])
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(self._last_scan, f, indent=2, ensure_ascii=False)
            messagebox.showinfo("Saved", f"Scan results saved to {path}")
        except Exception as e:
            messagebox.showerror("Error", str(e))

    def _toggle_cont(self) -> None:
        if self.cont_var.get():
            self._running = True
            self._start_continuous()
            self.status.config(text="Continuous scanning…")
        else:
            self._running = False
            self.status.config(text="Stopped continuous scanning")

    def _start_continuous(self) -> None:
        def loop():
            while self._running:
                self.trigger_scan()
                time.sleep(max(1.0, float(self.interval_var.get())))
        t = threading.Thread(target=loop, daemon=True)
        t.start()

    def trigger_scan(self) -> None:
        self.status.config(text="Scanning…")
        self.refresh_btn.config(state=tk.DISABLED)
        t = threading.Thread(target=self._worker_scan, daemon=True)
        t.start()

    def _worker_scan(self) -> None:
        try:
            results = scan()
        except Exception as e:
            results = {"error": str(e)}
        self._queue.put(results)

    def _process_queue(self) -> None:
        try:
            item = self._queue.get_nowait()
        except queue.Empty:
            self.after(200, self._process_queue)
            return
        # handle results
        if isinstance(item, dict) and item.get("error"):
            self.status.config(text=f"Error: {item.get('error')}")
            messagebox.showerror("Scan error", item.get("error"))
        else:
            self._last_scan = item
            self._populate_tree(item)
            self.status.config(text=f"Found {len(item)} networks")
        self.refresh_btn.config(state=tk.NORMAL)
        self.after(200, self._process_queue)

    def _populate_tree(self, items) -> None:
        for r in self.tree.get_children():
            self.tree.delete(r)
        for n in items:
            ssid = n.get("ssid", "")
            bssid = n.get("bssid", "")
            signal = n.get("signal", "")
            channel = n.get("channel", "")
            security = n.get("security", n.get("encryption", ""))
            self.tree.insert("", tk.END, values=(ssid, bssid, signal, channel, security))


def test_scan() -> None:
    """Run a single headless scan and print JSON (used with --test)."""
    results = scan()
    print(json.dumps(results, indent=2, ensure_ascii=False))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--test", action="store_true", help="run a single scan and print JSON")
    args = ap.parse_args()
    if args.test:
        test_scan()
        return
    app = WifiGUI()
    app.mainloop()


if __name__ == "__main__":
    main()
